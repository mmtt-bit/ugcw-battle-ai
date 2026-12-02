"""WIP21 (Parker's Crossroads 2026-11-22): beat a divided enemy one part at a time.

Measured on battle-20261122-092954.jsonl (second run, defeat: 17,142 men lost against 6,705 seen):
- From 65 to 110 min the player's army stood in two groups 1,000 to 1,500 apart: the garrison of Parker's
  Crossroads (10 to 12 units, strength 6,850 to 8,100, morale 0.70 to 0.89) and his reinforcements coming from the
  north (4 to 6 fresh units, 8,000 to 11,400). The AI had 12,400 fit strength at 70 min.
- The model read the global balance only ("outnumbered 0.6", "2 to 1") and held the woods from 86 min to the end.
  With a screen of about 30 % in cover facing the reinforcements, the rest gave about 1.3 to 1 on the garrison.

DefeatInDetail.step(state, objectives) -> prompt lines. It groups the enemy (visible and remembered) by chains of
units within `link` of each other. For each group big enough to matter it sets aside a screen of our fit brigades
nearest to every other group (`screen_factor` of that group's strength: a line in cover holds against about 2.5 to
1), counts the fit brigades left within `reach` of the target and their strength against it (quality counted:
stars and morale). The best target at `need` or more is written as a CONCENTRATE line naming both lists of
brigades. The choice is kept while it stays at `keep` or more, so the model does not get a new plan every turn.
"""
import math

from prompting import DEAD_STATUSES, unit_status
from ratio import ratio_text
from supply import known_enemies

DEFAULT_DETAIL = {
    "enabled": True,
    "link": 700.0,             # enemy units within this of each other are one group (chained)
    "min_gap": 1000.0,         # group centres at least this far apart, else one army
    "min_share": 0.2,          # a group must hold this share of the enemy strength to count
    "screen_factor": 0.35,     # screen strength against each other group (holds in cover at 2.5 to 1)
    "screen_reach": 2200.0,    # screen brigades are taken among those this close to the group they face
    "reach": 2200.0,           # attack brigades this close to the target group
    "need": 1.15,              # attack strength / target strength to propose it
    "keep": 1.0,               # a proposed target stays while it is at this or more
    "objective_bonus": 0.1,    # a group that holds an objective is preferred at equal odds
    "stick_bonus": 0.2,        # the target of the last turn is preferred (no flip from one group to the other)
    "objective_radius": 600.0,
    "fit_morale": 0.5,
    "fit_strength": 0.35,      # share of max men
    "fit_ammo": 0.15,
    "star_weight": 0.1,
    "max_listed": 8,
}

WEIGHT = {"Infantry": 1.0, "Cavalry": 1.0, "Skirmish": 0.5, "Artillery": 0.3}


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _xz(u):
    return float(u["x"]), float(u["z"])


def _q(units, sw):
    return sum(float(u.get("hp", 0)) * WEIGHT.get(u.get("kind"), 0.0) * (0.5 + 0.5 * float(u.get("morale", 1.0)))
               * (1.0 + sw * float(u.get("stars", 0) or 0)) for u in units)


def groups(units, link):
    """Chains of units within `link` of each other (single linkage), biggest first."""
    n = len(units)
    parent = list(range(n))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            if _d(_xz(units[i]), _xz(units[j])) <= link:
                parent[root(i)] = root(j)
    out = {}
    for i in range(n):
        out.setdefault(root(i), []).append(units[i])
    return sorted(out.values(), key=lambda g: -sum(float(u.get("hp", 0)) for u in g))


def _centre(g):
    w = sum(float(u.get("hp", 1)) for u in g) or 1.0
    return (sum(float(u["x"]) * float(u.get("hp", 1)) for u in g) / w,
            sum(float(u["z"]) * float(u.get("hp", 1)) for u in g) / w)


def _fit(u, cfg):
    mx = float(u.get("maxHp") or u.get("hp") or 1.0)
    return (u.get("kind") in ("Infantry", "Cavalry") and not u.get("offmap")
            and unit_status(u) not in DEAD_STATUSES + ("melee",)
            and float(u.get("morale", 1.0)) >= float(cfg["fit_morale"])
            and float(u.get("hp", 0)) >= float(cfg["fit_strength"]) * mx
            and (u.get("kind") == "Cavalry" or float(u.get("ammo", 1.0)) >= float(cfg["fit_ammo"])))


def _dir(frm, to):
    a = math.degrees(math.atan2(to[1] - frm[1], to[0] - frm[0])) % 360
    return ["east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"][int((a + 22.5) // 45) % 8]


def plan_detail(state, objectives=None, cfg=None, previous=None):
    """The best target (dict) or None. `previous` = centre of the last proposed target (kept at cfg keep)."""
    cfg = {**DEFAULT_DETAIL, **(cfg or {})}
    if not cfg["enabled"]:
        return None
    player = state["playerSide"]
    mine = [u for u in state["units"] if u["side"] != player]
    foes = [e for e in known_enemies([u for u in state["units"] if u["side"] == player])
            if e.get("kind") in WEIGHT and unit_status(e) not in DEAD_STATUSES]
    if not mine or len(foes) < 3:
        return None
    sw = float(cfg["star_weight"])
    total = _q(foes, sw)
    gs = [g for g in groups(foes, float(cfg["link"])) if _q(g, sw) >= float(cfg["min_share"]) * total]
    if len(gs) < 2:
        return None
    centres = [_centre(g) for g in gs]
    if max(_d(a, b) for a in centres for b in centres) < float(cfg["min_gap"]):
        return None
    fit = [u for u in mine if _fit(u, cfg)]
    if not fit:
        return None
    held = [o for o in (objectives if objectives is not None else state.get("objectives") or [])
            if o.get("side") == player]
    best = None
    for k, g in enumerate(gs):
        c = centres[k]
        others = [(gs[j], centres[j]) for j in range(len(gs)) if j != k and _d(centres[j], c) >= float(cfg["min_gap"])]
        if not others:
            continue
        free = list(fit)
        screen, short = [], []
        for og, oc in sorted(others, key=lambda t: -_q(t[0], sw)):
            want = float(cfg["screen_factor"]) * _q(og, sw)
            if min(_d(_xz(u), oc) for u in fit) > float(cfg["screen_reach"]):
                want = 0.0                                  # far from all our brigades: no screen needed yet
            got = 0.0
            for u in sorted(free, key=lambda u: _d(_xz(u), oc)):
                if got >= want:
                    break
                if _d(_xz(u), oc) > float(cfg["screen_reach"]):
                    break
                screen.append((u, oc))
                free.remove(u)
                got += _q([u], sw)
            if got < want:
                short.append(oc)
        attack = [u for u in free if _d(_xz(u), c) <= float(cfg["reach"])]
        a, b = _q(attack, sw), _q(g, sw)
        if b <= 0 or not attack:
            continue
        r = a / b
        obj = next((o for o in held if _d((float(o["x"]), float(o["z"])), c) <= float(cfg["objective_radius"])
                    or any(_d((float(o["x"]), float(o["z"])), _xz(e)) <= float(cfg["objective_radius"]) for e in g)),
                   None)
        score = r + (float(cfg["objective_bonus"]) if obj else 0.0)
        need = float(cfg["need"])
        if previous is not None and _d(previous, c) <= float(cfg["link"]):
            need = float(cfg["keep"])                     # the target of the last turns: kept while it holds
            score += float(cfg["stick_bonus"])            # ...and preferred, so the plan does not flip
        if r < need or short:
            continue
        if best is None or score > best["score"]:
            best = {"score": score, "ratio": r, "target": g, "centre": c, "attack": attack, "attack_q": a,
                    "target_q": b, "screen": screen, "objective": obj, "others": others,
                    "gap": min(_d(oc, c) for _, oc in others)}
    return best


def detail_lines(best, cfg=None, last_gap=None):
    if not best:
        return []
    cfg = {**DEFAULT_DETAIL, **(cfg or {})}
    n = int(cfg["max_listed"])
    ids = lambda us: ", ".join(f"#{u['id']}" for u in us[:n]) + (f" (+{len(us) - n})" if len(us) > n else "")
    c = best["centre"]
    g = best["target"]
    men = sum(float(e.get("hp", 0)) for e in g)
    mor = sum(float(e.get("morale", 1)) * float(e.get("hp", 0)) for e in g) / max(1.0, men)
    where = f"at {best['objective'].get('name')}" if best["objective"] else f"around {c[0]:.0f},{c[1]:.0f}"
    other_txt = "; ".join(f"{sum(float(e.get('hp', 0)) for e in og):.0f} men around {oc[0]:.0f},{oc[1]:.0f} "
                          f"({_d(oc, c):.0f} to the {_dir(c, oc)})" for og, oc in best["others"])
    screen = [u for u, _ in best["screen"]]
    line = (f"CONCENTRATE (beat him in detail): the enemy is divided. Target: the group {where} ({len(g)} units, "
            f"{men:.0f} men, morale {mor:.2f}); the rest: {other_txt}. Attack the target with {ids(best['attack'])} "
            f"({ratio_text(best['attack_q'], best['target_q'])} there, quality counted) and screen the rest from "
            f"cover with {ids(screen) or 'nobody'} (they hold, they do not advance). This beats the global balance: "
            "do not spread the army evenly, do not wait in the woods while he joins his groups.")
    if last_gap is not None and best["gap"] < last_gap - 50.0:
        line += (f" The groups are closing in ({last_gap:.0f} then {best['gap']:.0f} apart): act this turn, the "
                 "chance ends when they join.")
    if best["objective"]:
        line += (f" The target holds {best['objective'].get('name')}: an assault column on it with the attack "
                 "brigades fits.")
    return [line]


class DefeatInDetail:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_DETAIL, **(cfg or {})}
        self.last = None          # centre of the last proposed target
        self.last_gap = None      # distance from it to the nearest other group, last turn
        self.turns = 0

    def reset(self):
        self.last, self.last_gap = None, None

    def step(self, state, objectives=None, stats=None):
        best = plan_detail(state, objectives, self.cfg, self.last)
        lines = detail_lines(best, self.cfg, self.last_gap if best and self.last is not None else None)
        self.last = best["centre"] if best else None
        self.last_gap = best["gap"] if best else None
        if best:
            self.turns += 1
            if stats is not None:
                k = "CONCENTRATE (enemy divided, one group beatable) in the prompt"
                stats[k] = stats.get(k, 0) + 1
        return lines, best
