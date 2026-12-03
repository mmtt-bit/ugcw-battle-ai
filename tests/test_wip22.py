"""WIP22 tests (Stones River 2026-11-22): marches round the enemy, grand battery, faster column gathering,
temperament, cavalry recon, objective names matched to the goals' keys."""

import io
import json
import math
import os
import sys
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(__file__)
SERVER = os.path.join(HERE, "..", "server")
sys.path.insert(0, SERVER)

import planner_server  # noqa: E402
import routes  # noqa: E402
import supply  # noqa: E402
import temperament  # noqa: E402
import terrain as terrain_mod  # noqa: E402
from column import AssaultColumn  # noqa: E402
from goals import _same_objective, must_take  # noqa: E402
from grand_battery import GrandBattery  # noqa: E402
from recon import Recon, line_ends  # noqa: E402


def u(uid, kind, side, x, z, hp=1500.0, morale=1.0, **kw):
    d = {"id": uid, "name": f"{kind}{uid}", "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": hp,
         "maxHp": 1500.0, "morale": morale, "fatigue": 1.0, "status": "", "dx": 0.0, "dz": 1.0, "range": 400.0,
         "chargeRange": 500.0, "stars": 1, "ammo": 1.0}
    d.update(kw)
    return d


def st(units, t=1800.0, objectives=None, goals=None):
    return {"time": t, "playerSide": "North", "units": units, "objectives": objectives or [],
            "battleGoals": goals or []}


def grid(n=100, m=100, step=50, fill="."):
    rows = [fill * n] * m
    return terrain_mod.TerrainMap({"minX": 0, "minZ": 0, "maxX": n * step, "maxZ": m * step, "step": step,
                                   "terrain": rows, "heights": ["1" * n] * m,
                                   "legend": {".": "Grass", "F": "Forest"}, "objectives": []})


def path_min_distance(start, via, end, p):
    pts = [start] + [tuple(v) for v in via] + [end]
    best = 1e9
    for a, b in zip(pts, pts[1:]):
        for k in range(21):
            t = k / 20.0
            x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            best = min(best, math.hypot(x - p[0], z - p[1]))
    return best


class Routes(unittest.TestCase):
    def setUp(self):
        supply.set_known_foes([])

    def test_march_goes_round_the_enemy(self):
        t = grid()
        me = u(1, "Infantry", "South", 500, 2500)
        foe = u(9, "Infantry", "North", 2500, 2500)
        s = st([me, foe])
        danger = routes.danger_of(s, t)
        via = routes.route(t, me, 4500, 2500, None, danger)
        self.assertTrue(via)
        self.assertGreater(path_min_distance((500, 2500), via, (4500, 2500), (2500, 2500)), 500)
        # without the enemy: straight (no gain on open grass)
        self.assertIsNone(routes.route(t, me, 4500, 2500, None, routes.danger_of(st([me]), t)))

    def test_attack_arrives(self):
        t = grid()
        me = u(1, "Infantry", "South", 500, 2500)
        foe = u(9, "Infantry", "North", 2500, 2500)
        danger = routes.danger_of(st([me, foe]), t)
        via = routes.route(t, me, 2450, 2500, None, danger)       # the march's end is on the enemy
        self.assertIsNone(via)                                     # straight in: the final zone is free

    def test_add_routes_marks_stats(self):
        t = grid()
        me = u(1, "Infantry", "South", 500, 2500)
        foe = u(9, "Infantry", "North", 2500, 2500)
        stats = {}
        out = routes.add_routes([{"cmd": "move", "id": 1, "x": 4500, "z": 2500}], st([me, foe]), t, None, stats)
        self.assertIn("path", out[0])
        self.assertTrue(any("round the enemy" in k for k in stats))


class Objectives(unittest.TestCase):
    def test_keys_match_display_names(self):
        objs = [{"name": "Nashville Pike East"}, {"name": "Nashville Pike West"}, {"name": "Franklin Road Woods"}]
        self.assertTrue(_same_objective("NashvilleTurnPikeEast", objs[0], None, objs))
        self.assertFalse(_same_objective("NashvilleTurnPikeEast", objs[1], None, objs))
        o2 = [{"name": "Marye's Heights"}, {"name": "Telegraph Road"}, {"name": "Prospect Hill"}]
        self.assertTrue(_same_objective("TelergraphRoad_Fredericksburg", o2[1], None, o2))
        self.assertTrue(_same_objective("MaryesHeights_Fredericksburg", o2[0], None, o2))
        self.assertFalse(_same_objective("MaryesHeights_Fredericksburg", o2[2], None, o2))

    def test_must_take_finds_them(self):
        objs = [{"name": "Nashville Pike East", "side": "North", "x": 0, "z": 0},
                {"name": "Nashville Pike West", "side": "South", "x": 500, "z": 0}]
        goals = [{"result": "Victory", "or": [], "and": [
            {"type": "CaptureObjectivePoint", "objective": "NashvilleTurnPikeEast", "message": "Hold Nashville Pike East"},
            {"type": "CaptureObjectivePoint", "objective": "NashvilleTurnPikeWest", "message": "Hold Nashville Pike West"}]}]
        self.assertEqual([o["name"] for o in must_take(goals, objs, "South")], ["Nashville Pike East"])


class Column:
    """Minimal running column for the grand battery: one approach from the south-west."""
    def __init__(self, name, x, z, d):
        self.active = {"objective": (name, x, z), "groups": [{"dir": d}]}

    def members(self):
        return set()


class GrandBatteryTests(unittest.TestCase):
    def setUp(self):
        supply.set_known_foes([])

    def _state(self, guns):
        foe = u(9, "Infantry", "North", 2500, 4000)
        inf = [u(20 + k, "Infantry", "South", 2300 + 200 * k, 3300) for k in range(3)]
        return st(guns + inf + [foe])

    def test_batteries_massed_in_band(self):
        t = grid()
        guns = [u(k, "Artillery", "South", 500 + 150 * k, 500, hp=200, maxHp=200, range=1600.0) for k in range(1, 4)]
        s = self._state(guns)
        g = GrandBattery()
        drop, new = g.step(s, [], t, Column("Hill", 2500, 4000, (0.0, -1.0)))
        moves = [o for o in new if o["cmd"] == "move"]
        self.assertEqual(len(moves), 3)
        for o in moves:
            d = math.hypot(o["x"] - 2500, o["z"] - 4000)
            self.assertTrue(1000 - 1 <= d <= 1500 + 1, d)
        xs = sorted(o["x"] for o in moves)
        self.assertAlmostEqual(xs[1] - xs[0], 70.0, delta=25)
        self.assertIn("GRAND BATTERY", g.lines()[0])

    def test_in_place_fires_and_fort_is_left(self):
        t = grid()
        guns = [u(1, "Artillery", "South", 2500, 2800, hp=200, maxHp=200, range=1600.0),
                u(2, "Artillery", "South", 2600, 2800, hp=200, maxHp=200, range=1600.0),
                u(3, "Artillery", "South", 900, 900, hp=200, maxHp=200, range=1600.0, fort=True)]
        s = self._state(guns)
        drop, new = GrandBattery().step(s, [], t, Column("Hill", 2500, 4000, (0.0, -1.0)))
        cmds = {(o["id"], o["cmd"]) for o in new}
        self.assertIn((1, "range_attack"), cmds)
        self.assertIn((2, "range_attack"), cmds)
        self.assertFalse(any(o["id"] == 3 for o in new))

    def test_no_target_no_orders(self):
        t = grid()
        guns = [u(k, "Artillery", "South", 500 + 150 * k, 500, hp=200, maxHp=200) for k in range(1, 4)]
        self.assertEqual(GrandBattery().step(self._state(guns), [], t, None, None), (set(), []))

    def test_marching_battery_not_resent(self):
        t = grid()
        guns = [u(k, "Artillery", "South", 500 + 150 * k, 500, hp=200, maxHp=200, range=1600.0) for k in range(1, 4)]
        s = self._state(guns)
        g = GrandBattery()
        _, new = g.step(s, [], t, Column("Hill", 2500, 4000, (0.0, -1.0)))
        pending = {o["id"]: (o["x"], o["z"], 0) for o in new if o["cmd"] == "move"}
        _, again = g.step(s, [], t, Column("Hill", 2500, 4000, (0.0, -1.0)), pending_moves=pending)
        self.assertEqual([o for o in again if o["cmd"] == "move"], [])


class ColumnGather(unittest.TestCase):
    def setUp(self):
        supply.set_known_foes([])

    def _col(self):
        mine = [u(k, "Infantry", "South", 1000 + 200 * k, 500) for k in range(1, 7)]
        foe = u(9, "Infantry", "North", 1600, 3000)
        obj = {"name": "Hill", "x": 1600, "z": 3000, "side": "North"}
        s = st(mine + [foe], objectives=[obj])
        c = AssaultColumn()
        c.command({"objective": "Hill", "from": [[1600, 500]], "go": True}, s)
        return c, s

    def test_no_resend_when_marching(self):
        c, s = self._col()
        _, first = c.orders(s, [])
        moves = {o["id"]: o for o in first if o["cmd"] == "move"}
        self.assertTrue(moves)
        pending = {i: (o["x"], o["z"], 0) for i, o in moves.items()}
        ids, again = c.orders(s, [], pending_moves=pending)
        self.assertEqual([o for o in again if o["cmd"] == "move"], [])
        self.assertTrue(set(moves) <= ids)          # still taken over: model orders replaced

    def test_goes_early_when_bleeding(self):
        c, s = self._col()
        c.orders(s, [])
        for x in s["units"]:
            if x["side"] == "South":
                x["hp"] = 1300.0                    # 13 % lost while gathering
        s["time"] += 60
        c.orders(s, [])
        self.assertEqual(c.active["phase"], "advance")


class Temperament(unittest.TestCase):
    def test_labels_and_budget(self):
        self.assertEqual(temperament.label(0.9), "reckless")
        self.assertEqual(temperament.label(0.3), "careful")
        self.assertAlmostEqual(temperament.budget(0.5), 0.33)
        self.assertAlmostEqual(temperament.budget(0.0), 0.2)
        self.assertAlmostEqual(temperament.budget(1.0), 0.5)
        self.assertTrue(temperament.spent(0.3, 0.3))
        self.assertFalse(temperament.spent(0.9, 0.6))      # reckless goes on

    def test_lines(self):
        bold = temperament.temperament_lines(0.85, 0.1)[0]
        self.assertIn("objective comes first", bold)
        careful = temperament.temperament_lines(0.25, 0.3)[0]
        self.assertIn("army comes first", careful)
        self.assertIn("LOSS BUDGET SPENT", careful)

    def test_random_general(self):
        with redirect_stdout(io.StringIO()):
            c = planner_server.apply_doctrine({"doctrine": {"aggressiveness": "random"}})
        a = c["doctrine"]["current"]
        self.assertTrue(0.2 <= a <= 0.9)
        self.assertEqual(temperament.current(c), a)
        self.assertIn("min_attack_ratio", c["plan"])
        self.assertEqual(temperament.current({"doctrine": {"aggressiveness": None}}), 0.5)


class ReconTests(unittest.TestCase):
    def setUp(self):
        supply.set_known_foes([])

    def test_scout_rides_to_an_end_and_reports(self):
        mine = [u(1, "Infantry", "South", 2500, 1000), u(2, "Infantry", "South", 2800, 1000),
                u(5, "Cavalry", "South", 2600, 700, hp=600, maxHp=600, mount="mounted")]
        foes = [u(100 + k, "Infantry", "North", 1500 + 400 * k, 2500) for k in range(6)]
        ends = line_ends(mine, foes)
        self.assertIsNotNone(ends)
        r = Recon()
        s = st(mine + foes, t=1000.0)
        r.step(s, [])                                   # first state: the clock starts
        s["time"] = 1100.0
        drop, new = r.step(s, [])
        self.assertEqual(len(new), 1)
        o = new[0]
        self.assertEqual(o["id"], 5)
        self.assertTrue(o["x"] < 1300 or o["x"] > 3700, o)          # beyond an end of the line
        self.assertGreaterEqual(min(math.hypot(o["x"] - f["x"], o["z"] - f["z"]) for f in foes), 640)
        # arrives, watches, reports
        mine[2]["x"], mine[2]["z"] = o["x"], o["z"]
        s["time"] = 1200.0
        r.step(s, [])
        s["time"] = 1300.0
        r.step(s, [])
        self.assertTrue(r.reports)
        self.assertIn("RECON", r.lines()[0])

    def test_model_order_wins(self):
        mine = [u(1, "Infantry", "South", 2500, 1000),
                u(5, "Cavalry", "South", 2600, 700, hp=600, maxHp=600)]
        foes = [u(100 + k, "Infantry", "North", 1500 + 400 * k, 2500) for k in range(6)]
        r = Recon()
        s = st(mine + foes, t=1000.0)
        r.step(s, [])
        s["time"] = 1100.0
        self.assertEqual(r.step(s, [{"cmd": "move", "id": 5, "x": 0, "z": 0}])[1], [])


class Planner(unittest.TestCase):
    def test_llm_plus_routes_round_the_enemy(self):
        supply.set_known_foes([])
        config = planner_server.load_config(os.path.join(SERVER, "config.json"))
        config["backend"] = "placeholder"
        config["assessment"] = {"enabled": False}
        config["llm_only"], config["llm_plus"] = False, True
        answer = {"reasoning": "March east.", "orders": [{"cmd": "move", "id": 1, "x": 4500, "z": 2500}]}
        commander = planner_server.Commander(config)
        users = []

        class Stub:
            supports_schema = False
            last_info = {}

            def complete(self, system, user, **kw):
                users.append(user)
                return json.dumps(answer)

        commander.backend = Stub()
        t = {"type": "terrain", "minX": 0, "minZ": 0, "maxX": 5000, "maxZ": 5000, "step": 50,
             "terrain": ["." * 100] * 100, "heights": ["1" * 100] * 100, "legend": {".": "Grass"}, "objectives": []}
        s = st([u(1, "Infantry", "South", 500, 2500), u(2, "Infantry", "South", 500, 2300),
                u(9, "Infantry", "North", 2500, 2500)])
        s["type"] = "state"
        cwd = os.getcwd()
        os.chdir(SERVER)
        try:
            with redirect_stdout(io.StringIO()):
                commander.note_terrain(t, os.devnull)
                commander.track(s)
                orders = commander.plan(s, os.devnull)
        finally:
            os.chdir(cwd)
        mv = [o for o in orders if o["id"] == 1 and o["cmd"] == "move"]
        self.assertTrue(mv and mv[0].get("path"), orders)
        self.assertIn("COMMANDER'S TEMPERAMENT", users[0])


if __name__ == "__main__":
    unittest.main()


class Wip23Column(unittest.TestCase):
    """Stones River battle log (2026-11-22): columns of 25-40 brigades, half of them 2,000-5,000 away; a new "from"
    restarted the running column; 1,600-3,100 men of 40,000 reached the charge line; no charge in 10 launches."""

    def setUp(self):
        supply.set_known_foes([])

    def _state(self):
        near = [u(k, "Infantry", "South", 1000 + 150 * k, 600) for k in range(1, 7)]
        far = [u(50 + k, "Infantry", "South", 6000 + 150 * k, 600) for k in range(1, 5)]    # 4,000+ away
        foe = u(9, "Infantry", "North", 1600, 3000)
        obj = {"name": "Hill", "x": 1600, "z": 3000, "side": "North"}
        return st(near + far + [foe], objectives=[obj])

    def test_only_near_brigades_join(self):
        s = self._state()
        c = AssaultColumn()
        c.command({"objective": "Hill", "from": [[1600, 500]], "go": True}, s)
        self.assertFalse({51, 52, 53, 54} & c.members())
        self.assertTrue(c.members())

    def test_new_from_keeps_running_column(self):
        s = self._state()
        c = AssaultColumn()
        c.command({"objective": "Hill", "from": [[1600, 500]], "go": True}, s)
        c.active["phase"] = "advance"
        msg = c.command({"objective": "Hill", "from": [[0, 3000]], "go": True}, s)
        self.assertIn("kept", msg)
        self.assertEqual(c.active["phase"], "advance")

    def test_stragglers_left_behind_at_forced_step(self):
        s = self._state()
        c = AssaultColumn()
        c.command({"objective": "Hill", "from": [[1600, 500]], "go": True}, s)
        c.orders(s, [])
        c.active["phase"], c.active["line"], c.active["since"] = "advance", 1100.0, s["time"] - 1000.0
        before = set(c.active["groups"][0]["inf"])
        stats = {}
        c.orders(s, [], None, stats)
        self.assertTrue(c.active is None or set(c.active["groups"][0]["inf"]) < before)
        self.assertTrue(any("stragglers" in k or "dissolved" in str(c.last) for k in stats) or c.active is None)

    def test_cancel_steps_back_a_little(self):
        s = self._state()
        c = AssaultColumn()
        c.command({"objective": "Hill", "from": [[1600, 500]], "go": True}, s)
        c.active["line"] = 600.0
        ids, out = c._back(s, c.members(), {x["id"]: x for x in s["units"]})
        for o in out:
            self.assertLess(math.hypot(o["x"] - 1600, o["z"] - 3000), 600 + 300 + 400)
