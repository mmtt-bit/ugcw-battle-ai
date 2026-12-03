"""WIP24 tests (Supply raid 2026-11-23): brigades kept in their works, reserves to a threatened objective, no
escort taken from its defenders, cavalry massed (raids and the model's charges), one recon rider, no strike on a
big dismounted-cavalry screen."""

import io
import os
import sys
import unittest
from contextlib import redirect_stdout

HERE = os.path.dirname(__file__)
SERVER = os.path.join(HERE, "..", "server")
sys.path.insert(0, SERVER)

import cavalry  # noqa: E402
from escort import WagonEscort  # noqa: E402
from prompting import strike_ok  # noqa: E402
from recon import Recon  # noqa: E402
from reinforce import Reinforcer  # noqa: E402
from works import fortification_lines, works_keep_filter  # noqa: E402


def u(uid, kind, side, x, z, hp=800.0, morale=1.0, **kw):
    d = {"id": uid, "name": f"{kind}{uid}", "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": hp,
         "maxHp": max(hp, 800.0) if kind == "Infantry" else hp, "morale": morale, "fatigue": 1.0, "status": "", "dx": 0.0, "dz": 1.0, "range": 400.0,
         "chargeRange": 500.0, "stars": 1, "ammo": 1.0}
    d.update(kw)
    return d


def st(units, t=3000.0, objectives=None, works=None):
    return {"time": t, "playerSide": "North", "units": units, "objectives": objectives or [],
            "fortifications": works or [], "battleGoals": []}


DEPOT = {"name": "Supply Depot", "x": 0.0, "z": 0.0, "side": "South", "radius": 500.0, "captureRange": 300.0}


class WorksKeep(unittest.TestCase):
    def test_hold_and_range_attack_dropped_in_a_work(self):
        a = u(1, "Infantry", "South", 0, 0, fort=True)
        b = u(2, "Infantry", "South", 300, 0)
        e = u(9, "Skirmish", "North", 0, 400)
        orders = [{"cmd": "hold", "id": 1}, {"cmd": "range_attack", "id": 1, "target": 9},
                  {"cmd": "hold", "id": 2}, {"cmd": "range_attack", "id": 2, "target": 9}]
        stats = {}
        out = works_keep_filter(st([a, b, e]), orders, None, stats)
        self.assertEqual([(o["cmd"], o["id"]) for o in out], [("hold", 2), ("range_attack", 2)])
        self.assertEqual(sum(stats.values()), 2)

    def test_leaving_orders_kept(self):
        a = u(1, "Infantry", "South", 0, 0, fort=True)
        orders = [{"cmd": "charge", "id": 1, "target": 9}]
        self.assertEqual(works_keep_filter(st([a]), orders), orders)
        self.assertEqual(works_keep_filter(st([a]), [{"cmd": "hold", "id": 1}], {"works_keep": False}),
                         [{"cmd": "hold", "id": 1}])


class Reinforce(unittest.TestCase):
    def setUp(self):
        self.enemy = [u(20 + i, "Skirmish", "North", -200 + 200 * i, 600, hp=600) for i in range(3)]
        self.tent = {"name": "InfantryFence1", "x": 40.0, "z": 60.0, "free": True, "hp": 3000.0, "side": "Neutral"}
        self.screen_work = {"name": "TentFortification1", "x": 40.0, "z": 60.0, "free": True, "hp": 3000.0,
                            "side": "Neutral"}

    def test_fresh_reserve_fills_the_work_on_the_objective(self):
        defender = u(1, "Infantry", "South", 0, -300, hp=600)
        reserve = u(2, "Infantry", "South", 600, -500, hp=800, morale=0.95)
        r = Reinforcer()
        with redirect_stdout(io.StringIO()):
            drop, new = r.step(st([defender, reserve] + self.enemy, objectives=[DEPOT], works=[self.tent]),
                               [{"cmd": "hold", "id": 2}])
        self.assertEqual(drop, {2})
        self.assertEqual(new[0]["cmd"], "fortify")
        self.assertEqual((new[0]["id"], new[0]["x"], new[0]["z"]), (2, 40.0, 60.0))
        self.assertTrue(any("RESERVE TO OBJECTIVE" in l for l in r.lines()))

    def test_model_move_wins_and_no_threat_no_reserve(self):
        reserve = u(2, "Infantry", "South", 600, -500)
        r = Reinforcer()
        s = st([reserve] + self.enemy, objectives=[DEPOT], works=[self.tent])
        self.assertEqual(r.step(s, [{"cmd": "move", "id": 2, "x": 0, "z": 0}]), (set(), []))
        far = [dict(e, z=4000.0) for e in self.enemy]
        self.assertEqual(r.step(st([reserve] + far, objectives=[DEPOT], works=[self.tent]), []), (set(), []))

    def test_post_in_front_without_free_work(self):
        reserve = u(2, "Infantry", "South", 600, -500)
        r = Reinforcer()
        with redirect_stdout(io.StringIO()):
            _, new = r.step(st([reserve] + self.enemy, objectives=[DEPOT]), [])
        self.assertEqual(new[0]["cmd"], "move")
        self.assertGreater(new[0]["z"], 100.0)            # in front of the depot, on the attack's side

    def test_quiet_work_moves_then_fortifies(self):
        quiet = u(3, "Infantry", "South", -1000, -800, fort=True)
        r = Reinforcer()
        s = st([quiet] + self.enemy, objectives=[DEPOT], works=[self.tent])
        with redirect_stdout(io.StringIO()):
            _, new = r.step(s, [])
        self.assertEqual((new[0]["cmd"], new[0]["id"]), ("move", 3))
        arrived = dict(quiet, x=60.0, z=40.0, fort=False)
        with redirect_stdout(io.StringIO()):
            _, new = r.step(st([arrived] + self.enemy, t=3060.0, objectives=[DEPOT], works=[self.tent]), [])
        self.assertEqual((new[0]["cmd"], new[0]["id"]), ("fortify", 3))


    def test_screen_work_for_skirmishers_only(self):
        reserve = u(2, "Infantry", "South", 600, -500)
        screen = u(4, "Skirmish", "South", -600, -500, hp=200)
        r = Reinforcer()
        with redirect_stdout(io.StringIO()):
            _, new = r.step(st([reserve, screen] + self.enemy, objectives=[DEPOT], works=[self.screen_work]), [])
        by = {o["id"]: o for o in new}
        self.assertEqual(by[2]["cmd"], "move")             # infantry: a post, never the Tent (the game refuses it)
        self.assertEqual((by[4]["cmd"], by[4]["x"]), ("fortify", 40.0))
        lines = fortification_lines(st([reserve, screen] + self.enemy, objectives=[DEPOT], works=[self.screen_work]))
        self.assertTrue(any("skirmishers only" in l for l in lines))


class EscortSparesDefenders(unittest.TestCase):
    def test_no_escort_from_a_threatened_objective(self):
        wagon = u(50, "Supply", "South", 300, -300, hp=120)
        defender = u(1, "Infantry", "South", 100, -100)
        enemy = u(20, "Skirmish", "North", 300, 600, hp=600)
        esc = WagonEscort()
        with redirect_stdout(io.StringIO()):
            orders, lines = esc.step(st([wagon, defender, enemy], objectives=[DEPOT]))
        self.assertEqual(esc.escort_ids(), set())
        far = dict(defender, x=1500.0, z=-1500.0)      # 2,100 from the depot: free to escort
        esc2 = WagonEscort()
        with redirect_stdout(io.StringIO()):
            esc2.step(st([wagon, far, enemy], objectives=[DEPOT]))
        self.assertEqual(esc2.escort_ids(), {1})


class MassedRaids(unittest.TestCase):
    def setUp(self):
        cavalry.set_terrain(None)
        self.gun = u(30, "Artillery", "North", 0, 2000, hp=300)

    def test_group_charges_together(self):
        cav = [u(10 + i, "Cavalry", "South", -300 + 300 * i, 800, hp=400) for i in range(3)]
        mem, stats = {}, {}
        with redirect_stdout(io.StringIO()):
            out = cavalry.raid_orders(st(cav + [self.gun]), [], mem, None, stats)
        self.assertEqual(sorted(o["id"] for o in out if o["cmd"] == "charge"), [10, 11, 12])
        self.assertEqual({o["target"] for o in out}, {30})

    def test_far_ones_close_up_first(self):
        cav = [u(10, "Cavalry", "South", 0, 1500, hp=400), u(11, "Cavalry", "South", 200, 1500, hp=400),
               u(12, "Cavalry", "South", 0, 300, hp=400)]
        mem = {}
        with redirect_stdout(io.StringIO()):
            out = cavalry.raid_orders(st(cav + [self.gun]), [], mem)
        cmds = {o["id"]: o["cmd"] for o in out}
        self.assertEqual(cmds, {12: "move", 10: "hold", 11: "hold"})
        closer = [cav[0], cav[1], dict(cav[2], z=1300.0)]
        with redirect_stdout(io.StringIO()):
            out = cavalry.raid_orders(st(closer + [self.gun], t=3030.0), [], mem)
        self.assertEqual(sorted(o["id"] for o in out if o["cmd"] == "charge"), [10, 11, 12])

    def test_recently_ordered_cavalry_is_not_idle(self):
        cav = [u(10 + i, "Cavalry", "South", -300 + 300 * i, 800, hp=400) for i in range(3)]
        with redirect_stdout(io.StringIO()):
            out = cavalry.raid_orders(st(cav + [self.gun]), [], {}, None, None, busy={10, 11})
        self.assertEqual([o["id"] for o in out], [12])    # a lone raid, one per turn

    def test_big_dismounted_screen_guards_the_gun(self):
        cav = [u(10, "Cavalry", "South", 0, 800, hp=400)]
        screen = u(40, "Skirmish", "North", 100, 1900, hp=600)
        self.assertEqual(cavalry.raid_targets(st(cav + [self.gun, screen])), [])
        small = dict(screen, hp=150.0)
        self.assertEqual(len(cavalry.raid_targets(st(cav + [self.gun, small]))), 1)


class MassedCharges(unittest.TestCase):
    def test_split_cavalry_charge_turned_on_the_main_target(self):
        a, b = u(20, "Skirmish", "North", 0, 500, morale=0.5), u(21, "Skirmish", "North", 1000, 500)
        inf = u(1, "Infantry", "South", 0, 0)
        c1, c2, c3 = (u(10, "Cavalry", "South", 100, 0), u(11, "Cavalry", "South", 800, 0),
                      u(12, "Cavalry", "South", 900, 0))
        orders = [{"cmd": "charge", "id": 1, "target": 20}, {"cmd": "charge", "id": 10, "target": 20},
                  {"cmd": "charge", "id": 11, "target": 21}, {"cmd": "charge", "id": 12, "target": 21}]
        with redirect_stdout(io.StringIO()):
            out = cavalry.mass_cavalry_charges(st([inf, c1, c2, c3, a, b]), orders)
        self.assertEqual({o["id"]: o["target"] for o in out}, {1: 20, 10: 20, 11: 20, 12: 20})

    def test_neighbouring_targets_kept(self):
        a, b = u(20, "Skirmish", "North", 0, 500), u(21, "Skirmish", "North", 300, 500)
        c1, c2 = u(10, "Cavalry", "South", 0, 0), u(11, "Cavalry", "South", 300, 0)
        orders = [{"cmd": "charge", "id": 10, "target": 20}, {"cmd": "charge", "id": 11, "target": 21}]
        self.assertEqual(cavalry.mass_cavalry_charges(st([c1, c2, a, b]), orders), orders)


class ReconOneRider(unittest.TestCase):
    def test_one_rider_at_a_time(self):
        mine = [u(10 + i, "Cavalry", "South", 200 * i, 0, hp=400) for i in range(4)] + \
               [u(1, "Infantry", "South", 0, -200)]
        foes = [u(20, "Infantry", "North", -1500, 2500), u(21, "Infantry", "North", 1500, 2500)]
        r = Recon()
        with redirect_stdout(io.StringIO()):
            _, new = r.step(st(mine + foes, t=0.0), [])
            _, new = r.step(st(mine + foes, t=120.0), [])
        self.assertEqual(len([o for o in new if o.get("recon")]), 1)


class StrikeScreens(unittest.TestCase):
    def test_no_strike_on_a_big_steady_screen(self):
        me = u(1, "Infantry", "South", 0, 0, hp=800)
        big = u(9, "Skirmish", "North", 0, 400, hp=746, morale=0.99)
        small = u(9, "Skirmish", "North", 0, 400, hp=200, morale=0.99)
        self.assertFalse(strike_ok(me, big, [big]))
        self.assertTrue(strike_ok(me, small, [small]))


if __name__ == "__main__":
    unittest.main()
