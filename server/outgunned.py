"""WIP31 outgunned artillery (Pickett's Charge phase, 2026-12-05): our 4 batteries against 6-8 of the player's,
all lost by 75 min while the infantry waited. Marc: "its artillery was wiped out by mine, more powerful".

When the enemy batteries seen (or last seen) outnumber ours by `ratio` and by at least `margin`, our batteries do
not duel: a battery inside the range of an enemy battery steps back out of it (limbered by the plugin for the
march), and the grand battery leaves it alone. When our assault column prepares, charges or presses, or the rush
runs, the guns are free again (they fire for the assault: it is worth the risk then).
"""
import math

from supply import DEAD_STATUSES, known_enemies, split_units, unit_status

DEFAULT_OUTGUNNED = {
    "enabled": True,
    "ratio": 1.5,          # enemy batteries >= ratio x ours...
    "margin": 2,           # ...and at least this many more
    "clearance": 200.0,    # stand this far beyond the enemy battery's range
    "repeat_s": 150.0,
}


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _xz(u):
    return (float(u["x"]), float(u["z"]))


def _rng(u):
    return float(u.get("range") or 1300.0)


def batteries(state):
    mine, foes = split_units(state)
    ours = [u for u in mine if u["kind"] == "Artillery" and unit_status(u) not in DEAD_STATUSES]
    theirs = [e for e in known_enemies(foes) if e.get("kind") == "Artillery" and unit_status(e) not in DEAD_STATUSES]
    return ours, theirs


def is_outgunned(state, cfg=None):
    cfg = {**DEFAULT_OUTGUNNED, **(cfg or {})}
    if not cfg.get("enabled", True):
        return False
    ours, theirs = batteries(state)
    return bool(theirs) and len(theirs) >= float(cfg["ratio"]) * max(1, len(ours)) and \
        len(theirs) - len(ours) >= int(cfg["margin"])


def exposed(state, cfg=None):
    """Our batteries inside the range of an enemy battery while outgunned: {id: nearest enemy battery}."""
    if not is_outgunned(state, cfg):
        return {}
    ours, theirs = batteries(state)
    out = {}
    for b in ours:
        e = min(theirs, key=lambda t: _d(_xz(t), _xz(b)))
        if _d(_xz(e), _xz(b)) <= _rng(e) + 50.0:
            out[b["id"]] = e
    return out


def outgunned_orders(state, orders, terrain, mem, cfg=None, free=False, pending_moves=None, stats=None):
    """(ids taken over, orders). free: the assault is on, the guns fire for it."""
    cfg = {**DEFAULT_OUTGUNNED, **(cfg or {})}
    if free:
        return set(), []
    expo = exposed(state, cfg)
    if not expo:
        return set(), []
    now = float(state.get("time", 0.0))
    mine, _ = split_units(state)
    by_id = {u["id"]: u for u in mine}
    ids, out = set(), []
    for i, e in expo.items():
        b = by_id[i]
        ids.add(i)                                # no duel either way: its other orders are dropped
        if now - mem.get(i, -1e9) < float(cfg["repeat_s"]):
            continue
        ex, ez = _xz(e)
        d0 = _d((ex, ez), _xz(b)) or 1.0
        want = _rng(e) + float(cfg["clearance"])
        ux, uz = (b["x"] - ex) / d0, (b["z"] - ez) / d0
        x, z = ex + ux * want, ez + uz * want
        if terrain is not None and hasattr(terrain, "clamp"):
            try:
                x, z = terrain.clamp(x, z)
            except Exception:
                pass
        mem[i] = now
        out.append({"cmd": "move", "id": i, "x": round(x, 1), "z": round(z, 1), "fx": round(ex, 1),
                    "fz": round(ez, 1), "auto": True, "outgunned": True})
        if stats is not None:
            k = "outgunned batteries stepped out of the enemy guns' range"
            stats[k] = stats.get(k, 0) + 1
    return ids, out


def outgunned_lines(state, cfg=None):
    if not is_outgunned(state, cfg):
        return []
    ours, theirs = batteries(state)
    return [f"OUTGUNNED: the enemy has {len(theirs)} batteries seen against your {len(ours)}. The server keeps your "
            "guns out of his batteries' range (no duel you would lose); they fire again for the assault (column "
            "in PREPARE/CHARGE/PRESS). Use them on infantry that comes within their range, not on his guns."]
