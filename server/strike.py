"""WIP20: opportunity strikes in llm_plus (and full) mode.

A fresh brigade with a shaken or retreating enemy unit within 350 and no steady enemy within 250 of that unit
charges it, then comes back to where it stood (prompting.strike_ok). The model is told (STRIKE verdict in CHARGE
OPPORTUNITIES); when it does not order the charge itself, the server does, at most once per brigade every
cooldown_s and max_per_turn brigades per turn.

Fredericksburg 2026-11-21 (second session): 35 cases of a fresh AI brigade (2 or 3 stars) beside a shaken
enemy brigade (0 or 1 star), 18 of them with no steady enemy within 250 m of the target: no charge was made.
"""
import math

from prompting import DEAD_STATUSES, strike_pairs, unit_status

DEFAULT_STRIKE = {
    "enabled": True,
    "auto": True,              # the server orders the strike when the model does not
    "max_per_turn": 2,
    "cooldown_s": 600.0,       # one strike per brigade per 10 minutes
    "return_after_s": 60.0,    # then it walks back to where it stood
    "return_min": 80.0,        # unless it is already this close
    "objective_guard": 400.0,  # the last own unit within this of an objective we hold does not leave it
}


class Striker:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_STRIKE, **(cfg or {})}
        self.reset()

    def reset(self):
        self.mem = {}            # unit id -> {"t", "origin", "target", "back"}

    def busy_ids(self):
        return {uid for uid, m in self.mem.items() if not m.get("back")}

    def _guards_objective(self, u, mine, state):
        g = float(self.cfg["objective_guard"])
        for o in state.get("objectives") or []:
            if o.get("side") != u["side"] or math.hypot(u["x"] - o["x"], u["z"] - o["z"]) > g:
                continue
            others = [m for m in mine if m["id"] != u["id"] and m["kind"] in ("Infantry", "Cavalry")
                      and unit_status(m) not in DEAD_STATUSES and math.hypot(m["x"] - o["x"], m["z"] - o["z"]) <= g]
            if not others:
                return True
        return False

    def step(self, state, orders, busy=(), stats=None):
        """New orders: strikes the model did not order, and the walk back of earlier strikes."""
        if not self.cfg["enabled"]:
            return []
        now = float(state.get("time", 0.0))
        me = state["playerSide"]
        mine = [u for u in state["units"] if u["side"] != me and not u.get("offmap")]
        foes = [u for u in state["units"] if u["side"] == me]
        by_id = {u["id"]: u for u in mine}
        ordered = {o.get("id"): o.get("cmd") for o in orders}
        out = []
        # walk back
        for uid, m in list(self.mem.items()):
            u = by_id.get(uid)
            if u is None or unit_status(u) in DEAD_STATUSES:
                self.mem.pop(uid, None)
                continue
            if m.get("back") or now - m["t"] < float(self.cfg["return_after_s"]):
                continue
            if unit_status(u) == "melee" or uid in ordered:
                continue
            m["back"] = True
            ox, oz = m["origin"]
            if math.hypot(u["x"] - ox, u["z"] - oz) >= float(self.cfg["return_min"]):
                out.append({"cmd": "move", "id": uid, "x": round(ox, 1), "z": round(oz, 1), "auto": True,
                            "strike": "back"})
        for uid in [k for k, m in self.mem.items() if m.get("back") and now - m["t"] > float(self.cfg["cooldown_s"])]:
            self.mem.pop(uid, None)
        # the model's own charges (and the assault column's) count for the cooldown only. WIP29 (Gettysburg
        # 2026-12-05): they were walked back too: the column's charge of 6 brigades at 117 min was pulled back to
        # its start 60-240 s later ("strike": "back"), every charge of the model as well. Only the server's own
        # opportunity strikes walk back.
        for o in orders:
            if o.get("cmd") in ("charge", "attack") and o.get("id") in by_id and o["id"] not in self.mem \
                    and o.get("strike") != "go":
                u = by_id[o["id"]]
                self.mem[o["id"]] = {"t": now, "origin": (u["x"], u["z"]), "target": o.get("target"), "back": True}
        if not self.cfg["auto"]:
            return out
        n = 0
        busy = set(busy)
        for u, e in strike_pairs(mine, foes):
            if n >= int(self.cfg["max_per_turn"]):
                break
            if u["id"] in ordered or u["id"] in busy or u["id"] in self.mem:
                continue   # the model chose something else for it this turn, or it is driven by another module
            if self._guards_objective(u, mine, state):
                continue
            self.mem[u["id"]] = {"t": now, "origin": (u["x"], u["z"]), "target": e["id"], "back": False}
            out.append({"cmd": "charge", "id": u["id"], "target": e["id"], "auto": True, "strike": "go"})
            n += 1
            if stats is not None:
                stats["opportunity strikes (server)"] = stats.get("opportunity strikes (server)", 0) + 1
            print(f"  Strike: {u['name']} (#{u['id']}) charges {e['name']} (#{e['id']}, morale {e['morale']:.2f}, "
                  f"{math.hypot(e['x'] - u['x'], e['z'] - u['z']):.0f} away)")
        return out
