"""WIP22 (Stones River 2026-11-22, Marc): the general's temperament decides between the objective and the losses.

On the second day the model was "quickly confused between the order to take the objective and its numerical
inferiority and losses": the assault column was launched at 0, 7, 14, 50 and 61 min, cancelled at 30, refused at
34, 45, 78 and 87 min (assessment). The prompt gave it a duty (take the objective), a balance (outnumbered) and a
trend (losing) with nothing to say which wins. Marc: a bold, reckless general ignores the losses to try for the
objective; a careful one preserves his army.

doctrine.aggressiveness: 0 (careful) .. 1 (reckless), "random" (a new general for every battle, drawn in
`random_range` and printed at the start), or null (balanced, 0.5). apply_doctrine() already sets the server's
thresholds from it; this module writes the COMMANDER'S TEMPERAMENT line every turn, which settles the conflict for
the model, and keeps a loss budget: the share of the army the general accepts to lose
(`budget` at 0, 0.5 and 1, interpolated). Once it is spent, a careful or balanced general launches no new assault
column (the server refuses it) and the line says to keep what remains; a reckless one goes on.
"""
import random

DEFAULT_TEMPERAMENT = {
    "enabled": True,
    "random_range": [0.2, 0.9],
    "budget": [0.2, 0.33, 0.5],     # share of the army's men accepted lost at aggressiveness 0, 0.5 and 1
    "reckless_from": 0.7,           # at or above: the budget does not stop new assaults
    "careful_under": 0.4,
    # WIP28 (Second Winchester 2026-12-04, Marc: "in an attack scenario like this one, the mod should favour an
    # aggressive AI general, and a careful one in defence scenarios"). The random draw gave a careful general (0.26,
    # budget 27 %) the attack on Winchester: it refused assaults for three hours and stopped at 29 % lost, just as its
    # only assault was contesting the town. With doctrine.aggressiveness "random" (or "scenario") the general is now
    # drawn at the start of each battle in the range of the AI's role: attack (it holds no objective), defence (it
    # holds them all) or mixed. "scenario" takes the middle of the range instead of a draw.
    "by_role": True,
    "role_ranges": {"attack": [0.65, 0.9], "defence": [0.2, 0.45], "mixed": [0.35, 0.75]},
}


def scenario_role(state):
    """WIP28: 'attack' when the AI holds none of the objectives, 'defence' when it holds them all, else 'mixed'.
    WIP31 (Pickett's Charge 2026-12-05: the AI held South Seminary Ridge, 1 of 4 objectives, and got a balanced
    general for a battle it had to win by attacking): by victory points, the side that holds less than half of them
    attacks, the side that holds more than half defends; an even split is 'mixed'."""
    player = (state or {}).get("playerSide")
    objs = [o for o in (state or {}).get("objectives") or [] if isinstance(o, dict)]
    if not objs or player is None:
        return "mixed"
    ours = [o for o in objs if o.get("side") in ("North", "South") and o.get("side") != player]
    if not ours:
        return "attack"
    if len(ours) == len(objs):
        return "defence"

    def vp(o):
        try:
            return float(o.get("victoryPoints") or 1.0)
        except (TypeError, ValueError):
            return 1.0
    total = sum(vp(o) for o in objs)
    mine = sum(vp(o) for o in ours)
    if mine < total / 2.0:
        return "attack"
    if mine > total / 2.0:
        return "defence"
    return "mixed"


def role_aggressiveness(role, mode, cfg=None, rng=None):
    """WIP28: the aggressiveness for this role: a draw in its range ("random") or its middle ("scenario")."""
    cfg = {**DEFAULT_TEMPERAMENT, **(cfg or {})}
    lo, hi = ((cfg.get("role_ranges") or {}).get(role) or cfg["random_range"])[:2]
    if mode == "scenario":
        return round((float(lo) + float(hi)) / 2.0, 2)
    return round((rng or random).uniform(float(lo), float(hi)), 2)


def draw(cfg=None, rng=None):
    cfg = {**DEFAULT_TEMPERAMENT, **(cfg or {})}
    lo, hi = (cfg["random_range"] or [0.2, 0.9])[:2]
    return round((rng or random).uniform(float(lo), float(hi)), 2)


def current(config):
    """The aggressiveness in force (0.5 when none is set)."""
    d = config.get("doctrine") or {}
    a = d.get("current", d.get("aggressiveness"))
    try:
        return max(0.0, min(1.0, float(a)))
    except (TypeError, ValueError):
        return 0.5


def label(a):
    if a >= 0.85:
        return "reckless"
    if a >= 0.7:
        return "bold"
    if a >= 0.4:
        return "balanced"
    if a >= 0.2:
        return "careful"
    return "very careful"


def budget(a, cfg=None):
    cfg = {**DEFAULT_TEMPERAMENT, **(cfg or {})}
    b0, b5, b1 = [float(v) for v in cfg["budget"]]
    return b0 + (b5 - b0) * (a / 0.5) if a <= 0.5 else b5 + (b1 - b5) * ((a - 0.5) / 0.5)


def spent(a, lost_share, cfg=None, lost_anyway=False):
    """True when the loss budget is spent and this general stops launching assaults.
    WIP27 (Salem Church): not while the battle is lost anyway (the player's victory is met now), except for a
    careful general, who keeps his army for the campaign."""
    cfg = {**DEFAULT_TEMPERAMENT, **(cfg or {})}
    if lost_anyway and a >= float(cfg["careful_under"]):
        return False
    return a < float(cfg["reckless_from"]) and lost_share >= budget(a, cfg)


def temperament_lines(a, lost_share, cfg=None, lost_anyway=False):
    cfg = {**DEFAULT_TEMPERAMENT, **(cfg or {})}
    if not cfg["enabled"]:
        return []
    b = budget(a, cfg)
    name = label(a)
    head = (f"COMMANDER'S TEMPERAMENT: {name} general (aggressiveness {a:.2f}); losses so far {lost_share * 100:.0f} % "
            f"of the army, budget {b * 100:.0f} %. ")
    if a >= float(cfg["reckless_from"]):
        body = ("The objective comes first. When the plan says take it and the balance says outnumbered, you attack: "
                "concentrate, send the assault column, relaunch it with fresh brigades after a failure; losses do not "
                "stop you while brigades can still charge. Stop-loss pauses are for regrouping, not for giving up. "
                "Do not throw away the last fresh reserve: it goes in with the final assault.")
        if lost_share >= b:
            body += f" The budget is spent ({lost_share * 100:.0f} %): you go on anyway, this is the moment to decide it."
    elif a < float(cfg["careful_under"]):
        body = ("The army comes first: a draw or a defeat that keeps it is better than a victory that destroys it (the "
                "campaign goes on). Attack only with a clear local superiority (CONCENTRATE, LOCAL ADVANTAGE, 1.5 to 1 "
                "or more where you strike) and after the guns have shaken the defenders; cancel an assault that costs "
                "more than twice the enemy's losses, and never relaunch on the same objective from the same side "
                "without new forces. Hold good ground otherwise.")
    else:
        body = ("Take the objective when the odds where you strike are at least even (CONCENTRATE, LOCAL ADVANTAGE, the "
                "grand battery firing first); one decisive, prepared assault, not five small ones. Cancel it when it "
                "costs more than three times the enemy's losses over ten minutes, and do not relaunch on the same side "
                "within twenty minutes unless the defence there has weakened.")
    if lost_anyway and a >= float(cfg["careful_under"]) and lost_share >= b and a < float(cfg["reckless_from"]):
        body += (f" The budget is spent ({lost_share * 100:.0f} %) BUT the battle is lost as it stands: the budget "
                 "stops nothing now. One assault with everything fit that can still reach the objective, kept going "
                 "while it trades at least one for one; call it off only when it cannot arrive in time.")
    elif spent(a, lost_share, cfg):
        body += (f" LOSS BUDGET SPENT ({lost_share * 100:.0f} % lost): no new assault (the server refuses a new "
                 "assault column); keep what remains on good ground, pull the broken brigades out, take only what is "
                 "offered (an empty objective, a shaken unit). An assault already in contact that is winning (its "
                 "enemy falling back, the exchange at least one for one) is not a new assault: keep it going and "
                 "follow the enemy onto the objective.")
    return [head + body]
