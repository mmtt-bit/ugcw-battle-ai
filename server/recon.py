"""WIP22 (Stones River 2026-11-22, Marc): cavalry reconnaissance of the enemy's flanks.

Marc: the AI never tried a flank attack nor went round the lines, and never scouted with its cavalry. The
OPEN FLANK lines (works.py) only judge what is seen: an unscouted flank looks like nothing.

Recon.step(): every `period_s`, for each end of the enemy's line (enemies seen now or last seen, projected on the
line across the axis from our army to his), one fit mounted cavalry brigade that the model left without orders
(morale `fit_morale`+, `fit_strength`+ of its men, not driven by another module) rides to a point `offset_out`
beyond that end and `offset_in` towards his rear, pulled back so that it stays `stand_off` from every known enemy.
The march is a normal long move: routes.py takes it round the enemy's fire. Once there (or after `max_ride_s`) it
watches for `watch_s`, then the report is written (men seen within `report_radius` of the point) and the brigade
is released where it stands, as a flank guard. Prompt line RECON, with the reports of the last `report_s`.
"""
import math

from prompting import DEAD_STATUSES, split_units, unit_status

DEFAULT_RECON = {
    "enabled": True,
    "first_s": 60.0,
    "period_s": 300.0,
    "offset_out": 700.0,
    "offset_in": 300.0,
    "stand_off": 650.0,
    "arrive": 150.0,
    "max_ride_s": 600.0,
    "watch_s": 60.0,
    "report_radius": 1000.0,
    "report_s": 900.0,
    "fit_morale": 0.7,
    "fit_strength": 0.5,
    "max_distance": 4500.0,
    # WIP24 (Supply raid 2026-11-23): four of Stuart's seven regiments were sent scouting within 18 minutes of their
    # arrival (Munford 1st and F.Lee at 74 min, Munford 2nd and W.Lee 1st at 80, then Beale and W.Lee 2nd), while
    # the others charged one by one. One rider at a time now, and never one the model ordered a few minutes ago
    # (planner busy set) or one waiting with a raid group.
    "max_riders": 1,
}

DIRS8 = ["east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"]


def _d(ax, az, bx, bz):
    return math.hypot(ax - bx, az - bz)


def _dir_name(dx, dz):
    a = math.degrees(math.atan2(dz, dx)) % 360
    return DIRS8[int((a + 22.5) // 45) % 8]


def line_ends(mine, foes):
    """((x, z) of each end of the enemy line, the outward unit vector for each, axis u, centre E) or None."""
    inf = [u for u in mine if u.get("kind") in ("Infantry", "Cavalry") and unit_status(u) not in DEAD_STATUSES
           and not u.get("offmap")]
    foes = [e for e in foes if e.get("kind") in ("Infantry", "Cavalry", "Artillery", "Skirmish")]
    if not inf or len(foes) < 2:
        return None
    cx = sum(float(u["x"]) for u in inf) / len(inf)
    cz = sum(float(u["z"]) for u in inf) / len(inf)
    ex = sum(float(e["x"]) for e in foes) / len(foes)
    ez = sum(float(e["z"]) for e in foes) / len(foes)
    ux, uz = ex - cx, ez - cz
    n = math.hypot(ux, uz)
    if n < 1.0:
        return None
    ux, uz = ux / n, uz / n
    px, pz = -uz, ux
    proj = sorted(foes, key=lambda e: (float(e["x"]) - ex) * px + (float(e["z"]) - ez) * pz)
    lo, hi = proj[0], proj[-1]
    return ([(float(lo["x"]), float(lo["z"])), (float(hi["x"]), float(hi["z"]))], [(-px, -pz), (px, pz)],
            (ux, uz), (ex, ez))


class Recon:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_RECON, **(cfg or {})}
        self.reset()

    def reset(self):
        self.start = None
        self.scouts = {}       # side index -> {"id", "point", "since", "phase", "watch_from"}
        self.last = {}         # side index -> battle time a scout was last sent
        self.reports = {}      # side index -> (time, point, men, units, direction)
        self.last_lines = []

    def busy_ids(self):
        return {s["id"] for s in self.scouts.values()}

    def _fit(self, u, busy, by_order):
        cfg = self.cfg
        mx = float(u.get("maxHp") or u.get("hp") or 1.0)
        o = by_order.get(u["id"])
        return (u.get("kind") == "Cavalry" and not u.get("offmap") and u["id"] not in busy
                and unit_status(u) == "" and str(u.get("mount") or "mounted") == "mounted"
                and float(u.get("morale", 0)) >= float(cfg["fit_morale"])
                and float(u.get("hp", 0)) >= float(cfg["fit_strength"]) * mx
                and (o is None or (o.get("cmd") == "hold" and not o.get("raid_group"))))

    def _point(self, end, out, axis, foes):
        cfg = self.cfg
        x = end[0] + out[0] * float(cfg["offset_out"]) + axis[0] * float(cfg["offset_in"])
        z = end[1] + out[1] * float(cfg["offset_out"]) + axis[1] * float(cfg["offset_in"])
        for _ in range(12):                    # pulled back (outwards, then towards us) until clear
            near = min((_d(x, z, float(e["x"]), float(e["z"])) for e in foes), default=1e9)
            if near >= float(cfg["stand_off"]):
                break
            x += out[0] * 100.0 - axis[0] * 100.0
            z += out[1] * 100.0 - axis[1] * 100.0
        return x, z

    def step(self, state, orders, busy=(), terrain=None, stats=None):
        """Returns (ids whose order is replaced, new orders)."""
        cfg = self.cfg
        self.last_lines = []
        if not cfg["enabled"]:
            return set(), []
        now = float(state.get("time", 0.0))
        if self.start is None:
            self.start = now
        mine, foes_vis = split_units(state)
        from supply import known_enemies
        foes = [e for e in known_enemies(foes_vis) if unit_status(e) not in DEAD_STATUSES]
        by_id = {u["id"]: u for u in mine}
        by_order = {o["id"]: o for o in orders}
        ends = line_ends(mine, foes)
        drop, new = set(), []

        def bump(k):
            if stats is not None:
                stats[k] = stats.get(k, 0) + 1

        # running scouts
        for side, sc in list(self.scouts.items()):
            u = by_id.get(sc["id"])
            o = by_order.get(sc["id"])
            if (u is None or unit_status(u) in DEAD_STATUSES + ("melee", "fallback", "routing")
                    or (o is not None and o.get("cmd") != "hold" and not o.get("recon"))):
                self.scouts.pop(side)              # lost, fighting, or taken by the model / another module
                continue
            px, pz = sc["point"]
            there = _d(float(u["x"]), float(u["z"]), px, pz) <= float(cfg["arrive"])
            if sc["phase"] == "ride" and (there or now - sc["since"] >= float(cfg["max_ride_s"])):
                sc["phase"], sc["watch_from"] = "watch", now
            if sc["phase"] == "watch" and now - sc["watch_from"] >= float(cfg["watch_s"]):
                ux, uz = float(u["x"]), float(u["z"])
                seen = [e for e in foes_vis if unit_status(e) not in DEAD_STATUSES
                        and _d(ux, uz, float(e["x"]), float(e["z"])) <= float(cfg["report_radius"])]
                direction = _dir_name(ux - ends[3][0], uz - ends[3][1]) if ends else "flank"
                self.reports[side] = (now, (ux, uz), sum(float(e.get("hp", 0)) for e in seen), len(seen), direction)
                self.scouts.pop(side)
                bump("recon reports (cavalry scouted an end of the enemy line)")
                continue
        # new scouts
        if ends and now - self.start >= float(cfg["first_s"]):
            pts, outs, axis, centre = ends
            for side in (0, 1):
                if side in self.scouts or now - self.last.get(side, -1e9) < float(cfg["period_s"]):
                    continue
                if len(self.scouts) >= int(cfg.get("max_riders", 1)):
                    break
                px, pz = self._point(pts[side], outs[side], axis, foes)
                if terrain is not None and (not terrain.inside(px, pz) or not terrain.passable(px, pz)):
                    continue
                taken = set(busy) | self.busy_ids() | drop
                cands = [u for u in mine if self._fit(u, taken, by_order)
                         and _d(float(u["x"]), float(u["z"]), px, pz) <= float(cfg["max_distance"])]
                if not cands:
                    continue
                u = min(cands, key=lambda v: _d(float(v["x"]), float(v["z"]), px, pz))
                self.scouts[side] = {"id": u["id"], "point": (px, pz), "since": now, "phase": "ride"}
                self.last[side] = now
                if u["id"] in by_order:
                    drop.add(u["id"])
                new.append({"cmd": "move", "id": u["id"], "x": round(px, 1), "z": round(pz, 1), "auto": True,
                            "recon": True})
                bump("recon rides (idle cavalry sent to scout an end of the enemy line)")
        # lines
        rows = []
        for side, sc in self.scouts.items():
            u = by_id.get(sc["id"])
            name = u.get("name") if u else ""
            d = _dir_name(sc["point"][0] - ends[3][0], sc["point"][1] - ends[3][1]) if ends else "flank"
            rows.append(f"#{sc['id']} {name} {'riding to' if sc['phase'] == 'ride' else 'watching at'} "
                        f"{sc['point'][0]:.0f},{sc['point'][1]:.0f} ({d} end of his line)")
        for side, (t, (x, z), men, n, direction) in sorted(self.reports.items()):
            if now - t > float(cfg["report_s"]):
                continue
            age = (now - t) / 60.0
            rows.append(f"{direction} end, {age:.0f} min ago at {x:.0f},{z:.0f}: "
                        + (f"{n} units, {men:.0f} men within {float(cfg['report_radius']):.0f}" if n else
                           f"nothing within {float(cfg['report_radius']):.0f}: that flank looks open, a way round "
                           "his line (assault column \"from\" on that side; marches are routed out of his fire)"))
        if rows:
            self.last_lines = ["RECON (server, cavalry you leave idle): " + "; ".join(rows) + "."]
        return drop, new

    def lines(self):
        return list(self.last_lines)
