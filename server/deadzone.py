"""WIP31 dead zone (Gettysburg campaign phases, 2026-12-05 evening).

Measured on battle-20261205-153509.jsonl (4 phases): 62-67 % of the infantry's losses in every phase were taken
while the brigade stood 420-1000 from the nearest enemy: out of its own musket range (400), inside the enemy's
artillery and skirmisher range. The infantry spent 62-79 % of its time there and 3-13 % in musket range. The last
orders that left it there: the assault column's lines (25 %), the model's moves (18 %), rally (14.5 %) and rotation
(10 %) destinations. Marc: "it advanced its troops into fire range without firing".

Rule: a fit brigade standing in the OPEN in that band for `grace_s` either closes in (attack: the game walks it into
range and it fires) when the local odds allow it for this general, or steps back out of the band (beyond `back_to`
from the enemy, or into cover nearer). A brigade in cover (wood, wheat, works) may stay: it trades from cover.
Rally and rotation destinations of the server obey the same rule (fix_destinations).
"""
import math

from supply import DEAD_STATUSES, known_enemies, split_units, unit_status

DEFAULT_DEADZONE = {
    "enabled": True,
    "near": 420.0,             # the band: beyond our musket range...
    "far": 1000.0,             # ...and inside the enemy's guns and skirmishers
    "back_to": 1150.0,         # a brigade stepping back goes this far from the nearest enemy (or into cover nearer)
    "min_back": 450.0,         # a covered spot nearer counts only this far from the enemy (not a wood in his line)
    "cover_min": 1.0,          # terrain cover (terrain.cover_of) at or above this is not the open (wheat 1.15)
    "grace_s": 60.0,           # standing this long in the band in the open: the server decides
    "still": 60.0,             # moved less than this since the last state: standing
    "repeat_s": 90.0,          # the same brigade is not handled again before this
    "local_radius": 600.0,     # the local odds: our fit brigades round the unit vs the enemy round its target
    "advance_base": 1.6,       # odds needed to close in: advance_base - advance_slope x aggressiveness
    "advance_slope": 0.8,      # (careful 0.2: 1.44; balanced 0.5: 1.2; bold 0.84: 0.93)
    "advance_morale": 0.6,     # a brigade closes in only with this morale and stamina
    "max_per_turn": 10,
    "hold_s": 240.0,           # after the server pulled a brigade out, other server moves back into the band are dropped
}

SHOOTERS = ("Infantry", "Cavalry", "Skirmish", "Artillery")


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _xz(u):
    return (float(u["x"]), float(u["z"]))


def _open(terrain, x, z, cfg):
    if terrain is None or not hasattr(terrain, "name_at"):
        return True
    try:
        return terrain.cover_of(terrain.name_at(x, z)) < float(cfg["cover_min"])
    except Exception:
        return True


def _passable(terrain, x, z):
    if terrain is None or not hasattr(terrain, "passable"):
        return True
    try:
        return bool(terrain.passable(x, z))
    except Exception:
        return True


def _enemies(foes):
    return [e for e in known_enemies(foes) if e.get("kind") in SHOOTERS and unit_status(e) not in DEAD_STATUSES]


def nearest_enemy(p, enemies):
    return min(enemies, key=lambda e: _d(_xz(e), p), default=None)


def in_band(p, enemies, terrain, cfg):
    """(nearest enemy, distance) when p is in the open inside the band, else (None, distance)."""
    e = nearest_enemy(p, enemies)
    if e is None:
        return None, 1e9
    d = _d(_xz(e), p)
    if float(cfg["near"]) <= d < float(cfg["far"]) and _open(terrain, p[0], p[1], cfg):
        return e, d
    return None, d


def back_spot(p, enemies, terrain, cfg):
    """Where a brigade at p steps back to: along the line from its nearest enemy, the first passable spot that is
    in cover (and at least min_back from every enemy) or beyond back_to; None when there is no enemy."""
    e = nearest_enemy(p, enemies)
    if e is None:
        return None
    ex, ez = _xz(e)
    d0 = _d((ex, ez), p) or 1.0
    ux, uz = (p[0] - ex) / d0, (p[1] - ez) / d0
    px, pz = -uz, ux
    best = None
    for dist in range(int(d0) + 60, int(float(cfg["back_to"])) + 260, 60):
        for lat in (0.0, 120.0, -120.0, 240.0, -240.0):
            x, z = ex + ux * dist + px * lat, ez + uz * dist + pz * lat
            if hasattr(terrain, "clamp"):
                try:
                    x, z = terrain.clamp(x, z)
                except Exception:
                    pass
            if not _passable(terrain, x, z):
                continue
            dn = min(_d(_xz(f), (x, z)) for f in enemies)
            covered = not _open(terrain, x, z, cfg) and dn >= float(cfg["min_back"])
            if covered or dn >= float(cfg["back_to"]):
                return (round(x, 1), round(z, 1))
            if best is None:
                best = (round(x, 1), round(z, 1))
    return best


def advance_ratio(aggressiveness, cfg=None):
    cfg = {**DEFAULT_DEADZONE, **(cfg or {})}
    return max(0.6, float(cfg["advance_base"]) - float(cfg["advance_slope"]) * float(aggressiveness))


class DeadZone:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_DEADZONE, **(cfg or {})}
        self.since = {}       # unit id -> battle time first seen standing in the band in the open
        self.last_pos = {}
        self.done = {}        # unit id -> time handled
        self.report = []      # prompt lines of the last turn

    def reset(self):
        self.since, self.last_pos, self.done, self.report = {}, {}, {}, []

    def step(self, state, orders, terrain, aggressiveness, exempt=(), pending_moves=None, stats=None):
        """(ids taken over, new orders). `exempt`: units another module drives (assault column, opening rush,
        withdrawal...)."""
        cfg = self.cfg
        self.report = []
        if not cfg.get("enabled", True):
            return set(), []
        now = float(state.get("time", 0.0))
        mine, foes = split_units(state)
        enemies = _enemies(foes)
        if not enemies:
            self.since.clear()
            return set(), []
        attacking = {o["id"] for o in orders if o.get("cmd") in ("attack", "charge", "fallback", "retreat")}
        ids, out = set(), []
        need = advance_ratio(aggressiveness, cfg)
        fit_inf = [u for u in mine if u["kind"] == "Infantry" and unit_status(u) == ""
                   and float(u["morale"]) >= float(cfg["advance_morale"])]
        for u in mine:
            p = _xz(u)
            prev = self.last_pos.get(u["id"])
            self.last_pos[u["id"]] = p
            if u["kind"] != "Infantry" or unit_status(u) != "" or u["id"] in exempt:
                self.since.pop(u["id"], None)
                continue
            e, d = in_band(p, enemies, terrain, cfg)
            moving = prev is not None and _d(prev, p) >= float(cfg["still"])
            if e is None or moving:
                self.since.pop(u["id"], None)
                continue
            t0 = self.since.setdefault(u["id"], now)
            if now - t0 < float(cfg["grace_s"]) or u["id"] in attacking:
                continue
            if now - self.done.get(u["id"], -1e9) < float(cfg["repeat_s"]) or len(out) >= int(cfg["max_per_turn"]):
                continue
            own = sum(float(v["hp"]) for v in fit_inf if _d(_xz(v), p) <= float(cfg["local_radius"]))
            theirs = sum(float(f["hp"]) for f in enemies if f["kind"] in ("Infantry", "Cavalry", "Skirmish")
                         and _d(_xz(f), _xz(e)) <= float(cfg["local_radius"]))
            ok_unit = (float(u["morale"]) >= float(cfg["advance_morale"])
                       and float(u.get("fatigue", 1.0)) >= float(cfg["advance_morale"]))
            if ok_unit and theirs > 0 and own >= need * theirs and e.get("id") is not None and \
                    any(f["id"] == e["id"] for f in foes):
                out.append({"cmd": "attack", "id": u["id"], "target": e["id"], "auto": True, "deadzone": True})
                k, why = "dead zone: brigades closing in to fire (local odds allow it)", "closes in"
            else:
                spot = back_spot(p, enemies, terrain, cfg)
                if spot is None:
                    continue
                out.append({"cmd": "move", "id": u["id"], "x": spot[0], "z": spot[1],
                            "fx": round(float(e["x"]), 1), "fz": round(float(e["z"]), 1), "auto": True,
                            "deadzone": True})
                k, why = "dead zone: brigades stepped back out of the enemy's fire", "steps back"
            ids.add(u["id"])
            self.done[u["id"]] = now
            self.since.pop(u["id"], None)
            self.report.append(f"#{u['id']} {why} ({d:.0f} from #{e['id']}, own {own:.0f} vs {theirs:.0f} men)")
            if stats is not None:
                stats[k] = stats.get(k, 0) + 1
        return ids, out

    def guard(self, state, orders, terrain):
        """Server moves (not the model's, not the dead zone's own) that would send a brigade the dead-zone rule just
        handled back into the band in the open are dropped for hold_s (hold-line, cohesion... churn)."""
        now = float(state.get("time", 0.0))
        recent = {i for i, t in self.done.items() if now - t < float(self.cfg["hold_s"])}
        if not recent:
            return orders
        _, foes = split_units(state)
        enemies = _enemies(foes)
        out = []
        for o in orders:
            if o["id"] in recent and o.get("auto") and not o.get("deadzone") and o.get("cmd") == "move" \
                    and "x" in o and in_band((float(o["x"]), float(o["z"])), enemies, terrain, self.cfg)[0] is not None:
                continue
            out.append(o)
        return out

    def lines(self):
        if not self.report:
            return []
        return ["DEAD ZONE (server: brigades left in the open 420-1000 from the enemy, out of their musket range "
                "under his guns, either close in and fire or step back out of range or into cover): "
                + "; ".join(self.report[:8])]


def fix_destinations(state, orders, terrain, cfg=None, keys=("rally", "rotation", "rest", "reserve"), stats=None):
    """Server moves of these kinds (rally points, rotations, rests) do not end in the band in the open: the spot is
    moved back out of it (or into cover). The model's moves are left alone (the dead-zone rule handles them)."""
    cfg = {**DEFAULT_DEADZONE, **(cfg or {})}
    if not cfg.get("enabled", True):
        return orders
    _, foes = split_units(state)
    enemies = _enemies(foes)
    if not enemies:
        return orders
    kinds = {u["id"]: u["kind"] for u in state.get("units") or []}
    out = []
    for o in orders:
        if o.get("cmd") == "move" and o.get("auto") and any(o.get(k) for k in keys) and kinds.get(o["id"]) == "Infantry":
            p = (float(o["x"]), float(o["z"]))
            e, _ = in_band(p, enemies, terrain, cfg)
            if e is not None:
                spot = back_spot(p, enemies, terrain, cfg)
                if spot is not None:
                    o = dict(o, x=spot[0], z=spot[1])
                    if stats is not None:
                        k = "dead zone: rally/rotation spots moved out of the enemy's fire"
                        stats[k] = stats.get(k, 0) + 1
        out.append(o)
    return out
