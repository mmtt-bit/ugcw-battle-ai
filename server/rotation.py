"""WIP21: early rotation of shaken brigades (llm_plus) and rally away from enemy cavalry (all modes).

Early rotation. In llm_plus the server's relief (relief.py: pull back under 0.5 morale and send a replacement)
does not run; only the rally on high ground does, under 0.3. Brigades stayed in the line between 0.5 and 0.3 until
they broke: on Parker's Crossroads (2026-11-22) 3rd Ky (#4047) went from 0.50 to 0.29 in three minutes at 400 from
the enemy and routed; 28th Tenn 1st (#4089) went from melee at 0.42 to routing and was captured. Rotator.step: a
brigade in contact under `shaken_morale` (`cover_morale` in forest or works) that the model left holding or
firing, with a fresh brigade out of contact within `max_distance`, swaps with it: the fresh one moves to its place,
the shaken one steps `step_back` behind. Two swaps per turn at most, each brigade once per `cooldown_s`.

Rally away from cavalry. A shaken brigade (under `rally_morale`, or falling back) is the cavalry's favourite prey
(Fredericksburg 2026-11-21: remnants run down on open ground). With enemy cavalry within `cavalry_radius` and no
fit infantry of ours within `cover_radius`, it moves to `behind` past the nearest fit brigade (on the side away
from the cavalry), where the charge meets a steady line first. relief.rally_spot also leaves out spots within
`cavalry_radius` of enemy horse.
"""
import math

from prompting import DEAD_STATUSES, split_units, unit_status

DEFAULT_ROTATION = {
    "enabled": True,
    "shaken_morale": 0.55,     # in contact under this: rotated (open ground)
    "cover_morale": 0.45,      # ...under this in forest, dense forest or works (cover halves the losses)
    "floor_morale": 0.2,       # under this the rally / relief takes it (no swap: it would not get away in order)
    "contact": 600.0,
    "fresh_morale": 0.75,
    "fresh_strength": 0.6,
    "fresh_ammo": 0.4,
    "fresh_clear": 650.0,      # a fresh brigade counts as out of contact beyond this from every enemy
    "max_distance": 900.0,
    "step_back": 350.0,
    "max_per_turn": 2,
    "cooldown_s": 180.0,
    "cover": ["Forest", "DenseForest", "Fortifications"],
    "replaceable": ["hold", "range_attack", "attack", "formation"],   # model orders a swap may replace
    # rally away from cavalry
    "cavalry_rally": True,
    "rally_morale": 0.45,
    "cavalry_radius": 800.0,
    "cover_radius": 300.0,
    "behind": 150.0,
    "rally_cooldown_s": 90.0,
}


def _d(a, b):
    return math.hypot(float(a["x"]) - float(b["x"]), float(a["z"]) - float(b["z"]))


def _nearest(u, others):
    best = None
    for o in others:
        d = _d(u, o)
        if best is None or d < best[1]:
            best = (o, d)
    return best


def _mounted_cavalry(foes):
    return [e for e in foes if e.get("kind") == "Cavalry" and unit_status(e) not in DEAD_STATUSES
            and str(e.get("mount") or "mounted") in ("mounted", "mounting")]


class Rotator:
    def __init__(self, cfg=None, ground_at=None):
        self.cfg = {**DEFAULT_ROTATION, **(cfg or {})}
        self.ground_at = ground_at
        self.clock = {}

    def reset(self):
        self.clock = {}

    def _fresh(self, u, foes):
        cfg = self.cfg
        mx = float(u.get("maxHp") or u.get("hp") or 1.0)
        if (u.get("kind") != "Infantry" or unit_status(u) or u.get("offmap") or u.get("fort")
                or float(u.get("morale", 0)) < float(cfg["fresh_morale"])
                or float(u.get("hp", 0)) < float(cfg["fresh_strength"]) * mx
                or float(u.get("ammo", 1.0)) < float(cfg["fresh_ammo"])):
            return False
        near = _nearest(u, foes)
        return near is None or near[1] > float(cfg["fresh_clear"])

    def rotate(self, state, orders, busy=(), stats=None):
        """Returns (ids whose model order is replaced, new orders). llm_plus only."""
        cfg = self.cfg
        if not cfg["enabled"]:
            return set(), []
        now = float(state.get("time", 0.0))
        mine, foes = split_units(state)
        foes = [e for e in foes if unit_status(e) not in DEAD_STATUSES and e.get("kind") != "Supply"]
        if not foes:
            return set(), []
        by_order = {o["id"]: o for o in orders}
        replaceable = set(cfg["replaceable"])
        free = lambda u: (u["id"] not in busy and now - self.clock.get(u["id"], -1e9) >= float(cfg["cooldown_s"])
                          and (u["id"] not in by_order or by_order[u["id"]].get("cmd") in replaceable))
        fresh = [u for u in mine if self._fresh(u, foes) and free(u)
                 and (u["id"] not in by_order or by_order[u["id"]].get("cmd") == "hold")]
        shaken = []
        for u in mine:
            if (u.get("kind") != "Infantry" or unit_status(u) or u.get("offmap") or u.get("fort") or not free(u)):
                continue
            near = _nearest(u, foes)
            if near is None or near[1] > float(cfg["contact"]):
                continue
            ground = self.ground_at(u["x"], u["z"]) if self.ground_at else None
            limit = float(cfg["cover_morale"] if ground in cfg["cover"] else cfg["shaken_morale"])
            m = float(u.get("morale", 1.0))
            if float(cfg["floor_morale"]) <= m < limit:
                shaken.append((m, u, near[0]))
        drop, new = set(), []
        for m, u, e in sorted(shaken, key=lambda t: t[0]):
            if len(new) >= 2 * int(cfg["max_per_turn"]):
                break
            cands = [f for f in fresh if _d(f, u) <= float(cfg["max_distance"])]
            if not cands:
                continue
            f = min(cands, key=lambda f: _d(f, u))
            fresh.remove(f)
            dx, dz = float(u["x"]) - float(e["x"]), float(u["z"]) - float(e["z"])
            n = math.hypot(dx, dz) or 1.0
            back = (float(u["x"]) + dx / n * float(cfg["step_back"]), float(u["z"]) + dz / n * float(cfg["step_back"]))
            new.append({"cmd": "move", "id": f["id"], "x": round(float(u["x"]), 1), "z": round(float(u["z"]), 1),
                        "auto": True, "rotation": "in"})
            new.append({"cmd": "move", "id": u["id"], "x": round(back[0], 1), "z": round(back[1], 1),
                        "auto": True, "rotation": "out"})
            drop |= {f["id"], u["id"]}
            self.clock[f["id"]] = self.clock[u["id"]] = now
            if stats is not None:
                k = "early rotations (shaken brigade swapped with a fresh one before it breaks)"
                stats[k] = stats.get(k, 0) + 1
        return drop, new

    def cavalry_rally(self, state, orders, busy=(), stats=None):
        """Returns (ids whose order is replaced, new orders). All modes."""
        cfg = self.cfg
        if not cfg["cavalry_rally"]:
            return set(), []
        now = float(state.get("time", 0.0))
        mine, foes = split_units(state)
        horse = _mounted_cavalry(foes)
        if not horse:
            return set(), []
        by_order = {o["id"]: o for o in orders}
        steady = [u for u in mine if u.get("kind") == "Infantry" and not unit_status(u) and not u.get("offmap")
                  and float(u.get("morale", 0)) >= float(cfg["fresh_morale"])]
        drop, new = set(), []
        for u in mine:
            if u.get("kind") not in ("Infantry", "Artillery", "Skirmish") or u.get("offmap") or u["id"] in busy:
                continue
            st = unit_status(u)
            if st in DEAD_STATUSES or st == "melee":
                continue
            if st != "fallback" and float(u.get("morale", 1.0)) >= float(cfg["rally_morale"]):
                continue
            if now - self.clock.get(("cav", u["id"]), -1e9) < float(cfg["rally_cooldown_s"]):
                continue
            o = by_order.get(u["id"])
            if o is not None and o.get("cmd") in ("move", "fallback", "charge", "ammo", "supply") and not o.get("auto"):
                continue                     # the model already moves it: its choice
            c = _nearest(u, horse)
            if c is None or c[1] > float(cfg["cavalry_radius"]):
                continue
            friends = [f for f in steady if f["id"] != u["id"]]
            if any(_d(f, u) <= float(cfg["cover_radius"]) for f in friends):
                continue
            # the nearest steady brigade that is not nearer to the cavalry than ourselves by much
            cands = [f for f in friends if _d(f, c[0]) >= c[1] - 200.0]
            if not cands:
                continue
            f = min(cands, key=lambda f: _d(f, u))
            dx, dz = float(f["x"]) - float(c[0]["x"]), float(f["z"]) - float(c[0]["z"])
            n = math.hypot(dx, dz) or 1.0
            spot = (float(f["x"]) + dx / n * float(cfg["behind"]), float(f["z"]) + dz / n * float(cfg["behind"]))
            self.clock[("cav", u["id"])] = now
            drop.add(u["id"])
            new.append({"cmd": "move", "id": u["id"], "x": round(spot[0], 1), "z": round(spot[1], 1), "auto": True,
                        "rally": "cavalry"})
            if stats is not None:
                k = "shaken units sent behind a steady brigade (enemy cavalry near)"
                stats[k] = stats.get(k, 0) + 1
        return drop, new
