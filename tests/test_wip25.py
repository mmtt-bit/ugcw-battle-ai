"""WIP25 tests (Suffolk 2026-11-23): the army kept off the map's edge, batteries kept in their works, artillery
works for batteries only, free works garrisoned once the enemy is in sight, PROTECT line for DestroyUnit goals."""

import io
import os
import sys
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(__file__)
SERVER = os.path.join(HERE, "..", "server")
sys.path.insert(0, SERVER)

from edge import EdgeGuard  # noqa: E402
from goals import protect_lines  # noqa: E402
from reinforce import Reinforcer  # noqa: E402
from works import fortification_lines, work_kind, works_keep_filter  # noqa: E402


def u(uid, kind, side, x, z, hp=1000.0, morale=1.0, **kw):
    d = {"id": uid, "name": f"{kind}{uid}", "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": hp,
         "maxHp": hp, "morale": morale, "fatigue": 1.0, "status": "", "range": 400.0, "chargeRange": 400.0}
    d.update(kw)
    return d


def st(units, t=3000.0, objectives=None, works=None, field=(-311.4, 541.4, 2737.1, 4346.1)):
    return {"time": t, "playerSide": "North", "units": units, "objectives": objectives or [],
            "fortifications": works or [], "battleGoals": [], "field": list(field)}


FORT = {"name": "Battery Fort", "x": 2127.0, "z": 3289.0, "side": "South", "radius": 300.0}


class Edge(unittest.TestCase):
    def test_destinations_and_waypoints_pulled_inside(self):
        g = EdgeGuard()
        s = st([u(1, "Cavalry", "South", 500, 3000)])
        orders = [{"cmd": "move", "id": 1, "x": -299.8, "z": 2690.2, "auto": True, "recon": True,
                   "path": [[326.1, 3578.9], [-223.9, 2403.9]]}]
        stats = {}
        out = g.filter(s, orders, stats=stats)
        self.assertAlmostEqual(out[0]["x"], -111.4, places=1)
        self.assertEqual(out[0]["path"][1][0], -111.4)
        self.assertEqual(out[0]["path"][0], [326.1, 3578.9])
        self.assertEqual(stats.get("moves pulled inside the field (destination or waypoint near the map edge)"), 1)

    def test_unit_seen_on_field_is_no_reinforcement(self):
        g = EdgeGuard()
        a = u(1, "Infantry", "South", 1000, 3000)
        g.note_seen(st([a]))
        stuck = dict(a, z=4344.0, offmap=True)          # the server's own edge flag
        s = st([stuck])
        self.assertEqual(g.note_seen(s), set())
        self.assertFalse(stuck["offmap"])
        out = g.filter(s, [])
        self.assertEqual((out[0]["id"], out[0].get("edge")), (1, True))
        self.assertLess(out[0]["z"], 4346.1 - 200.0)
        # a reinforcement never seen on the field stays off it, and gets no walk-back
        new = u(2, "Infantry", "South", 1000, 4344, offmap=True, offField=True)
        self.assertEqual(g.note_seen(st([new])), {2})
        self.assertEqual(g.filter(st([new]), []), [])


class BatteriesKeepTheirWorks(unittest.TestCase):
    def test_server_moves_dropped_model_orders_kept(self):
        gun = u(5087, "Artillery", "South", 2108, 3312, hp=205, fort=True)
        orders = [{"cmd": "move", "id": 5087, "x": 1738, "z": 3159, "auto": True, "gunline": True},
                  {"cmd": "limber", "id": 5087, "value": "pack", "auto": True}]
        self.assertEqual(works_keep_filter(st([gun]), orders), [])
        unpack = [{"cmd": "limber", "id": 5087, "value": "unpack", "auto": True}]
        self.assertEqual(works_keep_filter(st([gun]), unpack), unpack)
        mine = [{"cmd": "move", "id": 5087, "x": 1738, "z": 3159}]
        self.assertEqual(works_keep_filter(st([gun]), mine), mine)

    def test_artillery_works(self):
        self.assertEqual(work_kind({"name": "ArtilleryTrench1"}), "Artillery")
        self.assertEqual(work_kind({"name": "InfantryTrench1"}), "Infantry")
        inf = u(1, "Infantry", "South", 2000, 3400)
        foe = u(9, "Infantry", "North", 1400, 1800)
        w = {"name": "ArtilleryTrench1", "x": 2094.1, "z": 3359.8, "free": True, "hp": 3000.0}
        lines = fortification_lines(st([inf, foe], objectives=[FORT], works=[w]))
        self.assertTrue(any("artillery work: batteries only" in l for l in lines))


class Garrison(unittest.TestCase):
    def test_free_works_manned_when_enemy_in_sight(self):
        reserve = u(5111, "Infantry", "South", 1004, 3120)
        foe = u(9, "Infantry", "North", 1412, 1839, hp=1750)
        works = [{"name": "InfantryTrench3", "x": 1954.7, "z": 3256.1, "free": True, "hp": 3000.0},
                 {"name": "ArtilleryTrench3", "x": 2098.1, "z": 3224.6, "free": True, "hp": 3000.0}]
        r = Reinforcer()
        with redirect_stdout(io.StringIO()):
            _, new = r.step(st([reserve, foe], objectives=[FORT], works=works), [])
        self.assertEqual([(o["cmd"], o["x"]) for o in new], [("fortify", 1954.7)])
        # no free work: a garrison sends nobody to a post
        r2 = Reinforcer()
        with redirect_stdout(io.StringIO()):
            _, new = r2.step(st([reserve, foe], objectives=[FORT], works=works[1:]), [])
        self.assertEqual(new, [])


class Protect(unittest.TestCase):
    def test_destroy_unit_goals_named(self):
        goals = [{"result": "Victory", "and": [
            {"type": "CaptureObjectivePoint", "state": False, "message": "Hold Battery Fort"},
            {"type": "DestroyUnit", "state": False, "message": "Eliminate Caskie"},
            {"type": "DestroyUnit", "state": True, "message": "Eliminate Dearing"}]}]
        s = st([u(5087, "Artillery", "South", 0, 0, name="Caskie", fort=True),
                u(5083, "Artillery", "South", 0, 0, name="Dearing")])
        lines = protect_lines(goals, s)
        self.assertEqual(len(lines), 1)
        self.assertIn("#5087 Caskie (artillery, in a work)", lines[0])
        self.assertNotIn("Dearing", lines[0])


if __name__ == "__main__":
    unittest.main()
