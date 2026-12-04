"""0.1.6 WIP27 (Salem Church 2026-12-04): KEY GROUND, the defence of an objective planned before the contact.

Salem Church stands on open grass (height 8-9) with woods 400-600 from it to the north, north-west, east and
south-east. The AI reached the church in time (6,700 men within 500 at 30 min, the enemy within 800 only at 41 min)
but formed on the open crest: 45-56 % of its infantry stood on grass for the whole battle. Nobody held the woods
to the north; the player's brigades went into them (his infantry in forest rose from about 15 % to 38 %) and fired
from cover on brigades in the open, losing about one man for two (2,837 lost against 1,511 seen from 50 to
90 min). The line was then redrawn three times in contact. Marc: the AI must set its plan of defence in advance,
without being too ambitious (a line pushed too far runs into his army).

For every objective the AI holds (the most valuable first), this module walks the ring round it (inner..outer) in
eight sectors and writes, per sector with cover: where the near edge of the cover is, whose it is (yours, the
enemy's, nobody's), whether it faces the enemy's side, and for an empty one whether the AI gets there first (its
nearest fit brigade against the nearest known enemy) or must stand back out of its range. With the point on open
ground it says so: whoever holds the woods round it fires on it from cover.
"""
import math

DEFAULT_KEY_GROUND = {
    "enabled": True,
    "inner": 200.0,          # the ring searched for cover round the objective...
    "outer": 650.0,          # ...out to this (no line further out: the "not too ambitious" limit)
    "step": 50.0,
    "rifle_range": 450.0,    # cover nearer the point than this fires on it
    "min_cover": 1.1,        # infantry cover of a ground worth holding (wheat 1.15, forest 1.5, dense 1.6, works 2)
    "min_cells": 3,          # cover cells in a sector for it to count (no lone tree)
    "held_radius": 220.0,    # a brigade this near the edge spot holds it
    "enemy_radius": 300.0,
    "march_m_per_min": 65.0,
    "race_margin": 1.2,      # the enemy is "nearer" when his distance x this is under ours
    "max_objectives": 2,
    "max_sectors": 5,
    "contact_radius": 1000.0,  # an enemy this near the point: contact, only the sector rows are written
}

SECTORS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")


def _sector(dx, dz):
    ang = math.degrees(math.atan2(dx, dz)) % 360.0
    return int((ang + 22.5) // 45) % 8


def _angle_gap(a, b):
    d = abs(a - b) % 8
    return min(d, 8 - d)


def _fit(u):
    return (u.get("kind") == "Infantry" and not u.get("offmap") and str(u.get("status") or "") == ""
            and float(u.get("morale", 1.0)) >= 0.6)


def sector_cover(terrain, ox, oz, cfg):
    """{sector: {"cells": n, "edge": (x, z, distance, terrain, height), "best": cover}} for the ring round (ox, oz)."""
    out = {}
    step = float(cfg["step"])
    r = float(cfg["inner"])
    while r <= float(cfg["outer"]) + 1e-6:
        n = max(16, int(2 * math.pi * r / step))
        for i in range(n):
            a = 2 * math.pi * i / n
            x, z = ox + math.sin(a) * r, oz + math.cos(a) * r
            if not terrain.inside(x, z):
                continue
            name = terrain.name_at(x, z)
            cov = terrain.cover_of(name, "Infantry")
            if cov < float(cfg["min_cover"]) or not terrain.passable(x, z):
                continue
            s = _sector(x - ox, z - oz)
            rec = out.setdefault(s, {"cells": 0, "edge": None, "best": 0.0})
            rec["cells"] += 1
            rec["best"] = max(rec["best"], cov)
            if rec["edge"] is None or r < rec["edge"][2] - 1e-6:
                rec["edge"] = (x, z, r, name, terrain.height_at(x, z))
        r += step
    return {s: v for s, v in out.items() if v["cells"] >= int(cfg["min_cells"])}


def _covered(terrain, u, cfg):
    return terrain.cover_of(terrain.name_at(u["x"], u["z"]), "Infantry") >= float(cfg["min_cover"])


def key_ground_lines(state, terrain, objectives, cfg=None, known_foes=None):
    cfg = {**DEFAULT_KEY_GROUND, **(cfg or {})}
    if not cfg["enabled"] or terrain is None or not objectives:
        return []
    player = state.get("playerSide")
    units = state.get("units") or []
    mine = [u for u in units if u.get("side") != player]
    if not mine:
        return []
    ai_side = mine[0]["side"]
    foes = known_foes if known_foes is not None else [u for u in units if u.get("side") == player]
    foes = [e for e in foes if e.get("kind") in ("Infantry", "Cavalry", "Artillery")
            and str(e.get("status") or "") not in ("captured", "shattered", "routing")]
    held = [o for o in objectives if o.get("side") == ai_side]
    held.sort(key=lambda o: -(o.get("victoryPoints") or 0))
    fit = [u for u in mine if _fit(u)]
    speed = max(1.0, float(cfg["march_m_per_min"]))
    out = []
    for o in held[:int(cfg["max_objectives"])]:
        ox, oz = float(o["x"]), float(o["z"])
        if not terrain.inside(ox, oz):
            continue
        sectors = sector_cover(terrain, ox, oz, cfg)
        if not sectors:
            continue
        threat = None
        if foes:
            ex = sum(e["x"] for e in foes) / len(foes)
            ez = sum(e["z"] for e in foes) / len(foes)
            if math.hypot(ex - ox, ez - oz) > 50:
                threat = _sector(ex - ox, ez - oz)
        guessed = False
        if threat is None and fit:
            # not seen yet: he probably comes from the side away from our army
            cx = sum(u["x"] for u in fit) / len(fit)
            cz = sum(u["z"] for u in fit) / len(fit)
            if math.hypot(cx - ox, cz - oz) > 300:
                threat, guessed = _sector(ox - cx, oz - cz), True
        contact = any(math.hypot(e["x"] - ox, e["z"] - oz) <= float(cfg["contact_radius"]) for e in foes)
        point_name = terrain.name_at(ox, oz)
        open_point = terrain.cover_of(point_name, "Infantry") < float(cfg["min_cover"])
        head = f"KEY GROUND round {o.get('name', '?')} (you hold it; cover within {cfg['outer']:.0f}"
        if threat is None:
            head += ", the enemy not seen yet"
        elif guessed:
            head += f", the enemy not seen yet, probably from the {SECTORS[threat]}, away from your army"
        else:
            head += f", the enemy is to the {SECTORS[threat]}"
        head += "):"
        rows = []
        order = sorted(sectors, key=lambda s: (_angle_gap(s, threat) if threat is not None else 0,
                                               sectors[s]["edge"][2]))
        for s in order[:int(cfg["max_sectors"])]:
            rec = sectors[s]
            x, z, dist, name, h = rec["edge"]
            close = [u for u in mine if u.get("kind") in ("Infantry", "Skirmish")
                     and math.hypot(u["x"] - x, u["z"] - z) <= float(cfg["held_radius"])]
            # held means standing IN the cover; a brigade on the grass in front of it only offers itself
            mine_there = [u for u in close if _covered(terrain, u, cfg)]
            in_open = [u for u in close if u not in mine_there]
            foes_there = [e for e in foes if math.hypot(e["x"] - x, e["z"] - z) <= float(cfg["enemy_radius"])]
            facing = threat is not None and _angle_gap(s, threat) <= 1
            fires = dist <= float(cfg["rifle_range"])
            tag = f"{SECTORS[s]}: {name} from {dist:.0f} ({x:.0f},{z:.0f}, height {h})"
            tag += ", in rifle range of the point" if fires else ""
            tag += ", FACING THE ENEMY" if facing else ""
            if foes_there and not mine_there:
                verdict = ("ENEMY'S (" + ", ".join(f"#{e['id']}" for e in foes_there[:3]) + "): do not stand in the "
                           "open within his range of it; out of range, or take it back only with a clear superiority")
            elif mine_there:
                verdict = "YOURS (" + ", ".join(f"#{u['id']}" for u in mine_there[:3]) + "): keep it"
                if foes_there:
                    verdict += ", contested"
            elif in_open:
                verdict = ("BESIDE IT IN THE OPEN (" + ", ".join(f"#{u['id']}" for u in in_open[:3]) + "): step into "
                           f"the {name.lower()} at ({x:.0f},{z:.0f}), the grass in front of it is his killing ground")
            else:
                near = min(fit, key=lambda u: math.hypot(u["x"] - x, u["z"] - z), default=None)
                d_us = math.hypot(near["x"] - x, near["z"] - z) if near else None
                d_en = min((math.hypot(e["x"] - x, e["z"] - z) for e in foes), default=None)
                if near is None:
                    verdict = "EMPTY: no fit brigade to send"
                elif d_en is not None and d_en * float(cfg["race_margin"]) < d_us:
                    verdict = (f"EMPTY, TOO LATE: the enemy is nearer ({d_en:.0f} against {d_us:.0f} for #{near['id']}): "
                               "do not race for it; stand out of rifle range of it, behind cover or the crest")
                else:
                    verdict = (f"EMPTY: #{near['id']} is {d_us:.0f} away (about {d_us / speed:.0f} min)"
                               + (f", the enemy {d_en:.0f}" if d_en is not None else "")
                               + (": OCCUPY IT NOW" if facing else ": a screen or one brigade"))
            rows.append(f"  - {tag}: {verdict}")
        out.append(head)
        out.extend(rows)
        if contact:
            continue        # in contact the rows are enough; the planning text was given before
        if open_point and any(sectors[s]["edge"][2] <= float(cfg["rifle_range"]) for s in sectors):
            out.append(f"  The point itself is open ({point_name}): whoever holds the cover round it fires on it from "
                       "cover. Your line is the near edge of that cover on the enemy's side, not the open crest; keep "
                       "one fresh brigade inside the capture range.")
        out.append(f"  Plan it now and stay inside {cfg['outer']:.0f} of the point: further out the line meets his army "
                   "on his ground and splits. Once in contact, step back at most once, and only out of his range.")
    return out
