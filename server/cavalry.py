"""Cavalry roles: reserve against enemy cavalry, flank guard against skirmishers, early scout.

Cavalry is fragile against steady infantry in front of the line. It is kept behind the front as a
reserve (to meet enemy charges, mainly enemy melee cavalry), sent to the flanks to deal with enemy
skirmishers and scouts, and in the first minutes one brigade may scout to find the enemy dispositions.
"""
import math

import perks as perks_mod

DEFAULT_CAVALRY = {
    "enabled": True,
    "recon_minutes": 12.0,       # the scouting window at the start of the battle
    "recon_units": 1,            # brigades sent to scout
    "recon_keep_away": 500.0,    # a scout stays at least this far from enemy infantry
    "front_gap": 40.0,           # cavalry may not stand closer to the enemy than the front infantry minus this
    "exposure_radius": 700.0,    # enemy infantry within this of a cavalry destination makes it exposed
    "ride_down": True,           # find isolated skirmishers / dismounted troops for the cavalry to ride down
    "ride_max_distance": 1800.0, # farthest target considered
    "ride_isolation": 350.0,     # no steady enemy infantry (or guns) within this of the target
    "ride_path_clear": 250.0,    # the ride must pass at least this far from enemy infantry
    "ride_max_ratio": 1.3,       # target men / cavalry men
    "ride_min_morale": 0.7,      # the cavalry must be fresh
    "ride_min_stamina": 0.5,
    "ride_min_strength": 0.6,    # share of its men left
    "ride_auto": True,           # the server orders the charge when the model leaves the cavalry idle
    "ride_woods_clear": 250.0,  # no ride-down on a target this close to woods (hidden support, slow ground)
    "ride_max_slow_share": 0.3,  # nor through a path more than this share on slow ground
    "ride_auto_max": 2,         # automatic ride-downs per cavalry brigade...
    "ride_auto_window_s": 600,  # ...within this many seconds
    "scout_words": ["scout", "recon", "vision", "sight", "spot", "explor", "observ", "eagle", "hawk"],
}

DEAD = ("routing", "shattered", "captured")


def _live(units):
    return [u for u in units if str(u.get("status") or "") not in DEAD]


def _split(state):
    p = state["playerSide"]
    return _live([u for u in state["units"] if u["side"] != p]), _live([u for u in state["units"] if u["side"] == p])


def _d(a, b):
    return math.hypot(a["x"] - b["x"], a["z"] - b["z"])


def scout_perks(u, cfg):
    """Perks that help scouting. When the Rebalance bonus files give the perk's effects, only the effects count
    (spotting / stealth up): J&P's "Recon_course" is a charge and speed perk despite its name. The name words
    (cfg "scout_words") are the fallback for perks whose effects are unknown (base game, other mods)."""
    words = [w.lower() for w in cfg["scout_words"]]
    out = []
    for p in (u.get("perks") or []):
        effects = perks_mod.effects_of(u.get("kind"), str(p))
        if effects:
            if any(e[0] in ("Spotting", "Stealth") and e[1] > 0 for e in effects):
                out.append(p)
        elif any(w in str(p).lower() for w in words):
            out.append(p)
    return out


def scouts(state, cfg):
    """Ids of the cavalry brigades that may scout now: the ones with scouting perks first, else the
    least valuable (fewest stars, fewest men). Empty after the recon window or when infantry is close."""
    mine, foes = _split(state)
    if float(state.get("time", 0.0)) / 60.0 >= float(cfg["recon_minutes"]):
        return []
    cav = [u for u in mine if u["kind"] == "Cavalry" and u["morale"] >= 0.6]
    if not cav:
        return []
    if any(_d(c, e) < 800 for c in cav for e in foes if e["kind"] == "Infantry"):
        return []        # the enemy is already near: no time for scouting
    cav.sort(key=lambda u: (-len(scout_perks(u, cfg)), int(u.get("stars") or 0), u["hp"]))
    return [u["id"] for u in cav[:int(cfg["recon_units"])]]


def front_distance(mine, enemy):
    """Distance from `enemy` to the nearest friendly infantry (the front line facing it)."""
    inf = [u for u in mine if u["kind"] == "Infantry"]
    return min((_d(u, enemy) for u in inf), default=None)


def exposed_move(me, x, z, state, cfg):
    """True when a cavalry move to (x, z) ends in front of the line, near enemy infantry.
    Dismounted cavalry fights like infantry and may stand in the line."""
    if me.get("mount") in ("dismounted", "dismounting"):
        return False
    mine, foes = _split(state)
    point = {"x": x, "z": z}
    for e in foes:
        if e["kind"] != "Infantry" or _d(point, e) > float(cfg["exposure_radius"]):
            continue
        front = front_distance([u for u in mine if u["id"] != me["id"]], e)
        if front is not None and _d(point, e) < front - float(cfg["front_gap"]):
            return True
    return False


def cavalry_lines(state, cfg=None):
    cfg = {**DEFAULT_CAVALRY, **(cfg or {})}
    if not cfg["enabled"]:
        return []
    mine, foes = _split(state)
    cav = [u for u in mine if u["kind"] == "Cavalry"]
    if not cav:
        return []
    ids = set(scouts(state, cfg))
    enemy_cav = [e for e in foes if e["kind"] == "Cavalry"]
    skirm = [e for e in foes if e["kind"] == "Skirmish"]
    lines = ["CAVALRY (roles: see CAVALRY in the rules):"]
    for c in cav:
        perks = scout_perks(c, cfg)
        bits = []
        if c["id"] in ids:
            bits.append(f"SCOUT NOW along a flank (stay {cfg['recon_keep_away']:.0f}+ from enemy infantry)")
        else:
            ec = min(enemy_cav, key=lambda e: _d(c, e), default=None)
            sk = min(skirm, key=lambda e: _d(c, e), default=None)
            if ec is not None and _d(c, ec) < 900:
                bits.append(f"enemy cavalry #{ec['id']} at {_d(c, ec):.0f}: reserve, meet its charge")
            elif sk is not None:
                bits.append(f"flank task: skirmishers #{sk['id']} at {_d(c, sk):.0f}")
            else:
                bits.append("reserve")
        lines.append(f"- #{c['id']} {c['name']}: " + "; ".join(bits))
    return lines + ride_down_lines(state, cfg) + raid_lines(state, cfg)


def _seg_dist(p, a, b):
    """Distance from point p to the segment a-b (all dicts with x, z)."""
    dx, dz = b["x"] - a["x"], b["z"] - a["z"]
    n = dx * dx + dz * dz
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p["x"] - a["x"]) * dx + (p["z"] - a["z"]) * dz) / n))
    return math.hypot(p["x"] - (a["x"] + t * dx), p["z"] - (a["z"] + t * dz))


TERRAIN = None          # TerrainMap of the battle, set by the planner (set_terrain)
_AUTO_RIDES = {}        # cavalry id -> battle times of its automatic ride-downs


def set_terrain(terrain):
    global TERRAIN
    TERRAIN = terrain
    _AUTO_RIDES.clear()


def ride_down_targets(state, cfg=None):
    """[(cavalry, target, distance)] best target per fresh cavalry brigade: enemy skirmishers or dismounted
    troops that stand apart from steady infantry and guns, with a clear ride to them."""
    cfg = {**DEFAULT_CAVALRY, **(cfg or {})}
    if not cfg["ride_down"]:
        return []
    mine, foes = _split(state)
    steady_inf = [e for e in foes if e["kind"] == "Infantry" and str(e.get("status") or "") == ""]
    guns = [e for e in foes if e["kind"] == "Artillery"]
    targets = [e for e in foes if e["kind"] == "Skirmish"]
    out = []
    for c in mine:
        if (c["kind"] != "Cavalry" or c.get("mount") not in (None, "mounted") or c["morale"] < cfg["ride_min_morale"] or c["fatigue"] < cfg["ride_min_stamina"]
                or c["hp"] < cfg["ride_min_strength"] * c["maxHp"] or str(c.get("status") or "") not in ("",)):
            continue
        best = None
        for t in targets:
            d = _d(c, t)
            if d > float(cfg["ride_max_distance"]) or t["hp"] > float(cfg["ride_max_ratio"]) * c["hp"]:
                continue
            if any(_d(t, e) < float(cfg["ride_isolation"]) for e in steady_inf) or any(_d(t, g) < 400 for g in guns):
                continue
            if any(_seg_dist(e, c, t) < float(cfg["ride_path_clear"]) for e in steady_inf):
                continue
            if TERRAIN is not None and hasattr(TERRAIN, "nearest_hiding_place"):
                if TERRAIN.nearest_hiding_place(t["x"], t["z"], float(cfg["ride_woods_clear"])):
                    continue                           # woods next to it may hide its support; slow ground
                if TERRAIN.path_profile(c["x"], c["z"], t["x"], t["z"], "Cavalry")[2] > float(cfg["ride_max_slow_share"]):
                    continue
            key = (t["morale"] + d / 4000.0)       # shaken and near first
            if best is None or key < best[0]:
                best = (key, t, d)
        if best:
            out.append((c, best[1], best[2]))
    return out


def ride_down_lines(state, cfg=None):
    lines = []
    for c, t, d in ride_down_targets(state, cfg):
        lines.append(f"- {c['name']} (#{c['id']}) can ride down {t['name']} (#{t['id']}, {t['hp']:.0f} men, morale "
                     f"{t['morale']:.2f}) at {d:.0f}: isolated, clear ride. Order a charge from here; the cavalry closes "
                     "the distance by itself and the target's morale drops as it comes. Afterwards, go for the next "
                     "isolated target or return to the reserve.")
    return (["RIDE-DOWN OPPORTUNITIES (see READING THE STATE):"] + lines) if lines else []


def ride_down_orders(state, orders, cfg=None, last_cmds=None, stats=None):
    """Charge orders for fresh cavalry the model left idle, at an isolated skirmish target."""
    cfg = {**DEFAULT_CAVALRY, **(cfg or {})}
    if not cfg["ride_auto"]:
        return []
    ordered = {o["id"] for o in orders if o["cmd"] not in ("ammo", "supply", "limber")}
    out, taken = [], set()
    for c, t, d in ride_down_targets(state, cfg):
        if c["id"] in ordered or t["id"] in taken:
            continue
        last = (last_cmds or {}).get(c["id"])
        if last and last.get("cmd") == "charge" and last.get("target") == t["id"]:
            continue                                   # already on its way
        now = float(state.get("time", 0.0))
        recent = [x for x in _AUTO_RIDES.get(c["id"], []) if now - x < float(cfg["ride_auto_window_s"])]
        if len(recent) >= int(cfg["ride_auto_max"]):
            continue                                   # do not wear the cavalry out with charge after charge
        _AUTO_RIDES[c["id"]] = recent + [now]
        out.append({"cmd": "charge", "id": c["id"], "target": t["id"], "auto": True})
        taken.add(t["id"])
        if stats is not None:
            key = "auto cavalry charges on isolated skirmishers"
            stats[key] = stats.get(key, 0) + 1
    return out


# WIP18 (Iuka 2026-11-17): four cavalry regiments stayed in "reserve" all battle while the player's guns stood
# behind his line with no infantry next to them. Raid targets: enemy batteries, supply wagons and generals with no
# steady enemy infantry near, reachable by a ride that keeps away from his infantry.
DEFAULT_RAID = {
    "raid": True,
    "raid_kinds": ["Artillery", "Supply", "General"],
    "raid_max_distance": 2200.0,   # farthest target
    "raid_isolation": 250.0,       # no steady enemy infantry or dismounted cavalry within this of the target
    "raid_path_clear": 300.0,      # the ride passes at least this far from steady enemy infantry
    "raid_min_morale": 0.7,
    "raid_min_stamina": 0.6,
    "raid_min_strength": 0.6,
    "raid_auto": True,             # llm_plus: fresh cavalry the model leaves without an order rides on its own
    "raid_auto_max": 1,            # automatic raids per cavalry regiment...
    "raid_auto_window_s": 600,     # ...within this many seconds
    "raid_turn_offsets": [500.0, 800.0, 1100.0],   # turning points tried this far beside the target
    "raid_ride_repeat_s": 240,     # a ride round the line is not ordered again within this time
    # WIP24 (Supply raid 2026-11-23, Marc: Stuart's cavalry split its charge over several units, so he could turn
    # his fire on one regiment after the other). Seven regiments arrived at 74 min: the raids sent them one per
    # turn at Tidball or Martin (74.3 Rosser, 75.2 W.Lee 2nd, 76.2 W.Lee 1st and Munford 2nd, 77.1 Beale and
    # Munford 1st, 78.1 F.Lee), each alone, while the recon took four others away to the map's ends.
    "raid_mass": True,             # raids go in together: one target per turn, every regiment that can reach it
    "raid_mass_min": 2,            # a group needs this many regiments (a lone regiment raids alone, as before)
    "raid_sync_spread": 350.0,     # members farther than the nearest + this first close up to a staging line
    "raid_sync_timeout_s": 120.0,  # ...then the group charges anyway
    "raid_stage_min": 500.0,       # the staging line is at least this far from the target
    "model_keep_s": 240.0,         # cavalry the model ordered within this time is not "left idle"
    "raid_screen_men": 300.0,      # a steady skirmish-kind unit this big guards a raid target like infantry
}


def _short(a, b, cut):
    """Point on the way from a to b, `cut` short of b (the last stretch is judged by the target's isolation)."""
    dx, dz = b["x"] - a["x"], b["z"] - a["z"]
    n = math.hypot(dx, dz)
    if n <= cut:
        return {"x": a["x"], "z": a["z"]}
    return {"x": b["x"] - dx / n * cut, "z": b["z"] - dz / n * cut}


def _clear(a, b, steady, cfg):
    end = _short(a, b, float(cfg["raid_isolation"]))
    if any(_seg_dist(e, a, end) < float(cfg["raid_path_clear"]) for e in steady):
        return False
    if TERRAIN is not None and hasattr(TERRAIN, "path_profile"):
        if TERRAIN.path_profile(a["x"], a["z"], b["x"], b["z"], "Cavalry")[2] > float(cfg["ride_max_slow_share"]):
            return False
        if hasattr(TERRAIN, "passable"):
            n = max(2, int(math.hypot(b["x"] - a["x"], b["z"] - a["z"]) // 60))
            if not all(TERRAIN.passable(a["x"] + (b["x"] - a["x"]) * i / n, a["z"] + (b["z"] - a["z"]) * i / n)
                       for i in range(1, n)):
                return False
    return True


def raid_targets(state, cfg=None):
    """[(cavalry, target, distance, via)] the best raid target per fresh mounted cavalry regiment. via is None for
    a straight ride, else the (x, z) of a turning point round the end of the enemy line (ride there first)."""
    cfg = {**DEFAULT_CAVALRY, **DEFAULT_RAID, **(cfg or {})}
    if not cfg["raid"]:
        return []
    mine, foes = _split(state)
    # WIP24: dismounted cavalry brigades come in the state as "Skirmish" (500-770 men at the Supply raid): a big
    # skirmish-kind unit guards a battery like infantry (Tidball stood behind them and drew seven lone charges)
    steady = [e for e in foes if str(e.get("status") or "") == "" and (
        e["kind"] == "Infantry" or (e["kind"] == "Cavalry" and e.get("mount") in ("dismounted", "dismounting"))
        or (e["kind"] == "Skirmish" and float(e.get("hp", 0)) >= float(cfg["raid_screen_men"])
            and float(e.get("morale", 0)) >= 0.6))]
    enemy_cav = [e for e in foes if e["kind"] == "Cavalry" and e.get("mount") in (None, "mounted")]
    targets = [e for e in foes if e["kind"] in cfg["raid_kinds"]]
    out = []
    for c in mine:
        if (c["kind"] != "Cavalry" or c.get("mount") not in (None, "mounted") or c["morale"] < cfg["raid_min_morale"]
                or c["fatigue"] < cfg["raid_min_stamina"] or c["hp"] < cfg["raid_min_strength"] * c["maxHp"]
                or str(c.get("status") or "") != ""):
            continue
        best = None
        for t in targets:
            d = _d(c, t)
            if d > float(cfg["raid_max_distance"]):
                continue
            if any(_d(t, e) < float(cfg["raid_isolation"]) for e in steady):
                continue
            if any(_d(t, e) < 500 and e["hp"] > 0.8 * c["hp"] for e in enemy_cav):
                continue                               # his cavalry guards it
            via = None
            if not _clear(c, t, steady, cfg):
                # round the end of his line: a turning point beside the target, either side
                dx, dz = (t["x"] - c["x"]) / max(d, 1.0), (t["z"] - c["z"]) / max(d, 1.0)
                opts = []
                for side in (-1, 1):
                    for off in cfg["raid_turn_offsets"]:
                        w = {"x": t["x"] - dx * 300 + side * -dz * off, "z": t["z"] - dz * 300 + side * dx * off}
                        if TERRAIN is not None and hasattr(TERRAIN, "inside") and not TERRAIN.inside(w["x"], w["z"]):
                            continue
                        if any(_d(w, e) < float(cfg["raid_path_clear"]) + 100 for e in steady):
                            continue
                        if _clear(c, w, steady, {**cfg, "raid_isolation": 0.0}) and _clear(w, t, steady, cfg):
                            opts.append((_d(c, w) + _d(w, t), w))
                            break
                if not opts:
                    continue
                length, w = min(opts, key=lambda r: r[0])
                if length > float(cfg["raid_max_distance"]) * 1.4:
                    continue
                via, d = (round(w["x"]), round(w["z"])), length
            prio = {"Artillery": 0, "Supply": 1, "General": 2}.get(t["kind"], 3)
            key = (prio, d)
            if best is None or key < best[0]:
                best = (key, t, d, via)
        if best:
            out.append((c, best[1], best[2], best[3]))
    return out


def raid_lines(state, cfg=None):
    rows = raid_targets(state, cfg)
    if not rows:
        return []
    iso = ({**DEFAULT_RAID, **(cfg or {})})["raid_isolation"]
    lines = [f"RAID TARGETS (enemy guns, wagons or generals with no steady infantry within {iso:.0f} and a ride clear "
             "of his infantry; a charge on a battery or a wagon takes it out of the fight, and the threat alone pulls "
             "his reserves back):"]
    for c, t, d, via in rows:
        how = (f"ride round to {via[0]},{via[1]} first, then charge it" if via else "order a charge on it")
        lines.append(f"- {c['name']} (#{c['id']}) -> {t['kind'].lower()} {t['name']} (#{t['id']}, {t['hp']:.0f} men), "
                     f"a ride of {d:.0f}: {how}; afterwards come back behind your line")
    return lines


def raid_orders(state, orders, mem, cfg=None, stats=None, busy=()):
    """WIP18 llm_plus: fresh cavalry the model left without an order rides at its raid target: straight to the
    charge, or first to the turning point round his line. Charges are limited to raid_auto_max per window.
    WIP24: the raids are massed. Each turn one target is chosen, the one most idle regiments can reach (guns first,
    then the nearest); when raid_mass_min or more can, they go together: the far ones first close up to a staging
    line (the nearest one's distance + raid_sync_spread, at least raid_stage_min), the others wait, and all charge
    in the same turn once they are within the spread (or after raid_sync_timeout_s). No other target is raided
    while a group forms. `busy`: units ordered by the model within model_keep_s, or driven by another module."""
    cfg = {**DEFAULT_CAVALRY, **DEFAULT_RAID, **(cfg or {})}
    if not (cfg["raid"] and cfg["raid_auto"]):
        return []
    ordered = {o["id"] for o in orders if o["cmd"] not in ("ammo", "supply", "limber")} | set(busy)
    now = float(state.get("time", 0.0))
    out, taken = [], set()

    def bump(key):
        if stats is not None:
            stats[key] = stats.get(key, 0) + 1

    def can_charge(c):
        rec = mem.setdefault(c["id"], {"charges": [], "ride": -1e9})
        rec["charges"] = [x for x in rec["charges"] if now - x < float(cfg["raid_auto_window_s"])]
        return len(rec["charges"]) < int(cfg["raid_auto_max"])

    rows = [r for r in raid_targets(state, cfg) if r[0]["id"] not in ordered and can_charge(r[0])]
    if cfg.get("raid_mass", True):
        grp = mem.get("_group")
        by_c = {r[0]["id"]: r for r in rows}
        if grp is not None:
            members = [by_c[i] for i in grp["members"] if i in by_c and by_c[i][1]["id"] == grp["target"]
                       and by_c[i][3] is None]
            if len(members) < int(cfg["raid_mass_min"]):
                mem.pop("_group", None)
                grp = None
            else:
                grp["members"] = [m[0]["id"] for m in members]
        if grp is None:
            counts = {}
            for c, t, d, via in rows:
                if via is None:
                    counts.setdefault(t["id"], []).append((c, t, d, via))
            if counts:
                prio = {"Artillery": 0, "Supply": 1, "General": 2}
                tid, members = min(counts.items(), key=lambda kv: (-len(kv[1]), prio.get(kv[1][0][1]["kind"], 3),
                                                                   min(m[2] for m in kv[1])))
                if len(members) >= int(cfg["raid_mass_min"]):
                    grp = {"target": tid, "members": [m[0]["id"] for m in members], "since": now}
                    mem["_group"] = grp
                    bump("cavalry raid groups formed (several regiments on one target)")
        if grp is not None:
            members = [by_c[i] for i in grp["members"]]
            near = min(m[2] for m in members)
            stage = max(near + float(cfg["raid_sync_spread"]), float(cfg["raid_stage_min"]))
            late = [m for m in members if m[2] > stage + 100.0]
            if late and now - grp["since"] < float(cfg["raid_sync_timeout_s"]):
                for c, t, d, via in late:
                    k = (d - stage) / max(d, 1.0)
                    out.append({"cmd": "move", "id": c["id"], "x": round(c["x"] + (t["x"] - c["x"]) * k, 1),
                                "z": round(c["z"] + (t["z"] - c["z"]) * k, 1), "auto": True, "raid_group": t["id"]})
                for c, t, d, via in members:
                    if c not in [m[0] for m in late]:
                        out.append({"cmd": "hold", "id": c["id"], "auto": True, "raid_group": t["id"]})
                bump("cavalry raid groups closing up before the charge")
                return out
            for c, t, d, via in members:
                mem[c["id"]]["charges"].append(now)
                out.append({"cmd": "charge", "id": c["id"], "target": t["id"], "auto": True, "raid_group": t["id"]})
                bump("cavalry raids on enemy guns, wagons or generals (left idle by the model)")
            mem.pop("_group", None)
            print(f"  Raid: {len(members)} cavalry regiments charge {members[0][1]['name']} (#{grp['target']}) "
                  "together: " + ", ".join(f"{m[0]['name']} (#{m[0]['id']}, {m[2]:.0f} away)" for m in members))
            return out
    for c, t, d, via in rows:
        if t["id"] in taken:
            continue
        rec = mem[c["id"]]
        if via is not None:
            if now - rec["ride"] < float(cfg["raid_ride_repeat_s"]):
                continue                               # already riding round
            rec["ride"] = now
            out.append({"cmd": "move", "id": c["id"], "x": float(via[0]), "z": float(via[1]), "auto": True})
            key = "cavalry rides round the enemy line towards a raid target (left idle by the model)"
        else:
            rec["charges"].append(now)
            out.append({"cmd": "charge", "id": c["id"], "target": t["id"], "auto": True})
            key = "cavalry raids on enemy guns, wagons or generals (left idle by the model)"
        taken.add(t["id"])
        bump(key)
        if cfg.get("raid_mass", True):
            break                                      # WIP24: one lone raid per turn, never a spray of them
    return out


# WIP24 (Supply raid 2026-11-23): at 79 min the model sent Munford 1st, Munford 2nd and Beale (with 6th SC) at
# Doster and W.Lee 2nd, Rosser and F.Lee at Wyndham in the same turn. Marc: the charge should have been made on one
# part of the front; split, it let him turn his fire on one regiment after the other.
DEFAULT_MASS = {
    "charge_mass": True,
    "mass_radius": 600.0,       # charges on targets farther apart than this are on different parts of the front
    "mass_reach": 1500.0,       # a regiment is moved to the main target only if it is within this of it
}


def mass_cavalry_charges(state, orders, cfg=None, stats=None):
    """WIP24: the model's cavalry charges of one turn go to one part of the front. The main target is the one most
    of the turn's chargers (infantry included) go at, then the shakiest; a cavalry charge at a target farther than
    mass_radius from it is turned on the main target when that is within mass_reach of the regiment. Returns the
    orders."""
    cfg = {**DEFAULT_MASS, **(cfg or {})}
    if not cfg["charge_mass"]:
        return orders
    me = state.get("playerSide")
    units = {u["id"]: u for u in state.get("units") or []}
    charges = [o for o in orders if o.get("cmd") == "charge" and not o.get("auto")
               and o.get("id") in units and o.get("target") in units and units[o["id"]].get("side") != me]
    cav = [o for o in charges if units[o["id"]].get("kind") == "Cavalry"]
    targets = {o["target"] for o in charges}
    if len(cav) < 2 or len(targets) < 2:
        return orders
    by_t = {}
    for o in charges:
        by_t.setdefault(o["target"], []).append(o)
    main = min(by_t, key=lambda t: (-len(by_t[t]), float(units[t].get("morale", 1.0)),
                                    sum(_d(units[o["id"]], units[t]) for o in by_t[t]) / len(by_t[t])))
    mt = units[main]
    out, moved = [], []
    for o in orders:
        if (o in cav and o["target"] != main and _d(units[o["target"]], mt) > float(cfg["mass_radius"])
                and _d(units[o["id"]], mt) <= float(cfg["mass_reach"])
                and str(units[main].get("status") or "") not in DEAD):
            o = dict(o, target=main, massed=True)
            moved.append(units[o["id"]]["name"])
        out.append(o)
    if moved:
        print(f"  Charge massed: {', '.join(moved)} turned on {mt['name']} (#{main}) with the main charge")
        if stats is not None:
            k = "cavalry charges turned on the main charge's target (one part of the front)"
            stats[k] = stats.get(k, 0) + len(moved)
    return out
