"""WIP29 tests (Gettysburg day 2, 2026-12-05): the assault column fires on contact and presses after its charge,
a bold general's column is not called off at the first losses, its smoothbores go with it, charges are no longer
walked back by the strike module, and the grand battery's batteries no longer overlap."""

import os
import sys
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "server"))

import column  # noqa: E402
import supply  # noqa: E402
from grand_battery import GrandBattery  # noqa: E402
from strike import Striker  # noqa: E402
from test_smoke import soldier  # noqa: E402
from test_wip22 import Column, grid, st as gst, u as gu  # noqa: E402

NAPOLEON = {"weapon": "gun_12pdr_Napoleon", "range": 900.0}
PARROTT = {"weapon": "gun_10pdr_Parrott_Rifle_RF", "range": 1500.0}


def army(foe_x=100.0):
    o = {"name": "Gap", "x": 0.0, "z": 0.0, "side": "North"}
    mine = [soldier(k, "South", -2500 + 200 * (k % 5), -300 + 200 * (k // 5)) for k in range(1, 11)]
    mine += [soldier(22, "South", -2800, 0, kind="Artillery", **NAPOLEON),
             soldier(23, "South", -2800, 300, kind="Artillery", **PARROTT)]
    foes = [soldier(50 + k, "North", foe_x + 100 * k - 100, 100, morale=0.9) for k in range(3)]
    return {"playerSide": "North", "time": 2000.0, "objectives": [o], "units": mine + foes}


def started(cfg=None, foe_x=100.0):
    s = army(foe_x)
    col = column.AssaultColumn(cfg)
    col.command({"objective": "Gap", "from": [[-2000, 0]], "go": True}, s)
    return s, col


class ColumnFightsItsWayIn(unittest.TestCase):
    def setUp(self):
        supply.set_known_foes([])

    def test_takes_the_smoothbore_only(self):
        _, col = started()
        guns = col.active["groups"][0]["guns"]
        self.assertEqual(guns, [22])

    def test_smoothbore_spot_close_behind_the_front(self):
        _, col = started()
        g = col.active["groups"][0]
        sp = col._spots(g, 600.0, {u for u in col.members()})
        x, z = sp[22][0], sp[22][1]
        self.assertLess(abs(x), 600.0 + 160.0)              # near the ranks, not 1,100 back
        self.assertGreater(abs(z), 100.0)                    # on a flank

    def test_contact_turns_the_advance_into_fire(self):
        s, col = started(foe_x=-1150.0)                     # defenders out in front of the objective
        col.active.update({"phase": "advance", "since": 2000.0, "line": 1250.0})
        front = col.active["groups"][0]["front"][0]
        for u in s["units"]:
            if u["id"] == front:
                u["x"], u["z"] = -1500.0, 0.0                # 350-450 from the defenders
            if u["side"] == "North":
                u["hp"] = 6000.0                             # strong: no charge at once, fire first
        stats = {}
        ids, out = col.orders(s, [], None, stats)
        self.assertEqual(col.active["phase"], "prepare")
        self.assertTrue(any(o["cmd"] == "range_attack" and o["id"] == front for o in out), out)

    def test_presses_after_the_charge_then_ends_on_the_objective(self):
        s, col = started()
        col.active.update({"phase": "charge", "since": 2000.0, "line": 550.0})
        _, out = col.orders(s, [], None, {})
        self.assertTrue(any(o["cmd"] == "charge" for o in out))
        self.assertEqual(col.active["phase"], "press")
        ids = [i for g in col.active["groups"] for i in g["front"] + g["back"]]
        for u in s["units"]:                                 # the members come within reach of the defenders
            if u["id"] in ids:
                u["x"], u["z"] = -200.0, 100.0
        s["time"] += 90.0
        _, out = col.orders(s, [], None, {})
        self.assertTrue(any(o["cmd"] == "charge" for o in out), out)
        s["objectives"][0]["side"] = "South"
        s["time"] += 30.0
        col.orders(s, [], None, {})
        self.assertIsNone(col.active)
        self.assertIn("pressed home", col.last)

    def test_bold_general_cancel_refused_until_heavy_losses(self):
        s, col = started({"cancel_lock": True})
        col.active.update({"phase": "advance", "since": 2000.0, "line": 1000.0})
        msg = col.command({"cancel": True}, s)
        self.assertIn("refused", msg)
        self.assertIsNotNone(col.active)
        self.assertIn("BOLD GENERAL", col.lines(s)[0])
        for u in s["units"]:
            if u["side"] == "South" and u["kind"] == "Infantry":
                u["hp"] = 900.0                              # 40 % lost
        col.command({"cancel": True}, s)
        self.assertIsNone(col.active)

    def test_balanced_general_cancel_obeyed(self):
        s, col = started()
        col.active.update({"phase": "advance", "since": 2000.0, "line": 1000.0})
        col.command({"cancel": True}, s)
        self.assertIsNone(col.active)


class StrikeLeavesChargesAlone(unittest.TestCase):
    def test_model_and_column_charges_not_walked_back(self):
        s = army()
        sk = Striker({"auto": False})
        sk.step(s, [{"cmd": "charge", "id": 1, "target": 50, "auto": True}])
        for u in s["units"]:
            if u["id"] == 1:
                u["x"] += 400.0
        s["time"] += 300.0
        out = sk.step(s, [])
        self.assertFalse([o for o in out if o.get("strike") == "back"])


class GrandBatterySpacing(unittest.TestCase):
    def test_spacing_at_least_the_widest_battery(self):
        supply.set_known_foes([])
        t, g = grid(), GrandBattery()
        foe = gu(9, "Infantry", "North", 2500, 4000)
        inf = [gu(20 + k, "Infantry", "South", 2300 + 200 * k, 3300) for k in range(3)]
        guns = [gu(k, "Artillery", "South", 500 + 150 * k, 500, hp=200, maxHp=200, range=1600.0, width=170.0)
                for k in range(1, 4)]
        g.step(gst(guns + inf + [foe]), [], t, Column("Hill", 2500, 4000, (0.0, -1.0)))
        pts = sorted(g.slots.values())
        gaps = [((pts[i + 1][0] - pts[i][0]) ** 2 + (pts[i + 1][1] - pts[i][1]) ** 2) ** 0.5 for i in range(len(pts) - 1)]
        self.assertTrue(gaps and min(gaps) >= 199.0, gaps)


if __name__ == "__main__":
    unittest.main()
