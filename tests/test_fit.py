"""A note changed after the plan was made: the plan is fitted to it, or the person is told what does not fit."""
import unittest

from guard import files
from guard.plan import leave_out, load
from guard.problem import Problem
from guard.sets import Conflicts
from tests.helpers import VaultTest


class Fit(VaultTest):
    OLD = "# Log\n- first\n- pump needs 1.2 A\n"

    def setUp(self):
        super().setUp()
        self.write("log.md", self.OLD)
        self.mark = "sha256:" + files.sha(self.OLD.encode())

    def entry(self, action, **more):
        return {"note": "log.md", "action": action, "fingerprint": self.mark, **more}

    def after(self, *notes):
        step = self.guard.look(self.plan(*notes)).steps[0]
        return step.after.decode(), " ".join(step.notices)

    def test_changes_that_still_fit_are_kept_together_with_the_new_lines(self):
        self.write("log.md", self.OLD.replace("# Log\n", "# Log\r\n- by hand\r\n"))
        after, notices = self.after(self.entry("edit", changes=[{"find": "1.2 A", "replace": "1.4 A"}, {"at_end": "- plan"}]))
        self.assertEqual(after, "# Log\r\n- by hand\r\n- first\n- pump needs 1.4 A\n- plan\r\n")
        self.assertIn("changed since the plan was made", notices)

    def test_an_unchanged_note_gets_no_such_notice(self):
        self.assertNotIn("changed since", self.after(self.entry("edit", changes=[{"at_end": "x"}]))[1])

    def test_a_change_that_no_longer_fits_is_a_conflict_with_its_number(self):
        self.write("log.md", self.OLD.replace("1.2 A", "1.3 A"))
        plan = self.plan({"note": "index.md", "action": "edit", "changes": [{"at_end": "x"}]},
                         self.entry("edit", changes=[{"at_end": "- plan"}, {"find": "1.2 A", "replace": "1.4 A"}]))
        with self.assertRaises(Conflicts) as caught:
            self.guard.look(plan)
        self.assertEqual(list(caught.exception.places), [(2, 2)])
        self.assertIn("2.2  log.md: ", str(caught.exception))
        self.assertIn("changed since the plan was made", str(caught.exception))
        work = self.guard.look(leave_out(plan, [(2, 2)]))
        self.assertEqual([s.note for s in work.steps], ["index.md", "log.md"])
        self.assertTrue(work.steps[1].after.decode().endswith("1.3 A\n- plan\n"))

    def test_a_rewritten_note_is_joined_line_by_line_if_the_plan_holds_the_text_it_was_made_from(self):
        entry = self.entry("rewrite", text=self.OLD.replace("1.2 A", "1.4 A"), base=self.OLD)
        self.write("log.md", self.OLD + "- by hand\n")
        after, notices = self.after(entry)
        self.assertEqual(after, "# Log\n- first\n- pump needs 1.4 A\n- by hand\n")
        self.assertIn("changed since the plan was made", notices)

    def test_a_rewritten_note_where_both_changed_the_same_line_is_a_conflict(self):
        self.write("log.md", self.OLD.replace("1.2 A", "1.3 A"))
        with self.assertRaises(Conflicts) as caught:
            self.guard.look(self.plan(self.entry("rewrite", text=self.OLD.replace("1.2 A", "1.4 A"), base=self.OLD)))
        self.assertEqual(list(caught.exception.places), [(1, None)])
        self.assertIn("“- pump needs 1.3 A”", str(caught.exception))

    def test_without_that_text_a_rewritten_or_deleted_note_needs_a_new_plan(self):
        self.write("log.md", self.OLD + "- by hand\n")
        for entry in (self.entry("rewrite", text="x\n"), self.entry("delete")):
            with self.assertRaisesRegex(Conflicts, "changed since the plan was made.*new plan"):
                self.guard.look(self.plan(entry))

    def test_a_plan_that_was_applied_before_is_not_quietly_added_a_second_time(self):
        plan = self.plan(self.entry("edit", changes=[{"at_end": "- plan"}]))
        self.guard.apply(plan, self.guard.look(plan).code)
        with open(self.at("log.md"), "ab") as f:
            f.write(b"- by hand\n")
        self.assertIn("Already applied, as set 0001", " ".join(self.guard.look(plan).notices))


class LeaveOut(VaultTest):
    def both(self):
        return self.plan({"note": "log.md", "action": "edit", "changes": [{"at_end": "a"}, {"before": "# Log", "add": "b"}]},
                         {"note": "new.md", "action": "create", "text": "x"})

    def test_a_whole_note_or_one_change(self):
        plan = self.both()
        self.assertEqual([(e.number, e.note, e.numbers) for e in leave_out(plan, [(1, None)]).notes], [(2, "new.md", [])])
        self.assertEqual([(e.number, e.numbers, e.changes) for e in leave_out(plan, [(1, 1), (2, None)]).notes], [(1, [2], [{"before": "# Log", "add": "b"}])])
        self.assertEqual([e.number for e in leave_out(plan, [(1, 1), (1, 2)]).notes], [2])
        self.assertEqual([(e.number, e.numbers) for e in plan.notes], [(1, [1, 2]), (2, [])], "the plan itself stays whole")

    def test_what_is_not_in_the_plan(self):
        for place in ((3, None), (1, 3), (2, 1)):
            with self.assertRaisesRegex(Problem, "no .* in the plan"):
                leave_out(self.both(), [place])

    def test_nothing_left(self):
        with self.assertRaisesRegex(Problem, "Nothing is left"):
            leave_out(self.both(), [(1, None), (2, None)])

    def test_the_rest_can_be_applied_later(self):
        plan = self.both()
        first, second = leave_out(plan, [(1, 1)]), leave_out(plan, [(1, 2), (2, None)])
        self.guard.apply(first, self.guard.look(first).code)
        self.assertIsNone(self.guard.already(second))
        self.guard.apply(second, self.guard.look(second).code)
        self.assertEqual(self.read("log.md"), "b\r\n# Log\r\n- first\r\na\r\n")

    def test_the_record_and_the_code_know_it(self):
        plan = self.both()
        part = leave_out(plan, [(2, None)])
        self.assertNotEqual(self.guard.look(plan).code, self.guard.look(part).code)
        self.guard.apply(part, self.guard.look(part).code)
        self.assertEqual(self.guard.already(part), "0001")
        self.assertIsNone(self.guard.already(plan))

    def test_parts_that_were_applied_before_are_named(self):
        plan = self.both()
        part = leave_out(plan, [(2, None)])
        self.assertEqual(self.guard.done(plan), {})
        self.guard.apply(part, self.guard.look(part).code)
        done = self.guard.done(plan)
        self.assertEqual(set(done.values()), {"0001"})
        self.assertTrue(all(note == 1 for note, _ in done))
        rest = leave_out(plan, list(done))
        self.assertNotIn("twice", " ".join(self.guard.look(rest).notices))
        self.guard.undo()
        self.assertEqual(self.guard.done(plan), {})

    def test_a_part_that_would_come_in_twice_gets_a_notice(self):
        plan = self.plan({"note": "log.md", "action": "edit", "changes": [{"at_end": "- a"}, {"at_end": "- b"}]})
        part = leave_out(plan, [(1, 2)])
        self.guard.apply(part, self.guard.look(part).code)
        self.assertEqual(self.guard.done(plan), {(1, 1): "0001"})
        self.assertIn("Already applied, as set 0001: 1.1. Look whether it would come in twice.", self.guard.look(plan).notices)


class Base(unittest.TestCase):
    def test_the_text_it_was_made_from_has_to_be_text(self):
        with self.assertRaisesRegex(Problem, "base"):
            load(b'{"format": "edit-plan", "version": 1, "title": "T", "notes": [{"note": "a.md", "action": "rewrite", "text": "x", "base": 7, "fingerprint": "sha256:'
                 + b"0" * 64 + b'"}]}')


class Open(VaultTest):
    def test_a_note_that_obsidian_has_open_gets_a_notice(self):
        self.write(".obsidian/workspace.json", '{"main": {"children": [{"state": {"type": "markdown", "state": {"file": "log.md"}}}]}, "lastOpenFiles": ["index.md"]}')
        work = self.guard.look(self.plan(*({"note": n, "action": "edit", "changes": [{"at_end": "x"}]} for n in ("log.md", "index.md"))))
        self.assertEqual(["open in Obsidian" in " ".join(s.notices) for s in work.steps], [True, False])

    def test_settings_that_cannot_be_read_do_not_matter(self):
        for data in ("{", "[1]", '{"file": 7}', b"\xff"):
            self.write(".obsidian/workspace.json", data)
            self.guard.look(self.plan({"note": "log.md", "action": "edit", "changes": [{"at_end": "x"}]}))


if __name__ == "__main__":
    unittest.main()
