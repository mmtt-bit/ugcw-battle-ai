"""WIP30: artillery fires over friendly units (never masked); infantry still is."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
import assault, fire, prompting


def u(i, kind, side, x, z, **kw):
    d = {"id": i, "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": 1000.0, "morale": 1.0,
         "status": "", "name": f"U{i}", "width": 150.0, "range": 1000.0 if kind == "Artillery" else 400.0}
    d.update(kw)
    return d


class Wip30(unittest.TestCase):
    def test_guns_fire_over_friends(self):
        gun, inf = u(1, "Artillery", "South", 0, 0), u(2, "Infantry", "South", 0, 0)
        friend, foe = u(3, "Infantry", "South", 0, 150), u(9, "Artillery", "North", 0, 600)
        self.assertIsNone(fire.masker(gun, foe, [friend]))
        self.assertIs(fire.masker(inf, foe, [friend]), friend)
        self.assertIsNone(assault.lane_blocked(gun, foe, [gun, friend]))
        self.assertIsNone(prompting.lane_blocker(gun, [foe], [gun, friend]))
        live = [gun, friend]
        self.assertEqual(fire.duel_targets(gun, [foe], live, dict(fire.DEFAULT_FIRE)), [foe])


if __name__ == "__main__":
    unittest.main()
