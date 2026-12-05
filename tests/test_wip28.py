"""WIP28 tests (Second Winchester 2026-12-04): a grand battery that stays put (kept line, own slots, model orders
respected, a guard brigade), the general chosen for the scenario's role, far objectives in reach for an AI that
holds none, and the reinforcement entry point when the game leaves startFormation at (0, 0)."""

import math
import os
import random
import sys
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "server"))

import supply  # noqa: E402
import temperament  # noqa: E402
from grand_battery import GrandBattery  # noqa: E402
from schedule import ArrivalSchedule  # noqa: E402
from test_wip22 import Column, grid, st, u  # noqa: E402

HILL = ("Hill", 2500, 4000, (0.0, -1.0))


def guns3():
    return [u(k, "Artillery", "South", 500 + 150 * k, 500, hp=200, maxHp=200, range=1600.0) for k in range(1, 4)]


def moves(new):
    return {o["id"]: (o["x"], o["z"]) for o in new if o["cmd"] == "move" and o.get("grand_battery")}


class GrandBatteryStaysPut(unittest.TestCase):
    def setUp(self):
        supply.set_known_foes([])

    def test_each_battery_keeps_its_slot_when_another_arrives(self):
        t, g = grid(), GrandBattery()
        foe = u(9, "Infantry", "North", 2500, 4000)
        inf = [u(20 + k, "Infantry", "South", 2300 + 200 * k, 3300) for k in range(3)]
        guns = guns3()
        _, new = g.step(st(guns + inf + [foe]), [], t, Column(*HILL))
        first = moves(new)
        self.assertEqual(len(first), 3)
        x, z = first[1]
        guns[0] = dict(guns[0], x=x, z=z)                     # battery 1 has arrived
        _, new2 = g.step(st(guns + inf + [foe], t=1860.0), [], t, Column(*HILL))
        second = moves(new2)
        self.assertNotIn(1, second)
        for k in (2, 3):
            if k in second:
                self.assertLess(math.hypot(second[k][0] - first[k][0], second[k][1] - first[k][1]), 1.0)

    def test_line_kept_when_the_infantry_moves_away(self):
        t, g = grid(), GrandBattery()
        foe = u(9, "Infantry", "North", 2500, 4000)
        inf = [u(20 + k, "Infantry", "South", 2300 + 200 * k, 3300) for k in range(3)]
        g.step(st(guns3() + inf + [foe]), [], t, Column(*HILL))
        centre = g.centre
        gone = [dict(i, x=i["x"] - 2000, z=500) for i in inf]
        g.step(st(guns3() + gone + [foe], t=1900.0), [], t, Column(*HILL))
        self.assertEqual(g.centre, centre)

    def test_new_line_when_the_enemy_is_on_it(self):
        t, g = grid(), GrandBattery()
        foe = u(9, "Infantry", "North", 2500, 4000)
        inf = [u(20 + k, "Infantry", "South", 2300 + 200 * k, 3300) for k in range(3)]
        g.step(st(guns3() + inf + [foe]), [], t, Column(*HILL))
        cx, cz = g.centre[0], g.centre[1]
        raider = u(10, "Cavalry", "North", cx + 100, cz)
        g.step(st(guns3() + inf + [foe, raider], t=1900.0), [], t, Column(*HILL))
        self.assertNotEqual((g.centre[0], g.centre[1]), (cx, cz))

    def test_battery_ordered_by_the_model_is_left_to_it(self):
        t, g = grid(), GrandBattery()
        foe = u(9, "Infantry", "North", 2500, 4000)
        inf = [u(20 + k, "Infantry", "South", 2300 + 200 * k, 3300) for k in range(3)]
        s = st(guns3() + inf + [foe])
        mine = [{"cmd": "limber", "id": 1, "value": "unpack"}]
        drop, new = g.step(s, mine, t, Column(*HILL))
        self.assertNotIn(1, moves(new))
        self.assertNotIn(1, drop)
        _, later = g.step(st(guns3() + inf + [foe], t=1900.0), [], t, Column(*HILL))
        self.assertNotIn(1, moves(later))                    # still left to the model (release_s)

    def test_unsupported_line_gets_a_guard(self):
        t, g = grid(), GrandBattery({"stand_off": 0.0, "front_margin": 5000.0})
        foe = u(9, "Infantry", "North", 2500, 4000)
        behind = [u(30, "Infantry", "South", 2000, 2000)]    # no infantry in front of the line
        _, new = g.step(st(guns3() + behind + [foe]), [], t, Column(*HILL))
        guard = [o for o in new if o.get("grand_battery_guard")]
        self.assertIn([o["id"] for o in guard], ([30], []))   # sent, or already at its post
        self.assertIn("Its guard: #30", g.lines()[0])
        if guard:                                            # WIP29: on a flank, not in front of the guns
            cx, cz, vx, vz = g.centre
            ahead = (guard[0]["x"] - cx) * -vx + (guard[0]["z"] - cz) * -vz
            self.assertLess(ahead, 100.0)


class RoleTemperament(unittest.TestCase):
    OBJ = {"name": "Town", "x": 0, "z": 0, "victoryPoints": 500}

    def test_roles(self):
        self.assertEqual(temperament.scenario_role({"playerSide": "North", "objectives": [dict(self.OBJ, side="North")]}),
                         "attack")
        self.assertEqual(temperament.scenario_role({"playerSide": "North", "objectives": [dict(self.OBJ, side="South")]}),
                         "defence")
        both = [dict(self.OBJ, side="South"), dict(self.OBJ, name="Ford", side="North")]
        self.assertEqual(temperament.scenario_role({"playerSide": "North", "objectives": both}), "mixed")
        self.assertEqual(temperament.scenario_role({"playerSide": "North", "objectives": []}), "mixed")

    def test_draw_in_the_role_range(self):
        rng = random.Random(1)
        for _ in range(20):
            self.assertGreaterEqual(temperament.role_aggressiveness("attack", "random", rng=rng), 0.65)
            self.assertLessEqual(temperament.role_aggressiveness("defence", "random", rng=rng), 0.45)
        self.assertEqual(temperament.role_aggressiveness("attack", "scenario"), 0.78)

    def test_commander_draws_for_the_role(self):
        import planner_server as P
        cfg = P.load_config(os.path.join(HERE, "..", "server", "config.json"))
        cfg["backend"] = "placeholder"
        cfg.setdefault("doctrine", {})["aggressiveness"] = "random"
        cmd = P.Commander(P.apply_doctrine(cfg))
        cmd.set_role_temperament({"playerSide": "North", "objectives": [dict(self.OBJ, side="North")]})
        self.assertGreaterEqual(temperament.current(cmd.config), 0.65)
        self.assertEqual(cmd.role, "attack")


class ScheduleEntry(unittest.TestCase):
    def test_zero_start_uses_the_units(self):
        s = ArrivalSchedule()
        g = {"source": "controller", "fired": False, "fireIn": 600, "start": [0.0, 0.0],
             "units": [{"id": 1, "name": "A", "kind": "Infantry", "men": 1000, "x": 400, "z": 6000},
                       {"id": 2, "name": "B", "kind": "Infantry", "men": 1000, "x": 600, "z": 6000}]}
        state = {"time": 0.0, "playerSide": "North", "units": [u(5, "Infantry", "South", 0, 0)], "objectives": [],
                 "reinforcements": [g]}
        s.update(state)
        self.assertIn("entering at (500, 6000)", "\n".join(s.lines(state, [])))


if __name__ == "__main__":
    unittest.main()
