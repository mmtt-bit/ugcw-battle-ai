"""WIP27 tests (Chancellorsville-Wilderness 2026-12-03): what each goal changes, an empty Defeat entry as the default,
a careful general who strikes with the numbers, mass relief of an outnumbered objective and its commitment, the idle
fresh brigades line."""

import os
import sys
import unittest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "server"))

import temperament  # noqa: E402
from goals import default_result, goals_lines, result_lines  # noqa: E402
from reinforce import Reinforcer, idle_lines  # noqa: E402


def cap(obj, state, msg=None):
    return {"type": "CaptureObjectivePoint", "state": state, "message": msg or f"Hold {obj}", "objective": obj}


def goals(turnpike=False, plank=True, farm=True, kd=True):
    return [
        {"result": "Victory", "or": [], "and": [cap("Orange Turnpike", turnpike), cap("Orange Plank Road", plank),
                                                cap("Chancellor farm", farm)]},
        {"result": "Draw", "or": [], "and": [cap("Chancellor farm", farm),
                                             {"type": "KillRatio", "state": kd, "ratio": 1.05, "condition": "More",
                                              "message": "Inflict up to 5% more casualties than enemy"}]},
        {"result": "Defeat", "or": [], "and": []},
    ]


OBJS = [{"name": "Orange Turnpike", "x": 6211.0, "z": -2148.0, "side": "South"},
        {"name": "Orange Plank Road", "x": 4067.0, "z": -3054.0, "side": "North"},
        {"name": "Chancellor farm", "x": 2256.0, "z": -388.0, "side": "North"}]


def u(uid, kind, side, x, z, hp=1500.0, morale=1.0, **kw):
    d = {"id": uid, "name": f"{kind}{uid}", "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": hp,
         "maxHp": hp, "morale": morale, "fatigue": 1.0, "status": "", "range": 400.0, "chargeRange": 400.0,
         "ammo": 1.0}
    d.update(kw)
    return d


def st(units, objectives, t=5000.0):
    return {"time": t, "playerSide": "North", "units": units, "objectives": objectives, "fortifications": [],
            "battleGoals": []}


class Goals(unittest.TestCase):
    def test_empty_defeat_is_the_default(self):
        g = goals()
        self.assertEqual(default_result(g), "defeat")
        text = "\n".join(goals_lines(g))
        self.assertNotIn("(empty)", text)
        self.assertIn("when NONE of the sets above is met", text)

    def test_what_changes_the_result(self):
        text = "\n".join(result_lines(goals(), OBJS, 9025, 4476, "South"))
        self.assertIn("now you DRAW", text)
        better = [l for l in text.splitlines() if "Better for you" in l][0]
        self.assertIn("take Chancellor farm -> you WIN", better)
        self.assertIn("turn the casualty count round", better)
        self.assertIn("about 4119 more enemy casualties", better)
        worse = [l for l in text.splitlines() if "Worse for you" in l][0]
        self.assertIn("let the player take Orange Turnpike -> you LOSE", worse)
        same = [l for l in text.splitlines() if "No change alone" in l][0]
        self.assertIn("take Orange Plank Road", same)
        self.assertIn("gives you back your margin", same)

    def test_margin_while_both_held(self):
        same = [l for l in result_lines(goals(plank=False), OBJS, 0, 0, "South") if "No change alone" in l][0]
        self.assertIn("let the player take Orange Plank Road (but then losing Orange Turnpike", same)

    def test_no_goals(self):
        self.assertEqual(result_lines([], OBJS), [])


class Temperament(unittest.TestCase):
    def test_careful_strikes_with_the_numbers(self):
        line = temperament.temperament_lines(0.29, 0.16, None, 2.1)[0]
        self.assertIn("Careful is not passive", line)
        self.assertIn("YOU HAVE THE NUMBERS NOW (you lead 2.1 to 1", line)

    def test_careful_without_the_numbers(self):
        self.assertNotIn("YOU HAVE THE NUMBERS", temperament.temperament_lines(0.29, 0.16, None, 1.2)[0])
        self.assertNotIn("YOU HAVE THE NUMBERS", temperament.temperament_lines(0.29, 0.16)[0])

    def test_budget_spent_no_strike(self):
        self.assertNotIn("YOU HAVE THE NUMBERS", temperament.temperament_lines(0.29, 0.30, None, 2.5)[0])


def battlefield(t=5000.0, plank_side="South"):
    objs = [dict(OBJS[0]), dict(OBJS[1], side=plank_side)]
    units = [
        u(1, "Infantry", "South", 4100, -3100, hp=900),                 # Plank Road garrison
        u(2, "Infantry", "South", 6200, -2150, fort=True),              # Turnpike garrison, in a work
        u(3, "Infantry", "South", 6150, -2100),                         # Turnpike garrison, within 500
        u(4, "Infantry", "South", 5600, -2600),                         # fresh reserves out of contact
        u(5, "Infantry", "South", 5800, -2700),
        u(6, "Infantry", "South", 6000, -2800),
        u(7, "Infantry", "South", 6100, -2900),
        u(8, "Infantry", "South", 6300, -3000),
        u(20, "Infantry", "North", 3700, -3300, hp=4000),               # the player's mass at Plank Road
        u(21, "Infantry", "North", 3800, -3500, hp=4000),
    ]
    return st(units, objs, t)


class MassRelief(unittest.TestCase):
    def test_group_sent_even_against_model_moves(self):
        r = Reinforcer()
        stats = {}
        model = [{"cmd": "move", "id": 4, "x": 6300, "z": -2000}, {"cmd": "hold", "id": 5}]
        drop, new = r.step(battlefield(), model, set(), stats)
        ids = sorted(o["id"] for o in new if r.sent.get(o["id"], {}).get("mass"))
        self.assertEqual(ids, [4, 5, 6, 7])                            # the 4 nearest, together
        self.assertTrue({4, 5} <= drop)                                 # the model's move and hold replaced
        self.assertNotIn(2, ids)
        self.assertNotIn(3, ids)                                        # the Turnpike garrison stays
        self.assertIn("MASS RELIEF of Orange Plank Road", r.lines()[0])
        self.assertEqual(stats.get("mass reliefs sent to an objective outnumbered 3 to 1"), 1)

    def test_never_one_alone(self):
        s = battlefield()
        s["units"] = [x for x in s["units"] if x["id"] not in (5, 6, 7, 8)]
        r = Reinforcer()
        _, new = r.step(s, [], set(), {})
        self.assertFalse(any(r.sent.get(o["id"], {}).get("mass") for o in new))

    def test_commitment_drops_recall_until_released(self):
        r = Reinforcer()
        r.step(battlefield(), [], set(), {})
        recall = [{"cmd": "move", "id": 4, "x": 6000, "z": -2000}, {"cmd": "hold", "id": 5}]
        drop, _ = r.step(battlefield(t=5100.0), recall, set(), {})
        self.assertTrue({4, 5} <= drop)                                 # the 93-min call-back would not happen
        # a combat order of the model goes through and releases the brigade
        drop, _ = r.step(battlefield(t=5160.0), [{"cmd": "attack", "id": 6, "target": 20}], set(), {})
        self.assertNotIn(6, drop)
        self.assertNotIn(6, r.sent)
        # the objective lost: released, the model decides again
        drop, _ = r.step(battlefield(t=5200.0, plank_side="North"), recall, set(), {})
        self.assertFalse({4, 5} & drop)
        self.assertFalse(any(rec.get("mass") for rec in r.sent.values()))

    def test_leash_after_arrival(self):
        r = Reinforcer()
        r.step(battlefield(), [], set(), {})
        rec = r.sent[4]
        s = battlefield(t=5100.0)
        for x in s["units"]:
            if x["id"] == 4:
                x["x"], x["z"] = rec["x"], rec["z"]
        drop, _ = r.step(s, [{"cmd": "hold", "id": 4}], set(), {})
        self.assertNotIn(4, drop)                                       # holding there is fine
        self.assertTrue(r.sent[4].get("arrived"))
        drop, _ = r.step(s, [{"cmd": "move", "id": 4, "x": 6200, "z": -2100}], set(), {})
        self.assertIn(4, drop)                                          # walking back to the quiet objective is not
        drop, _ = r.step(s, [{"cmd": "move", "id": 4, "x": rec["x"] + 100, "z": rec["z"]}], set(), {})
        self.assertNotIn(4, drop)                                       # a short step is

    def test_disabled(self):
        r = Reinforcer({"enabled": False})
        self.assertEqual(r.step(battlefield(), [], set(), {}), (set(), []))


class Idle(unittest.TestCase):
    def test_idle_line(self):
        text = idle_lines(battlefield())[0]
        self.assertTrue(text.startswith("IDLE FRESH BRIGADES: "))
        self.assertIn("#8 ", text)
        self.assertNotIn("#1 ", text)                                   # in contact range of the enemy mass

    def test_no_enemy_seen(self):
        s = battlefield()
        s["units"] = [x for x in s["units"] if x["side"] == "South"]
        self.assertEqual(idle_lines(s), [])


if __name__ == "__main__":
    unittest.main()
