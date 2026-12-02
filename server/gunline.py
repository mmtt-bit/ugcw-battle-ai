"""WIP21 (Parker's Crossroads 2026-11-22): batteries out of the woods.

Measured on battle-20261122-092954.jsonl: the 5th Ky battery (#4051) stood in dense forest in 220 of 253 states
and in forest in 31 more. The game's rules (sent by the plugin in the terrain message) give artillery 70 % of its
damage in dense forest and 80 % in forest, against 100 % on grass and roads. It was not far from the fight
(median 630 from the nearest enemy, always within range): it was on the wrong ground.

GunLine.step(): a battery that has stood `dwell_s` on bad ground with an enemy within its range (+ `margin`) and
no order of its own to move, limber or fall back gets a move to the best clear spot within `search` (100 to 600):
- ground in `good` (grass, road; scrub and wheat are accepted at 90 %), not lower than where it stands;
- at least `min_enemy` from every enemy seen, not more than `max_closer` nearer to the nearest one than now (or
  still `keep_back` from him), and within its range of him;
- our infantry in front of it (nearer to that enemy) within `screen_radius`, and no unit of ours within `room`.
Each battery is moved at most once per `cooldown_s`. The unpack on arrival is the usual unpack_orders.
"""
import math

from prompting import DEAD_STATUSES, split_units, unit_status

DEFAULT_GUNLINE = {
    "enabled": True,
    "bad": ["Forest", "DenseForest"],
    "good": {"Grass": 1.0, "Road": 1.0, "Scrub": 0.9, "Wheatfield": 0.9},
    "dwell_s": 120.0,
    "margin": 300.0,          # "in action": an enemy within its range + margin
    "search": [100.0, 200.0, 300.0, 400.0, 500.0, 600.0],   # deep woods: the first clear ground was 400+ away
    "angles": 16,
    "min_enemy": 350.0,
    "max_closer": 150.0,      # not more than this nearer to the enemy than now...
    "keep_back": 700.0,       # ...unless it stays at least this far from him
    "screen_radius": 350.0,
    "room": 60.0,
    "cooldown_s": 300.0,
}

KEEP = ("move", "limber", "fallback", "ammo", "supply")


def _d(ax, az, bx, bz):
    return math.hypot(ax - bx, az - bz)


class GunLine:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_GUNLINE, **(cfg or {})}
        self.since = {}       # battery id -> battle time it was first seen on bad ground
        self.moved = {}       # battery id -> battle time of its last move

    def reset(self):
        self.since, self.moved = {}, {}

    def spot(self, u, enemy, foes, friends, terrain, rng):
        cfg = self.cfg
        x, z = float(u["x"]), float(u["z"])
        here_h = terrain.height_at(x, z)
        d_now = _d(x, z, enemy["x"], enemy["z"])
        best = None
        n = int(cfg["angles"])
        for r in cfg["search"]:
            for k in range(n):
                a = 2 * math.pi * k / n
                sx, sz = x + math.cos(a) * float(r), z + math.sin(a) * float(r)
                if not terrain.inside(sx, sz) or not terrain.passable(sx, sz):
                    continue
                g = terrain.name_at(sx, sz)
                gain = (cfg["good"] or {}).get(g)
                if gain is None:
                    continue
                h = terrain.height_at(sx, sz)
                if h < here_h:
                    continue
                d_e = _d(sx, sz, enemy["x"], enemy["z"])
                if d_e > rng or d_e < min(d_now - float(cfg["max_closer"]), float(cfg["keep_back"])):
                    continue
                if any(_d(sx, sz, e["x"], e["z"]) < float(cfg["min_enemy"]) for e in foes):
                    continue
                if any(_d(sx, sz, f["x"], f["z"]) < float(cfg["room"]) for f in friends):
                    continue
                screened = any(f.get("kind") == "Infantry" and _d(sx, sz, f["x"], f["z"]) <= float(cfg["screen_radius"])
                               and _d(f["x"], f["z"], enemy["x"], enemy["z"]) < d_e for f in friends)
                if not screened:
                    continue
                key = (gain, h, -float(r))
                if best is None or key > best[0]:
                    best = (key, sx, sz)
        return None if best is None else (best[1], best[2])

    def step(self, state, orders, terrain, pending_moves=None, stats=None, busy=()):
        """Returns (ids whose order this turn is replaced, new orders). `busy`: batteries left alone (column)."""
        cfg = self.cfg
        if not cfg["enabled"] or terrain is None:
            return set(), []
        now = float(state.get("time", 0.0))
        mine, foes = split_units(state)
        foes = [e for e in foes if unit_status(e) not in DEAD_STATUSES and e.get("kind") != "Supply"]
        live = [u for u in mine if unit_status(u) not in DEAD_STATUSES and not u.get("offmap")]
        by_order = {o["id"]: o for o in orders}
        drop, new = set(), []
        for u in live:
            if u.get("kind") != "Artillery" or u.get("fort"):
                continue            # WIP25: a battery in a field work stays there (Suffolk: three moved out, lost)
            uid = u["id"]
            if not terrain.inside(u["x"], u["z"]) or terrain.name_at(u["x"], u["z"]) not in cfg["bad"]:
                self.since.pop(uid, None)
                continue
            self.since.setdefault(uid, now)
            if now - self.since[uid] < float(cfg["dwell_s"]) or now - self.moved.get(uid, -1e9) < float(cfg["cooldown_s"]):
                continue
            if unit_status(u) or uid in (pending_moves or {}) or uid in busy:
                continue
            o = by_order.get(uid)
            if o is not None and o.get("cmd") in KEEP:
                continue
            if not foes:
                continue
            enemy = min(foes, key=lambda e: _d(u["x"], u["z"], e["x"], e["z"]))
            rng = float(u.get("range") or 1000.0)
            if _d(u["x"], u["z"], enemy["x"], enemy["z"]) > rng + float(cfg["margin"]):
                continue
            friends = [f for f in live if f["id"] != uid]
            s = self.spot(u, enemy, foes, friends, terrain, rng)
            if s is None:
                if stats is not None:
                    k = "batteries in woods with no clear spot behind the infantry (left where they are)"
                    stats[k] = stats.get(k, 0) + 1
                continue
            self.moved[uid] = now
            if o is not None:
                drop.add(uid)
            new.append({"cmd": "move", "id": uid, "x": round(s[0], 1), "z": round(s[1], 1), "auto": True,
                        "gunline": True})
            if stats is not None:
                k = "batteries moved out of the woods to clear ground behind the infantry (WIP21)"
                stats[k] = stats.get(k, 0) + 1
        return drop, new
