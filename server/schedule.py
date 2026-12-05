"""0.1.6 WIP27 (Salem Church 2026-12-04): the AI's own reinforcement schedule, read from the game.

Salem Church (defeat, 6,621 lost against 2,856 seen): the AI held the church with 7,071 men against about 15,000
seen, not knowing that Early's division (Barksdale, Hays, Hoke, Smith, Gordon 1st and 2nd, Andrews: about 7,400
infantry, a battery and a wagon) would walk in at 94 min at the south-east edge, 3.8 km from the church, on the
flank of the Union line. The church fell at 96 min; the newcomers were pulled north-west to form one column, which
went in only at 120-150 min and was called off at 167 min. Marc: the AI must make its plan of defence in advance,
without being too ambitious, and use its reinforcements together.

The plugin (Reinforcements.cs, DLL of WIP27) now sends "reinforcements": the AI side's groups from the game's
ReinforcementsController (fireTime against the battle clock, entry formation, units). The player's groups are
never sent. Without the new DLL the field is missing and this module writes nothing.

REINFORCEMENTS EXPECTED, every turn while a group is due: when, where, how many, how far from the objectives and
from the army, whether they enter on the enemy's side, and the plan that goes with it (hold at low cost until
they come, then strike together from where they enter, the line attacking at the same time).
"""
import math

DEFAULT_SCHEDULE = {
    "enabled": True,
    "march_m_per_min": 65.0,     # infantry on the march (about 1 unit/s plus halts), for the "takes about" estimate
    "max_units_named": 8,
    "show_after_due_s": 300.0,   # a group past its time and not yet fired is still listed this long (random delay)
}

KIND_ORDER = ("Infantry", "Cavalry", "Artillery", "Skirmish", "Supply", "General")
WORD = {"Infantry": "brigade", "Cavalry": "cavalry regiment", "Artillery": "battery", "Skirmish": "skirmish screen",
        "Supply": "wagon", "General": "general"}
PLURAL = {"battery": "batteries"}


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def bearing_word(dx, dz):
    """Compass word for a vector in map coordinates (x east, z north)."""
    ang = math.degrees(math.atan2(dx, dz)) % 360.0
    names = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
    return names[int((ang + 22.5) // 45) % 8]


def _key(g):
    units = g.get("units") or []
    ids = sorted(str(u.get("id") if u.get("id") is not None else u.get("name")) for u in units)
    return "|".join(ids[:6]) or str(g.get("start"))


def _start(g):
    s = g.get("start")
    if isinstance(s, (list, tuple)) and len(s) >= 2 and (abs(float(s[0])) > 1 or abs(float(s[1])) > 1):
        return float(s[0]), float(s[1])
    # WIP28: the game leaves startFormation at (0, 0) (Second Winchester log): the units' own positions are the entry
    units = g.get("units") or []
    if units:
        return (sum(float(u.get("x", 0)) for u in units) / len(units),
                sum(float(u.get("z", 0)) for u in units) / len(units))
    return None


def composition(units, max_named=8):
    """'6 brigades, 1 battery (8,622 men: Barksdale 1227, ...)'."""
    count = {}
    for u in units:
        count[u.get("kind", "?")] = count.get(u.get("kind", "?"), 0) + 1
    parts = []
    for k in KIND_ORDER + tuple(sorted(set(count) - set(KIND_ORDER))):
        n = count.get(k)
        if n:
            w = WORD.get(k, k.lower())
            parts.append(f"{n} {PLURAL.get(w, w + 's') if n > 1 else w}")
    fighting = [u for u in units if u.get("kind") in ("Infantry", "Cavalry", "Artillery")]
    men = sum(float(u.get("men", 0) or 0) for u in fighting)
    named = ", ".join(f"{u.get('name', '?')} {float(u.get('men', 0) or 0):.0f}" for u in fighting[:max_named])
    if len(fighting) > max_named:
        named += ", ..."
    return ", ".join(parts) + (f" ({men:,.0f} men: {named})" if fighting else "")


class ArrivalSchedule:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_SCHEDULE, **(cfg or {})}
        self.reset()

    def reset(self):
        self.groups = {}     # key -> {"eta": battle time or None, "start": (x, z), "units": [...], "fired": bool, ...}
        self.seen_field = False

    def update(self, state):
        """Remember the groups the plugin sends (the list may shrink once a group has fired)."""
        if "reinforcements" not in state:
            return
        self.seen_field = True
        now = float(state.get("time", 0.0))
        for g in state.get("reinforcements") or []:
            if not isinstance(g, dict):
                continue
            k = _key(g)
            rec = self.groups.setdefault(k, {"first_seen": now})
            rec["start"] = _start(g)
            rec["units"] = [u for u in (g.get("units") or []) if isinstance(u, dict)]
            rec["fired"] = bool(g.get("fired"))
            rec["source"] = g.get("source")
            rec["clock"] = g.get("fireClock")
            rec["max_delay"] = g.get("maxDelayS")
            fi = g.get("fireIn")
            rec["eta"] = now + float(fi) if fi is not None else None
            rec["last_seen"] = now

    def pending(self, now):
        out = []
        for rec in self.groups.values():
            if rec.get("fired") or not rec.get("units"):
                continue
            eta = rec.get("eta")
            if eta is not None and now - eta > float(self.cfg["show_after_due_s"]):
                continue
            out.append(rec)
        out.sort(key=lambda r: (r["eta"] is None, r["eta"] or 0.0))
        return out

    def expected_men(self, now, within_s=None):
        men = 0.0
        for rec in self.pending(now):
            if within_s is not None and (rec["eta"] is None or rec["eta"] - now > within_s):
                continue
            men += sum(float(u.get("men", 0) or 0) for u in rec["units"]
                       if u.get("kind") in ("Infantry", "Cavalry", "Artillery"))
        return men

    def lines(self, state, objectives=None, known_foes=None):
        if not self.cfg["enabled"]:
            return []
        now = float(state.get("time", 0.0))
        groups = self.pending(now)
        if not groups:
            return []
        player = state.get("playerSide")
        mine = [u for u in state.get("units") or [] if u.get("side") != player and not u.get("offmap")
                and u.get("kind") in ("Infantry", "Cavalry", "Artillery")]
        foes = known_foes if known_foes is not None else [u for u in state.get("units") or []
                                                           if u.get("side") == player]
        foes = [e for e in foes if e.get("kind") in ("Infantry", "Cavalry", "Artillery")]
        ai_side = mine[0]["side"] if mine else None
        centre = ((sum(u["x"] for u in mine) / len(mine), sum(u["z"] for u in mine) / len(mine)) if mine else None)
        e_centre = ((sum(e["x"] for e in foes) / len(foes), sum(e["z"] for e in foes) / len(foes)) if foes else None)
        speed = max(1.0, float(self.cfg["march_m_per_min"]))
        held = [o for o in objectives or [] if ai_side is not None and o.get("side") == ai_side]
        other = [o for o in objectives or [] if o not in held]
        out = ["REINFORCEMENTS EXPECTED (your side only; the player's reinforcements are unknown to you):"]
        for rec in groups:
            if rec["eta"] is None:
                when = "time unknown"
            else:
                left = rec["eta"] - now
                when = (f"in about {left / 60:.0f} min" if left > 60 else "due now")
                if rec.get("clock"):
                    when += f" ({rec['clock']})"
                if left <= 60 and rec.get("max_delay"):
                    when += f", up to {float(rec['max_delay']) / 60:.0f} min late"
            text = f"- {when}: {composition(rec['units'], int(self.cfg['max_units_named']))}"
            s = rec.get("start")
            if s:
                text += f", entering at ({s[0]:.0f}, {s[1]:.0f})"
                for o in (held + other)[:2]:
                    dd = _d(s, (o["x"], o["z"]))
                    text += (f"; {dd:,.0f} from {o.get('name', '?')} ({bearing_word(s[0] - o['x'], s[1] - o['z'])} "
                             f"of it, about {dd / speed:.0f} min of march)")
                if centre:
                    text += f"; {_d(s, centre):,.0f} from your army"
                if e_centre and centre and _d(s, e_centre) < _d(s, centre):
                    text += (f". They enter nearer the enemy's army ({_d(s, e_centre):,.0f}) than yours: on his "
                             "flank or in his rear")
            out.append(text + ".")
        now_men = sum(float(u["hp"]) for u in mine)
        foe_men = sum(float(e["hp"]) for e in foes)
        extra = self.expected_men(now)
        bal = f"Now {now_men:,.0f} men on the field"
        if foes:
            bal += f" against {foe_men:,.0f} seen"
        bal += f"; with them {now_men + extra:,.0f}."
        if held:
            names = ", ".join(str(o.get("name")) for o in held[:2])
            out.append(f"PLAN WITH THEM: {bal} Until they come, keep {names} at low cost: a short line on the cover "
                       "next to it chosen now (KEY GROUND), no counter-attack, no march into the open. Losing ground "
                       "slowly is fine, losing brigades is not. When they come, they strike together from where they "
                       "enter at the nearest end of the enemy line while the line attacks at the same time: two "
                       "directions at once. Do not march them round to join the army first.")
        else:
            out.append(f"PLAN WITH THEM: {bal} An assault that cannot win now waits for them if they come within "
                       "about 20 minutes; meanwhile take only what is cheap. Then attack together, the newcomers from "
                       "their own side of the field (a second direction), not marched round behind the army.")
        return out
