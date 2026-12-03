"""WIP24 (Supply raid 2026-11-23, Marc): reinforce a threatened objective.

Marc: "the AI did not try to reinforce its positions under attack; it had brigades in other works that did little
all battle". Measured on battle-20261123-120147.jsonl (second session, defeat, depot lost at 68 min):
- the work on the depot itself (TentFortification1, 60 from it, a skirmishers' work) stood empty from 45.7 min until
  the depot fell; the model sent three infantry brigades to it, refused by the game each time;
- 1st SC - 1st BDE (#4807, morale 0.90-0.95 from 50 min) held 645 from the depot for 30 minutes ("hold" from the
  model, never in contact) while dismounted cavalry closed to 200 of the depot;
- 2nd SC - 1st BDE (#4804, morale 0.92-0.98) was taken by the wagon escort at 36 min and followed the wagon away
  (escort.py now leaves the defenders of a threatened objective alone).

Reinforcer.step(), llm_plus and full mode, after the model's orders:
  threat   an objective we hold with enemy men (no guns, no wagons) within `threat_radius`, and our men within
           `defence_radius` under `want_ratio` times them (fit units only: morale `fit_morale`+)
  reserve  fit infantry (morale `fresh_morale`+, `fresh_strength`+ of its men, no status), not in a work, out of
           contact (no enemy within its range + `contact`), within `max_distance` of the objective and farther than
           `defence_radius`, not driven by another module, and whose order this turn is none or "hold"
  quiet    a brigade in a work with no enemy within `quiet_radius`: it may move into a free work nearer the threat
           (work to work only, `max_quiet_per_turn` per turn), never onto open ground
  screen   a fresh skirmish screen out of contact may fill a free screen work (Tent, Farm: works.infantry_work)
  where    first a free work within `work_reach` of the objective that the unit can hold (the nearest to the enemy
           first: "fortify" with x, z; the plugin refused infantry five times at the depot's Tent work), else, for
           infantry, a post `post_offset` from the objective on the threat's side, `spacing` from our units
At most `max_per_turn` reserves per turn, each brigade once per `cooldown_s`; it is not sent again while it walks
there. Prompt line RESERVE TO OBJECTIVE so the model knows (its own move order for the brigade wins).
"""
import math

from prompting import DEAD_STATUSES, split_units, unit_status
from works import note_works, work_kind

DEFAULT_REINFORCE = {
    "enabled": True,
    "threat_radius": 800.0,
    "defence_radius": 500.0,
    "want_ratio": 1.2,
    "fit_morale": 0.4,
    "fresh_morale": 0.7,
    "fresh_strength": 0.5,
    "contact": 100.0,
    "max_distance": 1600.0,
    "quiet_radius": 900.0,
    "max_quiet_per_turn": 1,
    "work_reach": 450.0,
    "post_offset": 180.0,
    "spacing": 90.0,
    "max_per_turn": 2,
    "cooldown_s": 300.0,
    "arrive": 120.0,
    # WIP25 (Suffolk 2026-11-23): the three infantry trenches of Battery Fort stood empty for the first 13 minutes
    # and again from 40 min, while brigades redeployed across open fields under the player's flank fire. As soon as
    # an enemy is seen within garrison_radius of an objective we hold, its free works are manned (works only: no
    # post in front, no move from a quiet work).
    "garrison_radius": 3000.0,
}

FOE_KINDS = ("Infantry", "Cavalry", "Skirmish")


def _d(a, b):
    return math.hypot(float(a["x"]) - float(b["x"]), float(a["z"]) - float(b["z"]))


def _alive(units):
    return [u for u in units if unit_status(u) not in DEAD_STATUSES and not u.get("offmap")]


class Reinforcer:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_REINFORCE, **(cfg or {})}
        self.reset()

    def reset(self):
        self.sent = {}          # unit id -> {"t", "x", "z", "objective"}
        self.clock = {}         # unit id -> time of the last send
        self.last_lines = []

    def busy_ids(self):
        return set(self.sent)

    def lines(self):
        return list(self.last_lines)

    def _threats(self, state, mine, foes):
        c = self.cfg
        side = mine[0]["side"] if mine else None
        out = []
        for ob in state.get("objectives") or []:
            if side is None or ob.get("side") != side or "x" not in ob:
                continue
            near = [e for e in foes if e.get("kind") in FOE_KINDS and _d(e, ob) <= c["threat_radius"]]
            own = sum(float(u.get("hp", 0)) for u in mine
                      if u.get("kind") in ("Infantry", "Cavalry", "Skirmish") and unit_status(u) == ""
                      and float(u.get("morale", 0)) >= c["fit_morale"] and _d(u, ob) <= c["defence_radius"])
            garrison = False
            if not near or own >= c["want_ratio"] * sum(float(e.get("hp", 0)) for e in near):
                far = [e for e in foes if e.get("kind") in FOE_KINDS and _d(e, ob) <= c["garrison_radius"]]
                if not far:
                    continue
                near, garrison = far, True      # WIP25: only the free works next to it are manned
            enemy = sum(float(e.get("hp", 0)) for e in near)
            cx = sum(float(e["x"]) * float(e.get("hp", 1)) for e in near) / max(enemy, 1.0)
            cz = sum(float(e["z"]) * float(e.get("hp", 1)) for e in near) / max(enemy, 1.0)
            out.append({"objective": ob, "enemy": enemy, "own": own, "centre": (cx, cz), "garrison": garrison})
        out.sort(key=lambda t: (t["garrison"], t["own"] / max(t["enemy"], 1.0)))
        return out

    def _in_contact(self, u, foes):
        rng = float(u.get("range") or 400.0) + self.cfg["contact"]
        return any(_d(u, e) <= rng for e in foes if e.get("kind") != "Supply")

    def _fresh(self, u, foes):
        c = self.cfg
        mx = float(u.get("maxHp") or u.get("hp") or 1.0)
        return (u.get("kind") == "Infantry" and unit_status(u) == "" and not u.get("fort")
                and float(u.get("morale", 0)) >= c["fresh_morale"]
                and float(u.get("hp", 0)) >= c["fresh_strength"] * mx and not self._in_contact(u, foes))

    def _free_works(self, state, ob, centre, taken, kind="Infantry"):
        c = self.cfg
        side = ob.get("side")
        out = []
        for w in state.get("fortifications") or []:
            if not w.get("free") or float(w.get("hp", 1)) <= 0:
                continue
            if any(abs(t["x"] - w["x"]) < 1.0 and abs(t["z"] - w["z"]) < 1.0 for t in taken):
                continue
            if work_kind(w) != kind:
                continue            # infantry: infantry works; skirmishers: the screen works (Tent, Farm)
            if w.get("side") in ("North", "South") and w.get("side") != side:
                continue
            if _d(w, ob) > c["work_reach"]:
                continue
            out.append(w)
        out.sort(key=lambda w: math.hypot(w["x"] - centre[0], w["z"] - centre[1]))
        return out

    def _post(self, ob, centre, mine, taken):
        c = self.cfg
        dx, dz = centre[0] - float(ob["x"]), centre[1] - float(ob["z"])
        n = math.hypot(dx, dz) or 1.0
        dx, dz = dx / n, dz / n
        for k in (0, 1, -1, 2, -2, 3, -3):
            px = float(ob["x"]) + dx * c["post_offset"] - dz * k * c["spacing"]
            pz = float(ob["z"]) + dz * c["post_offset"] + dx * k * c["spacing"]
            p = {"x": px, "z": pz}
            if all(_d(p, u) >= c["spacing"] for u in mine) and all(_d(p, t) >= c["spacing"] for t in taken):
                return px, pz
        return float(ob["x"]) + dx * c["post_offset"], float(ob["z"]) + dz * c["post_offset"]

    def step(self, state, orders, busy=(), stats=None):
        """Returns (ids whose order is replaced, new orders)."""
        c = self.cfg
        self.last_lines = []
        if not c["enabled"]:
            return set(), []
        now = float(state.get("time", 0.0))
        mine, foes = split_units(state)
        mine, foes = _alive(mine), _alive(foes)
        by_id = {u["id"]: u for u in mine}
        by_order = {o["id"]: o for o in orders}
        drop, new, taken_spots, rows = set(), [], [], []
        # walks under way: kept until arrival, an order from the model or another module (a "hold" is dropped: it
        # would stop the walk), or the brigade not fit any more. A brigade that left a quiet work for a free one
        # gets its "fortify" when it is near (the plugin refuses it to a brigade still in a work).
        for uid, rec in list(self.sent.items()):
            u = by_id.get(uid)
            o = by_order.get(uid)
            if o is not None and o.get("cmd") == "hold" and not o.get("reinforce"):
                drop.add(uid)
                o = None
            if (u is None or unit_status(u) not in ("",) or float(u.get("morale", 0)) < c["fit_morale"]
                    or (o is not None and not o.get("reinforce")) or now - rec["t"] > 2 * c["cooldown_s"]):
                self.sent.pop(uid)
                drop.discard(uid)
                continue
            if rec.get("fortify") and not u.get("fort") and _d(u, rec) <= 2 * c["arrive"]:
                new.append({"cmd": "fortify", "id": uid, "x": round(rec["x"], 1), "z": round(rec["z"], 1),
                            "auto": True, "reinforce": True})
                self.sent.pop(uid)
                continue
            if (_d(u, rec) <= c["arrive"] and not rec.get("fortify")) or (u.get("fort") and now - rec["t"] > 20.0):
                self.sent.pop(uid)
        if not mine or not foes:
            return drop, new
        note_works(state)
        threats = self._threats(state, mine, foes)
        if not threats:
            return drop, new
        busy = set(busy) | set(self.sent)
        taken_spots += [{"x": rec["x"], "z": rec["z"]} for rec in self.sent.values()]   # works already claimed
        n_fresh = n_quiet = 0

        def free_order(u):
            o = by_order.get(u["id"])
            return o is None or o.get("cmd") == "hold"

        for th in threats:
            ob, centre = th["objective"], th["centre"]
            works = {"Infantry": self._free_works(state, ob, centre, taken_spots, "Infantry"),
                     "Skirmish": self._free_works(state, ob, centre, taken_spots, "Skirmish")}
            cands = []
            for u in mine:
                if (u["id"] in busy or u["id"] in drop or not free_order(u)
                        or now - self.clock.get(u["id"], -1e9) < c["cooldown_s"]):
                    continue
                d = _d(u, ob)
                if d <= c["defence_radius"] or d > c["max_distance"]:
                    continue
                if self._fresh(u, foes):
                    cands.append((0, d, u))
                elif (u.get("kind") == "Infantry" and u.get("fort") and unit_status(u) == ""
                      and float(u.get("morale", 0)) >= c["fresh_morale"]
                      and not any(_d(u, e) <= c["quiet_radius"] for e in foes if e.get("kind") in FOE_KINDS)):
                    cands.append((1, d, u))      # quiet work: only into a free work nearer the threat
                elif (u.get("kind") == "Skirmish" and not u.get("fort") and unit_status(u) == ""
                      and float(u.get("morale", 0)) >= c["fresh_morale"] and not self._in_contact(u, foes)):
                    cands.append((2, d, u))      # a screen: only into a free screen work (Tent, Farm)
            cands.sort(key=lambda r: (r[0], r[1]))
            for kind, d, u in cands:
                if n_fresh + n_quiet >= c["max_per_turn"]:
                    break
                if kind == 1 and (n_quiet >= c["max_quiet_per_turn"] or th["garrison"]):
                    continue
                pool = works["Skirmish" if kind == 2 else "Infantry"]
                order = None
                if pool:
                    w = pool[0]
                    if kind == 1 and _d(u, {"x": centre[0], "z": centre[1]}) <= math.hypot(w["x"] - centre[0],
                                                                                            w["z"] - centre[1]):
                        continue                 # its own work is already as near the threat
                    pool.pop(0)
                    taken_spots.append({"x": w["x"], "z": w["z"]})
                    # from a work: walk out first (the plugin refuses "fortify" to a brigade in a work)
                    order = {"cmd": "move" if kind == 1 else "fortify", "id": u["id"], "x": round(float(w["x"]), 1),
                             "z": round(float(w["z"]), 1), "auto": True, "reinforce": True}
                    where = f"into the free work {w.get('name', '')} at {w['x']:.0f},{w['z']:.0f}"
                    tx, tz = float(w["x"]), float(w["z"])
                elif kind == 0 and not th["garrison"]:
                    tx, tz = self._post(ob, centre, mine, taken_spots)
                    taken_spots.append({"x": tx, "z": tz})
                    order = {"cmd": "move", "id": u["id"], "x": round(tx, 1), "z": round(tz, 1),
                             "fx": round(centre[0], 1), "fz": round(centre[1], 1), "auto": True, "reinforce": True}
                    where = f"to {tx:.0f},{tz:.0f}, facing the attack"
                if order is None:
                    continue
                if kind == 1:
                    n_quiet += 1
                else:
                    n_fresh += 1
                new.append(order)
                if u["id"] in by_order:
                    drop.add(u["id"])
                self.sent[u["id"]] = {"t": now, "x": tx, "z": tz, "objective": ob.get("name"),
                                      "fortify": kind == 1}
                self.clock[u["id"]] = now
                rows.append(f"#{u['id']} {u['name']} {where} ({ob.get('name')}: "
                            + (f"garrison of its free works, enemy seen within {c['garrison_radius']:.0f})"
                               if th["garrison"] else f"ours {th['own']:.0f} vs {th['enemy']:.0f} enemy men "
                               f"within {c['threat_radius']:.0f})"))
                if stats is not None:
                    k = {0: "reserves sent to a threatened objective",
                         1: "brigades moved from a quiet work to a work nearer the attack",
                         2: "skirmish screens sent into a free screen work at a threatened objective"}[kind]
                    stats[k] = stats.get(k, 0) + 1
        for uid, rec in self.sent.items():
            if uid in by_id and not any(r.startswith(f"#{uid} ") for r in rows):
                rows.append(f"#{uid} {by_id[uid]['name']} still marching to {rec['x']:.0f},{rec['z']:.0f} "
                            f"({rec['objective']})")
        if rows:
            self.last_lines = ["RESERVE TO OBJECTIVE (server: the free works of an objective you hold are manned once "
                               "the enemy is in sight, and reserves come when more men attack it than defend it; a "
                               "move order of yours for these brigades replaces this): "
                               + "; ".join(rows) + "."]
        if new:
            print("  Reinforce: " + "; ".join(rows[:len(new)]))
        return drop, new
