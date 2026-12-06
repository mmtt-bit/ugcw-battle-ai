"""WIP31 opening rush (Pickett's Charge phase, 2026-12-05): at 4 min Cemetery Hill had no enemy seen within 800 and
Cemetery Ridge 3,352 men; by 24 min 10-11,000 stood on each. The column gathered for 13 minutes and the window
closed. Marc: "an objective that looks empty may only hold units not seen yet: make it depend on the general's
temperament, and let the rush be called off when the attackers become too weak against the defence, or send more
brigades in to make up for it."

In the first `window_s` of a battle, an objective not ours with no enemy seen (or last seen) within `empty_radius`
gets the nearest fit brigades at once, without gathering: round(size_base + size_slope x aggressiveness) of them
(careful 0.2: 2 if allowed at all; balanced 0.5: 3; bold 0.84: 4). A general under `min_aggressiveness` does not rush.
While it runs, enemy foot and horse found within empty_radius of the objective are weighed against the rushing men:
above `hold_base + hold_slope x aggressiveness` times them (careful 0.66, balanced 0.9, bold 1.17), fit brigades
nearby join first (up to max_total); if that is still not enough, the rush is called off and its brigades step back
out of the enemy's fire (deadzone.back_spot). It ends when the objective is ours or after max_s.
"""
import math

from deadzone import DEFAULT_DEADZONE, _enemies, back_spot
from supply import DEAD_STATUSES, known_enemies, split_units, unit_status

DEFAULT_RUSH = {
    "enabled": True,
    "window_s": 900.0,          # only in the first minutes of a battle (of each phase)
    "min_aggressiveness": 0.35,  # a careful general does not rush an objective he cannot see into
    "empty_radius": 800.0,      # no enemy seen or last seen this near: the objective looks empty
    "reach": 1800.0,            # rushing brigades are taken within this of the objective
    "size_base": 1.0,
    "size_slope": 3.0,
    "hold_base": 0.5,           # enemy found / rushing men allowed: hold_base + hold_slope x aggressiveness
    "hold_slope": 0.8,
    "reinforce_reach": 2000.0,
    "max_total": 7,
    "max_s": 900.0,
    "spread": 170.0,            # the rushing brigades stand this far apart round the objective
    "fit_morale": 0.6,
    "fire_at": 380.0,           # a rusher with enemy foot or horse this near fires at it on the way
}


def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _xz(u):
    return (float(u["x"]), float(u["z"]))


class OpeningRush:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_RUSH, **(cfg or {})}
        self.reset()

    def reset(self):
        self.active = None        # {"objective": (name, x, z), "ids": [...], "start": t, "men0": n}
        self.tried = set()
        self.last = None
        self.start_time = None
        self.cancel_requested = False

    def members(self):
        return set(self.active["ids"]) if self.active else set()

    def _fit(self, u):
        return (u["kind"] == "Infantry" and unit_status(u) == "" and float(u["morale"]) >= float(self.cfg["fit_morale"])
                and float(u.get("fatigue", 1.0)) >= 0.5)

    def size(self, a):
        return max(1, int(float(self.cfg["size_base"]) + float(self.cfg["size_slope"]) * a + 0.5))

    def allowed(self, a):
        return float(self.cfg["hold_base"]) + float(self.cfg["hold_slope"]) * a

    def cancel(self, state, why):
        if not self.active:
            return set(), []
        mine, foes = split_units(state)
        enemies = _enemies(foes)
        out = []
        for u in mine:
            if u["id"] in self.active["ids"] and unit_status(u) not in DEAD_STATUSES:
                spot = back_spot(_xz(u), enemies, None, DEFAULT_DEADZONE)
                if spot is not None:
                    out.append({"cmd": "move", "id": u["id"], "x": spot[0], "z": spot[1], "auto": True, "rush": True})
        self.last = f"{why} at {float(state.get('time', 0.0)) / 60:.0f} min (on {self.active['objective'][0]})"
        self.active = None
        return {o["id"] for o in out}, out

    def step(self, state, orders, aggressiveness, busy=(), pending_moves=None, stats=None):
        """(ids taken over, orders)."""
        cfg = self.cfg
        if not cfg.get("enabled", True):
            return set(), []
        now = float(state.get("time", 0.0))
        if self.start_time is None or now < self.start_time:
            self.start_time = now
        me = "North" if state.get("playerSide") == "South" else "South"
        mine, foes = split_units(state)
        known = [e for e in known_enemies(foes) if e.get("kind") in ("Infantry", "Cavalry", "Artillery", "Skirmish")
                 and unit_status(e) not in DEAD_STATUSES]
        model_fight = {o["id"] for o in orders if not o.get("auto") and o.get("cmd") in ("attack", "charge", "fallback")}

        def bump(k):
            if stats is not None:
                stats[k] = stats.get(k, 0) + 1

        if self.cancel_requested:
            self.cancel_requested = False
            if self.active:
                return self.cancel(state, "cancelled by you")
        if not self.active:
            if now - self.start_time > float(cfg["window_s"]) or aggressiveness < float(cfg["min_aggressiveness"]):
                return set(), []
            best = None
            for ob in state.get("objectives") or []:
                name = ob.get("name")
                if ob.get("side") == me or name in self.tried:
                    continue
                p = (float(ob["x"]), float(ob["z"]))
                if any(_d(_xz(e), p) <= float(cfg["empty_radius"]) for e in known):
                    continue
                cands = sorted((u for u in mine if self._fit(u) and u["id"] not in busy and u["id"] not in model_fight
                                and _d(_xz(u), p) <= float(cfg["reach"])), key=lambda u: _d(_xz(u), p))
                n = self.size(aggressiveness)
                if len(cands) < min(2, n):
                    continue
                dist = sum(_d(_xz(u), p) for u in cands[:n]) / len(cands[:n])
                if best is None or dist < best[0]:
                    best = (dist, ob, cands[:n])
            if best is None:
                return set(), []
            _, ob, chosen = best
            self.tried.add(ob.get("name"))
            self.active = {"objective": (ob.get("name"), float(ob["x"]), float(ob["z"])),
                           "ids": [u["id"] for u in chosen], "start": now,
                           "men0": sum(float(u["hp"]) for u in chosen)}
            bump("opening rushes on objectives that looked empty")
        a = self.active
        name, ox, oz = a["objective"]
        p = (ox, oz)
        by_id = {u["id"]: u for u in mine if unit_status(u) not in DEAD_STATUSES}
        a["ids"] = [i for i in a["ids"] if i in by_id]
        if not a["ids"]:
            self.last, self.active = f"dissolved at {now / 60:.0f} min (on {name})", None
            return set(), []
        ours = any(ob.get("name") == name and ob.get("side") == me for ob in state.get("objectives") or [])
        if ours:
            self.last, self.active = f"took {name} at {now / 60:.0f} min", None
            bump("opening rushes that took their objective")
            return set(), []
        if now - a["start"] >= float(cfg["max_s"]):
            self.last, self.active = f"ran out of time at {now / 60:.0f} min (on {name})", None
            return set(), []
        own = sum(float(by_id[i]["hp"]) for i in a["ids"] if by_id[i]["morale"] >= 0.3)
        found = sum(float(e["hp"]) for e in known if e["kind"] in ("Infantry", "Cavalry")
                    and _d(_xz(e), p) <= float(cfg["empty_radius"]))
        if found > self.allowed(aggressiveness) * own:
            # more men first: the nearest fit brigades not busy elsewhere
            extra = sorted((u for u in mine if self._fit(u) and u["id"] not in a["ids"] and u["id"] not in busy
                            and u["id"] not in model_fight and _d(_xz(u), p) <= float(cfg["reinforce_reach"])),
                           key=lambda u: _d(_xz(u), p))
            while extra and len(a["ids"]) < int(cfg["max_total"]) and found > self.allowed(aggressiveness) * own:
                u = extra.pop(0)
                a["ids"].append(u["id"])
                by_id[u["id"]] = u
                own += float(u["hp"])
                bump("opening rushes reinforced (defenders found)")
            if found > self.allowed(aggressiveness) * own:
                bump("opening rushes called off (defenders found, too strong)")
                return self.cancel(state, f"called off: {found:.0f} defenders found against {own:.0f} men")
        out = []
        n = len(a["ids"])
        fire_foes = [e for e in foes if e["kind"] in ("Infantry", "Cavalry") and unit_status(e) not in DEAD_STATUSES]
        for k, i in enumerate(a["ids"]):
            u = by_id[i]
            if unit_status(u) in ("melee",) or i in model_fight:
                continue
            e = min((f for f in fire_foes if _d(_xz(f), _xz(u)) <= float(cfg["fire_at"])),
                    key=lambda f: _d(_xz(f), _xz(u)), default=None)
            if e is not None:
                out.append({"cmd": "attack", "id": i, "target": e["id"], "auto": True, "rush": True})
                continue
            ang = 2 * math.pi * k / max(1, n)
            r = 0.0 if n == 1 else float(cfg["spread"])
            x, z = ox + math.cos(ang) * r, oz + math.sin(ang) * r
            if _d(_xz(u), (x, z)) <= 60:
                continue
            pm = (pending_moves or {}).get(i)
            if pm is not None and _d((float(pm[0]), float(pm[1])), (x, z)) <= 60:
                continue
            out.append({"cmd": "move", "id": i, "x": round(x, 1), "z": round(z, 1), "auto": True, "rush": True})
        return set(a["ids"]), out

    def lines(self, aggressiveness):
        if self.active:
            name = self.active["objective"][0]
            return [f"OPENING RUSH (server) on {name}, which looked empty: "
                    + ", ".join(f"#{i}" for i in self.active["ids"])
                    + f" march straight to it. It gets more brigades, or is called off, if the defenders found "
                    f"there pass {self.allowed(aggressiveness):.2f} times its men; send \"opening_rush\": "
                    "{\"cancel\": true} to stop it."]
        if self.last:
            return [f"OPENING RUSH: the last one {self.last}."]
        return []


def parse_directive(data):
    raw = data.get("opening_rush") if isinstance(data, dict) else None
    return bool(isinstance(raw, dict) and raw.get("cancel"))
