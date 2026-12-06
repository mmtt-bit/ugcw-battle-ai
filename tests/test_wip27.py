"""WIP27 tests (Salem Church 2026-12-04): REINFORCEMENTS EXPECTED from the game's schedule, KEY GROUND round an
objective we hold, OCCUPY when the army starts far from it, the loss budget void when the battle is lost anyway,
and the HISTORY lines of the system prompt."""

import os
import sys
import unittest

HERE = os.path.dirname(__file__)
SERVER = os.path.join(HERE, "..", "server")
sys.path.insert(0, SERVER)

import terrain as terrain_mod  # noqa: E402
import temperament  # noqa: E402
from assault import briefing_static  # noqa: E402
from goals import player_wins_now  # noqa: E402
from history import history_lines  # noqa: E402
from key_ground import key_ground_lines  # noqa: E402
from schedule import ArrivalSchedule  # noqa: E402
from situation import situation_lines  # noqa: E402


def u(uid, kind, side, x, z, hp=1000.0, morale=1.0, **kw):
    d = {"id": uid, "name": f"{kind}{uid}", "kind": kind, "side": side, "x": float(x), "z": float(z), "hp": hp,
         "maxHp": hp, "morale": morale, "fatigue": 1.0, "status": ""}
    d.update(kw)
    return d


CHURCH = {"name": "Church", "x": 2500.0, "z": 2500.0, "side": "South", "radius": 500.0, "victoryPoints": 500}


def st(units, t=600.0, objectives=None, **kw):
    d = {"time": t, "playerSide": "North", "units": units, "objectives": objectives or [CHURCH], "battleGoals": []}
    d.update(kw)
    return d


def ground(n=100, step=50, woods_north=True):
    """Open grass, the church at (2500, 2500); a wood from 350 to 700 north of it."""
    rows = []
    for r in range(n):
        z = r * step + step / 2
        row = ""
        for c in range(n):
            x = c * step + step / 2
            row += "F" if woods_north and 2850 <= z <= 3200 and 2200 <= x <= 2800 else "."
        rows.append(row)
    return terrain_mod.TerrainMap({"minX": 0, "minZ": 0, "maxX": n * step, "maxZ": n * step, "step": step,
                                   "terrain": rows, "heights": ["5" * n] * n,
                                   "legend": {".": "Grass", "F": "Forest"},
                                   "rules": {"Infantry": {"Grass": "Cover 50%", "Forest": "Cover 150%"}},
                                   "objectives": [CHURCH]})


GROUP = {"source": "controller", "side": "South", "fired": False, "fireIn": 3000, "fireClock": "19:34",
         "start": [4800, 300],
         "units": [{"id": 50 + i, "name": f"Early{i}", "kind": "Infantry", "men": 1200} for i in range(5)]
         + [{"id": 60, "name": "Andrews", "kind": "Artillery", "men": 277}]}


class Schedule(unittest.TestCase):
    def test_no_field_no_lines(self):
        s = ArrivalSchedule()
        state = st([u(1, "Infantry", "South", 2500, 2400)])
        s.update(state)
        self.assertEqual(s.lines(state, [CHURCH]), [])

    def test_expected_group_is_described_with_a_plan(self):
        s = ArrivalSchedule()
        state = st([u(1, "Infantry", "South", 2500, 2400), u(90, "Infantry", "North", 4000, 2000)],
                   reinforcements=[GROUP])
        s.update(state)
        text = "\n".join(s.lines(state, [CHURCH]))
        self.assertIn("REINFORCEMENTS EXPECTED", text)
        self.assertIn("in about 50 min (19:34)", text)
        self.assertIn("5 brigades, 1 battery", text)
        self.assertIn("entering at (4800, 300)", text)
        self.assertIn("nearer the enemy's army", text)
        self.assertIn("PLAN WITH THEM", text)
        self.assertIn("keep Church at low cost", text)

    def test_group_remembered_when_the_list_shrinks_then_dropped_once_fired(self):
        s = ArrivalSchedule()
        state = st([u(1, "Infantry", "South", 2500, 2400)], reinforcements=[GROUP])
        s.update(state)
        later = st([u(1, "Infantry", "South", 2500, 2400)], t=900.0, reinforcements=[])
        s.update(later)
        self.assertTrue(s.lines(later, [CHURCH]))          # still due: the countdown keeps going
        fired = st([u(1, "Infantry", "South", 2500, 2400)], t=3700.0,
                   reinforcements=[dict(GROUP, fired=True, fireIn=-100)])
        s.update(fired)
        self.assertEqual(s.lines(fired, [CHURCH]), [])


class KeyGround(unittest.TestCase):
    def test_empty_wood_facing_the_enemy_is_to_occupy_before_contact(self):
        t = ground()
        state = st([u(1, "Infantry", "South", 2500, 1500), u(90, "Infantry", "North", 2500, 4800)])
        text = "\n".join(key_ground_lines(state, t, [CHURCH]))
        self.assertIn("KEY GROUND round Church", text)
        self.assertIn("north: Forest from 350", text)
        self.assertIn("FACING THE ENEMY", text)
        self.assertIn("OCCUPY IT NOW", text)
        self.assertIn("The point itself is open", text)

    def test_too_late_when_the_enemy_is_nearer(self):
        t = ground()
        state = st([u(1, "Infantry", "South", 2500, 1200), u(90, "Infantry", "North", 2500, 3700)])
        text = "\n".join(key_ground_lines(state, t, [CHURCH]))
        self.assertIn("TOO LATE", text)

    def test_brigade_on_the_grass_in_front_of_the_wood_is_told_to_step_in(self):
        t = ground()
        state = st([u(1, "Infantry", "South", 2500, 2800), u(90, "Infantry", "North", 2500, 4300)])
        text = "\n".join(key_ground_lines(state, t, [CHURCH]))
        self.assertIn("BESIDE IT IN THE OPEN (#1)", text)
        inside = st([u(1, "Infantry", "South", 2500, 2900), u(90, "Infantry", "North", 2500, 4300)])
        self.assertIn("YOURS (#1)", "\n".join(key_ground_lines(inside, t, [CHURCH])))

    def test_enemy_in_the_wood(self):
        t = ground()
        state = st([u(1, "Infantry", "South", 2500, 2300), u(90, "Infantry", "North", 2500, 2950)])
        text = "\n".join(key_ground_lines(state, t, [CHURCH]))
        self.assertIn("ENEMY'S (#90)", text)
        self.assertNotIn("Plan it now", text)                # in contact: the sector rows only

    def test_nothing_for_an_objective_we_do_not_hold(self):
        t = ground()
        state = st([u(1, "Infantry", "South", 2500, 1500)], objectives=[dict(CHURCH, side="North")])
        self.assertEqual(key_ground_lines(state, t, state["objectives"]), [])


class Occupy(unittest.TestCase):
    def test_far_army_and_no_enemy_seen_gives_occupy(self):
        state = st([u(1, "Infantry", "South", 300, 2500), u(2, "Infantry", "South", 400, 2600)])
        text = "\n".join(situation_lines(state, [CHURCH]))
        self.assertIn("Posture: OCCUPY", text)
        self.assertIn("OCCUPY: the whole infantry goes there", text)

    def test_army_near_keeps_hold(self):
        state = st([u(1, "Infantry", "South", 2400, 2500)])
        text = "\n".join(situation_lines(state, [CHURCH]))
        self.assertIn("Posture: HOLD", text)


VICTORY_MET = [{"result": "Victory", "or": [], "and": [
    {"type": "CaptureObjectivePoint", "state": True}, {"type": "KillRatio", "state": True}]}]
VICTORY_HALF = [{"result": "Victory", "or": [], "and": [
    {"type": "CaptureObjectivePoint", "state": False}, {"type": "KillRatio", "state": True}]}]


class LostAnyway(unittest.TestCase):
    def test_player_wins_now(self):
        self.assertTrue(player_wins_now(VICTORY_MET))
        self.assertFalse(player_wins_now(VICTORY_HALF))
        self.assertFalse(player_wins_now([]))

    def test_budget_void_when_lost_except_for_a_careful_general(self):
        self.assertTrue(temperament.spent(0.62, 0.40))
        self.assertFalse(temperament.spent(0.62, 0.40, lost_anyway=True))
        self.assertTrue(temperament.spent(0.3, 0.40, lost_anyway=True))
        text = temperament.temperament_lines(0.62, 0.40, lost_anyway=True)[0]
        self.assertIn("the budget stops nothing now", text)
        self.assertNotIn("LOSS BUDGET SPENT", text)


class History(unittest.TestCase):
    def test_curated_note_for_salem_church(self):
        lines = history_lines({"name": "Battle of Salem Church"})
        self.assertTrue(lines[0].startswith("HISTORY (Battle of Salem Church"))
        self.assertIn("Early's division", lines[1])

    def test_generic_line_for_other_battles_and_nothing_without_a_name(self):
        self.assertIn("If it is a real battle you know", history_lines({"name": "Battle of Iuka"})[0])
        self.assertEqual(history_lines({}), [])

    def test_in_the_static_briefing(self):
        text = "\n".join(briefing_static({"name": "Battle of Salem Church", "description": "x"}, []))
        self.assertIn("HISTORY", text)


if __name__ == "__main__":
    unittest.main()
