"""WIP31 (Gettysburg campaign phases, 2026-12-05 evening): dead zone, column charge line / count / reinforcement /
cancel, scenario role by victory points, opening rush, outgunned batteries."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))

import column        # noqa: E402
import deadzone      # noqa: E402
import outgunned     # noqa: E402
import rush          # noqa: E402
import supply        # noqa: E402
import temperament   # noqa: E402


def u(i, kind, side, x, z, hp=1000.0, morale=1.0, **kw):
    d = {"id": i, "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": hp, "morale": morale,
         "fatigue": 1.0, "status": "", "name": f"U{i}", "width": 150.0,
         "range": 1300.0 if kind == "Artillery" else 400.0}
    d.update(kw)
    return d


def st(units, t=100.0, objectives=None):
    return {"type": "state", "time": t, "playerSide": "North", "units": units, "objectives": objectives or []}


class Ground:
    """Open grass everywhere except a wood for x < -2000."""
    def name_at(self, x, z):
        return "Forest" if x < -2000 else "Grass"

    def cover_of(self, name, kind="Infantry"):
        return 1.5 if name == "Forest" else 0.5

    def passable(self, x, z):
        return True

    def clamp(self, x, z):
        return x, z


def setUpModule():
    supply.KNOWN_FOES[:] = []


class ScenarioRole(unittest.TestCase):
    def test_by_victory_points(self):
        objs = lambda sides: [{"name": f"O{k}", "x": 0, "z": 0, "side": s, "victoryPoints": 500}
                              for k, s in enumerate(sides)]
        self.assertEqual(temperament.scenario_role({"playerSide": "North",
                                                    "objectives": objs(["South", "North", "North", "North"])}),
                         "attack")                         # Pickett: we hold 1 of 4
        self.assertEqual(temperament.scenario_role({"playerSide": "North",
                                                    "objectives": objs(["South", "South", "South", "North"])}),
                         "defence")
        self.assertEqual(temperament.scenario_role({"playerSide": "North",
                                                    "objectives": objs(["South", "South", "North", "North"])}),
                         "mixed")


class DeadZone(unittest.TestCase):
    def _run(self, units, a, exempt=(), terrain=None, rounds=4):
        dz = deadzone.DeadZone()
        out = None
        for k in range(rounds):
            s = st(units, t=100.0 + 30.0 * k)
            ids, out = dz.step(s, [], terrain or Ground(), a, exempt)
            if out:
                return dz, out
        return dz, out

    def test_weak_odds_step_back_out_of_range(self):
        me = u(1, "Infantry", "South", 0, 0)
        foes = [u(50, "Infantry", "North", 0, 600, hp=1500), u(51, "Infantry", "North", 200, 650, hp=1500)]
        _, out = self._run([me] + foes, a=0.5)
        self.assertEqual(out[0]["cmd"], "move")
        d = min(math.hypot(out[0]["x"] - f["x"], out[0]["z"] - f["z"]) for f in foes)
        self.assertGreaterEqual(d, 1150.0 - 1.0)

    def test_bold_general_with_the_odds_closes_in(self):
        mine = [u(1, "Infantry", "South", 0, 0), u(2, "Infantry", "South", 200, 0)]
        foes = [u(50, "Infantry", "North", 0, 600, hp=1500)]
        _, out = self._run(mine + foes, a=0.84)
        self.assertEqual({o["cmd"] for o in out}, {"attack"})
        self.assertEqual(out[0]["target"], 50)

    def test_cover_exempt_and_moving_units_left_alone(self):
        me = u(1, "Infantry", "South", -2500, 0)              # in the wood
        foe = u(50, "Infantry", "North", -2500, 600)
        _, out = self._run([me, foe], a=0.5)
        self.assertFalse(out)
        me2 = u(2, "Infantry", "South", 0, 0)
        _, out = self._run([me2, u(51, "Infantry", "North", 0, 600)], a=0.5, exempt={2})
        self.assertFalse(out)

    def test_rally_spot_moved_out_and_guard(self):
        foe = u(50, "Infantry", "North", 0, 600)
        s = st([u(1, "Infantry", "South", 0, -2000), foe])
        orders = [{"cmd": "move", "id": 1, "x": 0.0, "z": 0.0, "auto": True, "rally": True}]
        fixed = deadzone.fix_destinations(s, orders, Ground())
        self.assertGreaterEqual(math.hypot(fixed[0]["x"], fixed[0]["z"] - 600), 1150 - 1)
        dz = deadzone.DeadZone()
        dz.done[1] = 100.0
        kept = dz.guard(s, [{"cmd": "move", "id": 1, "x": 0.0, "z": 0.0, "auto": True},
                            {"cmd": "move", "id": 1, "x": 0.0, "z": 0.0}], Ground())
        self.assertEqual(kept, [{"cmd": "move", "id": 1, "x": 0.0, "z": 0.0}])   # the model's move stays


class Rush(unittest.TestCase):
    def _army(self):
        mine = [u(k, "Infantry", "South", -1200 + 150 * k, -1000) for k in range(1, 8)]
        return mine

    def test_size_by_temperament_and_careful_general_waits(self):
        obj = [{"name": "Hill", "x": 0.0, "z": 0.0, "side": "North", "victoryPoints": 500}]
        r = rush.OpeningRush()
        ids, out = r.step(st(self._army(), objectives=obj), [], 0.84)
        self.assertEqual(len(ids), 4)                         # round(1 + 3 x 0.84)
        self.assertTrue(all(o["cmd"] == "move" for o in out))
        r2 = rush.OpeningRush()
        self.assertEqual(r2.step(st(self._army(), objectives=obj), [], 0.2), (set(), []))
        r3 = rush.OpeningRush()
        self.assertEqual(len(r3.step(st(self._army(), objectives=obj), [], 0.5)[0]), 3)

    def test_defenders_found_reinforce_then_call_off(self):
        obj = [{"name": "Hill", "x": 0.0, "z": 0.0, "side": "North", "victoryPoints": 500}]
        r = rush.OpeningRush()
        army = self._army()
        r.step(st(army, objectives=obj), [], 0.5)             # 3 brigades
        # 3,000 men found: allowed 0.9 x 3,000 = 2,700 -> one more brigade joins
        foes = [u(50 + k, "Infantry", "North", 100 * k, 300) for k in range(3)]
        ids, out = r.step(st(army + foes, t=160.0, objectives=obj), [], 0.5)
        self.assertEqual(len(ids), 4)
        # 9,000 men: no reinforcement can make it up -> called off, its brigades step back
        foes = [u(50 + k, "Infantry", "North", 100 * k, 300) for k in range(9)]
        r.cfg["max_total"] = 5
        ids, out = r.step(st(army + foes, t=220.0, objectives=obj), [], 0.5)
        self.assertIsNone(r.active)
        self.assertIn("called off", r.last)
        self.assertTrue(out and all(o["cmd"] == "move" for o in out))

    def test_ends_when_the_objective_is_ours(self):
        obj = [{"name": "Hill", "x": 0.0, "z": 0.0, "side": "North", "victoryPoints": 500}]
        r = rush.OpeningRush()
        r.step(st(self._army(), objectives=obj), [], 0.8)
        obj[0]["side"] = "South"
        self.assertEqual(r.step(st(self._army(), t=300.0, objectives=obj), [], 0.8), (set(), []))
        self.assertIn("took Hill", r.last)


class Outgunned(unittest.TestCase):
    def test_outgunned_batteries_step_out_of_range(self):
        mine = [u(1, "Artillery", "South", 0, 0), u(2, "Artillery", "South", 300, 0)]
        foes = [u(50 + k, "Artillery", "North", 200 * k, 1100) for k in range(5)]
        s = st(mine + foes)
        ids, out = outgunned.outgunned_orders(s, [], None, {})
        self.assertEqual(ids, {1, 2})
        for o in out:
            near = min(math.hypot(o["x"] - f["x"], o["z"] - f["z"]) for f in foes)
            self.assertGreater(near, 1300.0)
        self.assertEqual(outgunned.outgunned_orders(s, [], None, {}, free=True), (set(), []))
        even = st(mine + foes[:3])
        self.assertEqual(outgunned.outgunned_orders(even, [], None, {}), (set(), []))


class ColumnWip31(unittest.TestCase):
    def _state(self, t=2000.0, foes_hp=1500.0, n_foes=3):
        o = {"name": "Hill", "x": 0.0, "z": 0.0, "side": "North"}
        mine = [u(k, "Infantry", "South", -900 - 160 * (k // 4), -300 + 190 * (k % 4)) for k in range(1, 9)]
        foes = [u(50 + k, "Infantry", "North", -150, -200 + 200 * k, hp=foes_hp) for k in range(n_foes)]
        return {"playerSide": "North", "time": t, "objectives": [o], "units": mine + foes}

    def _prepare(self, s):
        col = column.AssaultColumn()
        col.command({"objective": "Hill", "from": [[-2000, 0]], "go": True}, s)
        col.active["phase"], col.active["since"], col.active["line"] = "prepare", s["time"], 550.0
        return col

    def test_whole_column_counted(self):
        s = self._state()
        col = self._prepare(s)
        z = col.zone(s, (-150.0, 0.0))
        members = [x for x in s["units"] if x["id"] in col.members() and x["kind"] == "Infantry"]
        self.assertAlmostEqual(z["own"], sum(x["hp"] for x in members))   # 750-1,050 away: counted now (WIP29: within 710 only)

    def test_front_closes_to_musket_range_back_follows(self):
        s = self._state()
        col = self._prepare(s)
        ids, out = col.orders(s, [], None, {})
        g = col.active["groups"][0]
        fronts = [o for o in out if o["id"] in g["front"]]
        self.assertTrue(fronts and all(o["cmd"] == "move" for o in fronts))
        by = {x["id"]: x for x in s["units"]}
        for o in fronts:
            near = min(math.hypot(o["x"] - by[f]["x"], o["z"] - by[f]["z"]) for f in (50, 51, 52))
            self.assertLess(near, 300.0)
        self.assertTrue(any(o["cmd"] == "move" for o in out if o["id"] in g["back"]))

    def test_too_few_reinforced_before_cancel(self):
        s = self._state(foes_hp=4000.0)
        extra = [u(30 + k, "Infantry", "South", -1400, 600 + 150 * k) for k in range(3)]
        s["units"] += extra
        col = self._prepare(s)
        before = len(col.members())
        stats = {}
        col.orders(s, [], None, stats)
        self.assertGreater(len(col.members()), before)
        self.assertIn("assault columns reinforced at the charge line (too few)", stats)

    def test_model_cancel_steps_back_out_of_range(self):
        s = self._state()
        col = self._prepare(s)
        col.cfg["cancel_lock"] = False
        col.command({"cancel": True}, s)
        ids, out = col.orders(s, [{"cmd": "hold", "id": 1}], None, {})
        self.assertNotIn(1, ids)                                # the model's own order for #1 stands
        self.assertTrue(out)
        by = {x["id"]: x for x in s["units"]}
        for o in out:
            near = min(math.hypot(o["x"] - by[f]["x"], o["z"] - by[f]["z"]) for f in (50, 51, 52))
            self.assertGreaterEqual(near, 1100.0)

    def test_lock_covers_press_but_not_a_too_weak_column(self):
        s = self._state()
        col = self._prepare(s)
        col.cfg["cancel_lock"] = True
        col.active["phase"] = "press"
        self.assertIn("refused", col.command({"cancel": True}, s))
        s2 = self._state(foes_hp=6000.0)
        col2 = self._prepare(s2)
        col2.cfg["cancel_lock"] = True
        col2.active["phase"] = "press"
        self.assertIn("cancelled", col2.command({"cancel": True}, s2))

    def test_model_adds_brigades(self):
        s = self._state()
        s["units"].append(u(40, "Infantry", "South", -1600, 0))
        col = self._prepare(s)
        self.assertEqual(column.parse_directive({"assault_column": {"add": [40]}}), {"add": [40]})
        self.assertIn("#40", col.command({"add": [40]}, s))
        self.assertIn(40, col.members())


if __name__ == "__main__":
    unittest.main()
