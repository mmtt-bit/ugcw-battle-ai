"""WIP26 tests (East Suffolk 2026-11-23): the grand battery stands off until its infantry covers it, the APPROACHES
line compares the ways in, infantry attacks go in with the odds and together."""

import io
import os
import sys
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(__file__)
SERVER = os.path.join(HERE, "..", "server")
sys.path.insert(0, SERVER)

import terrain as terrain_mod  # noqa: E402
from approaches import approach_lines  # noqa: E402
from attack_mass import AttackMass  # noqa: E402
from grand_battery import GrandBattery  # noqa: E402


def u(uid, kind, side, x, z, hp=1000.0, morale=1.0, **kw):
    d = {"id": uid, "name": f"{kind}{uid}", "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": hp,
         "maxHp": hp, "morale": morale, "fatigue": 1.0, "status": "", "range": 1200.0 if kind == "Artillery"
         else 400.0, "chargeRange": 400.0, "ammo": 1.0}
    d.update(kw)
    return d


def st(units, t=1800.0, objectives=None, works=None):
    return {"time": t, "playerSide": "North", "units": units, "objectives": objectives or [],
            "fortifications": works or [], "battleGoals": []}


def grid(rows=None, n=100, m=100, step=50, heights=None):
    rows = rows or ["." * n] * m
    return terrain_mod.TerrainMap({"minX": 0, "minZ": 0, "maxX": n * step, "maxZ": m * step, "step": step,
                                   "terrain": rows, "heights": heights or ["1" * n] * m,
                                   "legend": {".": "Grass", "F": "Forest", "~": "Water", "B": "Bridge"},
                                   "objectives": []})


class Plan:
    pass


OBJ = {"name": "Hill", "x": 1000.0, "z": 2500.0, "side": "North", "radius": 300.0}


class StandOff(unittest.TestCase):
    def _go(self, inf_x):
        t = grid()
        guns = [u(10 + i, "Artillery", "South", 4000, 2300 + 100 * i, hp=200) for i in range(3)]
        inf = [u(20 + i, "Infantry", "South", inf_x, 2400 + 150 * i) for i in range(3)]
        foes = [u(90, "Infantry", "North", 1700, 2500, hp=1300)]       # his line 700 in front of the objective
        s = st(guns + inf + foes, objectives=[OBJ])
        plan = {"mode": "ATTACK", "target": ("Hill", 1000.0, 2500.0)}
        g = GrandBattery()
        g._target = lambda state, column, plan_info: ("Hill", 1000.0, 2500.0, 1.0, 0.0, "the plan")
        with redirect_stdout(io.StringIO()):
            drop, new = g.step(s, [], t, None, plan)
        return [o for o in new if o["cmd"] == "move"], g

    def test_no_infantry_in_front_keeps_off(self):
        moves, g = self._go(inf_x=3800)
        self.assertTrue(moves)
        for o in moves:                       # behind our infantry front and 900+ from his line
            self.assertGreaterEqual(o["x"], 1700 + 900 - 1)
            self.assertGreaterEqual(o["x"], 3800 - 100 - 1)

    def test_covered_line_may_close_in(self):
        moves, g = self._go(inf_x=2300)       # three brigades 600 from his line
        self.assertTrue(moves)
        self.assertTrue(all(o["x"] > 2300 for o in moves))          # still behind the brigades
        self.assertTrue(any(o["x"] < 2700 for o in moves))          # but closer than the stand-off (2,600)


class Approaches(unittest.TestCase):
    def test_stream_and_works_side_is_worst(self):
        n = m = 100
        rows = []
        for r in range(m):
            row = ["."] * n
            if r < 60:                         # a stream across the east approach only (x = 1,500-1,550)
                row[30] = "~"
            rows.append("".join(row))
        t = grid(rows)
        army = [u(20 + i, "Infantry", "South", 3000, 2000 + 100 * i) for i in range(3)]
        works = [{"name": "InfantryTrench1", "x": 1700.0, "z": 2300.0, "occupant": 90, "free": False}]
        foe = u(90, "Infantry", "North", 1700, 2300, hp=1300, fort=True)
        lines = approach_lines(st(army + [foe], objectives=[OBJ], works=works), t)
        self.assertEqual(len(lines), 1)
        text = lines[0]
        self.assertIn("APPROACHES to Hill", text)
        best = text.split("best from the ")[1].split(";")[0]
        self.assertIn("no stream", best)
        self.assertIn("march round", text)


class Mass(unittest.TestCase):
    def setUp(self):
        self.hawk = u(90, "Infantry", "North", 1500, 2500, hp=1300, morale=0.95, fort=True, name="Hawkins")

    def test_lone_attack_on_works_is_held(self):
        a = u(1, "Infantry", "South", 2000, 2500, hp=900)
        m = AttackMass()
        stats = {}
        out = m.step(st([a, self.hawk]), [{"cmd": "attack", "id": 1, "target": 90}], stats)
        self.assertEqual([(o["cmd"], o["id"]) for o in out], [("move", 1)])
        self.assertAlmostEqual(out[0]["x"], 2600.0, places=0)     # back to 1,100 from him (WIP31: was 700)
        self.assertTrue(any("ATTACK HELD" in l and "2600 needed" in l for l in m.lines()))

    def test_enough_and_together(self):
        att = [u(i, "Infantry", "South", 2000 + (0 if i < 3 else 700), 2300 + 100 * i, hp=1000) for i in range(1, 4)]
        m = AttackMass()
        with redirect_stdout(io.StringIO()):
            out = m.step(st(att + [self.hawk]), [{"cmd": "attack", "id": i, "target": 90} for i in range(1, 4)])
        cmds = {o["id"]: o["cmd"] for o in out}
        self.assertEqual(cmds[3], "attack")                         # the far one walks
        self.assertIn(cmds[1], ("hold", "move"))                    # the near ones wait for it
        closer = [dict(a, x=2000.0) for a in att]
        with redirect_stdout(io.StringIO()):
            out = m.step(st(closer + [self.hawk], t=1860.0), [])
        self.assertEqual(sorted(o["id"] for o in out if o["cmd"] == "attack"), [1, 2, 3])

    def test_shaken_or_running_target_needs_less(self):
        a = u(1, "Infantry", "South", 2000, 2500, hp=900)
        shaken = dict(self.hawk, morale=0.3)
        out = AttackMass().step(st([a, shaken]), [{"cmd": "charge", "id": 1, "target": 90}])
        self.assertEqual(out[0]["cmd"], "move")                     # 1,300 x 2 x 0.5 = 1,300 > 900: still held
        out = AttackMass().step(st([a, dict(self.hawk, status="fallback")]),
                                [{"cmd": "charge", "id": 1, "target": 90}])
        self.assertEqual(out[0]["cmd"], "charge")

    def test_server_orders_untouched(self):
        a = u(1, "Infantry", "South", 2000, 2500, hp=900)
        orders = [{"cmd": "charge", "id": 1, "target": 90, "auto": True, "column": True}]
        self.assertEqual(AttackMass().step(st([a, self.hawk]), orders), orders)


if __name__ == "__main__":
    unittest.main()
