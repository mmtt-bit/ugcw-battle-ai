"""WIP21 (Parker's Crossroads 2026-11-22): ammunition when the army has no supply wagon.

Measured on battle-20261122-092954.jsonl: the AI had no wagon at all. Its only battery on the field (5th Ky,
#4051) shelled from 15 min at 600 to 1,250 and from dense forest (70 % damage): ammunition 0.42 at 45 min, 0.17 at
75 min, 0 at 105 min of 282. The brigades went dry one by one from about 150 min ("no ammunition" in 9 answers) and
the line held in the woods melted (14,100 men at 90 min, 5,500 at 180 min).

The game has no hold-fire order: a unit fires by itself at what comes within its range. What the server can do:
- tell the model, every turn, that nothing will be refilled (NO SUPPLY line, with the driest units);
- never send a long-range shot itself, and drop the model's: a battery's range_attack (or its counter-battery
  duel) at a target farther than `battery_fire_max` is not sent (foot only when `infantry_fire_max` is set: its
  shots within its own range would be fired by the game anyway).
"""
import math

from prompting import DEAD_STATUSES, split_units, unit_status

DEFAULT_ECONOMY = {
    "enabled": True,
    "battery_fire_max": 700.0,    # no ordered shot of a battery at a target farther than this without a wagon
    "infantry_fire_max": None,    # nor of foot (skirmishers included) when set; None: foot fires at its own range
    "dry_list": 4,                # units listed in the NO SUPPLY line, driest first
    "low_ammo": 0.4,              # listed only under this
}


def no_supply(state):
    """True when the AI has no supply wagon left (none on the field or walking in, none alive)."""
    mine, _ = split_units(state)
    return not any(u.get("kind") == "Supply" and unit_status(u) not in DEAD_STATUSES for u in mine)


def economy_lines(state, cfg=None):
    cfg = {**DEFAULT_ECONOMY, **(cfg or {})}
    if not cfg["enabled"] or not no_supply(state):
        return []
    mine, _ = split_units(state)
    shooters = [u for u in mine if u.get("kind") in ("Infantry", "Artillery", "Skirmish")
                and unit_status(u) not in DEAD_STATUSES and not u.get("offmap") and u.get("ammo") is not None]
    if not shooters:
        return []
    dry = sorted((u for u in shooters if float(u["ammo"]) < float(cfg["low_ammo"])), key=lambda u: float(u["ammo"]))
    avg = sum(float(u["ammo"]) for u in shooters) / len(shooters)
    n = int(cfg["dry_list"])
    tail = (": lowest " + ", ".join(f"#{u['id']} {float(u['ammo']) * 100:.0f} %" for u in dry[:n])) if dry else ""
    return [f"NO SUPPLY WAGON: nothing refills your ammunition in this battle (average left {avg * 100:.0f} %{tail}). "
            f"Guns shoot at what is within {float(cfg['battery_fire_max']):.0f} (ordered long-range shots are not "
            "sent): place them where the enemy must come, not where they can reach him first. Infantry fires from "
            "cover at what comes close; keep the brigades that still have ammunition for the assault or the last "
            "defence, and pull the dry ones out before they are caught (Parker's Crossroads 2026-11-22: the only "
            "battery was empty at 105 of 282 minutes, the brigades from about 150)."]


def economy_filter(orders, state, cfg=None, stats=None):
    """Drops long-range shots (model and server) when there is no wagon."""
    cfg = {**DEFAULT_ECONOMY, **(cfg or {})}
    if not cfg["enabled"] or not no_supply(state):
        return orders
    by_id = {u["id"]: u for u in state["units"]}
    out = []
    for o in orders:
        if o.get("cmd") == "range_attack":
            u, t = by_id.get(o.get("id")), by_id.get(o.get("target"))
            if u is not None and t is not None:
                d = math.hypot(float(u["x"]) - float(t["x"]), float(u["z"]) - float(t["z"]))
                limit = cfg["battery_fire_max"] if u.get("kind") == "Artillery" else cfg["infantry_fire_max"]
                if limit is not None and d > float(limit):
                    if stats is not None:
                        k = "long-range shots not sent (no supply wagon: ammunition kept)"
                        stats[k] = stats.get(k, 0) + 1
                    continue
        out.append(o)
    return out
