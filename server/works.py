"""WIP17 (Antietam, 2026-11-15): crossings and field works in the prompt.

CROSSINGS: at 300-352 min 10-12 fresh AI brigades (15-18k men) stood out of contact while the middle bridge was
empty and the Stone Bridge was held by one brigade (captured). Each ford or bridge near an objective or near the
enemy gets a line: our men within crossing_own, enemy men within crossing_enemy, the nearest fresh brigade.

FORTIFICATIONS: the map had 703 fortification cells and the AI never had more than 3 brigades in them, because
nothing ever asked the game to occupy a work (the player right-clicks its shield). The plugin (WIP17) reports the
works in "fortifications" and runs {"cmd": "fortify", "id": N}; this block lists the free works worth taking.
"""
import math

from prompting import DEAD_STATUSES, split_units, unit_status

DEFAULT_WORKS = {
    "crossings": True,
    "crossing_own": 700.0,        # our men this close to a ford or bridge hold it
    "crossing_enemy": 1000.0,     # enemy men this close threaten it
    "crossing_objective": 2500.0, # a crossing this close to an objective is listed even without an enemy near
    "crossing_lines": 6,
    "fresh_morale": 0.7,          # a reserve brigade: morale at least this...
    "fresh_contact": 500.0,       # ...and no enemy within this
    "fortifications": True,
    "works_reach": 1200.0,        # a free work this close to one of our objectives or brigades is listed
    "works_lines": 6,
    "works_hold": True,             # llm_plus: a brigade in a work near a held objective is not moved out...
    "works_hold_objective": 1200.0, # ...within this of the objective...
    "works_leave_morale": 0.2,      # ...unless its morale is under this...
    "works_cutoff_radius": 400.0,   # ...or enemy men within this radius...
    "works_cutoff_ratio": 3.0,      # ...outnumber it more than this
    "works_keep": True,             # WIP24: no hold / range_attack for a brigade in a work (the plugin takes it out)
}


def _d(a, b):
    return math.hypot(float(a["x"]) - float(b["x"]), float(a["z"]) - float(b["z"]))


def _alive(units):
    return [u for u in units if unit_status(u) not in DEAD_STATUSES]


def _men(units):
    return sum(float(u.get("hp") or 0) for u in units)


def fresh_brigades(mine, foes, cfg, exclude=()):
    """Our infantry brigades in good order and out of contact (reserves)."""
    return [u for u in mine if u["kind"] == "Infantry" and u["id"] not in exclude
            and float(u.get("morale") or 0) >= cfg["fresh_morale"] and unit_status(u) == ""
            and not u.get("fort") and all(_d(u, e) > cfg["fresh_contact"] for e in foes)]


def crossing_lines(state, terrain, cfg=None):
    cfg = {**DEFAULT_WORKS, **(cfg or {})}
    if not cfg["crossings"] or terrain is None or not hasattr(terrain, "crossings"):
        return []
    mine, foes = split_units(state)
    mine, foes = _alive(mine), _alive(foes)
    if not mine:
        return []
    objs = state.get("objectives") or []
    reserves = fresh_brigades(mine, foes, cfg)
    rows = []
    for c in terrain.crossings():
        own = [u for u in mine if u["kind"] != "Artillery" and _d(u, c) <= cfg["crossing_own"]]
        foe = [e for e in foes if e["kind"] != "Artillery" and _d(e, c) <= cfg["crossing_enemy"]]
        near_obj = min((_d(o, c) for o in objs if "x" in o and "z" in o), default=1e9)
        if not foe and near_obj > cfg["crossing_objective"]:
            continue
        own_m, foe_m = _men(own), _men(foe)
        if foe_m > 0 and own_m == 0:
            flag, rank = "THREATENED AND EMPTY", 0
        elif foe_m > own_m * 1.5:
            flag, rank = "OUTNUMBERED", 1
        elif foe_m > 0:
            flag, rank = "contested", 2
        elif own_m == 0:
            flag, rank = "empty, no enemy near", 3
        else:
            flag, rank = "held", 4
        text = (f"  {c['kind'].lower()} at {c['x']},{c['z']}: yours {own_m:.0f} men within {cfg['crossing_own']:.0f}"
                f", enemy {foe_m:.0f} within {cfg['crossing_enemy']:.0f} -> {flag}")
        if rank <= 1:
            pool = [u for u in reserves if u not in own]
            if pool:
                r = min(pool, key=lambda u: _d(u, c))
                text += f"; nearest reserve #{r['id']} ({float(r['hp']):.0f} men) at {_d(r, c):.0f}"
            else:
                text += "; no fresh brigade out of contact"
        rows.append((rank, near_obj, text))
    if not rows:
        return []
    rows.sort(key=lambda r: (r[0], r[1]))
    head = (f"CROSSINGS (fords and bridges; {len(reserves)} fresh brigade(s) out of contact, "
            f"{_men(reserves):.0f} men, are your reserve):")
    return [head] + [t for _, _, t in rows[:int(cfg["crossing_lines"])]]


# WIP24 (Supply raid 2026-11-23): the plugin refused "fortify" into TentFortification1 (on the depot) five times for
# infantry brigades ("no free work within 150": Fortification.IsSupported is false for them). Over both sessions the
# Tent and Farm works only ever held skirmish-kind units, the Infantry* works infantry. A work whose name says
# Tent or Farm takes skirmishers only, unless it has been seen holding infantry (either side).
SCREEN_WORK_WORDS = ("Tent", "Farm")
_SEEN_INFANTRY = set()      # work names seen holding an infantry brigade


def note_works(state):
    """WIP24: remember the works seen holding infantry."""
    units = {u["id"]: u for u in state.get("units") or []}
    for w in state.get("fortifications") or []:
        occ = units.get(w.get("occupant"))
        if occ is not None and occ.get("kind") == "Infantry" and w.get("name"):
            _SEEN_INFANTRY.add(w["name"])


def infantry_work(w):
    """WIP24: True when an infantry brigade can hold this work (see SCREEN_WORK_WORDS). WIP25 (Suffolk 2026-11-23):
    an "Artillery..." work takes batteries only (the plugin refused infantry 12 times at ArtilleryTrench1-3)."""
    name = str(w.get("name") or "")
    if "Artillery" in name and name not in _SEEN_INFANTRY:
        return False
    return "Infantry" in name or name in _SEEN_INFANTRY or not any(k in name for k in SCREEN_WORK_WORDS)


def work_kind(w):
    """WIP25: "Artillery", "Skirmish" (screens only) or "Infantry" (infantry and screens)."""
    name = str(w.get("name") or "")
    if "Artillery" in name and name not in _SEEN_INFANTRY:
        return "Artillery"
    return "Infantry" if infantry_work(w) else "Skirmish"


def fortification_lines(state, cfg=None):
    cfg = {**DEFAULT_WORKS, **(cfg or {})}
    works = state.get("fortifications")
    if not cfg["fortifications"] or not isinstance(works, list) or not works:
        return []
    mine, foes = split_units(state)
    mine, foes = _alive(mine), _alive(foes)
    if not mine:
        return []
    side = mine[0].get("side")
    held = [o for o in state.get("objectives") or [] if o.get("side") == side and "x" in o and "z" in o]
    inside = [u for u in mine if u.get("fort")]
    note_works(state)
    takers = [u for u in mine if u["kind"] == "Infantry" and not u.get("fort") and unit_status(u) == ""]
    screens = [u for u in mine if u["kind"] == "Skirmish" and not u.get("fort") and unit_status(u) == ""]
    rows = []
    for w in works:
        if not w.get("free") or float(w.get("hp") or 0) <= 0 or "x" not in w or "z" not in w:
            continue
        near_obj = min((_d(o, w) for o in held), default=1e9)
        near_own = min((_d(u, w) for u in mine), default=1e9)
        if min(near_obj, near_own) > cfg["works_reach"]:
            continue
        foe_d = min((_d(e, w) for e in foes), default=1e9)
        kind = work_kind(w)
        inf_ok = kind == "Infantry"
        text = f"  free work at {round(float(w['x']))},{round(float(w['z']))}"
        if kind == "Skirmish":
            text += " (skirmishers only: infantry is refused)"
        elif kind == "Artillery":
            text += " (artillery work: batteries only)"
        if near_obj < 1e9:
            text += f", {near_obj:.0f} from an objective you hold"
        text += f", nearest enemy {foe_d:.0f}" if foe_d < 1e9 else ""
        guns = [u for u in mine if u["kind"] == "Artillery" and not u.get("fort") and unit_status(u) == ""]
        pool = takers if inf_ok else (guns if kind == "Artillery" else screens)
        if pool:
            t = min(pool, key=lambda u: _d(u, w))
            text += (f"; nearest {'brigade' if inf_ok else ('battery' if kind == 'Artillery' else 'screen')} "
                     f"#{t['id']} at {_d(t, w):.0f}")
        rows.append((min(near_obj, 1e8), foe_d, text))
    # WIP18 (Iuka 2026-11-17): the block is shown whenever there are works near you, held ones included: with
    # every work held there was no block at all, and the model marched the three brigades out at minute 0
    by_id = {u["id"]: u for u in mine}
    held_rows = []
    for w in works:
        if w.get("free") or "x" not in w or "z" not in w:
            continue
        occ = by_id.get(w.get("occupant"))
        if occ is None:
            continue
        near_obj = min((_d(o, w) for o in held), default=1e9)
        held_rows.append(f"  #{occ['id']} {occ['name']} holds the work at {round(float(w['x']))},{round(float(w['z']))}"
                         + (f", {near_obj:.0f} from an objective you hold" if near_obj < 1e9 else "")
                         + ": it stays there")
    if not rows and not held_rows:
        return []
    rows.sort(key=lambda r: (r[0], r[1]))
    return ([f"FORTIFICATIONS ({len(inside)} of your brigades in works; a brigade in a work takes far less fire and "
             "rests there; leave it in unless it is about to be cut off. "
             "{\"cmd\": \"fortify\", \"id\": N, \"x\": X, \"z\": Z} marches brigade N into the free work at "
             "X,Z; without x/z, into the nearest free work within 400 m):"]
            + held_rows + [t for _, _, t in rows[:int(cfg["works_lines"])]])


def hold_works_guard(state, orders, cfg=None, stats=None):
    """WIP18 llm_plus: a brigade in a field work within works_hold_objective of an objective you hold keeps it.
    The model's move or fallback order for it is dropped, unless the brigade is about to be cut off (enemy men
    within works_cutoff_radius more than works_cutoff_ratio times its own) or its morale is under
    works_leave_morale. Returns the orders kept."""
    cfg = {**DEFAULT_WORKS, **(cfg or {})}
    if not cfg["works_hold"]:
        return orders
    mine, foes = split_units(state)
    mine, foes = _alive(mine), _alive(foes)
    if not mine:
        return orders
    side = mine[0].get("side")
    held = [o for o in state.get("objectives") or [] if o.get("side") == side and "x" in o and "z" in o]
    by_id = {u["id"]: u for u in mine}
    out = []
    for o in orders:
        u = by_id.get(o.get("id"))
        if (u is not None and u.get("fort") and o.get("cmd") in ("move", "fallback") and not o.get("auto")
                and any(_d(u, ob) <= cfg["works_hold_objective"] for ob in held)
                and float(u.get("morale") or 0) >= cfg["works_leave_morale"]):
            close = _men([e for e in foes if e["kind"] != "Artillery" and _d(e, u) <= cfg["works_cutoff_radius"]])
            if close <= cfg["works_cutoff_ratio"] * float(u.get("hp") or 0):
                if stats is not None:
                    k = "orders dropped: a brigade in a field work near a held objective stays in it"
                    stats[k] = stats.get(k, 0) + 1
                continue
        out.append(o)
    return out


# WIP18 (Perryville 2026-11-17): the player's right flank, east of the crossroads, had nobody within a kilometre
# and a river fordable everywhere, while 7,800 AI men waited 800 north of the crossroads for 55 minutes. Nothing in
# the prompt said where the enemy line ended.
DEFAULT_OPEN_FLANK = {
    "open_flank": True,
    "open_flank_radius": 900.0,     # approach points looked at, this far from the objective
    "open_flank_clear": 700.0,      # no enemy unit within this of the point
    "open_flank_enemy": 1500.0,     # enemy units within this of the objective make its defence
    "open_flank_route": 400.0,      # the march from the brigade passes at least this far from enemy units
    "open_flank_min_angle": 70.0,   # degrees from the side facing your army: a flank or the rear
    "open_flank_lines": 2,
    "open_flank_routed": True,      # WIP22: no clear straight march? a march round the enemy (routes.Danger) counts
    "open_flank_routed_tries": 8,   # ...tried for at most this many (point, brigade) pairs per turn
    "open_flank_routed_detour": 2.5,  # ...at most this many times the straight distance
}


def _seg(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dz * dz
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / n))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dz))


def open_flank_points(state, terrain, cfg=None):
    """[(objective, (x, z), angle, side, brigade, distance)] best open approach points, most flank first."""
    cfg = {**DEFAULT_OPEN_FLANK, **(cfg or {})}
    if not cfg["open_flank"] or terrain is None or not hasattr(terrain, "passable"):
        return []
    mine, foes = split_units(state)
    mine, foes = _alive(mine), _alive(foes)
    foot = [u for u in mine if u["kind"] == "Infantry"]
    if not foot or not foes:
        return []
    from goals import must_take
    side = mine[0].get("side")
    objs = must_take(state.get("battleGoals"), state.get("objectives"), side) or [
        o for o in state.get("objectives") or [] if o.get("side") != side]
    cx, cz = sum(u["x"] for u in foot) / len(foot), sum(u["z"] for u in foot) / len(foot)
    fresh = [u for u in foot if float(u.get("morale") or 0) >= 0.6 and unit_status(u) == ""]
    out = []
    tries = [int(cfg["open_flank_routed_tries"])]
    danger = [None]

    def routed(u, px, pz):
        """WIP22: waypoints of a march round the enemy that stays open_flank_route from him, or None."""
        if not cfg["open_flank_routed"] or tries[0] <= 0:
            return None
        tries[0] -= 1
        import routes as routes_mod                     # local import: routes imports nothing from here
        if danger[0] is None:
            danger[0] = routes_mod.danger_of(state, terrain) or False
        if not danger[0]:
            return None
        via = routes_mod.route(terrain, u, px, pz, dict(routes_mod.DEFAULT_ROUTES, min_distance=0.0), danger[0])
        if not via:
            return None
        pts = [(u["x"], u["z"])] + list(via) + [(px, pz)]
        length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
        if length > float(cfg["open_flank_routed_detour"]) * math.hypot(px - u["x"], pz - u["z"]):
            return None
        for a, b in zip(pts, pts[1:-1] + [pts[-1]]):
            if any(_seg((e["x"], e["z"]), a, b) < 0.75 * cfg["open_flank_route"] for e in foes
                   if math.hypot(e["x"] - px, e["z"] - pz) > cfg["open_flank_clear"]):
                return None
        return via
    for o in objs:
        if "x" not in o or "z" not in o:
            continue
        defence = [e for e in foes if _d(e, o) <= cfg["open_flank_enemy"]]
        if not defence:
            continue
        ax, az = cx - o["x"], cz - o["z"]               # from the objective towards your army
        n = math.hypot(ax, az) or 1.0
        ax, az = ax / n, az / n
        best = []
        for k in range(24):
            b = math.radians(k * 15.0)
            dx, dz = math.cos(b), math.sin(b)
            angle = math.degrees(math.acos(max(-1.0, min(1.0, dx * ax + dz * az))))
            if angle < cfg["open_flank_min_angle"]:
                continue
            px, pz = o["x"] + dx * cfg["open_flank_radius"], o["z"] + dz * cfg["open_flank_radius"]
            if not terrain.passable(px, pz):
                continue
            if any(math.hypot(e["x"] - px, e["z"] - pz) < cfg["open_flank_clear"] for e in foes):
                continue
            # a brigade with a clear, passable march there
            cand = []
            for u in fresh:
                if any(_seg((e["x"], e["z"]), (u["x"], u["z"]), (px, pz)) < cfg["open_flank_route"] for e in foes):
                    continue
                steps = max(2, int(math.hypot(px - u["x"], pz - u["z"]) // 60))
                if not all(terrain.passable(u["x"] + (px - u["x"]) * i / steps, u["z"] + (pz - u["z"]) * i / steps)
                           for i in range(1, steps)):
                    continue
                cand.append(u)
            via = None
            if not cand and angle >= cfg["open_flank_min_angle"]:
                for u in sorted(fresh, key=lambda v: math.hypot(v["x"] - px, v["z"] - pz))[:2]:
                    via = routed(u, px, pz)
                    if via:
                        cand = [u]
                        break
            if not cand:
                continue
            u = min(cand, key=lambda v: math.hypot(v["x"] - px, v["z"] - pz))
            cross = ax * dz - az * dx                     # which side of the axis army -> objective
            where = "rear" if angle >= 135 else "flank"
            best.append((o, (round(px), round(pz)), angle, (where, cross > 0), u, math.hypot(u["x"] - px, u["z"] - pz),
                         via))
        best.sort(key=lambda r: (-r[2], r[5]))
        # one point per side of the objective
        seen = set()
        for r in best:
            if r[3] not in seen:
                seen.add(r[3])
                out.append(r)
    return out[:int(cfg["open_flank_lines"])]


def open_flank_lines(state, terrain, cfg=None):
    rows = open_flank_points(state, terrain, cfg)
    if not rows:
        return []
    cfg = {**DEFAULT_OPEN_FLANK, **(cfg or {})}
    lines = ["OPEN FLANK (no enemy within "
             f"{cfg['open_flank_clear']:.0f} of these approach points, passable ground, a march out of his fire for "
             "the brigade named; attack there with the main effort or an assault-column group, while guns and fire pin "
             "the front. For the column give the point as an approach: \"from\": [[x, z]]; the server routes every "
             "march round the enemy's fire):"]
    for o, (px, pz), angle, (where, _), u, dist, via in rows:
        lines.append(f"  {o.get('name')}: on its {where}, at {px},{pz} ({cfg['open_flank_radius']:.0f}"
                     f" from the objective, ground {terrain.name_at(px, pz)}); nearest fresh brigade #{u['id']} "
                     f"{u['name']} at {dist:.0f}" + (f", by a march round his line ({len(via)} waypoints)" if via else ""))
    return lines


# WIP24 (Supply raid 2026-11-23, Marc: "the AI gave up its works easily"). The plugin runs every "hold" and
# "range_attack" as CancelActions() + HoldPosition / PlayerRangeAttack, and CancelActions takes the brigade out of
# its field work. Measured on battle-20261123-120147.jsonl (both sessions): 9 of 9 hold or range_attack orders sent
# to a brigade in a work had it out of the work at the next state, at full morale (5th SC at 28.5 min; 6th SC,
# 2nd SC - 2nd BDE and 1st SC - 2nd BDE together at 51.4 min, when the model wrote "I keep the works"). A brigade
# in a work fires by itself at what comes in range: these two orders are dropped for it. Leaving a work stays
# possible with move, fallback, attack or charge (which hold_works_guard still judges).
WORKS_KEEP_CMDS = ("hold", "range_attack")
WORKS_GUN_CMDS = ("move", "limber", "fallback")


def works_keep_filter(state, orders, cfg=None, stats=None):
    """WIP24: drop hold and range_attack for our units in a field work (they would leave it). Returns the orders
    kept."""
    cfg = {**DEFAULT_WORKS, **(cfg or {})}
    if not cfg.get("works_keep", True):
        return orders
    me = state.get("playerSide")
    units = {u["id"]: u for u in state.get("units") or [] if u.get("side") != me and u.get("fort")}
    if not units:
        return orders
    out = []
    for o in orders:
        u = units.get(o.get("id"))
        if u is not None and o.get("cmd") in WORKS_KEEP_CMDS:
            if stats is not None:
                k = "hold / range_attack dropped for a brigade in a field work (it fires from the work by itself)"
                stats[k] = stats.get(k, 0) + 1
            continue
        # WIP25 (Suffolk 2026-11-23): the server's own moves took the fort's three batteries (the player's goals:
        # "Eliminate Caskie / Dearing / Stribling") out of their artillery works at 3.8 and 9.5 min; in the open
        # they were destroyed by 20-46 min and the fort had no canister. A battery in a work keeps it against every
        # server order that would move or limber it (the model's own orders go through hold_works_guard).
        if (u is not None and u.get("kind") == "Artillery" and o.get("auto") and o.get("cmd") in WORKS_GUN_CMDS
                and not (o.get("cmd") == "limber" and o.get("value") == "unpack")
                and float(u.get("morale") or 0) >= cfg["works_leave_morale"]):
            if stats is not None:
                k = "server moves dropped for a battery in a field work (it stays in the work)"
                stats[k] = stats.get(k, 0) + 1
            continue
        out.append(o)
    return out
