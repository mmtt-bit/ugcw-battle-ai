"""WIP21 tests (Parker's Crossroads 2026-11-22): reinforcements at the map edge, divided enemy, ammunition without
a wagon, batteries out of the woods, early rotation, rally away from cavalry, one force-ratio format."""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(__file__)
SERVER = os.path.join(HERE, "..", "server")
sys.path.insert(0, SERVER)

import planner_server  # noqa: E402
import prompting  # noqa: E402
import supply  # noqa: E402
import terrain as terrain_mod  # noqa: E402
from ammo_economy import economy_filter, economy_lines, no_supply  # noqa: E402
from detail import DefeatInDetail, groups, plan_detail  # noqa: E402
from exchange import force_lines  # noqa: E402
from gunline import GunLine  # noqa: E402
from ratio import ratio_of, ratio_text  # noqa: E402
from relief import rally_spot, DEFAULT_RELIEF  # noqa: E402
from rotation import Rotator  # noqa: E402
from situation import situation_lines  # noqa: E402


def u(uid, kind, side, x, z, hp=1500.0, morale=1.0, **kw):
    d = {"id": uid, "name": f"{kind}{uid}", "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": hp,
         "maxHp": 1500.0, "morale": morale, "fatigue": 1.0, "status": "", "dx": 0.0, "dz": 1.0, "range": 400.0,
         "chargeRange": 500.0, "stars": 1, "ammo": 1.0}
    d.update(kw)
    return d


def st(units, t=1800.0, objectives=None):
    return {"time": t, "playerSide": "North", "units": units, "objectives": objectives or []}


def grid(rows, legend=None, step=100):
    """A terrain map from rows of letters (row 0 = z 0)."""
    legend = legend or {".": "Grass", "F": "DenseForest", "f": "Forest"}
    n = len(rows[0])
    return terrain_mod.TerrainMap({"minX": 0, "minZ": 0, "maxX": n * step, "maxZ": len(rows) * step, "step": step,
                                   "terrain": rows, "heights": ["1" * n] * len(rows), "legend": legend,
                                   "objectives": []})


class Ratio(unittest.TestCase):
    def test_one_format(self):
        self.assertEqual(ratio_text(1600, 1000), "you lead 1.6 to 1")
        self.assertEqual(ratio_text(1000, 2300), "you are outnumbered 2.3 to 1")
        self.assertEqual(ratio_text(1000, 1050), "even (1.0 to 1)")
        self.assertEqual(ratio_text(1000, 0), "no enemy seen")
        self.assertEqual(ratio_of(0.5), "you are outnumbered 2.0 to 1")
        self.assertEqual(ratio_of(float("inf")), "no enemy seen")

    def test_force_balance_and_sectors_use_it(self):
        units = [u(k, "Infantry", "South", 1000 + 100 * k, 1000) for k in range(1, 4)]
        units += [u(100 + k, "Infantry", "North", 1000 + 100 * k, 1400) for k in range(1, 8)]
        lines = situation_lines(st(units), [])
        self.assertTrue(any("FORCE BALANCE" in l and "you are outnumbered" in l for l in lines), lines)
        self.assertFalse(any("ratio 0." in l for l in lines))
        sec = force_lines(st(units))
        self.assertTrue(all("to 1" not in l or "OUTNUMBERED" in l or "you lead" in l for l in sec), sec)


class OffMap(unittest.TestCase):
    def test_sanitize_drops_orders_to_units_off_the_field(self):
        s = st([u(1, "Infantry", "South", 100, 100, offmap=True), u(2, "Infantry", "South", 900, 900),
                u(9, "Infantry", "North", 2000, 2000)])
        stats = {}
        out = prompting.sanitize([{"cmd": "move", "id": 1, "x": 500, "z": 500},
                                  {"cmd": "move", "id": 2, "x": 1000, "z": 1000}], s, 10, stats=stats)
        self.assertEqual([o["id"] for o in out], [2])
        self.assertTrue(any("off the field" in k for k in stats))

    def test_unit_table_says_entering(self):
        s = st([u(1, "Infantry", "South", 100, 100, offmap=True), u(9, "Infantry", "North", 2000, 2000)])
        text = prompting.build_user_prompt(s, [], [])
        self.assertIn("ENTERING THE FIELD", text)


class Planner(unittest.TestCase):
    def _commander(self, answer=None):
        config = planner_server.load_config(os.path.join(SERVER, "config.json"))
        config["backend"] = "placeholder"
        config["assessment"] = {"enabled": False}
        config["llm_only"], config["llm_plus"] = False, True
        commander = planner_server.Commander(config)
        users = []

        class Stub:
            supports_schema = False
            last_info = {}

            def complete(self, system, user, **kw):
                users.append(user)
                return json.dumps(answer or {"reasoning": "Hold.", "orders": []})

        commander.backend = Stub()
        return commander, users

    def _plan(self, commander, state):
        cwd = os.getcwd()
        os.chdir(SERVER)
        try:
            with redirect_stdout(io.StringIO()):
                commander.track(state)
                return commander.plan(state, os.devnull)
        finally:
            os.chdir(cwd)

    def test_llm_plus_sends_nothing_to_a_unit_off_the_field(self):
        answer = {"reasoning": "Bring the reinforcement in.", "orders": [{"cmd": "move", "id": 7, "x": 2000, "z": 3000}]}
        commander, _ = self._commander(answer)
        s = st([u(k, "Infantry", "South", 1000 + 60 * k, 3500) for k in range(1, 4)]
               + [u(7, "Infantry", "South", 1000, 3000, offField=True)]
               + [u(5001, "Infantry", "North", 1000, 3900)])
        s["type"] = "state"
        orders = self._plan(commander, s)
        self.assertFalse(any(o["id"] == 7 for o in orders), orders)

    def test_two_brigades_on_one_spot_do_not_crash_the_turn(self):
        commander, _ = self._commander()
        s = st([u(1, "Infantry", "South", 1000, 3500), u(2, "Infantry", "South", 1000, 3500),
                u(3, "Infantry", "South", 1200, 3500), u(5001, "Infantry", "North", 1000, 3900),
                u(5002, "Infantry", "North", 1300, 3900)])
        s["type"] = "state"
        self._plan(commander, s)            # TypeError in exchange._line_geometry before WIP21

    def test_prompt_has_concentrate_and_no_supply(self):
        supply.set_known_foes([])
        commander, users = self._commander()
        mine = [u(k, "Infantry", "South", 3000 + 120 * k, 3000) for k in range(1, 9)]
        near = [u(100 + k, "Infantry", "North", 3000 + 120 * k, 3700, hp=900) for k in range(1, 4)]
        far = [u(200 + k, "Infantry", "North", 3000 + 120 * k, 6500) for k in range(1, 5)]
        s = st(mine + near + far)
        s["type"] = "state"
        self._plan(commander, s)
        self.assertTrue(users)
        self.assertIn("CONCENTRATE", users[0])
        self.assertIn("NO SUPPLY WAGON", users[0])


class Detail(unittest.TestCase):
    def setUp(self):
        supply.set_known_foes([])

    def test_groups(self):
        units = [u(1, "Infantry", "North", 0, 0), u(2, "Infantry", "North", 500, 0), u(3, "Infantry", "North", 3000, 0)]
        self.assertEqual(sorted(len(g) for g in groups(units, 700)), [1, 2])

    def test_divided_enemy_gives_target_and_screen(self):
        mine = [u(k, "Infantry", "South", 120 * k, 0) for k in range(1, 9)]          # 8 x 1500
        a = [u(100 + k, "Infantry", "North", 120 * k, 700, hp=1000, morale=0.7) for k in range(1, 5)]
        b = [u(200 + k, "Infantry", "North", 120 * k, 2000) for k in range(1, 5)]   # fresh, 1,300 beyond
        best = plan_detail(st(mine + a + b))
        self.assertIsNotNone(best)
        self.assertEqual({e["id"] for e in best["target"]}, {101, 102, 103, 104})
        self.assertTrue(best["screen"])
        self.assertGreaterEqual(best["ratio"], 1.15)
        lines, _ = DefeatInDetail().step(st(mine + a + b))
        self.assertIn("CONCENTRATE", lines[0])
        self.assertIn("you lead", lines[0])

    def test_one_army_gives_nothing(self):
        mine = [u(k, "Infantry", "South", 120 * k, 0) for k in range(1, 9)]
        foes = [u(100 + k, "Infantry", "North", 300 * k, 900) for k in range(1, 8)]
        self.assertIsNone(plan_detail(st(mine + foes)))

    def test_too_weak_gives_nothing(self):
        mine = [u(k, "Infantry", "South", 120 * k, 0) for k in range(1, 4)]
        a = [u(100 + k, "Infantry", "North", 120 * k, 700) for k in range(1, 5)]
        b = [u(200 + k, "Infantry", "North", 120 * k, 3000) for k in range(1, 5)]
        self.assertIsNone(plan_detail(st(mine + a + b)))

    def test_target_kept_between_turns(self):
        mine = [u(k, "Infantry", "South", 120 * k, 0) for k in range(1, 9)]
        a = [u(100 + k, "Infantry", "North", 120 * k, 700, hp=1000, morale=0.7) for k in range(1, 5)]
        b = [u(200 + k, "Infantry", "North", 120 * k, 3000) for k in range(1, 5)]
        dd = DefeatInDetail()
        _, first = dd.step(st(mine + a + b))
        for e in b:
            e["z"] -= 200                       # the other group closes in
        lines, again = dd.step(st(mine + a + b))
        self.assertEqual({e["id"] for e in again["target"]}, {e["id"] for e in first["target"]})
        self.assertIn("closing in", lines[0])


class AmmoEconomy(unittest.TestCase):
    def test_no_wagon_line_and_long_shots_dropped(self):
        bat = u(1, "Artillery", "South", 0, 0, hp=200, ammo=0.3, range=1600.0)
        inf = u(2, "Infantry", "South", 100, 0, ammo=0.2)
        far = u(9, "Infantry", "North", 0, 1200)
        near = u(10, "Infantry", "North", 0, 600)
        s = st([bat, inf, far, near])
        self.assertTrue(no_supply(s))
        self.assertIn("NO SUPPLY WAGON", economy_lines(s)[0])
        orders = [{"cmd": "range_attack", "id": 1, "target": 9}, {"cmd": "range_attack", "id": 1, "target": 10},
                  {"cmd": "range_attack", "id": 2, "target": 10}]
        kept = economy_filter(orders, s)
        self.assertEqual([(o["id"], o["target"]) for o in kept], [(1, 10), (2, 10)])

    def test_with_a_wagon_nothing_changes(self):
        s = st([u(1, "Artillery", "South", 0, 0, hp=200), u(3, "Supply", "South", -500, 0, hp=100),
                u(9, "Infantry", "North", 0, 1200)])
        self.assertEqual(economy_lines(s), [])
        orders = [{"cmd": "range_attack", "id": 1, "target": 9}]
        self.assertEqual(economy_filter(orders, s), orders)


class GunLineTests(unittest.TestCase):
    def test_battery_leaves_the_woods_for_clear_ground_behind_infantry(self):
        # z 0..900 forest band at the bottom, grass from z 1000 up; enemy north at z 2200
        rows = ["FFFFFFFFFFFFFFFFFFFF"] * 9 + ["...................."] * 21
        t = grid(rows)
        bat = u(1, "Artillery", "South", 1000, 700, hp=200, range=1600.0)
        inf = u(2, "Infantry", "South", 1000, 1500)
        foe = u(9, "Infantry", "North", 1000, 2200)
        g = GunLine()
        self.assertEqual(g.step(st([bat, inf, foe], t=1000.0), [], t)[1], [])     # first seen: dwell starts
        drop, new = g.step(st([bat, inf, foe], t=1200.0), [], t)
        self.assertEqual(len(new), 1)
        o = new[0]
        self.assertEqual(t.name_at(o["x"], o["z"]), "Grass")
        self.assertLess(abs(o["z"] - 700), 650)
        # cooldown: no second move at once
        self.assertEqual(g.step(st([bat, inf, foe], t=1230.0), [], t)[1], [])

    def test_no_move_without_infantry_screen_or_with_own_order(self):
        rows = ["FFFFFFFFFFFFFFFFFFFF"] * 9 + ["...................."] * 21
        t = grid(rows)
        bat = u(1, "Artillery", "South", 1000, 700, hp=200, range=1600.0)
        foe = u(9, "Infantry", "North", 1000, 2200)
        g = GunLine()
        g.step(st([bat, foe], t=1000.0), [], t)
        self.assertEqual(g.step(st([bat, foe], t=1200.0), [], t)[1], [])         # nobody in front of it
        inf = u(2, "Infantry", "South", 1000, 1500)
        g2 = GunLine()
        g2.step(st([bat, inf, foe], t=1000.0), [], t)
        self.assertEqual(g2.step(st([bat, inf, foe], t=1200.0), [{"cmd": "limber", "id": 1}], t)[1], [])


class RotationTests(unittest.TestCase):
    def test_shaken_brigade_swaps_with_fresh_one(self):
        shaken = u(1, "Infantry", "South", 0, 0, morale=0.45)
        fresh = u(2, "Infantry", "South", 0, -700)
        foe = u(9, "Infantry", "North", 0, 400)
        r = Rotator()
        drop, new = r.rotate(st([shaken, fresh, foe]), [{"cmd": "hold", "id": 1}])
        self.assertEqual(drop, {1, 2})
        by = {o["id"]: o for o in new}
        self.assertEqual((by[2]["x"], by[2]["z"]), (0.0, 0.0))
        self.assertLess(by[1]["z"], 0)
        # cooldown: nothing next turn
        self.assertEqual(r.rotate(st([shaken, fresh, foe], t=1830.0), [])[1], [])

    def test_cover_holds_longer_and_model_moves_are_kept(self):
        shaken = u(1, "Infantry", "South", 0, 0, morale=0.5)
        fresh = u(2, "Infantry", "South", 0, -700)
        foe = u(9, "Infantry", "North", 0, 400)
        r = Rotator(ground_at=lambda x, z: "Forest")
        self.assertEqual(r.rotate(st([shaken, fresh, foe]), [])[1], [])            # 0.5 in forest: stays
        r2 = Rotator()
        self.assertEqual(r2.rotate(st([shaken, fresh, foe]), [{"cmd": "move", "id": 1, "x": 0, "z": -300}])[1], [])

    def test_shaken_unit_goes_behind_a_steady_brigade_when_cavalry_is_near(self):
        shaken = u(1, "Infantry", "South", 0, 0, morale=0.3)
        steady = u(2, "Infantry", "South", 0, -800)
        horse = u(9, "Cavalry", "North", 0, 500, hp=600)
        drop, new = Rotator().cavalry_rally(st([shaken, steady, horse]), [])
        self.assertEqual(drop, {1})
        self.assertLess(new[0]["z"], -800)                     # past the steady brigade, away from the horse
        # dismounted cavalry is no charge threat
        horse["mount"] = "dismounted"
        self.assertEqual(Rotator().cavalry_rally(st([shaken, steady, horse]), [])[1], [])

    def test_rally_spot_avoids_cavalry(self):
        rows = ["...................."] * 30
        t = grid(rows)
        me = u(1, "Infantry", "South", 1000, 1500, morale=0.2)
        foe = u(9, "Infantry", "North", 1000, 1800)
        horse = u(10, "Cavalry", "North", 1000, 1000, hp=600)     # waiting straight behind
        spot = rally_spot(me, foe, t, DEFAULT_RELIEF, force=True, foes=[foe, horse])
        if spot is not None:
            self.assertGreaterEqual(((spot[0] - 1000) ** 2 + (spot[1] - 1000) ** 2) ** 0.5, 700)


if __name__ == "__main__":
    unittest.main()
