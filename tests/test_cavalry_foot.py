"""Tests for the cavalry_foot server reflex (dismount under infantry fire,
fallback on foot, remount, ride away)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))

from cavalry_foot import CavalryFoot  # noqa: E402


def cav(uid=10, x=0.0, z=0.0, hp=700.0, morale=1.0, ammo=1.0, mount="mounted", status="", **kw):
    u = {"id": uid, "name": f"Cav{uid}", "side": "South", "kind": "Cavalry", "x": x, "z": z,
         "hp": hp, "maxHp": 700.0, "morale": morale, "ammo": ammo, "status": status,
         "mount": mount, "canDismount": True, "dx": 0.0, "dz": 1.0, "range": 340.0}
    u.update(kw)
    return u


def foe(uid=90, x=0.0, z=300.0, kind="Infantry", hp=1000.0, **kw):
    u = {"id": uid, "name": f"Foe{uid}", "side": "North", "kind": kind, "x": x, "z": z,
         "hp": hp, "maxHp": 1500.0, "morale": 1.0, "ammo": 1.0, "status": "", "range": 400.0}
    u.update(kw)
    return u


def wagon(uid=50, x=0.0, z=-2000.0):
    return {"id": uid, "name": "Wagon", "side": "South", "kind": "Supply", "x": x, "z": z,
            "hp": 50.0, "maxHp": 50.0, "morale": 1.0, "ammo": 1.0, "status": "", "supplyRange": 450.0}


def state(t, *units):
    return {"time": t, "playerSide": "North", "units": list(units)}


def cmds(orders):
    return [(o["cmd"], o.get("value")) for o in orders]


class CavalryFootTests(unittest.TestCase):
    def setUp(self):
        self.r = CavalryFoot({"cavalry_foot": {}}, ground_at=lambda x, z: "Forest")

    def under_fire(self, t0=0.0, **kw):
        """Two states with 20 men lost and enemy infantry 300 away."""
        self.r.step(state(t0, cav(hp=700.0, **kw), foe()))
        return self.r.step(state(t0 + 30, cav(hp=680.0, **kw), foe()))

    def test_dismounts_in_cover_under_infantry_fire(self):
        self.assertEqual(cmds(self.under_fire()), [("mount", "dismount")])

    def test_no_dismount_without_losses(self):
        self.r.step(state(0, cav(), foe()))
        self.assertEqual(self.r.step(state(30, cav(), foe())), [])

    def test_artillery_fire_alone_does_not_dismount(self):
        far = foe(z=1500.0)                       # infantry out of range; losses come from guns
        self.r.step(state(0, cav(hp=700.0), far))
        self.assertEqual(self.r.step(state(30, cav(hp=650.0), far)), [])

    def test_open_ground_rides_away_instead(self):
        r = CavalryFoot({}, ground_at=lambda x, z: "Grass")
        r.step(state(0, cav(hp=700.0), foe()))
        out = r.step(state(30, cav(hp=680.0), foe()))
        self.assertEqual(cmds(out), [("move", None)])
        self.assertLess(out[0]["z"], 0.0)        # away from the enemy at z=+300
        self.assertTrue(r.is_protected(10))

    def test_open_ground_dismount_option(self):
        r = CavalryFoot({"open_ground": "dismount"}, ground_at=lambda x, z: "Grass")
        r.step(state(0, cav(hp=700.0), foe()))
        self.assertEqual(cmds(r.step(state(30, cav(hp=680.0), foe()))), [("mount", "dismount")])

    def test_enemy_cavalry_blocks_dismount(self):
        horse = foe(uid=91, kind="Cavalry", z=500.0, mount="mounted")
        self.r.step(state(0, cav(hp=700.0), foe(), horse))
        out = self.r.step(state(30, cav(hp=680.0), foe(), horse))
        self.assertEqual(cmds(out), [("move", None)])

    def test_busy_brigade_is_left_alone(self):
        self.r.step(state(0, cav(hp=700.0), foe()), busy_ids={10})
        self.assertEqual(self.r.step(state(30, cav(hp=680.0), foe()), busy_ids={10}), [])

    def test_full_routine_fallback_remount_ride_to_wagon(self):
        w = wagon()
        self.r.step(state(0, cav(hp=700.0, ammo=0.4), foe(), w))
        self.assertEqual(cmds(self.r.step(state(30, cav(hp=680.0, ammo=0.4), foe(), w))), [("mount", "dismount")])
        self.assertEqual(self.r.step(state(60, cav(hp=675.0, ammo=0.35, mount="dismounted"), foe(), w)), [])
        # ammo runs low on foot: fallback on foot
        out = self.r.step(state(90, cav(hp=670.0, ammo=0.1, mount="dismounted"), foe(), w))
        self.assertEqual(cmds(out), [("fallback", None)])
        self.assertEqual(out[0]["duration"], 20.0)
        self.assertTrue(self.r.is_protected(10))
        # fallback running
        self.assertEqual(self.r.step(state(100, cav(z=-60, hp=668.0, ammo=0.1, mount="dismounted",
                                                    status="fallback"), foe(), w)), [])
        # fallback over: remount
        out = self.r.step(state(115, cav(z=-90, hp=668.0, ammo=0.1, mount="dismounted"), foe(), w))
        self.assertEqual(cmds(out), [("mount", "mount")])
        # in the saddle: ride to the wagon
        out = self.r.step(state(150, cav(z=-90, hp=668.0, ammo=0.1), foe(), w))
        self.assertEqual(cmds(out), [("move", None)])
        self.assertLess(abs(out[0]["z"] - (-2000.0)), 450.0)
        # arrived, rearming, then released
        here = {"x": out[0]["x"], "z": out[0]["z"]}
        self.assertEqual(self.r.step(state(250, cav(hp=668.0, ammo=0.1, **here), foe(), w)), [])
        self.assertTrue(self.r.is_protected(10))
        self.r.step(state(300, cav(hp=668.0, ammo=0.95, **here), foe(), w))
        self.assertFalse(self.r.is_protected(10))
        self.assertNotIn(10, self.r.tracks)

    def test_cooldown_after_release(self):
        r = CavalryFoot({"quiet_remount_s": 60.0}, ground_at=lambda x, z: "Forest")
        r.step(state(0, cav(hp=700.0), foe()))
        r.step(state(30, cav(hp=680.0), foe()))
        r.step(state(60, cav(hp=680.0, mount="dismounted"), foe(z=2000.0)))
        out = r.step(state(150, cav(hp=680.0, mount="dismounted"), foe(z=2000.0)))
        self.assertEqual(cmds(out), [("mount", "mount")])          # quiet remount
        r.step(state(180, cav(hp=680.0), foe(z=2000.0)))            # mounted: released
        self.assertNotIn(10, r.tracks)
        r.step(state(200, cav(hp=680.0), foe()))
        self.assertEqual(r.step(state(230, cav(hp=650.0), foe())), [])   # in cooldown
        r.step(state(330, cav(hp=650.0), foe()))
        self.assertEqual(cmds(r.step(state(360, cav(hp=620.0), foe()))), [("mount", "dismount")])

    def test_model_fallback_on_foot_is_capped_and_followed_by_remount(self):
        self.under_fire()
        s = state(60, cav(hp=675.0, mount="dismounted"), foe())
        self.r.step(s)
        kept = self.r.filter_orders([{"cmd": "fallback", "id": 10, "duration": 45}], s)
        self.assertEqual(kept[0]["duration"], 20.0)
        self.assertTrue(self.r.is_protected(10))
        out = self.r.step(state(85, cav(z=-80, hp=675.0, mount="dismounted"), foe()))
        self.assertEqual(cmds(out), [("mount", "mount")])

    def test_long_move_on_foot_waits_for_remount(self):
        self.under_fire()
        s = state(60, cav(hp=675.0, mount="dismounted"), foe())
        self.r.step(s)
        mv = {"cmd": "move", "id": 10, "x": 1000.0, "z": -1000.0}
        kept = self.r.filter_orders([mv], s)
        self.assertEqual(cmds(kept), [("mount", "mount")])
        self.assertEqual(self.r.step(state(90, cav(hp=675.0, mount="mounting"), foe())), [])
        out = self.r.step(state(120, cav(hp=675.0), foe()))
        self.assertEqual(out, [mv])
        self.assertNotIn(10, self.r.tracks)

    def test_orders_dropped_while_riding(self):
        r = CavalryFoot({}, ground_at=lambda x, z: "Grass")
        r.step(state(0, cav(hp=700.0), foe()))
        r.step(state(30, cav(hp=680.0), foe()))
        s = state(40, cav(hp=680.0), foe())
        kept = r.filter_orders([{"cmd": "fallback", "id": 10, "duration": 25},
                                {"cmd": "hold", "id": 11}], s)
        self.assertEqual(kept, [{"cmd": "hold", "id": 11}])

    def test_charge_while_riding_back_wins(self):
        r = CavalryFoot({}, ground_at=lambda x, z: "Grass")
        r.step(state(0, cav(hp=700.0), foe()))
        r.step(state(30, cav(hp=680.0), foe()))
        s = state(40, cav(hp=680.0), foe())
        charge = {"cmd": "charge", "id": 10, "target": 90}
        self.assertEqual(r.filter_orders([charge], s), [charge])
        self.assertNotIn(10, r.tracks)

    def test_short_move_on_foot_passes(self):
        self.under_fire()
        s = state(60, cav(hp=675.0, mount="dismounted"), foe())
        self.r.step(s)
        mv = {"cmd": "move", "id": 10, "x": 50.0, "z": -50.0}
        self.assertEqual(self.r.filter_orders([mv], s), [mv])

    def test_remount_refused_releases(self):
        r = CavalryFoot({"mount_retries": 0}, ground_at=lambda x, z: "Forest")
        r.step(state(0, cav(hp=700.0), foe()))
        r.step(state(30, cav(hp=680.0), foe()))
        r.step(state(60, cav(hp=680.0, mount="dismounted", morale=0.3), foe()))  # fallback
        r.step(state(90, cav(hp=680.0, mount="dismounted", morale=0.3), foe()))  # remount
        r.step(state(200, cav(hp=680.0, mount="dismounted", morale=0.3), foe()))
        self.assertNotIn(10, r.tracks)
        self.assertEqual(r.counts["aborted"], 1)

    def test_disabled(self):
        r = CavalryFoot({"enabled": False})
        r.step(state(0, cav(hp=700.0), foe()))
        self.assertEqual(r.step(state(30, cav(hp=680.0), foe())), [])

    # WIP20 (Fredericksburg 2026-11-21, second session)
    def test_remnant_rides_back_instead_of_dismounting(self):
        self.r.step(state(0, cav(hp=250.0), foe()))
        self.assertEqual(cmds(self.r.step(state(30, cav(hp=230.0), foe()))), [("move", None)])

    def test_no_dismount_against_two_to_one(self):
        self.r.step(state(0, cav(hp=700.0), foe(hp=1500.0)))
        self.assertEqual(cmds(self.r.step(state(30, cav(hp=680.0), foe(hp=1500.0)))), [("move", None)])

    def test_slow_bleed_on_foot_ends_in_a_fallback(self):
        self.under_fire()
        self.r.step(state(60, cav(hp=675.0, mount="dismounted"), foe()))     # hp0 675
        for k, hp in enumerate((670.0, 660.0, 640.0, 620.0, 600.0)):
            out = self.r.step(state(90 + 60 * k, cav(hp=hp, mount="dismounted"), foe()))
            self.assertEqual(out, [], hp)
        out = self.r.step(state(400, cav(hp=570.0, mount="dismounted"), foe()))   # 15.6 % lost since dismounting
        self.assertEqual(cmds(out), [("fallback", None)])

    def test_strength_floor_on_foot(self):
        r = CavalryFoot({"dismount_min_strength": 0.0}, ground_at=lambda x, z: "Forest")
        r.step(state(0, cav(hp=230.0), foe(hp=300.0)))
        r.step(state(30, cav(hp=220.0), foe(hp=300.0)))
        out = r.step(state(60, cav(hp=205.0, mount="dismounted"), foe(hp=300.0)))
        self.assertEqual(cmds(out), [("fallback", None)])                     # under 30 % of 700

    def test_prompt_lines(self):
        self.assertEqual(self.r.prompt_lines(), [])
        self.under_fire()
        self.assertIn("#10 dismounting", self.r.prompt_lines()[0])


if __name__ == "__main__":
    unittest.main()
