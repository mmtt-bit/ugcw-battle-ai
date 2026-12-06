"""Force balance and objective ownership, turned into prompt lines for the AI commander.

The AI is told, for the whole army and for each objective, whether it outnumbers the enemy or
not, and what that means: attack when stronger, defend when weaker (thresholds in config.json,
"posture"). Only the enemy units the AI currently sees are counted (fog of war), so the enemy
figure is a lower bound.
"""
import math

from ratio import ratio_of, ratio_text

# Share of the men that counts, per unit kind (artillery gunners are few and do not hold ground).
WEIGHT = {"Infantry": 1.0, "Cavalry": 1.0, "Skirmish": 0.5}
DEAD = ("routing", "shattered", "captured")

DEFAULT_POSTURE = {
    "enabled": True,
    "attack_ratio": 1.25,   # your strength / enemy strength at or above this: attack
    "defend_ratio": 0.80,   # at or below this: defend
    "local_radius": 800,    # units around an objective counted as "there"
    "occupy_distance": 1000.0,  # WIP27: the infantry's centre this far from the objective it must hold: OCCUPY
}


def far_objective(objectives, mine, ai_side, distance):
    """WIP27 (Salem Church 2026-12-04): the objective we hold that the battle turns on (the only one, or the one
    worth the most), when our infantry's centre stands more than `distance` from it; else None. At 2 min the army
    stood 2,000+ west of the church and the posture said "HOLD: stay in your positions", the objective "one steady
    brigade"."""
    held = [o for o in objectives or [] if o.get("side") == ai_side]
    foot = [u for u in mine if u["kind"] == "Infantry" and not u.get("offmap")]
    if not held or not foot:
        return None
    key = max(held, key=lambda o: o.get("victoryPoints") or 0)
    if len(held) > 1 and (key.get("victoryPoints") or 0) < 0.5 * sum(o.get("victoryPoints") or 0 for o in held):
        return None          # several objectives of similar weight: no single one to march the army to
    cx = sum(u["x"] for u in foot) / len(foot)
    cz = sum(u["z"] for u in foot) / len(foot)
    d = math.hypot(cx - key["x"], cz - key["z"])
    return (key, d) if d > distance else None


def strength(units):
    """Fighting strength: men weighted by kind and by morale (a shaken unit counts for less).

    0.1.4 WIP9: units still off the field (u["offmap"], reinforcements walking in) do not count. On 2026-11-12
    14:48 eight brigades and batteries stuck at the map edge kept the force ratio between 1.0 and 1.6 for the
    whole battle: the plan never switched to DEFEND and the withdrawal never started, while the army on the
    field was outnumbered and losing five men for one."""
    total = 0.0
    for u in units:
        w = WEIGHT.get(u["kind"])
        if w is None or str(u.get("status") or "") in DEAD or u.get("offmap"):
            continue
        total += float(u["hp"]) * w * (0.5 + 0.5 * float(u.get("morale", 1.0)))
    return total


def _ratio(a, b):
    if b <= 0:
        return math.inf if a > 0 else 1.0
    return a / b


def _fmt_ratio(r):
    # WIP21: one format for every ratio of the prompt (ratio.py)
    return ratio_of(r)


def owner(obj, ai_side, player_side):
    side = str(obj.get("side", ""))
    if side == ai_side:
        return "OURS"
    if side == player_side:
        return "ENEMY"
    return "UNHELD"


POCKET_CFG = None   # WIP20: config.json "pocket" block, set by the planner at every turn


def _reach(o, state, mine):
    """WIP20: (ok, nearest, minutes left) from pocket.reachable; always ok without a state."""
    if state is None:
        return True, None, None
    from pocket import reachable     # local import: pocket imports prompting and supply
    return reachable(o, state, POCKET_CFG, units=mine)


def objective_score(objectives, mine, foes, ai_side, player, cfg, state=None):
    """Who holds more objectives and victory points, and the best enemy objective to retake.
    WIP20: with the state, only an objective a fit brigade can reach in the time left is a retake target."""
    if not objectives:
        return [], None
    radius = float(cfg["local_radius"])
    own = [o for o in objectives if owner(o, ai_side, player) == "OURS"]
    enemy = [o for o in objectives if owner(o, ai_side, player) == "ENEMY"]
    free = [o for o in objectives if owner(o, ai_side, player) == "UNHELD"]
    vp = lambda lst: sum(o.get("victoryPoints") or 0 for o in lst)
    mine_vp, foe_vp = vp(own), vp(enemy)
    if mine_vp > foe_vp or (mine_vp == foe_vp and len(own) > len(enemy)):
        verdict = "WINNING"
    elif mine_vp < foe_vp or len(own) < len(enemy):
        verdict = "LOSING"
    else:
        verdict = "TIED"
    text = (f"OBJECTIVE SCORE: {verdict}. You hold {len(own)} of {len(objectives)} objectives "
            f"({mine_vp} VP), the enemy holds {len(enemy)} ({foe_vp} VP), {len(free)} unheld.")
    retake = None
    if verdict != "WINNING":
        best = None
        for o in enemy + free:
            if not _reach(o, state, mine)[0]:
                continue
            lm = strength([u for u in mine if math.hypot(u["x"] - o["x"], u["z"] - o["z"]) <= radius * 2])
            lf = strength([u for u in foes if math.hypot(u["x"] - o["x"], u["z"] - o["z"]) <= radius])
            key = (_ratio(lm, lf) if lm > 0 else 0.0, o.get("victoryPoints") or 0)
            if best is None or key > best[0]:
                best = (key, o)
        if best:
            o = best[1]
            retake = o
            text += (f" RETAKE TARGET: {o.get('name', '?')} at {o['x']:.0f},{o['z']:.0f} "
                     f"(best local odds among the objectives you do not hold).")
    return [text], retake


def garrison_advice(ratio, mode, needed, remote, covered):
    """What to leave on an objective we hold and nobody threatens. A garrison is there against a raid round the
    front (cavalry, skirmishers); it must not bleed the main effort, so it depends on the force ratio and on the
    plan: a picket when attacking or when badly outnumbered, a brigade only for a far objective the result
    depends on."""
    if covered or not remote:
        return "HOLD: the line covers it" if covered else "HOLD: a picket is enough (cavalry or skirmishers)"
    if mode == "ATTACK":
        return "HOLD: far from the army, a picket only (cavalry or skirmishers); the brigades go to the attack"
    if ratio < 0.5:
        return ("HOLD: far from the army, a picket only (cavalry or skirmishers): too weak to detach a brigade"
                + ("; if it is raided, retake it with cavalry" if needed else ""))
    if needed:
        return "HOLD: far from the army and the result depends on it: one steady brigade (a battery if one is free)"
    return "HOLD: far from the army, a picket (cavalry or skirmishers)"


def situation_lines(state, objectives, stale=False, cfg=None, posture_override=None, plan_targets=None,
                    capture=None, plan=None):
    """Prompt lines: force balance with a posture, then one line per objective with advice.
    `capture` (discipline.capture_status): who stands in or just outside the capture range of an undefended
    objective; `plan`: the strategic plan (its mode and the objectives the result depends on)."""
    cfg = {**DEFAULT_POSTURE, **(cfg or {})}
    if not cfg["enabled"]:
        return []
    player = state["playerSide"]
    mine = [u for u in state["units"] if u["side"] != player]
    foes = [u for u in state["units"] if u["side"] == player]
    if not mine:
        return []
    ai_side = mine[0]["side"]
    mine_s, foes_s = strength(mine), strength(foes)
    ratio = _ratio(mine_s, foes_s)
    if ratio >= cfg["attack_ratio"]:
        posture = ("ATTACK: you outnumber the enemy. Advance, take enemy and unheld objectives, "
                   "and charge shaken units.")
    elif ratio <= cfg["defend_ratio"]:
        posture = ("DEFEND: you are outnumbered. Hold the objectives you own, fight from good "
                   "terrain with a continuous line, let the enemy come to you, and charge only "
                   "when it is in charge range and shaken. Do not attack objectives held by a stronger force.")
    else:
        posture = ("BALANCED: strengths are close. Secure unheld objectives you can reach first, "
                   "keep the line and look for a weak enemy unit or flank to win local superiority.")
    # WIP18 (Iuka 2026-11-17): no enemy seen yet is not "you outnumber the enemy": the defender pulled its
    # brigades out of their works at minute 0 to "advance"
    held_all = bool(objectives) and all(o.get("side") == ai_side for o in objectives)
    occupy = far_objective(objectives, mine, ai_side, float(cfg["occupy_distance"])) if foes_s <= 0 else None
    if foes_s <= 0 and held_all:
        posture = ("HOLD: no enemy seen yet and you hold every objective. Stay in your positions and field works, "
                   "scout with cavalry and skirmishers, and let the enemy show his strength and direction first.")
    if occupy:
        posture = (f"OCCUPY: no enemy seen yet, and your infantry stands {occupy[1]:,.0f} from {occupy[0].get('name')}, "
                   "the objective the battle turns on. March the whole infantry there now, skirmishers ahead, and "
                   "form on the cover round it (KEY GROUND) before he arrives; a line built after the contact is "
                   "built under fire.")
    # WIP18 (Perryville 2026-11-17): the player wins by holding an objective you do not hold: outnumbered or not,
    # waiting in cover loses the battle (the model defended the woods for 55 minutes and lost)
    from goals import must_take
    lost_if_idle = must_take(state.get("battleGoals"), objectives, ai_side)
    # WIP20 (Fredericksburg 2026-11-21): Telegraph Road, 6 to 7 km from the army 40 minutes before the end, is no
    # reason to ATTACK OR LOSE (four cavalry regiments rode for it, two were shattered on the way)
    out_of_reach = [o for o in lost_if_idle if not _reach(o, state, mine)[0]]
    lost_if_idle = [o for o in lost_if_idle if o not in out_of_reach]
    if lost_if_idle and foes_s > 0:
        names = ", ".join(str(o.get("name")) for o in lost_if_idle)
        posture = (f"ATTACK OR LOSE: the player wins by holding {names}, which you do not hold. Defending cannot "
                   "save the battle whatever the odds: wear the defenders down with guns and fire, turn an open "
                   "flank, then attack with several fresh brigades together. Keep losses low on the rest of the "
                   "line, not by waiting.")
    if posture_override:
        posture = posture_override
    score_lines, retake = objective_score(objectives, mine, foes, ai_side, player, cfg, state)
    target_names = {str(o.get("name")) for o in plan_targets or []}
    if target_names and score_lines:
        # the plan already names the objectives to take: no second, possibly different, "retake target"
        score_lines = [score_lines[0].split(" RETAKE TARGET:")[0]]
    if retake and ratio <= cfg["defend_ratio"] and not posture_override and not lost_if_idle:
        posture += (" BUT you are losing the objective count: defending alone cannot win. "
                    "Also retake the target below with the units you can spare.")
    # with a strategic plan the posture is its AMBITION (written once, in STRATEGIC PLAN)
    lines = score_lines + [f"FORCE BALANCE: your strength {mine_s:.0f} vs visible enemy {foes_s:.0f} "
                           f"({_fmt_ratio(ratio)}; unseen enemy units are not counted)."
                           + ("" if posture_override else f" Posture: {posture}")]
    if not objectives:
        return lines
    radius = float(cfg["local_radius"])
    foot = [u for u in mine if u["kind"] == "Infantry"]
    centre = ((sum(u["x"] for u in foot) / len(foot), sum(u["z"] for u in foot) / len(foot)) if foot else None)
    needed = {str(o.get("name")) for o in ((plan or {}).get("hold") or [])}
    mode = (plan or {}).get("mode")
    lines.append("OBJECTIVES (name | x,z | owner | VP | your nearest unit | strength within "
                 + f"{radius:.0f}" + ": yours vs enemy | advice)"
                 + (" - owners are as at the start of the battle:" if stale else ":"))
    from supply import known_enemies   # WIP20: enemies out of sight count where they were last seen
    remembered = [e for e in known_enemies(foes) if e not in foes]
    for o in objectives:
        ox, oz = o["x"], o["z"]
        near_m = [u for u in mine if math.hypot(u["x"] - ox, u["z"] - oz) <= radius]
        near_f = [u for u in foes if math.hypot(u["x"] - ox, u["z"] - oz) <= radius]
        near_r = [e for e in remembered if math.hypot(e["x"] - ox, e["z"] - oz) <= radius]
        lm, lf = strength(near_m), strength(near_f + near_r)
        lr = _ratio(lm, lf)
        who = owner(o, ai_side, player)
        dists = [math.hypot(u["x"] - ox, u["z"] - oz) for u in mine if u["kind"] != "General"]
        nearest = f"{min(dists):.0f}" if dists else "-"
        if who != "OURS" and str(o.get("name")) in target_names:
            advice = "ASSAULT TARGET (see ASSAULT PLAN)"
        elif who == "OURS":
            if lf > 0 and lr < 1.0:
                advice = "DEFEND: threatened, reinforce it now"
            elif lf > 0:
                advice = "HOLD: enemy nearby, keep a garrison"
            else:
                remote = centre is not None and math.hypot(centre[0] - ox, centre[1] - oz) > 1.5 * radius
                covered = any(u["kind"] == "Infantry" for u in near_m)
                advice = garrison_advice(ratio, mode, str(o.get("name")) in needed or not needed, remote, covered)
                if occupy and occupy[0] is o:
                    advice = "OCCUPY: the whole infantry goes there before the enemy (KEY GROUND)"
        elif not _reach(o, state, mine)[0]:
            ok, near, left = _reach(o, state, mine)
            advice = ("OUT OF REACH: " + (f"nearest fit brigade {near:.0f} away" if near is not None else
                                           "no fit brigade")
                      + (f", {left:.0f} min left" if left is not None else "")
                      + ": do not march across the map for it; hold what you hold and keep losses low")
        else:
            cap = (capture or {}).get(str(o.get("name")))
            if cap and cap[0] == "in":
                advice = (f"CAPTURING: #{cap[1]['id']} stands inside the capture range ({cap[3]:.0f}); keep it "
                          "there until the owner changes (it takes minutes)")
            elif cap:
                advice = (f"TAKE: nobody defends it; a unit must stand within {cap[3]:.0f} of the point "
                          f"(#{cap[1]['id']} is at {cap[2]:.0f}: move it ONTO the point)")
            elif lf == 0 and lm > 0:
                advice = "TAKE: nobody is defending it, move a unit ONTO the point (inside its capture range)"
            elif lr >= cfg["attack_ratio"]:
                advice = "ATTACK: local superiority"
            elif lr <= cfg["defend_ratio"] and lf > 0:
                advice = "AVOID: outnumbered there, reinforce or take another one first"
            elif lm == 0 and lf == 0:
                advice = ("TAKE: send units" if ratio > cfg["defend_ratio"]
                          else "SECURE only if safe: you are outnumbered overall")
            else:
                advice = "CONTEST: bring more units before attacking"
        seen_there = f" (incl. {len(near_r)} enemy unit(s) last seen there)" if near_r else ""
        lines.append(f"- {o.get('name', '?')} | {ox:.0f},{oz:.0f} | {who} | {o.get('victoryPoints', 0)} VP | "
                     f"{nearest} | {lm:.0f} vs {lf:.0f}{seen_there} | {advice}")
    return lines


def stalemate_lines(state, objectives, since, cfg=None):
    """After a long time without any objective changing hands, tell the AI to force the issue.

    since: minutes of battle time since the last change of owner (or since the first contact).
    Only when the AI is not already winning the objective count.
    """
    cfg = {**DEFAULT_POSTURE, **(cfg or {})}
    minutes_limit = float(cfg.get("stalemate_minutes", 20))
    if not objectives or since < minutes_limit:
        return []
    player = state["playerSide"]
    mine = [u for u in state["units"] if u["side"] != player]
    foes = [u for u in state["units"] if u["side"] == player]
    if not mine:
        return []
    ai_side = mine[0]["side"]
    score, retake = objective_score(objectives, mine, foes, ai_side, player, cfg, state)
    if retake is None or not score or "WINNING" in score[0]:
        return []
    ox, oz = retake["x"], retake["z"]
    fresh = [u for u in mine
             if u["kind"] == "Infantry" and str(u.get("status") or "") == ""
             and u["morale"] >= 0.7 and u["hp"] / max(u["maxHp"], 1.0) >= 0.6 and u["fatigue"] >= 0.6]
    fresh.sort(key=lambda u: math.hypot(u["x"] - ox, u["z"] - oz))
    guns = [u for u in mine if u["kind"] == "Artillery" and str(u.get("status") or "") == ""]
    guns.sort(key=lambda u: math.hypot(u["x"] - ox, u["z"] - oz))
    lines = [f"STALEMATE: no objective has changed hands for {since:.0f} minutes and you do not lead the "
             f"objective count. Waiting at long range will lose the battle. Launch an assault on "
             f"{retake.get('name', '?')} at {ox:.0f},{oz:.0f} now: pin the enemy with fire, then attack "
             "with several fresh brigades together, one on a flank if you can."]
    if fresh:
        lines.append("  Fresh brigades for the assault (nearest first): " + ", ".join(
            f"{u['name']} (#{u['id']}, {u['hp']:.0f} men, morale {u['morale']:.2f})" for u in fresh[:4]))
    if guns:
        lines.append("  Batteries to support it: " + ", ".join(f"{u['name']} (#{u['id']})" for u in guns[:3]))
    return lines


def strength_q(units, star_weight=0.1):
    """WIP20: strength() with each star counting star_weight more (an assumption, see prompting.STAR_WEIGHT)."""
    return sum(strength([u]) * (1.0 + star_weight * float(u.get("stars", 0) or 0)) for u in units)


def local_advantage_lines(state, objectives, cfg=None):
    """WIP20 (Fredericksburg 2026-11-21, second session): outnumbered overall (0.44 to 0.63), the model answered
    "outnumbered, so I hold" at every turn, also at Prospect Hill where it had 22 to 25 brigades (19,000 to 22,000
    men, 1.4 stars) against about 16,000 (0.4 star). The posture stays global; this line names the sectors where
    the AI is locally stronger, quality counted, so it can take the initiative there."""
    cfg = {**DEFAULT_POSTURE, **(cfg or {})}
    if not cfg["enabled"] or not objectives:
        return []
    from supply import known_enemies
    player = state["playerSide"]
    mine = [u for u in state["units"] if u["side"] != player]
    foes = [u for u in state["units"] if u["side"] == player]
    ratio = _ratio(strength(mine), strength(foes))
    if ratio > cfg["defend_ratio"]:
        return []        # not outnumbered overall: the posture already allows attacks
    radius = float(cfg.get("sector_radius", 1500.0))
    need = float(cfg.get("sector_ratio", 1.3))
    sw = float(cfg.get("star_weight", 0.1))
    enemies = known_enemies(foes)
    lines = []
    for o in objectives:
        lm = [u for u in mine if math.hypot(u["x"] - o["x"], u["z"] - o["z"]) <= radius]
        lf = [e for e in enemies if math.hypot(e["x"] - o["x"], e["z"] - o["z"]) <= radius]
        a, b = strength_q(lm, sw), strength_q(lf, sw)
        if b <= 0 or a / b < need:
            continue
        stars = lambda us: (sum(float(u.get("stars", 0) or 0) for u in us if u["kind"] == "Infantry")
                            / max(1, sum(1 for u in us if u["kind"] == "Infantry")))
        lines.append(f"LOCAL ADVANTAGE near {o.get('name')}: {ratio_text(a, b)} within {radius:.0f}, quality counted "
                     f"(your infantry {stars(lm):.1f} stars, his {stars(lf):.1f}). Outnumbered overall, you are the "
                     "stronger here: take the initiative in this sector with fresh brigades (shaken or isolated "
                     "enemy units first, see STRIKE), keep the works held, and come back to cover before his "
                     "reserves arrive.")
    return lines
