"""WIP20: escort for the supply wagons.

Fredericksburg 2026-11-21 (second session): the four AI wagons were captured (345, 382, 605 and 683 min); the
army fought the end of the battle with no supply at all. Marc: when a fast enemy unit (cavalry, skirmishers, or
infantry on the run) comes within 1,000 of a wagon, the AI makes sure an escort is assigned to the wagon.

Each state:
  threats  enemy cavalry and skirmishers, and enemy infantry moving at run_speed or more (measured between two
           states), within threat_radius of one of our wagons
  escort   kept while it stays fit and near; otherwise the nearest fit brigade (infantry or cavalry, morale
           min_morale+, not in contact, not in works, not driven by another module, not the last unit on one of
           our objectives) within max_escort_distance; it takes post guard_offset from the wagon, on the side of
           the threat, and stays there (its other orders are dropped) until no threat is left for release_s
  wagon    no escort: it drives to the nearest friendly brigade at once (Fredericksburg: wagon 3692 stood 1.6 to
           2.5 km from any brigade while three cavalry regiments rode at it for 20 minutes); an escort still far:
           it drives towards it; escort close and a threat within withdraw_radius: withdraw_step away from the
           threat, leaning to the escort's side
"""
import math

from supply import DEAD_STATUSES, unit_status

DEFAULT_ESCORT = {
    "enabled": True,
    "threat_radius": 1000.0,
    "run_speed": 1.8,          # infantry faster than this (units/s) is running (median march 1.0, 90 % under 1.7)
    "fast_kinds": ["Cavalry", "Skirmish"],
    "min_morale": 0.6,
    "min_strength": 0.4,       # share of its men
    "contact": 50.0,           # in contact = a visible enemy within its own range + this
    "max_escort_distance": 2000.0,
    "meet_distance": 400.0,    # an escort farther than this from its wagon: the wagon drives towards it
    "shelter_gap": 100.0,      # a wagon with no escort drives to this distance of the nearest friendly brigade
    "guard_offset": 120.0,
    "reissue_distance": 150.0,
    "reissue_s": 30.0,
    "withdraw_radius": 600.0,
    "withdraw_step": 400.0,
    "withdraw_every_s": 45.0,
    "release_s": 120.0,
    "objective_guard": 400.0,
    # WIP24 (Supply raid 2026-11-23): 2nd SC - 1st BDE (#4804), fresh, 65-130 from the depot, was taken as escort at
    # 36 min and followed the wagon away; the depot fell at 68 min. No escort is taken within defend_radius of an
    # objective we hold while enemy men are within defend_threat of it, and an escort there is released.
    "defend_radius": 900.0,
    "defend_threat": 1200.0,
}


def _d(a, b):
    return math.hypot(a["x"] - b["x"], a["z"] - b["z"])


class WagonEscort:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_ESCORT, **(cfg or {})}
        self.reset()

    def reset(self):
        self.prev = {}        # enemy id -> (t, x, z)
        self.escorts = {}     # wagon id -> {"escort", "threat", "t_threat", "t_order", "post", "t_withdraw"}

    def escort_ids(self):
        return {e["escort"] for e in self.escorts.values() if e.get("escort") is not None}

    def _speeds(self, foes, now):
        sp = {}
        for e in foes:
            p = self.prev.get(e["id"])
            if p and 5.0 < now - p[0] < 150.0:
                sp[e["id"]] = math.hypot(e["x"] - p[1], e["z"] - p[2]) / (now - p[0])
            self.prev[e["id"]] = (now, e["x"], e["z"])
        return sp

    def _fit(self, u, foes, busy, mine, state):
        c = self.cfg
        if u["kind"] not in ("Infantry", "Cavalry") or u.get("offmap") or u.get("fort"):
            return False
        if unit_status(u) in DEAD_STATUSES or unit_status(u) in ("fallback", "melee") or u["id"] in busy:
            return False
        if u["morale"] < c["min_morale"] or u["hp"] < c["min_strength"] * max(u.get("maxHp", u["hp"]), 1.0):
            return False
        rng = float(u.get("range", 400.0)) + c["contact"]
        if any(_d(u, e) <= rng for e in foes if unit_status(e) not in DEAD_STATUSES):
            return False
        if self._defends(u, foes, state):
            return False
        for o in state.get("objectives") or []:
            if o.get("side") == u["side"] and _d(u, o) <= c["objective_guard"]:
                others = [m for m in mine if m["id"] != u["id"] and m["kind"] in ("Infantry", "Cavalry")
                          and unit_status(m) not in DEAD_STATUSES and _d(m, o) <= c["objective_guard"]]
                if not others:
                    return False
        return True

    def _defends(self, u, foes, state):
        """WIP24: u stands within defend_radius of an objective we hold that has enemy fighting men within
        defend_threat: it defends it and is not taken as an escort."""
        c = self.cfg
        for o in state.get("objectives") or []:
            if o.get("side") != u.get("side") or "x" not in o or _d(u, o) > c["defend_radius"]:
                continue
            if any(_d(e, o) <= c["defend_threat"] for e in foes
                   if e.get("kind") in ("Infantry", "Cavalry", "Skirmish") and unit_status(e) not in DEAD_STATUSES):
                return True
        return False

    def step(self, state, busy=(), stats=None):
        """(orders, lines)."""
        c = self.cfg
        if not c["enabled"]:
            return [], []
        now = float(state.get("time", 0.0))
        me = state["playerSide"]
        mine = [u for u in state["units"] if u["side"] != me]
        foes = [u for u in state["units"] if u["side"] == me]
        by_id = {u["id"]: u for u in mine}
        speeds = self._speeds(foes, now)
        wagons = [w for w in mine if w["kind"] == "Supply" and unit_status(w) not in DEAD_STATUSES]
        live = {w["id"] for w in wagons}
        for wid in list(self.escorts):
            if wid not in live:
                self.escorts.pop(wid)
        busy = set(busy)
        orders, lines = [], []
        taken = self.escort_ids()
        for w in wagons:
            threats = []
            for e in foes:
                if unit_status(e) in DEAD_STATUSES or _d(e, w) > c["threat_radius"]:
                    continue
                fast = e["kind"] in c["fast_kinds"] or (e["kind"] == "Infantry"
                                                      and speeds.get(e["id"], 0.0) >= c["run_speed"])
                if fast:
                    threats.append(e)
            rec = self.escorts.get(w["id"])
            if not threats:
                if rec and now - rec["t_threat"] >= c["release_s"]:
                    esc = by_id.get(rec.get("escort"))
                    print(f"  Escort: {esc['name'] if esc else rec.get('escort')} released from wagon #{w['id']}")
                    self.escorts.pop(w["id"])
                continue
            threat = min(threats, key=lambda e: _d(e, w))
            if rec is None:
                rec = {"escort": None, "t_order": -1e9, "post": None, "t_withdraw": -1e9}
                self.escorts[w["id"]] = rec
            rec["threat"], rec["t_threat"] = threat["id"], now
            esc = by_id.get(rec.get("escort"))
            keep = (esc is not None and unit_status(esc) not in DEAD_STATUSES and esc["morale"] >= c["min_morale"] * 0.8
                    and _d(esc, w) <= c["max_escort_distance"] and not self._defends(esc, foes, state))
            if esc is not None and not keep and stats is not None and self._defends(esc, foes, state):
                stats["escorts released to defend a threatened objective"] = stats.get(
                    "escorts released to defend a threatened objective", 0) + 1
            if not keep:
                cands = [u for u in mine if u["id"] not in taken and self._fit(u, foes, busy, mine, state)
                         and _d(u, w) <= c["max_escort_distance"]]
                if threat["kind"] == "Cavalry":   # steady infantry stops cavalry by fire; prefer it
                    cands.sort(key=lambda u: (u["kind"] != "Infantry", _d(u, w)))
                else:
                    cands.sort(key=lambda u: _d(u, w))
                esc = cands[0] if cands else None
                rec["escort"] = esc["id"] if esc else None
                rec["t_order"] = -1e9
                if esc:
                    taken.add(esc["id"])
                    if stats is not None:
                        stats["wagon escorts assigned"] = stats.get("wagon escorts assigned", 0) + 1
                    print(f"  Escort: {esc['name']} (#{esc['id']}) guards wagon #{w['id']} against "
                          f"{threat['name']} ({threat['kind']}, {_d(threat, w):.0f} away)")
            dist = _d(threat, w)
            if esc:
                ux, uz = (threat["x"] - w["x"]) / max(dist, 1.0), (threat["z"] - w["z"]) / max(dist, 1.0)
                post = (w["x"] + ux * c["guard_offset"], w["z"] + uz * c["guard_offset"])
                far = math.hypot(esc["x"] - post[0], esc["z"] - post[1]) > c["reissue_distance"]
                if far and now - rec["t_order"] >= c["reissue_s"]:
                    orders.append({"cmd": "move", "id": esc["id"], "x": round(post[0], 1), "z": round(post[1], 1),
                                   "auto": True, "escort": w["id"]})
                    rec["t_order"], rec["post"] = now, post
                lines.append(f"WAGON ESCORT: #{esc['id']} {esc['name']} guards wagon #{w['id']} against "
                             f"#{threat['id']} {threat['name']} ({threat['kind']}, {dist:.0f} away); its other "
                             "orders are ignored until the threat is gone.")
            else:
                lines.append(f"WAGON IN DANGER: wagon #{w['id']} has {threat['name']} ({threat['kind']}) "
                             f"{dist:.0f} away and no fit brigade within {c['max_escort_distance']:.0f} to guard it: "
                             "send one, or pull the wagon back behind the line.")
            if now - rec["t_withdraw"] >= c["withdraw_every_s"]:
                shelter = None
                if esc is None:
                    near = [u for u in mine if u["kind"] in ("Infantry", "Cavalry") and not u.get("offmap")
                            and unit_status(u) not in DEAD_STATUSES and u["morale"] >= 0.5]
                    shelter = min(near, key=lambda u: _d(u, w)) if near else None
                elif _d(esc, w) > c["meet_distance"]:
                    shelter = esc
                if shelter is not None and _d(shelter, w) > max(c["meet_distance"], c["shelter_gap"] * 1.5):
                    g = _d(shelter, w)
                    k = (g - c["shelter_gap"]) / g
                    orders.append({"cmd": "move", "id": w["id"], "x": round(w["x"] + (shelter["x"] - w["x"]) * k, 1),
                                   "z": round(w["z"] + (shelter["z"] - w["z"]) * k, 1), "auto": True,
                                   "escort": "wagon"})
                    rec["t_withdraw"] = now
                    if stats is not None:
                        stats["wagons driven to a friendly brigade"] = stats.get("wagons driven to a friendly brigade", 0) + 1
                    continue
            if dist <= c["withdraw_radius"] and now - rec["t_withdraw"] >= c["withdraw_every_s"]:
                ax, az = (w["x"] - threat["x"]) / max(dist, 1.0), (w["z"] - threat["z"]) / max(dist, 1.0)
                if esc:   # lean towards the escort's side
                    ex, ez = esc["x"] - w["x"], esc["z"] - w["z"]
                    n = math.hypot(ex, ez) or 1.0
                    ax, az = ax + 0.5 * ex / n, az + 0.5 * ez / n
                n = math.hypot(ax, az) or 1.0
                orders.append({"cmd": "move", "id": w["id"], "x": round(w["x"] + ax / n * c["withdraw_step"], 1),
                               "z": round(w["z"] + az / n * c["withdraw_step"], 1), "auto": True, "escort": "wagon"})
                rec["t_withdraw"] = now
                if stats is not None:
                    stats["wagons pulled back from a fast enemy"] = stats.get("wagons pulled back from a fast enemy", 0) + 1
        return orders, lines

    def filter(self, orders):
        """The escort (and a wagon pulling back) keep the server's orders: other orders for them are dropped,
        except a fallback (the escort must be able to save itself)."""
        guarded = self.escort_ids()
        out = []
        moving_wagons = {o["id"] for o in orders if o.get("escort") == "wagon"}
        for o in orders:
            uid = o.get("id")
            if uid in guarded and not o.get("escort") and o.get("cmd") not in ("fallback", "range_attack", "hold"):
                continue
            if uid in moving_wagons and o.get("escort") != "wagon" and o.get("cmd") == "move":
                continue
            out.append(o)
        return out
