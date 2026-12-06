"""WIP22 (Stones River 2026-11-22, Marc): mass the guns in one grand battery before an assault.

Marc's observation on the first day: the artillery stayed in the south while the main attack went in elsewhere,
battery by battery and without support. His rule: concentrate the artillery in a grand battery between 1000 and
1500 from the objective to be attacked.

GrandBattery.step(): when an assault column runs (column.py), or the STRATEGIC PLAN attacks an objective the
player holds, every fit battery of ours (not marching away from small-arms fire, not driven by another module) is
given a spot on one line, `spacing` apart, facing the objective, at `distance` from it: 85 % of the batteries'
median range, kept between `min_distance` and `max_distance` (1000 and 1500). The line's centre is searched on an
arc of +/- `arc` degrees around the side the attack comes from (the column's approach, else our army) and scored:
open ground (grass and road 1, scrub and wheat 0.9, woods excluded), height, our infantry within `cover_radius` and
nearer to the objective (the screen), and the batteries' walk. Every spot must keep `min_enemy` from known
enemies. The centre is kept while it stays valid (no enemy has come within `min_enemy`, ground still open).

At its spot a battery fires on the objective's defenders (the enemy unit nearest the objective within its range).
On the way it is a normal move (routes.py takes it round the enemy's fire). A battery whose order this turn comes
from a server reflex (pull back under small-arms fire, canister) is left alone for `release_s`.
"""
import math

from prompting import DEAD_STATUSES, split_units, unit_status

DEFAULT_GRAND_BATTERY = {
    "enabled": True,
    "min_batteries": 2,
    "min_distance": 1000.0,
    "max_distance": 1500.0,
    "range_share": 0.85,
    "spacing": 90.0,         # WIP28: was 70 (batteries masked each other)
    "arc": 40.0,
    "arc_step": 10.0,
    "ring_step": 125.0,
    "min_enemy": 450.0,
    "cover_radius": 450.0,
    "good": {"Grass": 1.0, "Road": 1.0, "Bridge": 1.0, "Scrub": 0.9, "Wheatfield": 0.9, "Mud": 0.8},
    "tolerance": 60.0,
    "max_trip": 3500.0,
    "release_s": 300.0,       # WIP28: was 120
    "fit_morale": 0.4,
    "fit_strength": 0.35,
    "fit_ammo": 0.15,
    "defenders_radius": 600.0,
    # WIP26 (East Suffolk 2026-11-23, Marc: "its artillery arrived well before its infantry, exposed. It must first
    # deploy at a distance from my lines to bombard, then close in once the infantry has come up and covers it").
    # At 3.8 min, before any enemy was seen, the line was put 1,000 from the objective: on the player's trench line
    # (x 1,250-1,900); from 10 to 30 min 7 of 9 batteries were the units nearest the enemy, 500-800 ahead of the
    # infantry. Now every spot keeps `stand_off` from known enemies and stays behind our own infantry front unless
    # `support_min` fit brigades stand in front of it (nearer the enemy, within cover_radius): then the line may
    # close to min_enemy. Rings run from min_distance to `far_distance` from the objective.
    "stand_off": 900.0,
    "support_min": 2,
    "front_margin": 100.0,
    "far_distance": 3000.0,
    "hold_s": 600.0,           # a chosen line is kept this long before it may close in (WIP28: was 120)
    # WIP28 (Second Winchester 2026-12-04, Marc: "the artillery is repositioned all the time, the batteries get in
    # each other's way, it hardly fired; if it deploys in a grand battery, keep a brigade back to protect it, but stop
    # moving the batteries all the time; find the cause"). Replayed: 269 server moves for 5 batteries in 8.5 hours,
    # 108 of them to a spot more than 150 from the battery's previous one (22 re-sitings each). Causes: (1) the line
    # was dropped as soon as one spot became "exposed" (our infantry moved, an enemy came within stand_off 900) and a
    # new one was chosen up to 3,000 from the objective; (2) a change of target (column objective / plan target)
    # dropped the line; (3) the spots were recomputed from the number of batteries still on the way, so each arrival
    # moved the others' spots and every re-sent move re-packed the guns; (4) the model's own "unpack and fire"
    # orders lasted one turn, then the server marched them again. Now: the line is kept until an enemy comes within
    # min_enemy of it or the target leaves its reach; each battery keeps its own slot; a battery in place stays
    # min_stay_s; a battery the model orders is left to it release_s; a brigade guards an unsupported line.
    "min_stay_s": 600.0,       # a battery in place on its slot stays this long (unless the enemy comes within min_enemy)
    "settle": 150.0,           # within this of its slot a battery counts as in place
    "retarget_reach": 1750.0,  # a new target within this of the line keeps the line (the guns change targets)
    "guard": True,             # an unsupported line gets the nearest free fit brigade as its guard
    "guard_ahead": 150.0,      # the guard stands this far in front of the line's centre, towards the enemy
    "guard_radius": 1500.0,    # a guard is taken from brigades within this of the line
    "guard_tolerance": 200.0,
    "guard_threat": 2500.0,    # a guard only while an enemy foot or horse unit is within this of the line
}

DIRS8 = ["east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"]


def _d(ax, az, bx, bz):
    return math.hypot(ax - bx, az - bz)


def _dir_name(dx, dz):
    a = math.degrees(math.atan2(dz, dx)) % 360
    return DIRS8[int((a + 22.5) // 45) % 8]


class GrandBattery:
    def __init__(self, cfg=None):
        self.cfg = {**DEFAULT_GRAND_BATTERY, **(cfg or {})}
        self.reset()

    def reset(self):
        self.target = None        # (name, x, z)
        self.centre = None        # (x, z, ux, uz): line centre and unit vector objective -> centre
        self.centre_t = -1e9      # WIP26: battle time the centre was chosen
        self.members = []
        self.slots = {}           # WIP28: battery id -> (x, z), kept for the line's life
        self.slot_base = None     # (cx, cz, vx, vz, n) the slots were laid out from
        self.placed_at = {}       # WIP28: battery id -> battle time it settled on its slot
        self.guard = None         # WIP28: the brigade guarding the line
        self.away = {}            # battery id -> battle time it was taken by a reflex
        self.last_lines = []

    # ---- what is attacked, and from where ------------------------------------------------------------------
    def _target(self, state, column, plan_info):
        mine, _ = split_units(state)
        a = getattr(column, "active", None) if column is not None else None
        if a:
            name, ox, oz = a["objective"][0], float(a["objective"][1]), float(a["objective"][2])
            dirs = [g.get("dir") for g in a["groups"] if g.get("dir")]
            if dirs:
                ux = sum(d[0] for d in dirs) / len(dirs)
                uz = sum(d[1] for d in dirs) / len(dirs)
                n = math.hypot(ux, uz)
                if n > 0.2:
                    return name, ox, oz, ux / n, uz / n, "the assault column"
        if isinstance(plan_info, dict) and str(plan_info.get("mode") or "") == "ATTACK" and plan_info.get("targets"):
            o = plan_info["targets"][0]
            if o is None or "x" not in o:
                return None
            inf = [u for u in mine if u.get("kind") == "Infantry" and unit_status(u) not in DEAD_STATUSES
                   and not u.get("offmap")]
            if not inf:
                return None
            cx = sum(float(u["x"]) for u in inf) / len(inf)
            cz = sum(float(u["z"]) for u in inf) / len(inf)
            ux, uz = cx - float(o["x"]), cz - float(o["z"])
            n = math.hypot(ux, uz) or 1.0
            return o.get("name"), float(o["x"]), float(o["z"]), ux / n, uz / n, "the plan"
        return None

    def _fit(self, u, now, busy):
        cfg = self.cfg
        mx = float(u.get("maxHp") or u.get("hp") or 1.0)
        return (u.get("kind") == "Artillery" and not u.get("offmap") and u["id"] not in busy and not u.get("fort")
                and unit_status(u) not in DEAD_STATUSES + ("melee", "fallback")
                and float(u.get("morale", 1.0)) >= float(cfg["fit_morale"])
                and float(u.get("hp", 0)) >= float(cfg["fit_strength"]) * mx
                and float(u.get("ammo", 1.0)) >= float(cfg["fit_ammo"])
                and now - self.away.get(u["id"], -1e9) >= float(cfg["release_s"]))

    def _sp(self):
        """WIP29: the spacing, never under the widest battery plus 30 (batteries are 140-180 wide in the game: at 90
        apart they overlapped and masked each other: 109 of 207 refused counter-battery shots at Gettysburg day 2
        were masked by one of our own batteries)."""
        return max(float(self.cfg["spacing"]), getattr(self, "width_max", 0.0) + 30.0)

    def _spots(self, cx, cz, ux, uz, n):
        px, pz = -uz, ux
        sp = self._sp()
        return [(cx + px * (k - (n - 1) / 2.0) * sp, cz + pz * (k - (n - 1) / 2.0) * sp) for k in range(n)]

    def supported(self, sx, sz, ox, oz, foes, infantry):
        """WIP26: support_min fit brigades of ours stand in front of the spot (nearer the objective, or the nearest
        enemy, than the spot) within cover_radius."""
        cfg = self.cfg
        near = [e for e in foes if e.get("kind") in ("Infantry", "Cavalry", "Skirmish", "Artillery")]
        ref = min(near, key=lambda e: _d(sx, sz, float(e["x"]), float(e["z"])), default=None)
        rx, rz = (float(ref["x"]), float(ref["z"])) if ref is not None else (ox, oz)
        d_ref = _d(sx, sz, rx, rz)
        n = sum(1 for f in infantry if _d(sx, sz, float(f["x"]), float(f["z"])) <= float(cfg["cover_radius"])
                and _d(float(f["x"]), float(f["z"]), rx, rz) < d_ref)
        return n >= int(cfg["support_min"])

    def exposed(self, sx, sz, ox, oz, foes, infantry):
        """WIP26: a spot is exposed when, without infantry in front of it, it is within stand_off of a known enemy
        or ahead of our infantry front (nearer the objective than our nearest fit brigade + front_margin)."""
        cfg = self.cfg
        if self.supported(sx, sz, ox, oz, foes, infantry):
            return False
        if any(_d(sx, sz, float(e["x"]), float(e["z"])) < float(cfg["stand_off"]) for e in foes
               if e.get("kind") in ("Infantry", "Cavalry", "Skirmish", "Artillery")):
            return True
        if infantry:
            front = min(_d(float(f["x"]), float(f["z"]), ox, oz) for f in infantry)
            if _d(sx, sz, ox, oz) < front - float(cfg["front_margin"]):
                return True
        return False

    def _score(self, cx, cz, ux, uz, n, ox, oz, terrain, foes, infantry, guns):
        cfg = self.cfg
        spots = self._spots(cx, cz, ux, uz, n)
        gain = 0.0
        for sx, sz in spots:
            if not terrain.inside(sx, sz) or not terrain.passable(sx, sz):
                return None
            g = (cfg["good"] or {}).get(terrain.name_at(sx, sz))
            if g is None:
                return None
            if any(_d(sx, sz, float(e["x"]), float(e["z"])) < float(cfg["min_enemy"]) for e in foes):
                return None
            if self.exposed(sx, sz, ox, oz, foes, infantry):
                return None
            gain += g
        gain /= n
        h = terrain.height_at(cx, cz)
        d_obj = _d(cx, cz, ox, oz)
        cover = sum(1 for f in infantry if _d(cx, cz, float(f["x"]), float(f["z"])) <= float(cfg["cover_radius"])
                    and _d(float(f["x"]), float(f["z"]), ox, oz) < d_obj)
        walk = sum(_d(cx, cz, float(b["x"]), float(b["z"])) for b in guns) / max(1, len(guns))
        if walk > float(cfg["max_trip"]):
            return None
        return gain * 10.0 + 0.5 * h + 2.0 * min(cover, 3) - walk / 500.0

    def _choose(self, ox, oz, ux, uz, dist, n, terrain, foes, infantry, guns):
        cfg = self.cfg
        best = None
        base = math.atan2(uz, ux)
        steps = int(float(cfg["arc"]) // float(cfg["arc_step"]))
        rings = [dist]
        r = dist - float(cfg["ring_step"])
        while r >= float(cfg["min_distance"]):
            rings.append(r)
            r -= float(cfg["ring_step"])
        r = dist + float(cfg["ring_step"])
        while r <= max(float(cfg["max_distance"]), float(cfg.get("far_distance", cfg["max_distance"]))):
            rings.append(r)
            r += float(cfg["ring_step"])
        for ring in rings:
            for k in range(-steps, steps + 1):
                a = base + math.radians(k * float(cfg["arc_step"]))
                vx, vz = math.cos(a), math.sin(a)
                cx, cz = ox + vx * ring, oz + vz * ring
                s = self._score(cx, cz, vx, vz, n, ox, oz, terrain, foes, infantry, guns)
                if s is None:
                    continue
                s -= abs(k) * 0.2 + abs(ring - dist) / 500.0
                if best is None or s > best[0]:
                    best = (s, cx, cz, vx, vz)
        return best

    def _slot_for(self, uid):
        """WIP28: the battery's own slot; a newcomer takes the next one at an end of the line."""
        if uid in self.slots:
            return self.slots[uid]
        cx, cz, vx, vz, n = self.slot_base
        px, pz = -vz, vx
        sp = self._sp()
        k = 0
        while True:                               # the first free slot: the layout's, then alternate ends
            if k < n:
                idx = k - (n - 1) / 2.0
            else:
                m = k - n
                idx = ((n - 1) / 2.0 + 1 + m // 2) * (1 if m % 2 == 0 else -1)
            x, z = cx + px * idx * sp, cz + pz * idx * sp
            if all(_d(x, z, a, b) > sp / 2.0 for a, b in self.slots.values()):
                self.slots[uid] = (x, z)
                return self.slots[uid]
            k += 1

    def _lay_out(self, guns):
        """WIP28: one slot per battery along the new line, in the order they stand along it (no crossing)."""
        cx, cz, vx, vz = self.centre
        n = max(1, len(guns))
        self.slot_base = (cx, cz, vx, vz, n)
        px, pz = -vz, vx
        order = sorted(guns, key=lambda u: (float(u["x"]) - cx) * px + (float(u["z"]) - cz) * pz)
        self.slots = {u["id"]: sp for u, sp in zip(order, self._spots(cx, cz, vx, vz, n))}
        self.placed_at = {}

    def _guard_orders(self, state, orders, foes, infantry, busy, ox, oz):
        """WIP28: an unsupported line gets a guard: the nearest free fit brigade stands guard_ahead in front of it."""
        cfg = self.cfg
        if not cfg.get("guard") or self.centre is None:
            self.guard = None
            return [], None
        cx, cz, vx, vz = self.centre
        near = [e for e in foes if e.get("kind") in ("Infantry", "Cavalry")
                and _d(cx, cz, float(e["x"]), float(e["z"])) <= float(cfg["guard_threat"])]
        if not near or self.supported(cx, cz, ox, oz, foes, infantry):
            self.guard = None
            return [], None
        model = {o["id"] for o in orders if not o.get("auto")}
        free = [u for u in infantry if u["id"] not in busy and u["id"] not in model
                and _d(cx, cz, float(u["x"]), float(u["z"])) <= float(cfg["guard_radius"])]
        by_id = {u["id"]: u for u in free}
        g = by_id.get(self.guard)
        if g is None:
            g = min(free, key=lambda u: _d(cx, cz, float(u["x"]), float(u["z"])), default=None)
        if g is None:
            self.guard = None
            return [], None
        self.guard = g["id"]
        ref = min(near, key=lambda e: _d(cx, cz, float(e["x"]), float(e["z"])))
        # WIP29: on the flank of the line nearer the enemy, a little forward: in front of the guns it masked
        # them (61 of 207 refused counter-battery shots at Gettysburg day 2 were masked by our infantry)
        px, pz = -vz, vx
        half = (max(1, len(self.slots)) - 1) / 2.0 * self._sp() + 150.0
        side = 1.0 if (float(ref["x"]) - cx) * px + (float(ref["z"]) - cz) * pz >= 0 else -1.0
        ax, az = -vx, -vz                                    # towards the objective (the line faces it)
        gx = cx + px * side * (half + 100.0) + ax * float(cfg["guard_ahead"]) / 3.0
        gz = cz + pz * side * (half + 100.0) + az * float(cfg["guard_ahead"]) / 3.0
        if _d(float(g["x"]), float(g["z"]), gx, gz) <= float(cfg["guard_tolerance"]):
            return [], g
        return [{"cmd": "move", "id": g["id"], "x": round(gx, 1), "z": round(gz, 1), "fx": round(float(ref["x"]), 1),
                 "fz": round(float(ref["z"]), 1), "auto": True, "grand_battery_guard": True}], g

    # ---- each state ---------------------------------------------------------------------------------------
    def step(self, state, orders, terrain, column=None, plan_info=None, busy=(), stats=None, pending_moves=None):
        """Returns (ids whose order this turn is replaced, new orders)."""
        cfg = self.cfg
        self.last_lines = []
        if not cfg["enabled"] or terrain is None:
            return set(), []
        now = float(state.get("time", 0.0))
        by_order = {o["id"]: o for o in orders}
        arty = {u["id"] for u in state["units"] if u.get("kind") == "Artillery"}
        for o in orders:
            if o.get("cmd") in ("move", "limber", "fallback") and not o.get("grand_battery") and o["id"] in arty:
                # a server reflex moved it this turn, or (WIP28) the model ordered it: leave it to them a while
                self.away[o["id"]] = now
        tgt = self._target(state, column, plan_info)
        if tgt is None:
            self.target, self.centre, self.members, self.slots, self.guard = None, None, [], {}, None
            return set(), []
        name, ox, oz, ux, uz, why = tgt
        if self.target is None or self.target[0] != name:
            # WIP28: a new target still within reach of the line keeps the line; the guns only change targets
            if self.centre is None or _d(self.centre[0], self.centre[1], ox, oz) > float(cfg["retarget_reach"]):
                self.centre, self.slots = None, {}
        self.target = (name, ox, oz)
        mine, foes = split_units(state)
        from supply import known_enemies           # remembered enemies count too
        foes = [e for e in known_enemies(foes) if unit_status(e) not in DEAD_STATUSES and e.get("kind") != "Supply"]
        guns = [u for u in mine if self._fit(u, now, busy)]
        self.width_max = max([float(u.get("width") or 0.0) for u in guns] + [getattr(self, "width_max", 0.0)])
        o_own = by_order
        guns = [u for u in guns if not (u["id"] in o_own and o_own[u["id"]].get("cmd") in ("limber", "fallback", "ammo")
                                        and not o_own[u["id"]].get("grand_battery"))]
        if len(guns) < int(cfg["min_batteries"]):
            self.members = []
            return set(), []
        infantry = [u for u in mine if u.get("kind") == "Infantry" and unit_status(u) == "" and not u.get("offmap")
                    and float(u.get("morale", 0)) >= 0.6]
        ranges = sorted(float(u.get("range") or 1200.0) for u in guns)
        med = ranges[len(ranges) // 2]
        dist = min(float(cfg["max_distance"]), max(float(cfg["min_distance"]), float(cfg["range_share"]) * med))
        # already in the band, on open ground, with the objective in range: it stays and fires where it is
        good = cfg["good"] or {}
        def in_band(u):
            d = _d(float(u["x"]), float(u["z"]), ox, oz)
            return (float(cfg["min_distance"]) - 100.0 <= d <= float(cfg["max_distance"]) + 100.0
                    and d <= float(u.get("range") or 1200.0) and terrain.inside(u["x"], u["z"])
                    and terrain.name_at(u["x"], u["z"]) in good
                    and not self.exposed(float(u["x"]), float(u["z"]), ox, oz, foes, infantry))
        def threatened_at(x, z):
            return any(_d(x, z, float(e["x"]), float(e["z"])) < float(cfg["min_enemy"]) for e in foes
                       if e.get("kind") in ("Infantry", "Cavalry"))
        # WIP28: a battery settled on its slot stays min_stay_s, unless the enemy comes within min_enemy of it
        for u in guns:
            sl = self.slots.get(u["id"])
            if sl is not None and _d(float(u["x"]), float(u["z"]), sl[0], sl[1]) <= float(cfg["settle"]):
                self.placed_at.setdefault(u["id"], now)
            elif sl is None or _d(float(u["x"]), float(u["z"]), sl[0], sl[1]) > 2 * float(cfg["settle"]):
                self.placed_at.pop(u["id"], None)
        def settled(u):
            t0 = self.placed_at.get(u["id"])
            return (t0 is not None and now - t0 < float(cfg["min_stay_s"])
                    and not threatened_at(float(u["x"]), float(u["z"])))
        staying = [u for u in guns if in_band(u) or settled(u)]
        guns = [u for u in guns if u not in staying]
        n = max(1, len(guns))
        valid = False
        if self.centre is not None:
            # WIP28: a chosen line is kept until the enemy is on it (min_enemy); exposure and ground were judged
            # when it was chosen, and an unsupported line gets a guard instead of a new site
            cx, cz, vx, vz = self.centre
            valid = not any(threatened_at(sx, sz) for sx, sz in
                            list(self.slots.values()) or self._spots(cx, cz, vx, vz, n))
        if not guns:
            cx = sum(float(u["x"]) for u in staying) / len(staying)
            cz = sum(float(u["z"]) for u in staying) / len(staying)
            vn = _d(cx, cz, ox, oz) or 1.0
            if self.centre is None:
                self.centre = (cx, cz, (cx - ox) / vn, (cz - oz) / vn)
            valid = True
        if (not valid and self.centre is not None and now - self.centre_t < float(cfg["hold_s"])
                and not any(_d(sx, sz, float(e["x"]), float(e["z"])) < float(cfg["min_enemy"])
                            for sx, sz in self._spots(self.centre[0], self.centre[1], self.centre[2], self.centre[3],
                                                      n) for e in foes)):
            valid = True                          # WIP26: keep a fresh line unless the enemy is on it
        if (valid and guns and now - self.centre_t >= float(cfg["hold_s"])
                and _d(self.centre[0], self.centre[1], ox, oz) > dist + 250.0):
            # WIP26: standing off; once the infantry covers a nearer line, the batteries close in
            best = self._choose(ox, oz, ux, uz, dist, n, terrain, foes, infantry, guns)
            if best is not None and _d(best[1], best[2], ox, oz) < _d(self.centre[0], self.centre[1], ox, oz) - 250.0:
                self.centre = (best[1], best[2], best[3], best[4])
                self.centre_t = now
                self._lay_out(guns)
                if stats is not None:
                    k = "grand battery closed in behind its infantry"
                    stats[k] = stats.get(k, 0) + 1
        if not valid:
            best = self._choose(ox, oz, ux, uz, dist, n, terrain, foes, infantry, guns)
            if best is None and staying:
                cx = sum(float(u["x"]) for u in staying) / len(staying)
                cz = sum(float(u["z"]) for u in staying) / len(staying)
                vn = _d(cx, cz, ox, oz) or 1.0
                best = (0.0, cx, cz, (cx - ox) / vn, (cz - oz) / vn)   # the others join those already in place
            if best is None:
                if stats is not None:
                    k = "grand battery: no open ground 1000-1500 from the objective on the attack's side"
                    stats[k] = stats.get(k, 0) + 1
                self.centre, self.members = None, []
                return set(), []
            self.centre = (best[1], best[2], best[3], best[4])
            self.centre_t = now
            self._lay_out(guns)
            if stats is not None:
                k = "grand battery: new line chosen"
                stats[k] = stats.get(k, 0) + 1
        cx, cz, vx, vz = self.centre
        if self.slot_base is None or not self.slots:
            self._lay_out(guns)
        spots = [self._slot_for(u["id"]) for u in guns]
        defenders = [e for e in foes if _d(float(e["x"]), float(e["z"]), ox, oz) <= float(cfg["defenders_radius"])]
        visible_ids = {u["id"] for u in state["units"] if u["side"] == state["playerSide"]}
        drop, new, placed = set(), [], 0
        for u in staying:
            placed += 1
            rng = float(u.get("range") or 1200.0)
            cands = [e for e in (defenders or foes) if e["id"] in visible_ids
                     and _d(float(u["x"]), float(u["z"]), float(e["x"]), float(e["z"])) <= rng]
            if cands and not (u["id"] in by_order and by_order[u["id"]].get("cmd") == "range_attack"):
                t = min(cands, key=lambda e: _d(float(e["x"]), float(e["z"]), ox, oz))
                new.append({"cmd": "range_attack", "id": u["id"], "target": t["id"], "auto": True,
                            "grand_battery": True})
                if u["id"] in by_order:
                    drop.add(u["id"])
        for u, (sx, sz) in zip(guns, spots):
            uid = u["id"]
            if _d(float(u["x"]), float(u["z"]), sx, sz) > float(cfg["tolerance"]):
                pm = (pending_moves or {}).get(uid)
                if pm is not None and _d(float(pm[0]), float(pm[1]), sx, sz) <= float(cfg["tolerance"]):
                    if uid in by_order:
                        drop.add(uid)             # already marching there: no new order (a re-sent move re-packs)
                    continue
                new.append({"cmd": "move", "id": uid, "x": round(sx, 1), "z": round(sz, 1),
                            "fx": round(ox, 1), "fz": round(oz, 1), "auto": True, "grand_battery": True})
            else:
                placed += 1
                if uid in by_order and by_order[uid].get("cmd") == "range_attack":
                    continue                      # WIP28: the model chose its target: keep its order
                rng = float(u.get("range") or 1200.0)
                cands = [e for e in (defenders or foes) if e["id"] in visible_ids
                         and _d(float(u["x"]), float(u["z"]), float(e["x"]), float(e["z"])) <= rng]
                if not cands:
                    continue
                t = min(cands, key=lambda e: _d(float(e["x"]), float(e["z"]), ox, oz))
                new.append({"cmd": "range_attack", "id": uid, "target": t["id"], "auto": True, "grand_battery": True})
            if uid in by_order:
                drop.add(uid)
        guns = staying + guns
        n = len(guns)
        self.members = [u["id"] for u in guns]
        g_orders, g_unit = self._guard_orders(state, orders, foes, infantry, set(busy) | set(self.members), ox, oz)
        for o in g_orders:
            new.append(o)
            if o["id"] in by_order:
                drop.add(o["id"])
            if stats is not None:
                k = "grand battery: guard brigade sent to the line"
                stats[k] = stats.get(k, 0) + 1
        if stats is not None:
            k = "grand battery turns (batteries massed on the attacked objective)"
            stats[k] = stats.get(k, 0) + 1
        g = terrain.name_at(cx, cz)
        self.last_lines = [
            f"GRAND BATTERY (server): {n} batteries ({', '.join('#' + str(u['id']) for u in guns)}) massed in one line "
            f"at {cx:.0f},{cz:.0f}, {_d(cx, cz, ox, oz):.0f} from {name} on its {_dir_name(vx, vz)} side (ground {g}), "
            f"for {why}; {placed} in place and firing on its defenders, {n - placed} on the way. "
            + ("It stands off (no infantry of yours in front of it yet): bring two brigades up in front of it and it "
               "will close in. " if _d(cx, cz, ox, oz) > float(cfg["max_distance"]) + 1.0
               or not self.supported(cx, cz, ox, oz, foes, infantry) else "")
            + (f"Its guard: #{g_unit['id']} {g_unit.get('name', '')} stands on its flank nearer the enemy (server); "
               "keep it there. "
               if g_unit is not None else "")
            + "The line is kept until the enemy comes within "
            f"{float(cfg['min_enemy']):.0f} of it; do not order these batteries elsewhere (a battery you order is left "
            "to you for a while); the assault goes in once the defenders are shaken."]
        return drop, new

    def lines(self):
        return list(self.last_lines)
