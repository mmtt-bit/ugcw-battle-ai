"""WIP25 (Suffolk 2026-11-23): keep the army off the map's edge.

Marc asked whether all the AI's units had entered the field. They had: 23 units on the field from the first state
(no reinforcements in this battle). But a unit that reaches the edge of the field is taken for a reinforcement
still walking in: the server stops ordering it (discipline.offmap_orders) and the plugin refuses its moves
(Commands.OnField, "left alone until the game walks it in"), which never happens for a unit already in the battle.
Measured on battle-20261123-132309.jsonl:
- Hays - 1st BDE (330 men, morale 1.00) was sent by the recon to -299.8,2690.2 (the field starts at x = -311.4) at
  32.4 min and stood there, flagged off the field, from 34 to 113 min: 82 states, out of the battle;
- Baker - 2nd BDE, the same at x = -309 from 87 min (recon and cavalry_foot moves to x = -271.8 and -411.8);
- phase 2 (field z up to 4,346): rally, rotation and model moves to z = 4,290-4,334 put Armistead, Benning,
  Anderson and Ferbee at z = 4,344, flagged off the field from 73-90 min: no order reached them (no rally, no
  fallback to cover) while the enemy shot them down; 12 orders "to units still off the field" were not sent.

edge_filter(): the last pass on the orders. Every move destination and waypoint is pulled `margin` inside the
field. A unit we have seen on the field before (not a reinforcement) that now stands within `recover` of its edge
and has no order gets a move `margin` + `inward` inside, at most once per `cooldown_s`. mark_seen() keeps the ids;
note_seen() lifts the server's own off-field flag (its 25 margin) for those units when the plugin does not say
offField itself (the WIP25 plugin no longer says it for a unit that has been on the field).
"""
import math

from prompting import DEAD_STATUSES, split_units, unit_status

DEFAULT_EDGE = {
    "enabled": True,
    "margin": 200.0,       # destinations and waypoints stay this far inside the field
    "recover": 120.0,      # a unit this close to the edge (or past it) is walked back in
    "inward": 100.0,
    "cooldown_s": 60.0,
}


def field_of(state, terrain=None):
    f = state.get("field")
    if isinstance(f, (list, tuple)) and len(f) == 4:
        x0, z0, x1, z1 = (float(v) for v in f)
        if x1 > x0 and z1 > z0:
            return x0, z0, x1, z1
    if terrain is not None and hasattr(terrain, "min_x"):
        return float(terrain.min_x), float(terrain.min_z), float(terrain.max_x), float(terrain.max_z)
    return None


def _clamp(x, z, f, m):
    x0, z0, x1, z1 = f
    m = min(m, (x1 - x0) / 4.0, (z1 - z0) / 4.0)
    return min(max(x, x0 + m), x1 - m), min(max(z, z0 + m), z1 - m)


def _edge_gap(u, f):
    x0, z0, x1, z1 = f
    x, z = float(u["x"]), float(u["z"])
    return min(x - x0, x1 - x, z - z0, z1 - z)


class EdgeGuard:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_EDGE, **(cfg or {})}
        self.reset()

    def reset(self):
        self.seen = set()     # our unit ids seen on the field (not off it) at least once
        self.clock = {}

    def note_seen(self, state):
        """After mark_offmap: units already seen on the field are no reinforcements. The server's own off-field
        flag (its edge margin) is lifted for them unless the plugin reports offField; the others are remembered
        when they stand on the field. Returns the ids still off the field."""
        mine, _ = split_units(state)
        out = set()
        for u in mine:
            if u["id"] in self.seen and u.get("offmap") and not u.get("offField"):
                u["offmap"] = False
            if not u.get("offmap"):
                if unit_status(u) not in DEAD_STATUSES:
                    self.seen.add(u["id"])
            else:
                out.add(u["id"])
        return out

    def filter(self, state, orders, terrain=None, pending_moves=None, stats=None):
        c = self.cfg
        if not c["enabled"]:
            return orders
        f = field_of(state, terrain)
        if f is None:
            return orders
        m = float(c["margin"])
        out = []
        pulled = 0
        for o in orders:
            if o.get("cmd") == "move" and "x" in o and "z" in o:
                x, z = _clamp(float(o["x"]), float(o["z"]), f, m)
                path = o.get("path")
                newpath = None
                if isinstance(path, list):
                    newpath = []
                    for p in path:
                        try:
                            newpath.append([round(v, 1) for v in _clamp(float(p[0]), float(p[1]), f, m)])
                        except (TypeError, ValueError, IndexError):
                            newpath.append(p)
                if abs(x - float(o["x"])) > 0.5 or abs(z - float(o["z"])) > 0.5 or (newpath is not None
                                                                                   and newpath != path):
                    o = dict(o, x=round(x, 1), z=round(z, 1))
                    if newpath is not None:
                        o["path"] = newpath
                    pulled += 1
            out.append(o)
        if pulled and stats is not None:
            k = "moves pulled inside the field (destination or waypoint near the map edge)"
            stats[k] = stats.get(k, 0) + pulled
        # walk back in the units of ours that stand at the edge with nothing to do
        now = float(state.get("time", 0.0))
        ordered = {o.get("id") for o in out}
        mine, _ = split_units(state)
        for u in mine:
            uid = u["id"]
            if (uid not in self.seen or uid in ordered or u.get("offField") or u.get("kind") == "Supply"
                    or unit_status(u) in DEAD_STATUSES + ("routing", "melee") or uid in (pending_moves or {})
                    or now - self.clock.get(uid, -1e9) < c["cooldown_s"]):
                continue
            if _edge_gap(u, f) > c["recover"]:
                continue
            x, z = _clamp(float(u["x"]), float(u["z"]), f, m + float(c["inward"]))
            out.append({"cmd": "move", "id": uid, "x": round(x, 1), "z": round(z, 1), "auto": True, "edge": True})
            self.clock[uid] = now
            if stats is not None:
                k = "units walked back in from the map edge (they are no reinforcements)"
                stats[k] = stats.get(k, 0) + 1
        return out
