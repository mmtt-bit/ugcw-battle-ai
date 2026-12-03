"""Road-aware routes for long marches.

A long straight move sends a brigade through whatever lies on the line: dense woods, scrub, a ford. The game's
own path finding only avoids what cannot be crossed, so the march runs at the speed of the slowest ground. Here
the server looks for the fastest way on the terrain grid (speed from the game's tooltips, roads slightly
preferred, as a player would draw the route with the mouse) and sends it as waypoints: the plugin walks the unit
from one waypoint to the next, facing along the next leg at each bend so the brigade does not wheel back.

Only moves longer than `min_distance` get a route, and only when it saves time on the straight line (or when the
unit stands outside the playing field, as reinforcements arriving at the start of a new phase do).

WIP22 (Stones River 2026-11-22, two days, llm_plus): routes were only drawn in full mode, so in llm_plus every
march went in a straight line; the southern wing marched to the objective straight along the player's line, in
contact all the way, and brigades crossed in front of his line to reach the assault column's gathering spots.
Now (both modes) the cost of a cell near a known enemy (seen now or last seen, supply.known_enemies) is
multiplied: `danger_cost` within his fire range + `danger_margin`, `danger_inner` within the inner part. The last
`final_zone` before the destination and the first `start_zone` after the start are free (a unit in contact can
leave it, an attack must arrive). A route that keeps a march out of fire is taken even when longer, up to
`max_detour` times the straight walking time.
"""

import heapq
import math

DEFAULT_ROUTES = {
    "enabled": True,
    "min_distance": 500.0,       # shorter moves go straight
    "min_gain": 0.10,            # the route must be this much faster than the straight line (share)
    "road_preference": 0.85,     # cost factor of road / bridge cells (1 = no preference)
    "max_waypoints": 8,
    "straighten_tolerance": 1.06,  # a straight leg may cost this much more than the grid path it replaces
    "max_routes_per_turn": 24,      # WIP22: 12 before (llm_plus moves many brigades at once)
    "kinds": ["Infantry", "Artillery", "Supply", "Cavalry", "Skirmish"],
    "edge_margin": 120.0,        # a unit outside the field first walks this far inside it
    # WIP22: around the enemy
    "avoid_enemy": True,
    "danger_margin": 300.0,      # zone = the enemy's fire range (at least 350) + this (cavalry: its charge range)
    "danger_cost": 4.0,          # cost factor of a cell in that zone...
    "danger_inner": 10.0,        # ...and in its inner 60 %
    "artillery_weight": 0.5,     # enemy batteries count half (shells, not volleys), within min(range, 1000)
    "final_zone": 700.0,         # the last 700 before the destination: no danger cost (an attack has to arrive)
    "start_zone": 250.0,         # nor the first 250 (a unit in contact may walk out of it)
    "max_detour": 2.0,           # a safer route at most twice the straight walking time
}

ROAD_CELLS = ("Road", "Bridge")


class Danger:
    """WIP22: cost factor of each grid cell near known enemies (1 elsewhere)."""

    def __init__(self, terrain, foes, cfg=None):
        cfg = {**DEFAULT_ROUTES, **(cfg or {})}
        self.terrain = terrain
        self.grid = {}
        step = float(terrain.step)
        for e in foes:
            kind = e.get("kind")
            if kind not in ("Infantry", "Cavalry", "Skirmish", "Artillery"):
                continue
            if kind == "Artillery":
                radius = min(float(e.get("range") or 1000.0), 1000.0)
                weight = float(cfg["artillery_weight"])
            elif kind == "Cavalry":
                radius = float(e.get("chargeRange") or 500.0) + float(cfg["danger_margin"])
                weight = 1.0
            else:
                radius = max(float(e.get("range") or 350.0), 350.0) + float(cfg["danger_margin"])
                weight = 1.0
            c0, r0 = terrain._cell(float(e["x"]), float(e["z"]))
            n = int(radius // step) + 1
            for dr in range(-n, n + 1):
                for dc in range(-n, n + 1):
                    d = math.hypot(dc, dr) * step
                    if d > radius:
                        continue
                    k = float(cfg["danger_inner"] if d <= 0.6 * radius else cfg["danger_cost"])
                    k = 1.0 + (k - 1.0) * weight
                    key = (c0 + dc, r0 + dr)
                    if k > self.grid.get(key, 1.0):
                        self.grid[key] = k

    def __bool__(self):
        return bool(self.grid)

    def at_cell(self, c, r):
        return self.grid.get((c, r), 1.0)

    def at(self, x, z):
        return self.grid.get(self.terrain._cell(x, z), 1.0)


class _Exempt:
    """The danger field with the start and end zones of one march left free."""

    def __init__(self, danger, start, end, cfg):
        self.d, self.t = danger, danger.terrain
        self.start, self.end = start, end
        self.sz, self.fz = float(cfg["start_zone"]), float(cfg["final_zone"])

    def _free(self, x, z):
        return (math.hypot(x - self.end[0], z - self.end[1]) <= self.fz
                or math.hypot(x - self.start[0], z - self.start[1]) <= self.sz)

    def at_cell(self, c, r):
        k = self.d.at_cell(c, r)
        if k <= 1.0:
            return 1.0
        x = self.t.min_x + (c + 0.5) * self.t.step
        z = self.t.min_z + (r + 0.5) * self.t.step
        return 1.0 if self._free(x, z) else k

    def at(self, x, z):
        k = self.d.at(x, z)
        return 1.0 if k <= 1.0 or self._free(x, z) else k


def _cell_cost(terrain, name, kind, cfg):
    speed = terrain.speed_of(name, kind)
    if speed <= 0.02:
        return None                                  # impassable (deep water and the like)
    cost = 1.0 / speed
    if name in ROAD_CELLS:
        cost *= float(cfg["road_preference"])
    return cost


def grid_path(terrain, x1, z1, x2, z2, kind, cfg, danger=None):
    """A* on the terrain grid, 8 neighbours. Returns ([(x, z), ...] cell centres, cost) or (None, None).
    WIP22: `danger` (Danger or _Exempt) multiplies the cost of cells near the enemy."""
    c0, r0 = terrain._cell(x1, z1)
    c1, r1 = terrain._cell(x2, z2)
    cache = {}

    def cost_at(c, r):
        key = (c, r)
        if key not in cache:
            k = _cell_cost(terrain, terrain.legend.get(terrain.grid[r][c], "Unknown"), kind, cfg)
            if k is not None and danger is not None:
                k *= danger.at_cell(c, r)
            cache[key] = k
        return cache[key]

    best_speed = min(1.0, float(cfg["road_preference"]))
    h = lambda c, r: math.hypot(c - c1, r - r1) * best_speed
    openq = [(h(c0, r0), 0.0, c0, r0)]
    came, gbest = {}, {(c0, r0): 0.0}
    steps = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
             (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]
    while openq:
        _, g, c, r = heapq.heappop(openq)
        if (c, r) == (c1, r1):
            break
        if g > gbest.get((c, r), math.inf):
            continue
        for dc, dr, length in steps:
            nc, nr = c + dc, r + dr
            if not (0 <= nc < terrain.cols and 0 <= nr < terrain.rows):
                continue
            k = cost_at(nc, nr)
            if k is None:
                continue
            ng = g + length * 0.5 * (k + (cost_at(c, r) or k))
            if ng < gbest.get((nc, nr), math.inf):
                gbest[(nc, nr)] = ng
                came[(nc, nr)] = (c, r)
                heapq.heappush(openq, (ng + h(nc, nr), ng, nc, nr))
    if (c1, r1) not in gbest:
        return None, None
    cells, cur = [], (c1, r1)
    while cur != (c0, r0):
        cells.append(cur)
        cur = came[cur]
    cells.append((c0, r0))
    cells.reverse()
    pts = [(terrain.min_x + (c + 0.5) * terrain.step, terrain.min_z + (r + 0.5) * terrain.step) for c, r in cells]
    return pts, gbest[(c1, r1)] * terrain.step


def _leg_cost(terrain, a, b, kind, cfg, danger=None):
    """Cost of walking straight from a to b, in the same units as grid_path (distance / speed)."""
    dist = math.hypot(b[0] - a[0], b[1] - a[1])
    if dist < 1:
        return 0.0
    n = max(2, int(dist // (terrain.step / 2.0)))
    total = 0.0
    for i in range(n):
        t = (i + 0.5) / n
        name = terrain.name_at(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        k = _cell_cost(terrain, name, kind, cfg)
        if k is None:
            return math.inf
        if danger is not None:
            k *= danger.at(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        total += dist / n * k
    return total


def straighten(terrain, pts, kind, cfg, danger=None):
    """Keep only the bends: from each kept point, jump to the farthest later point whose straight leg costs no more
    than the grid path it replaces (times a small tolerance)."""
    if len(pts) <= 2:
        return pts
    prefix = [0.0]
    for a, b in zip(pts, pts[1:]):
        prefix.append(prefix[-1] + _leg_cost(terrain, a, b, kind, cfg, danger))
    tol = float(cfg["straighten_tolerance"])
    out, i = [pts[0]], 0
    while i < len(pts) - 1:
        j = len(pts) - 1
        while j > i + 1 and _leg_cost(terrain, pts[i], pts[j], kind, cfg, danger) > tol * (prefix[j] - prefix[i]) + 1.0:
            j -= 1
        out.append(pts[j])
        i = j
    return out


def route(terrain, unit, x, z, cfg=None, danger=None, stats=None):
    """Waypoints [(x, z), ...] before the final point (x, z), or None to go straight.
    WIP22: with `danger` (Danger), a march that the straight line would take through the enemy's fire goes round."""
    cfg = {**DEFAULT_ROUTES, **(cfg or {})}
    if terrain is None or not cfg["enabled"] or unit["kind"] not in cfg["kinds"]:
        return None
    ux, uz = float(unit["x"]), float(unit["z"])
    if math.hypot(x - ux, z - uz) < float(cfg["min_distance"]):
        return None
    kind = "Artillery" if unit["kind"] in ("Artillery", "Supply") else (
        "Cavalry" if unit["kind"] == "Cavalry" else "Infantry")
    outside = not terrain.inside(ux, uz) or min(ux - terrain.min_x, terrain.max_x - ux,
                                                uz - terrain.min_z, terrain.max_z - uz) < terrain.step
    start = (ux, uz)
    entry = None
    if outside:
        # reinforcements at a new phase start outside (or on the edge of) the playing field: walk in first
        m = float(cfg["edge_margin"])
        ex = min(max(ux, terrain.min_x + m), terrain.max_x - m)
        ez = min(max(uz, terrain.min_z + m), terrain.max_z - m)
        spot = terrain.nearest_passable(ex, ez)
        if spot is not None:
            entry = spot
            start = spot
    dz_ = _Exempt(danger, start, (x, z), cfg) if (danger and cfg.get("avoid_enemy", True)) else None
    if dz_ is not None and _leg_cost(terrain, start, (x, z), kind, cfg, dz_) <= _leg_cost(terrain, start, (x, z), kind, cfg) * 1.001:
        dz_ = None                                    # the straight line stays out of fire: plain route rules
    pts, cost = grid_path(terrain, start[0], start[1], x, z, kind, cfg, dz_)
    if not pts:
        return [entry] if entry else None
    pts = straighten(terrain, [start] + pts[1:-1] + [(x, z)], kind, cfg, dz_)
    straight = _leg_cost(terrain, start, (x, z), kind, cfg, dz_)
    via = pts[1:-1]
    if not entry and (not via or cost >= straight * (1.0 - float(cfg["min_gain"]))):
        return None
    if dz_ is not None:
        # a safer route, but not an endless one: walking time against the straight line
        walk = sum(_leg_cost(terrain, a, b, kind, cfg) for a, b in zip(pts, pts[1:]))
        plain = _leg_cost(terrain, start, (x, z), kind, cfg)
        if plain > 0 and walk > float(cfg["max_detour"]) * plain:
            if stats is not None:
                k = "marches left straight (the way round the enemy was too long)"
                stats[k] = stats.get(k, 0) + 1
            return None
        if stats is not None:
            k = "marches routed round the enemy's fire (WIP22)"
            stats[k] = stats.get(k, 0) + 1
    via = via[:int(cfg["max_waypoints"])]
    if entry:
        via = [entry] + via
    return [(round(px, 1), round(pz, 1)) for px, pz in via]


def danger_of(state, terrain, cfg=None):
    """WIP22: the danger field of this state (known enemies: seen now or last seen)."""
    cfg = {**DEFAULT_ROUTES, **(cfg or {})}
    if terrain is None or not cfg.get("avoid_enemy", True):
        return None
    from supply import known_enemies          # local import: supply imports nothing from here
    foes = [u for u in state.get("units", []) if u.get("side") == state.get("playerSide")
            and str(u.get("status") or "") not in ("routing", "shattered", "captured")]
    return Danger(terrain, known_enemies(foes), cfg)


def add_routes(orders, state, terrain, cfg=None, stats=None):
    """Adds "path" (waypoints before the destination) to the long moves that gain from a route."""
    cfg = {**DEFAULT_ROUTES, **(cfg or {})}
    if terrain is None or not cfg["enabled"]:
        return orders
    try:
        danger = danger_of(state, terrain, cfg)
    except Exception as e:                        # the danger field is a bonus too
        print(f"  Danger field failed: {e}")
        danger = None
    by_id = {u["id"]: u for u in state.get("units", []) if u.get("side") != state.get("playerSide")}
    done = 0
    out = []
    for o in orders:
        u = by_id.get(o.get("id"))
        if (o.get("cmd") == "move" and u is not None and "path" not in o
                and done < int(cfg["max_routes_per_turn"])):
            try:
                via = route(terrain, u, float(o["x"]), float(o["z"]), cfg, danger, stats)
            except Exception as e:                    # a route is a bonus, never a reason to lose the order
                print(f"  Route for #{u['id']} failed: {e}")
                via = None
            if via:
                o = dict(o, path=[[px, pz] for px, pz in via])
                done += 1
                if stats is not None:
                    k = "long moves sent as road-aware routes (waypoints)"
                    stats[k] = stats.get(k, 0) + 1
        out.append(o)
    return out
