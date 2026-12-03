"""WIP22 (Stones River 2026-11-22, Marc): mass the guns in one grand battery before an assault.

Marc's observation on the first day: the artillery stayed in the south while the main attack went in elsewhere,
battery by battery and without support. His rule: concentrate the artillery in a grand battery between 1000 and
1500 from the objective to be attacked.

GrandBattery.step(): when an assault column runs (column.py), or the STRATEGIC PLAN attacks an objective the
player holds, every fit battery of ours (not marching away from small-arms fire, not driven by another module) is
given a spot on one line, `spacing` apart, facing the objective, at `distance` from it: 85 % of the batteries'
median range, kept between `min_distance` and `max_distance` (1000 and 1500). The line's centre is searched on an
arc of +/- `arc` degrees around the side the attack comes from (the column's approach, else our army) and scored:
open ground (grass and road 1, scrub and wheat 0.9, woods excluded), height, our infantry within `cover_radius` and
nearer to the objective (the screen), and the batteries' walk. Every spot must keep `min_enemy` from known
enemies. The centre is kept while it stays valid (no enemy has come within `min_enemy`, ground still open).

At its spot a battery fires on the objective's defenders (the enemy unit nearest the objective within its range).
On the way it is a normal move (routes.py takes it round the enemy's fire). A battery whose order this turn comes
from a server reflex (pull back under small-arms fire, canister) is left alone for `release_s`.
"""
import math

from prompting import DEAD_STATUSES, split_units, unit_status

DEFAULT_GRAND_BATTERY = {
    "enabled": True,
    "min_batteries": 2,
    "min_distance": 1000.0,
    "max_distance": 1500.0,
    "range_share": 0.85,
    "spacing": 70.0,
    "arc": 40.0,
    "arc_step": 10.0,
    "ring_step": 125.0,
    "min_enemy": 450.0,
    "cover_radius": 450.0,
    "good": {"Grass": 1.0, "Road": 1.0, "Bridge": 1.0, "Scrub": 0.9, "Wheatfield": 0.9, "Mud": 0.8},
    "tolerance": 60.0,
    "max_trip": 3500.0,
    "release_s": 120.0,
    "fit_morale": 0.4,
    "fit_strength": 0.35,
    "fit_ammo": 0.15,
    "defenders_radius": 600.0,
    # WIP26 (East Suffolk 2026-11-23, Marc: "its artillery arrived well before its infantry, exposed. It must first
    # deploy at a distance from my lines to bombard, then close in once the infantry has come up and covers it").
    # At 3.8 min, before any enemy was seen, the line was put 1,000 from the objective: on the player's trench line
    # (x 1,250-1,900); from 10 to 30 min 7 of 9 batteries were the units nearest the enemy, 500-800 ahead of the
    # infantry. Now every spot keeps `stand_off` from known enemies and stays behind our own infantry front unless
    # `support_min` fit brigades stand in front of it (nearer the enemy, within cover_radius): then the line may
    # close to min_enemy. Rings run from min_distance to `far_distance` from the objective.
    "stand_off": 900.0,
    "support_min": 2,
    "front_margin": 100.0,
    "far_distance": 3000.0,
    "hold_s": 120.0,           # a chosen line is kept this long (no flip-flop between stand-off and close-in)
}

DIRS8 = ["east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"]


def _d(ax, az, bx, bz):
    return math.hypot(ax - bx, az - bz)


def _dir_name(dx, dz):
    a = math.degrees(math.atan2(dz, dx)) % 360
    return DIRS8[int((a + 22.5) // 45) % 8]


class GrandBattery:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_GRAND_BATTERY, **(cfg or {})}
        self.reset()

    def reset(self):
        self.target = None        # (name, x, z)
        self.centre = None        # (x, z, ux, uz): line centre and unit vector objective -> centre
        self.centre_t = -1e9      # WIP26: battle time the centre was chosen
        self.members = []
        self.away = {}            # battery id -> battle time it was taken by a reflex
        self.last_lines = []

    # ---- what is attacked, and from where ------------------------------------------------------------------
    def _target(self, state, column, plan_info):
        mine, _ = split_units(state)
        a = getattr(column, "active", None) if column is not None else None
        if a:
            name, ox, oz = a["objective"][0], float(a["objective"][1]), float(a["objective"][2])
            dirs = [g.get("dir") for g in a["groups"] if g.get("dir")]
            if dirs:
                ux = sum(d[0] for d in dirs) / len(dirs)
                uz = sum(d[1] for d in dirs) / len(dirs)
                n = math.hypot(ux, uz)
                if n > 0.2:
                    return name, ox, oz, ux / n, uz / n, "the assault column"
        if isinstance(plan_info, dict) and str(plan_info.get("mode") or "") == "ATTACK" and plan_info.get("targets"):
            o = plan_info["targets"][0]
            if o is None or "x" not in o:
                return None
            inf = [u for u in mine if u.get("kind") == "Infantry" and unit_status(u) not in DEAD_STATUSES
                   and not u.get("offmap")]
            if not inf:
                return None
            cx = sum(float(u["x"]) for u in inf) / len(inf)
            cz = sum(float(u["z"]) for u in inf) / len(inf)
            ux, uz = cx - float(o["x"]), cz - float(o["z"])
            n = math.hypot(ux, uz) or 1.0
            return o.get("name"), float(o["x"]), float(o["z"]), ux / n, uz / n, "the plan"
        return None

    def _fit(self, u, now, busy):
        cfg = self.cfg
        mx = float(u.get("maxHp") or u.get("hp") or 1.0)
        return (u.get("kind") == "Artillery" and not u.get("offmap") and u["id"] not in busy and not u.get("fort")
                and unit_status(u) not in DEAD_STATUSES + ("melee", "fallback")
                and float(u.get("morale", 1.0)) >= float(cfg["fit_morale"])
                and float(u.get("hp", 0)) >= float(cfg["fit_strength"]) * mx
                and float(u.get("ammo", 1.0)) >= float(cfg["fit_ammo"])
                and now - self.away.get(u["id"], -1e9) >= float(cfg["release_s"]))

    def _spots(self, cx, cz, ux, uz, n):
        px, pz = -uz, ux
        sp = float(self.cfg["spacing"])
        return [(cx + px * (k - (n - 1) / 2.0) * sp, cz + pz * (k - (n - 1) / 2.0) * sp) for k in range(n)]

    def supported(self, sx, sz, ox, oz, foes, infantry):
        """WIP26: support_min fit brigades of ours stand in front of the spot (nearer the objective, or the nearest
        enemy, than the spot) within cover_radius."""
        cfg = self.cfg
        near = [e for e in foes if e.get("kind") in ("Infantry", "Cavalry", "Skirmish", "Artillery")]
        ref = min(near, key=lambda e: _d(sx, sz, float(e["x"]), float(e["z"])), default=None)
        rx, rz = (float(ref["x"]), float(ref["z"])) if ref is not None else (ox, oz)
        d_ref = _d(sx, sz, rx, rz)
        n = sum(1 for f in infantry if _d(sx, sz, float(f["x"]), float(f["z"])) <= float(cfg["cover_radius"])
                and _d(float(f["x"]), float(f["z"]), rx, rz) < d_ref)
        return n >= int(cfg["support_min"])

    def exposed(self, sx, sz, ox, oz, foes, infantry):
        """WIP26: a spot is exposed when, without infantry in front of it, it is within stand_off of a known enemy
        or ahead of our infantry front (nearer the objective than our nearest fit brigade + front_margin)."""
        cfg = self.cfg
        if self.supported(sx, sz, ox, oz, foes, infantry):
            return False
        if any(_d(sx, sz, float(e["x"]), float(e["z"])) < float(cfg["stand_off"]) for e in foes
               if e.get("kind") in ("Infantry", "Cavalry", "Skirmish", "Artillery")):
            return True
        if infantry:
            front = min(_d(float(f["x"]), float(f["z"]), ox, oz) for f in infantry)
            if _d(sx, sz, ox, oz) < front - float(cfg["front_margin"]):
                return True
        return False

    def _score(self, cx, cz, ux, uz, n, ox, oz, terrain, foes, infantry, guns):
        cfg = self.cfg
        spots = self._spots(cx, cz, ux, uz, n)
        gain = 0.0
        for sx, sz in spots:
            if not terrain.inside(sx, sz) or not terrain.passable(sx, sz):
                return None
            g = (cfg["good"] or {}).get(terrain.name_at(sx, sz))
            if g is None:
                return None
            if any(_d(sx, sz, float(e["x"]), float(e["z"])) < float(cfg["min_enemy"]) for e in foes):
                return None
            if self.exposed(sx, sz, ox, oz, foes, infantry):
                return None
            gain += g
        gain /= n
        h = terrain.height_at(cx, cz)
        d_obj = _d(cx, cz, ox, oz)
        cover = sum(1 for f in infantry if _d(cx, cz, float(f["x"]), float(f["z"])) <= float(cfg["cover_radius"])
                    and _d(float(f["x"]), float(f["z"]), ox, oz) < d_obj)
        walk = sum(_d(cx, cz, float(b["x"]), float(b["z"])) for b in guns) / max(1, len(guns))
        if walk > float(cfg["max_trip"]):
            return None
        return gain * 10.0 + 0.5 * h + 2.0 * min(cover, 3) - walk / 500.0

    def _choose(self, ox, oz, ux, uz, dist, n, terrain, foes, infantry, guns):
        cfg = self.cfg
        best = None
        base = math.atan2(uz, ux)
        steps = int(float(cfg["arc"]) // float(cfg["arc_step"]))
        rings = [dist]
        r = dist - float(cfg["ring_step"])
        while r >= float(cfg["min_distance"]):
            rings.append(r)
            r -= float(cfg["ring_step"])
        r = dist + float(cfg["ring_step"])
        while r <= max(float(cfg["max_distance"]), float(cfg.get("far_distance", cfg["max_distance"]))):
            rings.append(r)
            r += float(cfg["ring_step"])
        for ring in rings:
            for k in range(-steps, steps + 1):
                a = base + math.radians(k * float(cfg["arc_step"]))
                vx, vz = math.cos(a), math.sin(a)
                cx, cz = ox + vx * ring, oz + vz * ring
                s = self._score(cx, cz, vx, vz, n, ox, oz, terrain, foes, infantry, guns)
                if s is None:
                    continue
                s -= abs(k) * 0.2 + abs(ring - dist) / 500.0
                if best is None or s > best[0]:
                    best = (s, cx, cz, vx, vz)
        return best

    # ---- each state ---------------------------------------------------------------------------------------
    def step(self, state, orders, terrain, column=None, plan_info=None, busy=(), stats=None, pending_moves=None):
        """Returns (ids whose order this turn is replaced, new orders)."""
        cfg = self.cfg
        self.last_lines = []
        if not cfg["enabled"] or terrain is None:
            return set(), []
        now = float(state.get("time", 0.0))
        by_order = {o["id"]: o for o in orders}
        for o in orders:
            if o.get("auto") and o.get("cmd") in ("move", "limber", "fallback") and not o.get("grand_battery"):
                self.away[o["id"]] = now          # a server reflex moved it this turn: leave it a while
        tgt = self._target(state, column, plan_info)
        if tgt is None:
            self.target, self.centre, self.members = None, None, []
            return set(), []
        name, ox, oz, ux, uz, why = tgt
        if self.target is None or self.target[0] != name:
            self.centre = None
        self.target = (name, ox, oz)
        mine, foes = split_units(state)
        from supply import known_enemies           # remembered enemies count too
        foes = [e for e in known_enemies(foes) if unit_status(e) not in DEAD_STATUSES and e.get("kind") != "Supply"]
        guns = [u for u in mine if self._fit(u, now, busy)]
        o_own = by_order
        guns = [u for u in guns if not (u["id"] in o_own and o_own[u["id"]].get("cmd") in ("limber", "fallback", "ammo")
                                        and not o_own[u["id"]].get("grand_battery"))]
        if len(guns) < int(cfg["min_batteries"]):
            self.members = []
            return set(), []
        infantry = [u for u in mine if u.get("kind") == "Infantry" and unit_status(u) == "" and not u.get("offmap")
                    and float(u.get("morale", 0)) >= 0.6]
        ranges = sorted(float(u.get("range") or 1200.0) for u in guns)
        med = ranges[len(ranges) // 2]
        dist = min(float(cfg["max_distance"]), max(float(cfg["min_distance"]), float(cfg["range_share"]) * med))
        # already in the band, on open ground, with the objective in range: it stays and fires where it is
        good = cfg["good"] or {}
        def in_band(u):
            d = _d(float(u["x"]), float(u["z"]), ox, oz)
            return (float(cfg["min_distance"]) - 100.0 <= d <= float(cfg["max_distance"]) + 100.0
                    and d <= float(u.get("range") or 1200.0) and terrain.inside(u["x"], u["z"])
                    and terrain.name_at(u["x"], u["z"]) in good
                    and not self.exposed(float(u["x"]), float(u["z"]), ox, oz, foes, infantry))
        staying = [u for u in guns if in_band(u)]
        guns = [u for u in guns if not in_band(u)]
        n = max(1, len(guns))
        valid = False
        if self.centre is not None:
            cx, cz, vx, vz = self.centre
            valid = self._score(cx, cz, vx, vz, n, ox, oz, terrain, foes, infantry, guns) is not None
        if not guns:
            cx = sum(float(u["x"]) for u in staying) / len(staying)
            cz = sum(float(u["z"]) for u in staying) / len(staying)
            vn = _d(cx, cz, ox, oz) or 1.0
            self.centre, valid = (cx, cz, (cx - ox) / vn, (cz - oz) / vn), True
        if (not valid and self.centre is not None and now - self.centre_t < float(cfg["hold_s"])
                and not any(_d(sx, sz, float(e["x"]), float(e["z"])) < float(cfg["min_enemy"])
                            for sx, sz in self._spots(self.centre[0], self.centre[1], self.centre[2], self.centre[3],
                                                      n) for e in foes)):
            valid = True                          # WIP26: keep a fresh line unless the enemy is on it
        if (valid and guns and now - self.centre_t >= float(cfg["hold_s"])
                and _d(self.centre[0], self.centre[1], ox, oz) > dist + 250.0):
            # WIP26: standing off; once the infantry covers a nearer line, the batteries close in
            best = self._choose(ox, oz, ux, uz, dist, n, terrain, foes, infantry, guns)
            if best is not None and _d(best[1], best[2], ox, oz) < _d(self.centre[0], self.centre[1], ox, oz) - 250.0:
                self.centre = (best[1], best[2], best[3], best[4])
                self.centre_t = now
                if stats is not None:
                    k = "grand battery closed in behind its infantry"
                    stats[k] = stats.get(k, 0) + 1
        if not valid:
            best = self._choose(ox, oz, ux, uz, dist, n, terrain, foes, infantry, guns)
            if best is None and staying:
                cx = sum(float(u["x"]) for u in staying) / len(staying)
                cz = sum(float(u["z"]) for u in staying) / len(staying)
                vn = _d(cx, cz, ox, oz) or 1.0
                best = (0.0, cx, cz, (cx - ox) / vn, (cz - oz) / vn)   # the others join those already in place
            if best is None:
                if stats is not None:
                    k = "grand battery: no open ground 1000-1500 from the objective on the attack's side"
                    stats[k] = stats.get(k, 0) + 1
                self.centre, self.members = None, []
                return set(), []
            self.centre = (best[1], best[2], best[3], best[4])
            self.centre_t = now
        cx, cz, vx, vz = self.centre
        spots = self._spots(cx, cz, vx, vz, n) if guns else []
        # batteries to spots along the line in the order they stand along it (no crossing)
        px, pz = -vz, vx
        guns = sorted(guns, key=lambda u: (float(u["x"]) - cx) * px + (float(u["z"]) - cz) * pz)
        defenders = [e for e in foes if _d(float(e["x"]), float(e["z"]), ox, oz) <= float(cfg["defenders_radius"])]
        visible_ids = {u["id"] for u in state["units"] if u["side"] == state["playerSide"]}
        drop, new, placed = set(), [], 0
        for u in staying:
            placed += 1
            rng = float(u.get("range") or 1200.0)
            cands = [e for e in (defenders or foes) if e["id"] in visible_ids
                     and _d(float(u["x"]), float(u["z"]), float(e["x"]), float(e["z"])) <= rng]
            if cands and not (u["id"] in by_order and by_order[u["id"]].get("cmd") == "range_attack"):
                t = min(cands, key=lambda e: _d(float(e["x"]), float(e["z"]), ox, oz))
                new.append({"cmd": "range_attack", "id": u["id"], "target": t["id"], "auto": True,
                            "grand_battery": True})
                if u["id"] in by_order:
                    drop.add(u["id"])
        for u, (sx, sz) in zip(guns, spots):
            uid = u["id"]
            if _d(float(u["x"]), float(u["z"]), sx, sz) > float(cfg["tolerance"]):
                pm = (pending_moves or {}).get(uid)
                if pm is not None and _d(float(pm[0]), float(pm[1]), sx, sz) <= float(cfg["tolerance"]):
                    if uid in by_order:
                        drop.add(uid)             # already marching there: no new order (a re-sent move re-packs)
                    continue
                new.append({"cmd": "move", "id": uid, "x": round(sx, 1), "z": round(sz, 1),
                            "fx": round(ox, 1), "fz": round(oz, 1), "auto": True, "grand_battery": True})
            else:
                placed += 1
                rng = float(u.get("range") or 1200.0)
                cands = [e for e in (defenders or foes) if e["id"] in visible_ids
                         and _d(float(u["x"]), float(u["z"]), float(e["x"]), float(e["z"])) <= rng]
                if not cands:
                    continue
                t = min(cands, key=lambda e: _d(float(e["x"]), float(e["z"]), ox, oz))
                new.append({"cmd": "range_attack", "id": uid, "target": t["id"], "auto": True, "grand_battery": True})
            if uid in by_order:
                drop.add(uid)
        guns = staying + guns
        n = len(guns)
        self.members = [u["id"] for u in guns]
        if stats is not None:
            k = "grand battery turns (batteries massed on the attacked objective)"
            stats[k] = stats.get(k, 0) + 1
        g = terrain.name_at(cx, cz)
        self.last_lines = [
            f"GRAND BATTERY (server): {n} batteries ({', '.join('#' + str(u['id']) for u in guns)}) massed in one line "
            f"at {cx:.0f},{cz:.0f}, {_d(cx, cz, ox, oz):.0f} from {name} on its {_dir_name(vx, vz)} side (ground {g}), "
            f"for {why}; {placed} in place and firing on its defenders, {n - placed} on the way. "
            + ("It stands off (no infantry of yours in front of it yet): bring two brigades up in front of it and it "
               "will close in. " if _d(cx, cz, ox, oz) > float(cfg["max_distance"]) + 1.0
               or not self.supported(cx, cz, ox, oz, foes, infantry) else "")
            + "Keep a steady brigade beside it, do not order these batteries elsewhere; the assault goes in once "
            "the defenders are shaken."]
        return drop, new

    def lines(self):
        return list(self.last_lines)
