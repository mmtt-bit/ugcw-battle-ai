"""WIP20 tests (Fredericksburg 2026-11-21, second session): encircled objectives, reach, opportunity strikes,
local advantage, wagon escorts."""

import io
import math
import os
import sys
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))

import supply  # noqa: E402
from escort import WagonEscort  # noqa: E402
from pocket import pocket_filter, pocket_lines, pocket_status, reachable  # noqa: E402
from prompting import charge_opportunities, strike_ok  # noqa: E402
from situation import local_advantage_lines, situation_lines  # noqa: E402
from strike import Striker  # noqa: E402


def u(uid, kind, side, x, z, hp=1500.0, morale=1.0, **kw):
    d = {"id": uid, "name": f"{kind}{uid}", "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": hp,
         "maxHp": max(hp, 1500.0) if kind != "Supply" else hp, "morale": morale, "fatigue": 1.0, "status": "",
         "dx": 0.0, "dz": 1.0, "range": 400.0, "chargeRange": 500.0, "stars": 1, "ammo": 1.0}
    d.update(kw)
    return d


OBJ = {"name": "Hill", "x": 0.0, "z": 0.0, "side": "South", "victoryPoints": 500, "captureRange": 200}


def st(units, t=600.0, objectives=None, left=None):
    s = {"time": t, "playerSide": "North", "units": units, "objectives": objectives if objectives is not None else [OBJ]}
    if left is not None:
        s["briefing"] = {"timeLeftS": left}
    return s


def ring(n=8, r=1000.0, start=9000, hp=1500.0):
    return [u(start + k, "Infantry", "North", r * math.cos(k * 2 * math.pi / n), r * math.sin(k * 2 * math.pi / n), hp=hp)
            for k in range(n)]


class Pocket(unittest.TestCase):
    def setUp(self):
        supply.set_known_foes([])

    def test_encircled_and_feeding_dropped(self):
        garrison = [u(1, "Infantry", "South", 0, 0), u(2, "Infantry", "South", 100, 0)]
        outside = u(3, "Infantry", "South", 3000, 0)
        s = st(garrison + [outside] + ring(7))
        status = pocket_status(s)
        self.assertTrue(status[0]["encircled"])
        self.assertEqual(status[0]["sectors"], 7)
        self.assertIsNotNone(status[0]["exit"])
        self.assertIn("OBJECTIVE ENCIRCLED", pocket_lines(status)[0])
        orders = [{"cmd": "move", "id": 3, "x": 50, "z": 50}, {"cmd": "move", "id": 1, "x": 900, "z": -900}]
        with redirect_stdout(io.StringIO()):
            kept = pocket_filter(orders, s, status)
        self.assertEqual([o["id"] for o in kept], [1])      # the garrison may break out

    def test_not_encircled_when_strong_or_open(self):
        garrison = [u(k, "Infantry", "South", 50 * k, 0) for k in range(1, 7)]
        self.assertFalse(pocket_status(st(garrison + ring(8)))[0]["encircled"])        # 1.33 to 1 only
        few = [u(1, "Infantry", "South", 0, 0)]
        half = [e for e in ring(8) if e["x"] > -1]                                       # 5 of 8 sides
        self.assertFalse(pocket_status(st(few + half))[0]["encircled"])

    def test_remembered_enemies_count(self):
        garrison = [u(1, "Infantry", "South", 0, 0)]
        supply.set_known_foes(ring(8))
        try:
            self.assertTrue(pocket_status(st(garrison))[0]["encircled"])
        finally:
            supply.set_known_foes([])

    def test_reachable(self):
        far = [u(1, "Infantry", "South", 6000, 0)]
        self.assertFalse(reachable(OBJ, st(far))[0])
        near = [u(1, "Infantry", "South", 1500, 0)]
        self.assertTrue(reachable(OBJ, st(near))[0])
        self.assertFalse(reachable(OBJ, st(near, left=1800))[0])     # 1500 / 1.1 > half of 1,800 s
        self.assertTrue(reachable(OBJ, st(near, left=6000))[0])

    def test_out_of_reach_objective_advice(self):
        # WIP28: distance alone puts an objective out of reach only while the AI holds another one
        lost = dict(OBJ, side="North")
        held = dict(OBJ, name="Ford", x=6000, z=500, side="South")
        s = st([u(1, "Infantry", "South", 6000, 0), u(9, "Infantry", "North", 7000, 0)], objectives=[lost, held])
        lines = situation_lines(s, [lost, held])
        self.assertTrue(any("OUT OF REACH" in l for l in lines), lines)
        self.assertFalse(any("RETAKE TARGET" in l for l in lines))

    def test_far_objective_in_reach_when_the_ai_holds_nothing(self):
        lost = dict(OBJ, side="North")
        s = st([u(1, "Infantry", "South", 6000, 0), u(9, "Infantry", "North", 7000, 0)], objectives=[lost])
        lines = situation_lines(s, [lost])
        self.assertFalse(any("OUT OF REACH" in l for l in lines), lines)


class Strikes(unittest.TestCase):
    def test_strike_on_shaken_isolated_unit(self):
        me = u(1, "Infantry", "South", 0, 0, stars=3)
        weak = u(9, "Infantry", "North", 0, 450, morale=0.3, stars=0)
        far = u(10, "Infantry", "North", 0, 1200, stars=0)
        self.assertTrue(strike_ok(me, weak, [weak, far]))
        lines = charge_opportunities([me], [weak, far], {"charge": 500})
        self.assertIn("STRIKE", lines[0])
        # a steady brigade within 250 of the target: no strike
        guard = u(11, "Infantry", "North", 150, 450, stars=0)
        self.assertFalse(strike_ok(me, weak, [weak, guard]))
        # a tired charger: no strike
        self.assertFalse(strike_ok(dict(me, morale=0.6), weak, [weak]))
        # in works: no strike
        self.assertFalse(strike_ok(dict(me, fort=True), weak, [weak]))

    def test_server_strike_then_walk_back(self):
        me = u(1, "Infantry", "South", 0, 300)
        other = u(2, "Infantry", "South", 0, 0)   # the objective keeps a defender
        weak = u(9, "Infantry", "North", 0, 700, morale=0.3)
        s = Striker()
        with redirect_stdout(io.StringIO()):
            out = s.step(st([me, other, weak], t=600.0), [])
        self.assertEqual([(o["cmd"], o["id"], o["target"]) for o in out], [("charge", 1, 9)])
        moved = dict(me, z=650.0)
        with redirect_stdout(io.StringIO()):
            out = s.step(st([moved, other, weak], t=700.0), [])
        self.assertEqual([(o["cmd"], o["id"]) for o in out], [("move", 1)])
        self.assertEqual((out[0]["x"], out[0]["z"]), (0.0, 300.0))

    def test_no_strike_when_model_ordered_or_busy_or_last_guard(self):
        me = u(1, "Infantry", "South", 0, 0)
        weak = u(9, "Infantry", "North", 0, 400, morale=0.3)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(Striker().step(st([me, weak]), [{"cmd": "hold", "id": 1}]), [])
            self.assertEqual(Striker().step(st([me, u(2, "Infantry", "South", 0, 50, morale=0.6), weak]), [],
                                            busy={1}), [])
            self.assertEqual(Striker().step(st([me, weak]), []), [])      # last unit on the objective


class LocalAdvantage(unittest.TestCase):
    def test_line_when_outnumbered_overall_but_strong_here(self):
        supply.set_known_foes([])
        here = [u(k, "Infantry", "South", 100 * k, 0, stars=2) for k in range(1, 4)]
        foes_here = [u(90, "Infantry", "North", 0, 900, stars=0)]
        elsewhere = [u(100 + k, "Infantry", "North", 20000 + 100 * k, 0) for k in range(10)]
        lines = local_advantage_lines(st(here + foes_here + elsewhere), [OBJ])
        self.assertEqual(len(lines), 1)
        self.assertIn("LOCAL ADVANTAGE near Hill", lines[0])
        # not outnumbered overall: no line (the posture already allows attacks)
        self.assertEqual(local_advantage_lines(st(here + foes_here), [OBJ]), [])


class Escort(unittest.TestCase):
    def setUp(self):
        self.w = u(50, "Supply", "South", 0, 0, hp=100.0)

    def test_cavalry_within_1000_gets_an_escort(self):
        guard = u(1, "Infantry", "South", 600, 0)
        horse = u(9, "Cavalry", "North", 0, 900)
        e = WagonEscort()
        with redirect_stdout(io.StringIO()):
            orders, lines = e.step(st([self.w, guard, horse], objectives=[]))
        moves = {o["id"]: o for o in orders}
        self.assertIn(1, moves)                                   # the escort takes post
        self.assertAlmostEqual(moves[1]["z"], 120.0, places=0)    # between the wagon and the threat
        self.assertIn("WAGON ESCORT", lines[0])
        self.assertEqual(e.escort_ids(), {1})
        kept = e.filter([{"cmd": "move", "id": 1, "x": 5000, "z": 5000}, {"cmd": "fallback", "id": 1}])
        self.assertEqual([o["cmd"] for o in kept], ["fallback"])

    def test_walking_infantry_is_no_threat_running_infantry_is(self):
        guard = u(1, "Infantry", "South", 600, 0)
        e = WagonEscort()
        with redirect_stdout(io.StringIO()):
            e.step(st([self.w, guard, u(9, "Infantry", "North", 0, 990)], t=600.0, objectives=[]))
            orders, _ = e.step(st([self.w, guard, u(9, "Infantry", "North", 0, 960)], t=630.0, objectives=[]))
        self.assertEqual(orders, [])                                # 30 in 30 s: walking
        with redirect_stdout(io.StringIO()):
            orders, _ = e.step(st([self.w, guard, u(9, "Infantry", "North", 0, 900)], t=640.0, objectives=[]))
        self.assertIn(1, {o["id"] for o in orders})                 # 60 in 10 s = 6 per s: running

    def test_no_escort_wagon_drives_to_the_nearest_brigade(self):
        far = u(1, "Infantry", "South", 3000, 0, morale=0.55)       # too shaken to escort, still a shelter
        e = WagonEscort()
        with redirect_stdout(io.StringIO()):
            orders, lines = e.step(st([self.w, far, u(9, "Skirmish", "North", 0, 800)], objectives=[]))
        self.assertEqual([o["id"] for o in orders], [50])
        self.assertGreater(orders[0]["x"], 2000)
        self.assertIn("WAGON IN DANGER", lines[0])

    def test_released_after_quiet(self):
        guard = u(1, "Infantry", "South", 600, 0)
        e = WagonEscort()
        with redirect_stdout(io.StringIO()):
            e.step(st([self.w, guard, u(9, "Cavalry", "North", 0, 900)], t=600.0, objectives=[]))
            e.step(st([self.w, guard], t=660.0, objectives=[]))
            self.assertEqual(e.escort_ids(), {1})
            e.step(st([self.w, guard], t=760.0, objectives=[]))
        self.assertEqual(e.escort_ids(), set())

    def test_escort_not_taken_from_contact_or_works(self):
        busy = u(1, "Infantry", "South", 600, 0)
        foe_near_it = u(8, "Infantry", "North", 600, 300)
        works = u(2, "Infantry", "South", 500, 100, fort=True)
        e = WagonEscort()
        with redirect_stdout(io.StringIO()):
            e.step(st([self.w, busy, works, foe_near_it, u(9, "Cavalry", "North", 0, -900)], objectives=[]))
        self.assertEqual(e.escort_ids(), set())


if __name__ == "__main__":
    unittest.main()
