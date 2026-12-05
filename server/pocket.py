"""WIP20 (Fredericksburg 2026-11-21, second session): objectives we hold that the enemy surrounds, and
objectives too far to be retaken in the time left.

Measured on that battle (log battle-20261121-152149.jsonl):
- Marye's Heights, 404 to 448 min: the enemy stood on 7 of 8 sides within 1,300 (33 to 36 units, about 40,000 men
  against 14,000). The model sent five fresh brigades in (Garnett 1st and 2nd, Cooke, Corse, Jenkins 2nd, 6,357
  men): they ended with 2,688 men, all shattered or captured, and the objective fell at 448 min anyway.
- Telegraph Road, phase 3: lost at 640 min. From 703 min four cavalry regiments rode 6 to 7 km to retake it
  because "no enemy within 1200" (the 12 to 17 units seen there 15 minutes earlier were out of sight): two were
  shattered on the way, none came closer than 5.4 km before the battle ended.

pocket_status    who surrounds each objective we hold (visible and remembered enemies), with a way out if any
pocket_lines     OBJECTIVE ENCIRCLED lines for the model
pocket_filter    drops moves that would feed a brigade from outside into an encircled objective
reachable        an objective is worth a march only if a fit brigade can get there in the time left
"""
import math

from prompting import DEAD_STATUSES, unit_status
from supply import known_enemies
from ratio import ratio_text

DEFAULT_POCKET = {
    "enabled": True,
    "radius": 1300.0,           # enemy counted around the objective
    "garrison_radius": 900.0,   # own units counted as its garrison
    "sectors": 8,               # directions around the objective (45 degrees each)
    "min_sectors": 6,           # enemy on at least this many of them...
    "min_ratio": 2.0,           # ...and this many times the garrison's strength: encircled
    "feed_radius": 700.0,       # a move ending this close to an encircled objective feeds the pocket...
    "outside": 900.0,           # ...when the unit is now farther than this from it
    "exit_distance": 1200.0,    # way out: this far from the objective through the widest free arc
    # reachable(): a fit brigade at most this far, and able to march there in this share of the time left
    "reach_max": 2500.0,
    "march_speed": 1.1,         # infantry, units per second (median 1.06 measured on the battle above)
    "time_share": 0.5,
}

WEIGHT = {"Infantry": 1.0, "Cavalry": 1.0, "Skirmish": 0.5, "Artillery": 0.3}
COMBAT = ("Infantry", "Cavalry", "Skirmish", "Artillery")
DIRS = ["east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"]


def _d(a, b):
    return math.hypot(a["x"] - b["x"], a["z"] - b["z"])


def _strength(units):
    return sum(float(u.get("hp", 0)) * WEIGHT.get(u.get("kind"), 0.0) * (0.5 + 0.5 * float(u.get("morale", 1.0)))
               for u in units)


def _split(state):
    me = state["playerSide"]
    mine = [u for u in state["units"] if u["side"] != me and not u.get("offmap")
            and unit_status(u) not in DEAD_STATUSES]
    foes = [u for u in state["units"] if u["side"] == me]
    return mine, known_enemies(foes)


def pocket_status(state, objectives=None, cfg=None):
    """[{"objective", "sectors", "own", "enemy", "ratio", "encircled", "exit", "exit_dir"}] for the objectives the
    AI holds. Enemies out of sight count where they were last seen (supply.KNOWN_FOES)."""
    cfg = {**DEFAULT_POCKET, **(cfg or {})}
    if not cfg["enabled"]:
        return []
    mine, foes = _split(state)
    if not mine:
        return []
    ai_side = mine[0]["side"]
    n = int(cfg["sectors"])
    out = []
    for o in objectives if objectives is not None else (state.get("objectives") or []):
        if o.get("side") != ai_side:
            continue
        ring = [e for e in foes if e.get("kind") in COMBAT and _d(e, o) <= float(cfg["radius"])]
        garrison = [u for u in mine if u["kind"] in COMBAT and _d(u, o) <= float(cfg["garrison_radius"])]
        taken = set()
        for e in ring:
            a = math.atan2(e["z"] - o["z"], e["x"] - o["x"]) % (2 * math.pi)
            taken.add(int(a / (2 * math.pi / n)) % n)
        own, enemy = _strength(garrison), _strength(ring)
        ratio = enemy / own if own > 0 else (math.inf if enemy > 0 else 0.0)
        encircled = len(taken) >= int(cfg["min_sectors"]) and ratio >= float(cfg["min_ratio"])
        exit_pt, exit_dir = None, None
        free = [k for k in range(n) if k not in taken]
        if free and encircled:
            # widest run of free sectors (wrapping round), its middle is the way out
            best, run = [], []
            for k in list(range(n)) * 2:
                if k in free:
                    run.append(k)
                    if len(run) > len(best) and len(run) <= len(free):
                        best = list(run)
                else:
                    run = []
            mid = best[len(best) // 2] if len(best) % 2 else (best[len(best) // 2 - 1] + 0.5)
            ang = (mid + 0.5) * 2 * math.pi / n
            dist = float(cfg["exit_distance"])
            exit_pt = (o["x"] + math.cos(ang) * dist, o["z"] + math.sin(ang) * dist)
            exit_dir = DIRS[int(round(ang / (2 * math.pi / 8))) % 8]
        out.append({"objective": o, "sectors": len(taken), "own": own, "enemy": enemy, "ratio": ratio,
                    "encircled": encircled, "exit": exit_pt, "exit_dir": exit_dir,
                    "garrison": [u["id"] for u in garrison]})
    return out


def pocket_lines(status):
    lines = []
    for s in status:
        if not s["encircled"]:
            continue
        o = s["objective"]
        r = "no garrison" if math.isinf(s["ratio"]) else ratio_text(s["own"], s["enemy"])
        line = (f"OBJECTIVE ENCIRCLED: {o.get('name')} at {o['x']:.0f},{o['z']:.0f}: enemy on {s['sectors']} of 8 sides "
                f"within 1300, {s['enemy']:.0f} against {s['own']:.0f} ({r}; enemies out of sight counted where last "
                "seen). Do NOT send more brigades in: moves into it from outside are dropped, they would be lost with "
                "it (Marye's Heights 2026-11-21: 5 fresh brigades sent in, all shattered or captured). The garrison "
                "holds from its works while they hold")
        if s["exit"]:
            line += (f", or breaks out to the {s['exit_dir']} (towards {s['exit'][0]:.0f},{s['exit'][1]:.0f}) while "
                     "that side is open: a garrison that stays to the end surrenders.")
        else:
            line += "; no side is open: hold to the end from cover, do not counter-attack out of the works."
        lines.append(line)
    return lines


def pocket_filter(orders, state, status, cfg=None, stats=None):
    """Drop moves (model or server) of a unit outside an encircled objective that end inside it. Units already
    in the pocket move freely (breakout, rotation inside)."""
    cfg = {**DEFAULT_POCKET, **(cfg or {})}
    traps = [s["objective"] for s in status if s["encircled"]]
    if not traps:
        return orders
    by_id = {u["id"]: u for u in state["units"]}
    kept = []
    for o in orders:
        u = by_id.get(o.get("id"))
        if o.get("cmd") == "move" and u is not None and "x" in o and "z" in o:
            dest = {"x": float(o["x"]), "z": float(o["z"])}
            hit = next((t for t in traps if _d(dest, t) <= float(cfg["feed_radius"])
                        and _d(u, t) > float(cfg["outside"])), None)
            if hit is not None:
                if stats is not None:
                    stats["moves into an encircled objective dropped"] = \
                        stats.get("moves into an encircled objective dropped", 0) + 1
                print(f"  Pocket: move of {u.get('name')} (#{u['id']}) into encircled {hit.get('name')} dropped")
                continue
        kept.append(o)
    return kept


def reachable(o, state, cfg=None, units=None):
    """(ok, nearest distance, minutes left or None): a fit brigade (infantry or cavalry, not routing, morale 0.5+)
    within reach_max of the objective, and able to march there in time_share of the time left."""
    cfg = {**DEFAULT_POCKET, **(cfg or {})}
    if units is None:
        units, _ = _split(state)
    fit = [u for u in units if u.get("kind") in ("Infantry", "Cavalry") and float(u.get("morale", 1.0)) >= 0.5
           and unit_status(u) in ("", "fallback") and not u.get("offmap")]
    if not fit:
        return False, None, None
    near = min(_d(u, o) for u in fit)
    left = (state.get("briefing") or {}).get("timeLeftS")
    try:
        left = float(left) if left is not None else None
    except (TypeError, ValueError):
        left = None
    # WIP28 (Second Winchester 2026-12-04): reach_max is for an objective worth a detour while the AI holds others;
    # an AI that holds none must go for them whatever the distance (at 4 min both towns, 2,800 and 4,400 away, were
    # OUT OF REACH, "do not march across the map for it; hold what you hold": it held nothing). Only time counts then.
    player = state.get("playerSide")
    holds_any = any(isinstance(x, dict) and x.get("side") in ("North", "South") and x.get("side") != player
                    for x in state.get("objectives") or [])
    ok = near <= float(cfg["reach_max"]) or not holds_any
    if ok and left is not None and left > 0:
        ok = near / float(cfg["march_speed"]) <= float(cfg["time_share"]) * left
    return ok, near, (left / 60.0 if left is not None else None)
