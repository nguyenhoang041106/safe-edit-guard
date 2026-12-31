"""The window without the window: what is ticked, what fits, and what a yes is for."""
import json
import os
import unittest

from guard.desk import FITS_NOT, OFF, ON, PARTLY, Desk
from guard.problem import Problem

from .helpers import THREE, VaultTest


class DeskTest(VaultTest):
    def setUp(self):
        super().setUp()
        self.desk = Desk()
        self.desk.open_vault(self.vault)

    def open(self, *notes, name="plan.json"):
        path = os.path.join(self.folder, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"format": "edit-plan", "version": 1, "title": "Test", "notes": notes}, f)
        self.desk.open_plan(path)

    def ticks(self):
        return {row.at: row.tick for row in self.desk.rows()}


TWO = {"note": "log.md", "action": "edit", "changes": [{"at_end": "- a"}, {"find": "first", "replace": "1st"}]}


class Ticks(DeskTest):
    def test_everything_is_ticked_at_first(self):
        self.open(*THREE, )
        self.assertEqual(self.ticks(), {(1, None): ON, (2, None): ON, (3, None): ON})
        self.assertEqual([r.text for r in self.desk.rows()], ["1. log.md", "2. wiki/new/Mới.md", "3. wiki/Đồ án.md"])
        self.assertEqual([r.verb for r in self.desk.rows()], ["changes", "new", "changes"])

    def test_a_note_with_several_changes_has_a_row_for_each(self):
        self.open(TWO)
        self.assertEqual(self.ticks(), {(1, None): ON, (1, 1): ON, (1, 2): ON})
        self.assertEqual(self.desk.rows()[1].text, "adds at the end “- a”")

    def test_leaving_out_one_change(self):
        self.open(TWO)
        self.desk.tick((1, 2))
        self.assertEqual(self.ticks(), {(1, None): PARTLY, (1, 1): ON, (1, 2): OFF})
        self.desk.apply()
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n- a\r\n")

    def test_ticking_it_again(self):
        self.open(TWO)
        code = self.desk.work.code
        self.desk.tick((1, 2))
        self.assertNotEqual(self.desk.work.code, code)
        self.desk.tick((1, 2))
        self.assertEqual(self.desk.work.code, code)

    def test_a_note_takes_its_changes_along(self):
        self.open(TWO, THREE[1])
        self.desk.tick((1, None))
        self.assertEqual(self.ticks(), {(1, None): OFF, (1, 1): OFF, (1, 2): OFF, (2, None): ON})
        self.desk.tick((1, 1))
        self.assertEqual(self.ticks()[1, None], PARTLY)
        self.desk.tick((1, None))
        self.assertEqual(self.ticks()[1, None], ON)

    def test_nothing_ticked_leaves_nothing_to_apply(self):
        self.open(THREE[0])
        self.desk.tick((1, None))
        self.assertIsNone(self.desk.work)
        with self.assertRaises(Problem):
            self.desk.apply()
        self.desk.tick((1, None))
        self.assertIsNotNone(self.desk.work)


class Misfits(DeskTest):
    def test_what_does_not_fit_is_left_out_with_the_reason(self):
        self.write("wiki/new/Mới.md", "by hand")
        self.open(*THREE)
        rows = {r.at: r for r in self.desk.rows()}
        self.assertEqual(rows[2, None].tick, FITS_NOT)
        self.assertIn("already a note with this name", rows[2, None].why)
        self.assertEqual(len(self.desk.work.steps), 2)
        self.desk.apply()
        self.assertEqual(self.read("wiki/new/Mới.md"), "by hand")

    def test_a_single_change_that_does_not_fit(self):
        self.open({"note": "log.md", "action": "edit", "changes": [{"at_end": "- a"}, {"find": "nowhere", "replace": "x"}]})
        self.assertEqual(self.ticks(), {(1, None): PARTLY, (1, 1): ON, (1, 2): FITS_NOT})

    def test_a_note_of_which_nothing_fits(self):
        self.open({"note": "log.md", "action": "edit", "changes": [{"find": "no", "replace": "x"}, {"find": "nowhere", "replace": "x"}]}, THREE[1])
        self.assertEqual(self.ticks()[1, None], FITS_NOT)

    def test_nothing_fits_at_all(self):
        self.write("wiki/new/Mới.md", "by hand")
        self.open(THREE[1])
        self.assertIsNone(self.desk.work)
        self.assertEqual(self.ticks(), {(2 - 1, None): FITS_NOT})

    def test_of_two_changes_in_the_same_place_the_person_can_choose_one(self):
        self.open({"note": "log.md", "action": "edit", "changes": [{"find": "- first", "replace": "- one"}, {"find": "first", "replace": "1st"}]})
        self.assertEqual((self.ticks()[1, 1], self.ticks()[1, 2]), (ON, FITS_NOT))
        self.assertIn("same place as change 1", self.desk.rows()[2].why)
        self.desk.tick((1, 1))
        self.assertEqual((self.ticks()[1, 1], self.ticks()[1, 2]), (OFF, ON))
        self.desk.tick((1, 2))
        self.desk.tick((1, 1))
        self.assertEqual((self.ticks()[1, 1], self.ticks()[1, 2]), (ON, OFF))

    def test_ticking_a_misfit_tells_why_it_stays_so(self):
        self.write("wiki/new/Mới.md", "by hand")
        self.open(*THREE)
        self.desk.tick((2, None))
        self.assertEqual(self.ticks()[2, None], OFF)
        self.desk.tick((2, None))
        self.assertEqual(self.ticks()[2, None], FITS_NOT)


class Applying(DeskTest):
    def test_apply_gives_the_number_and_puts_the_plan_away(self):
        self.open(*THREE)
        self.assertEqual(self.desk.apply(), "0001")
        self.assertIsNone(self.desk.plan)
        self.assertEqual(self.desk.rows(), [])

    def test_a_note_that_changed_is_shown_again(self):
        self.open(*THREE)
        self.write("log.md", "# Log\r\n- first\r\n- by hand\r\n")
        before = self.state()
        self.assertIsNone(self.desk.apply())
        self.assertEqual(self.state(), before)
        self.assertIn(b"by hand", self.desk.work.steps[0].before)
        self.assertEqual(self.desk.apply(), "0001")

    def test_a_plan_that_was_applied_is_not_offered(self):
        self.open(*THREE)
        self.desk.apply()
        with self.assertRaisesRegex(Problem, "already applied"):
            self.open(*THREE)
        self.assertIsNone(self.desk.plan)

    def test_parts_that_were_applied_before_start_without_a_tick(self):
        self.open(*THREE)
        self.desk.tick((2, None))
        self.desk.apply()
        self.open(*THREE)
        self.assertEqual(self.ticks(), {(1, None): OFF, (2, None): ON, (3, None): OFF})
        self.assertIn("0001", self.desk.rows()[0].why)

    def test_a_plan_that_cannot_be_read_leaves_the_last_one_open(self):
        self.open(*THREE)
        with self.assertRaises(Problem):
            self.desk.open_plan(os.path.join(self.folder, "nowhere.json"))
        self.assertIsNotNone(self.desk.work)

    def test_another_vault_puts_the_plan_away(self):
        self.open(*THREE)
        os.makedirs(os.path.join(self.folder, "two"))
        self.desk.open_vault(os.path.join(self.folder, "two"))
        self.assertIsNone(self.desk.plan)

    def test_a_plan_needs_a_vault(self):
        self.desk = Desk()
        with self.assertRaisesRegex(Problem, "vault"):
            self.open(*THREE)


class Undoing(DeskTest):
    def test_the_last_set(self):
        self.assertIsNone(self.desk.last())
        before = self.state()
        self.open(*THREE)
        self.desk.apply()
        self.assertEqual(self.desk.last().id, "0001")
        self.assertEqual(self.desk.undo("0001").left, [])
        self.assertEqual(self.state(), before)
        self.assertIsNone(self.desk.last())

    def test_an_open_plan_is_looked_at_again(self):
        self.open(THREE[0])
        self.desk.apply()
        self.open(THREE[2], name="two.json")
        self.desk.undo("0001")
        self.assertEqual(len(self.desk.work.steps), 1)


if __name__ == "__main__":
    unittest.main()
