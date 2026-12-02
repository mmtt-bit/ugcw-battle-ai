"""WIP26 (East Suffolk 2026-11-23, Marc: "the AI chose the worst place to attack: ground in my favour, a stream to
cross and field works"). The army came from the east, straight at the trenches on the ridge west of the stream
(InfantryTrench0-4, x 1,250-1,900), never used the assault column and traded fire with Hawkins in his trench for an
hour. The model had the terrain map but no comparison of the ways in.

approach_lines(): for each objective the player holds (the one the plan attacks first), every 30 degrees around
it on our side (within +/- `arc` degrees of the bearing from the objective to our army), the strip from `outer` to
`inner` from the objective is walked every `step`:
  water     streams crossed (entries into Water; a Bridge or Ford is a crossing point, counted once, lighter),
            impassable water ends the sector
  works     field works within `works_reach` of the strip held by the enemy (or free, the enemy may man them)
  climb     height steps climbed walking in (a ridge in front of him counts, even if the objective is low)
  cover     share of the strip in woods (covered approach, slower)
  enemy     known enemy men within `enemy_reach` of the strip's inner half
  march     how far our army's centre is from the sector's start point
Score (lower is better) = 3 x water + bridges/fords + 2 x works + 1.5 x climb + enemy / 1000 + march / 1500
- cover. A sector whose start lies within 200 of the map's edge is skipped. The best
two sectors and the worst are given in one APPROACHES line, with the start point to give as the assault column's
"from".
"""
import math

DEFAULT_APPROACHES = {
    "enabled": True,
    "arc": 120.0,
    "sector_step": 30.0,
    "outer": 1500.0,
    "inner": 350.0,
    "step": 50.0,
    "works_reach": 250.0,
    "enemy_reach": 450.0,
}

DIRS8 = ["east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"]
WOODS = ("Forest", "DenseForest")


def _d(ax, az, bx, bz):
    return math.hypot(ax - bx, az - bz)


def _dir_name(dx, dz):
    a = math.degrees(math.atan2(dz, dx)) % 360
    return DIRS8[int((a + 22.5) // 45) % 8]


def sector_report(terrain, ox, oz, angle, works, foes, army, cfg):
    vx, vz = math.cos(angle), math.sin(angle)
    r = float(cfg["outer"])
    sx0, sz0 = ox + vx * r, oz + vz * r
    m = float(cfg.get("edge_margin", 200.0))
    if not all(terrain.inside(sx0 + dx, sz0 + dz) for dx, dz in ((m, 0), (-m, 0), (0, m), (0, -m))):
        return None                              # the start must stand clear of the map's edge
    water = crossing = 0
    in_water = False
    last_water = -100
    wood = n = 0
    pts = []
    while r >= float(cfg["inner"]) - 1e-6:
        x, z = ox + vx * r, oz + vz * r
        if not terrain.inside(x, z):
            return None
        name = terrain.name_at(x, z)
        if name == "WaterNoPass":
            return None
        if name == "Water":
            if not in_water and len(pts) - last_water > 4:
                water += 1                       # a stream that winds along the strip counts once
            in_water = True
            last_water = len(pts)
        else:
            if name in ("Bridge", "Ford") and (not pts or pts[-1][2] not in ("Bridge", "Ford")):
                crossing += 1
            in_water = False
        wood += name in WOODS
        n += 1
        pts.append((x, z, name))
        r -= float(cfg["step"])
    if not pts:
        return None
    hs = [terrain.height_at(x, z) for x, z, _ in pts]
    climb = sum(max(0, b - a) for a, b in zip(hs, hs[1:]))      # every rise met walking in (a ridge counts)
    drop = sum(max(0, a - b) for a, b in zip(hs, hs[1:]))
    wk = 0
    for w in works:
        if any(_d(w["x"], w["z"], x, z) <= float(cfg["works_reach"]) for x, z, _ in pts):
            wk += 1
    half = pts[len(pts) // 2:]
    men = sum(float(e.get("hp", 0)) for e in foes
              if any(_d(float(e["x"]), float(e["z"]), x, z) <= float(cfg["enemy_reach"]) for x, z, _ in half))
    sx, sz = pts[0][0], pts[0][1]
    march = _d(army[0], army[1], sx, sz) if army else 0.0
    cover = wood / max(n, 1)
    score = 3.0 * water + 1.0 * crossing + 2.0 * wk + 1.5 * climb + men / 1000.0 + march / 1500.0 - cover
    return {"dir": _dir_name(vx, vz), "start": (round(sx), round(sz)), "water": water, "crossing": crossing,
            "works": wk, "climb": climb, "drop": drop, "cover": cover, "men": men, "march": march, "score": score}


def _text(r):
    parts = []
    parts.append("no stream" if r["water"] == 0 else f"{r['water']} stream{'s' if r['water'] > 1 else ''} to wade")
    if r["crossing"]:
        parts.append(f"{r['crossing']} bridge/ford")
    parts.append("no works" if r["works"] == 0 else f"{r['works']} field work{'s' if r['works'] > 1 else ''}")
    if r["climb"] > 0:
        parts.append(f"climbs {r['climb']} height step{'s' if r['climb'] > 1 else ''} towards him")
    else:
        parts.append("no climb")
    parts.append(f"{round(100 * r['cover'])} % woods")
    if r["men"]:
        parts.append(f"{r['men']:.0f} enemy men seen on it")
    return ", ".join(parts)


def approach_lines(state, terrain, cfg=None, target=None):
    """Returns the APPROACHES line(s) for the objective to attack (`target` name, else every objective the player
    holds, the nearest to our army first; only the first is reported)."""
    cfg = {**DEFAULT_APPROACHES, **(cfg or {})}
    if not cfg["enabled"] or terrain is None:
        return []
    me = state.get("playerSide")
    mine = [u for u in state.get("units") or [] if u.get("side") != me and u.get("kind") == "Infantry"
            and not u.get("offmap")]
    foes = [u for u in state.get("units") or [] if u.get("side") == me]
    if not mine:
        return []
    ax = sum(float(u["x"]) for u in mine) / len(mine)
    az = sum(float(u["z"]) for u in mine) / len(mine)
    objs = [o for o in state.get("objectives") or [] if o.get("side") == me and "x" in o]
    if target:
        objs = [o for o in objs if o.get("name") == target] or objs
    if not objs:
        return []
    ob = min(objs, key=lambda o: _d(float(o["x"]), float(o["z"]), ax, az))
    ox, oz = float(ob["x"]), float(ob["z"])
    works = [w for w in state.get("fortifications") or []
             if w.get("occupant") is None or any(f["id"] == w.get("occupant") for f in foes)]
    works = [w for w in works if any(f["id"] == w.get("occupant") for f in foes) or w.get("free")]
    base = math.atan2(az - oz, ax - ox)
    rows = []
    k = -int(float(cfg["arc"]) // float(cfg["sector_step"]))
    while k * float(cfg["sector_step"]) <= float(cfg["arc"]):
        a = base + math.radians(k * float(cfg["sector_step"]))
        r = sector_report(terrain, ox, oz, a, works, foes, (ax, az), cfg)
        if r is not None:
            rows.append(r)
        k += 1
    if len(rows) < 2:
        return []
    rows.sort(key=lambda r: r["score"])
    seen, best = set(), []
    for r in rows:
        if r["dir"] not in seen:
            best.append(r)
            seen.add(r["dir"])
        if len(best) == 2:
            break
    worst = rows[-1]
    direct = min(rows, key=lambda r: abs(math.remainder(math.atan2(r["start"][1] - oz, r["start"][0] - ox) - base,
                                                       2 * math.pi)))
    text = (f"APPROACHES to {ob.get('name')} (server, the ground between {cfg['outer']:.0f} and {cfg['inner']:.0f} "
            f"from it): best from the {best[0]['dir']} (start {best[0]['start'][0]},{best[0]['start'][1]}: "
            f"{_text(best[0])})")
    if len(best) > 1:
        text += f"; next from the {best[1]['dir']} (start {best[1]['start'][0]},{best[1]['start'][1]}: {_text(best[1])})"
    text += (f"; worst from the {worst['dir']} (start {worst['start'][0]},{worst['start'][1]}: "
             f"{_text(worst)})")
    if direct is not best[0]:
        text += (f". Straight from where your army stands (start {direct['start'][0]},{direct['start'][1]}): "
                 f"{_text(direct)}: march round "
                 f"to the best side before you attack, and give its start as the assault column's \"from\"")
    return [text + "."]
