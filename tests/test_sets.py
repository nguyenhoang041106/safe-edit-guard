"""Applying a set and taking it back: all of it or nothing."""
import os
import subprocess
import sys
import unittest
from unittest import mock

from guard import files
from guard.problem import Problem, Stopped
from guard.sets import Guard
from tests.helpers import THREE, VaultTest


class Apply(VaultTest):
    def test_applies_the_whole_set(self):
        self.apply(*THREE)
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n- second\r\n")
        self.assertEqual(self.read("wiki/new/Mới.md"), "# Mới\n")
        self.assertEqual(self.read("wiki/Đồ án.md"), "---\nstatus: done\n---\nText\n")
        self.assertEqual(self.read("index.md"), "# Index\n- [[Đồ án]]\n")

    def test_needs_the_right_code(self):
        before, work = self.state(), self.guard.look(self.plan(*THREE))
        for code in ("", None, "0000-0000", work.code[:-1]):
            with self.assertRaisesRegex(Stopped, "approv"):
                self.guard.apply(work.plan, code)
        self.assertEqual(self.state(), before)

    def test_stops_when_a_note_changed_after_the_preview(self):
        work = self.guard.look(self.plan(*THREE))
        self.write("wiki/Đồ án.md", "---\nstatus: building\n---\nText and more\n")
        before = self.state()
        with self.assertRaisesRegex(Stopped, "changed"):
            self.guard.apply(work.plan, work.code)
        self.assertEqual(self.state(), before)

    def test_stops_when_a_new_note_appeared_after_the_preview(self):
        work = self.guard.look(self.plan(*THREE))
        self.write("wiki/new/Mới.md", "mine\n")
        before = self.state()
        with self.assertRaises(Problem):
            self.guard.apply(work.plan, work.code)
        self.assertEqual(self.state(), before)

    def test_leaves_nothing_of_its_own_in_the_vault(self):
        names = set(self.state())
        self.apply(*THREE)
        self.assertEqual(set(self.state()) - names, {os.path.join("wiki", "new") + os.sep, os.path.join("wiki", "new", "Mới.md")})

    def test_the_folder_for_undo_cannot_be_in_the_vault(self):
        for keep in (self.vault, self.at("tools"), self.at("wiki/../x")):
            with self.assertRaisesRegex(Problem, "outside"):
                Guard(self.vault, keep)

    def test_a_vault_that_is_not_there(self):
        with self.assertRaisesRegex(Problem, "no folder"):
            Guard(os.path.join(self.folder, "nope"))

    def test_the_same_plan_twice_changes_nothing_the_second_time(self):
        work = self.guard.look(self.plan(*THREE))
        self.guard.apply(work.plan, work.code)
        self.assertIsNotNone(self.guard.already(work.plan))
        self.write("log.md", "x\n")
        self.assertIsNone(self.guard.already(work.plan))
        self.assertIsNone(self.guard.already(self.plan(THREE[0])))


class AllOrNothing(VaultTest):
    """The third note cannot be written, or is edited at that moment."""

    def during(self, number, do):
        """Runs `do` right before the file with this number is written."""
        real, count = files.put, [0]

        def put(path, *rest):
            count[0] += 1
            if count[0] == number:
                do()
            return real(path, *rest)
        return mock.patch.object(files, "put", put)

    def refuse(self):
        raise PermissionError(13, "Permission denied")

    def test_a_file_that_cannot_be_written_takes_everything_back(self):
        before = self.state()
        for number in (1, 2, 3):
            with self.subTest(number), self.during(number, self.refuse), self.assertRaisesRegex(Stopped, "Nothing was changed"):
                self.apply(*THREE)
            self.assertEqual(self.state(), before)
            self.assertEqual(self.guard.history(), [])
        self.apply(*THREE)

    def test_a_read_only_note_is_not_blamed_on_open_programs(self):
        with mock.patch("os.access", side_effect=lambda path, mode: "log.md" not in str(path)), self.assertRaises(Stopped) as caught:
            self.apply(*THREE)
        self.assertIn("log.md could not be written (it is marked as read-only). Nothing was changed.", str(caught.exception))

    def test_a_note_saved_just_before_its_turn_stays_and_the_others_go_back(self):
        before = self.state()
        with self.during(3, lambda: self.write("wiki/Đồ án.md", "mine\n")), self.assertRaisesRegex(Stopped, "Đồ án.*changed"):
            self.apply(*THREE)
        self.assertEqual(self.read("wiki/Đồ án.md"), "mine\n")
        after = self.state()
        name = os.path.join("wiki", "Đồ án.md")
        del before[name], after[name]
        self.assertEqual(after, before)

    def test_a_note_edited_after_its_turn_keeps_that_edit_when_the_rest_goes_back(self):
        def edit_and_fail():
            with open(self.at("log.md"), "ab") as f:
                f.write(b"- by hand\r\n")
            self.refuse()
        with self.during(3, edit_and_fail), self.assertRaisesRegex(Stopped, "Nothing of the plan is left") as caught:
            self.apply(*THREE)
        self.assertIn("log.md", str(caught.exception))
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n- by hand\r\n")
        self.assertFalse(os.path.exists(self.at("wiki/new")))
        self.apply(THREE[2])  # nothing is blocked by it

    def test_an_edit_in_the_very_line_of_the_plan_stays_with_it(self):
        def edit_and_fail():
            self.write("log.md", "# Log\r\n- first\r\n- second by hand\r\n")
            self.refuse()
        with self.during(3, edit_and_fail), self.assertRaisesRegex(Stopped, "log.md") as caught:
            self.apply(*THREE)
        self.assertIn("keep both", str(caught.exception))
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n- second by hand\r\n")
        self.assertFalse(os.path.exists(self.at("wiki/new")))
        self.apply(THREE[2])

    def test_a_note_that_was_written_although_the_computer_said_no_goes_back_too(self):
        before, real, count = self.state(), files.put, [0]

        def put(path, *rest, **more):
            count[0] += 1
            real(path, *rest, **more)
            if count[0] == 2:
                self.refuse()
        with mock.patch.object(files, "put", put), self.assertRaisesRegex(Stopped, "Nothing was changed"):
            self.apply(*THREE)
        self.assertEqual(self.state(), before)


class Undo(VaultTest):
    def test_everything_is_as_before_dates_included(self):
        mark = "sha256:" + files.sha(self.read("index.md").encode())
        before = self.state()
        self.apply(*THREE, {"note": "index.md", "action": "delete", "fingerprint": mark})
        self.assertFalse(os.path.exists(self.at("index.md")))
        self.guard.undo()
        self.assertEqual(self.state(), before)

    def test_sets_go_back_one_by_one_and_can_come_again(self):
        states = [self.state()]
        for word in "ab":
            self.apply({"note": "log.md", "action": "edit", "changes": [{"at_end": word}]})
            states.append(self.state())
        self.guard.undo()
        self.assertEqual(self.state(), states[1])
        self.guard.undo()
        self.assertEqual(self.state(), states[0])
        with self.assertRaisesRegex(Problem, "nothing to undo"):
            self.guard.undo()
        self.apply(*THREE)

    def test_an_older_set_can_be_named(self):
        first = self.apply(THREE[0])
        self.apply(THREE[2])
        self.guard.undo(first)
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n")
        self.assertIn("done", self.read("wiki/Đồ án.md"))

    def test_an_older_set_goes_back_from_under_a_newer_one(self):
        first = self.apply(THREE[0])
        self.apply({"note": "log.md", "action": "edit", "changes": [{"at_end": "x"}]})
        self.guard.undo(first)
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\nx\r\n")
        self.guard.undo()
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n")

    def test_an_older_set_waits_for_a_newer_one_on_the_same_line(self):
        first = self.apply(THREE[0])
        self.apply({"note": "log.md", "action": "edit", "changes": [{"find": "second", "replace": "x"}]})
        before = self.state()
        with self.assertRaisesRegex(Stopped, "log.md"):
            self.guard.undo(first)
        self.assertEqual(self.state(), before)

    def test_a_note_changed_since_stops_undo_and_nothing_is_touched(self):
        self.apply(*THREE)
        self.write("log.md", "# Log\r\n- first\r\n- second by hand\r\n")
        before = self.state()
        with self.assertRaisesRegex(Stopped, "log.md"):
            self.guard.undo()
        self.assertEqual(self.state(), before)
        back = self.guard.undo(leave_changed=True)
        self.assertEqual((back.left, back.joined), (["log.md"], []))
        self.assertIn("by hand", self.read("log.md"))
        self.assertIn("building", self.read("wiki/Đồ án.md"))
        self.assertFalse(os.path.exists(self.at("wiki/new")))

    def test_lines_written_since_stay_and_only_the_set_goes(self):
        self.apply(*THREE)
        self.write("log.md", "# Log\r\n- before\r\n- first\r\n- second\r\n- by hand\r\n")
        self.write("wiki/Đồ án.md", "---\nstatus: done\n---\nText\n\nThêm một dòng.\n")
        back = self.guard.undo()
        self.assertEqual((back.left, back.joined), ([], ["log.md", "wiki/Đồ án.md"]))
        self.assertEqual(self.read("log.md"), "# Log\r\n- before\r\n- first\r\n- by hand\r\n")
        self.assertEqual(self.read("wiki/Đồ án.md"), "---\nstatus: building\n---\nText\n\nThêm một dòng.\n")
        self.assertFalse(os.path.exists(self.at("wiki/new")))
        self.assertEqual(self.guard.history()[-1].state, "undone")

    def test_the_text_before_such_an_undo_is_kept_outside_the_vault(self):
        self.apply(THREE[0])
        self.write("log.md", "# Log\r\n- first\r\n- second\r\n- by hand\r\n")
        self.guard.undo()
        folder = os.path.join(self.guard.keep, "sets", "0001")
        with open(os.path.join(folder, "1 now.md"), "rb") as f:
            self.assertEqual(f.read(), b"# Log\r\n- first\r\n- second\r\n- by hand\r\n")

    def test_a_new_note_that_was_written_in_since_is_not_deleted(self):
        self.apply(*THREE)
        self.write("wiki/new/Mới.md", "# Mới\nby hand\n")
        with self.assertRaisesRegex(Stopped, "Mới.md"):
            self.guard.undo()
        self.assertEqual(self.guard.undo(leave_changed=True).left, ["wiki/new/Mới.md"])
        self.assertEqual(self.read("wiki/new/Mới.md"), "# Mới\nby hand\n")

    def test_a_note_that_is_no_longer_text_is_left_alone(self):
        self.apply(THREE[0])
        self.write("log.md", b"\xff\xfe")
        with self.assertRaisesRegex(Stopped, "log.md"):
            self.guard.undo()

    def test_a_note_deleted_since_stays_deleted(self):
        self.apply(THREE[0])
        os.remove(self.at("log.md"))
        with self.assertRaisesRegex(Stopped, "log.md"):
            self.guard.undo()
        self.assertEqual(self.guard.undo(leave_changed=True).left, ["log.md"])
        self.assertFalse(os.path.exists(self.at("log.md")))

    def test_a_note_saved_while_undo_is_at_work_keeps_that_too(self):
        self.apply(*THREE)
        real, done = files.put, []

        def put(path, *rest, **more):
            if path.endswith("log.md") and not done:
                done.append(1)
                self.write("log.md", "# Log\r\n- first\r\n- second\r\n- just now\r\n")
            return real(path, *rest, **more)
        with mock.patch.object(files, "put", put):
            self.assertEqual(self.guard.undo().joined, ["log.md"])
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n- just now\r\n")

    def test_a_folder_the_set_made_stays_if_something_is_in_it(self):
        self.apply(*THREE)
        self.write("wiki/new/mine.md", "mine\n")
        self.guard.undo()
        self.assertEqual(self.read("wiki/new/mine.md"), "mine\n")

    def test_a_deleted_note_that_was_made_again_by_hand_is_not_overwritten(self):
        self.apply({"note": "index.md", "action": "delete", "fingerprint": "sha256:" + files.sha(self.read("index.md").encode())})
        self.write("index.md", "mine\n")
        with self.assertRaisesRegex(Stopped, "index.md"):
            self.guard.undo()
        self.assertEqual(self.read("index.md"), "mine\n")

    def test_the_vault_may_have_moved(self):
        before = self.state()
        self.apply(*THREE)
        keep, new = self.guard.keep, os.path.join(self.folder, "moved")
        os.rename(self.vault, new)
        self.vault = new
        Guard(new, keep).undo()
        self.assertEqual(self.state(), before)

    def test_history_tells_what_happened(self):
        self.apply(*THREE)
        self.guard.undo()
        self.apply(THREE[0])
        self.assertEqual([(s.state, s.title, len(s.notes)) for s in self.guard.history()], [("undone", "Test", 3), ("applied", "Test", 1)])


class Interrupted(VaultTest):
    """The program ends at once in the middle, as in a power cut."""
    CODE = """
import os, sys
sys.path[:0] = [{here!r}]
from guard import files
from guard.sets import Guard
from guard.plan import load
real, count = files.{name}, [0]
def stop(*a):
    count[0] += 1
    if count[0] == {number}: {when}
    real(*a)
    if count[0] == {number}: os._exit(9)
files.{name} = stop
g = Guard({vault!r})
if {undo}: g.undo()
else:
    w = g.look(load(open({plan!r}, 'rb').read())); g.apply(w.plan, w.code)
"""

    def cut(self, name, number, before=False, undo=False):
        import json
        plan = os.path.join(self.folder, "plan.json")
        with open(plan, "w") as f:
            json.dump({"format": "edit-plan", "version": 1, "title": "Test", "notes": THREE}, f)
        code = self.CODE.format(here=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), name=name, number=number, vault=self.vault,
                                plan=plan, undo=undo, when="os._exit(9)" if before else "pass")
        ran = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        self.assertIn(ran.returncode, (0, 9), ran.stderr)
        return ran.returncode == 9

    def test_undo_puts_everything_back_whenever_applying_was_cut(self):
        before = self.state()
        cuts = 0
        for name in ("put", "keep_whole"):
            for number in range(1, 15):
                for early in (True, False):
                    if not self.cut(name, number, early):
                        self.guard.undo()
                        continue
                    cuts += 1
                    if any(s.state == "unfinished" for s in self.guard.history()):
                        with self.assertRaisesRegex(Problem, "undo"):
                            self.apply(THREE[0])
                        self.guard.undo()
                    elif self.guard.history() and self.guard.history()[-1].state == "applied":
                        self.guard.undo()
                    self.assertEqual(self.state(), before, (name, number, early))
        self.assertGreater(cuts, 15)

    def test_undo_that_was_cut_can_go_on(self):
        before = self.state()
        cuts = 0
        for name in ("put", "keep_whole"):
            for number in range(1, 8):
                for early in (True, False):
                    self.apply(*THREE)
                    if self.cut(name, number, early, undo=True):
                        cuts += 1
                        if self.guard.history()[-1].state != "undone":
                            self.guard.undo()
                    self.assertEqual(self.state(), before, (name, number, early))
        self.assertGreater(cuts, 6)

    def test_undo_among_later_lines_that_was_cut_can_go_on(self):
        plan = (*THREE, {"note": "index.md", "action": "edit", "changes": [{"find": "Index", "replace": "All notes"}]})
        cuts = 0
        for name in ("put", "keep_whole"):
            for number in range(1, 12):
                for early in (True, False):
                    before = self.state()
                    self.apply(*plan)
                    for note in ("log.md", "index.md"):
                        with open(self.at(note), "ab") as f:
                            f.write(b"- later\r\n")
                    if self.cut(name, number, early, undo=True):
                        cuts += 1
                        if self.guard.history()[-1].state != "undone":
                            self.guard.undo()
                    for note in ("log.md", "index.md"):
                        self.assertEqual(self.read(note).encode(), before[note][0] + b"- later\r\n", (name, number, early))
                        self.write(note, before[note][0])
                    self.assertFalse(os.path.exists(self.at("wiki/new")))
                    self.assertIn("building", self.read("wiki/Đồ án.md"))
        self.assertGreater(cuts, 12)

    def test_two_at_once_are_not_possible(self):
        with self.guard.alone():
            with self.assertRaisesRegex(Stopped, "already running"):
                Guard(self.vault).undo()


class Put(VaultTest):
    """One file is replaced. A save at the same moment is never lost."""

    def setUp(self):
        super().setUp()
        self.keep = os.path.join(self.folder, "keep")
        os.makedirs(self.keep)
        self.path = self.at("log.md")

    def test_replaces_creates_and_removes(self):
        files.put(self.path, b"new", self.read("log.md").encode(), self.keep)
        self.assertEqual(self.read("log.md"), "new")
        files.put(self.path, None, b"new", self.keep)
        self.assertFalse(os.path.exists(self.path))
        files.put(self.path, b"again", None, self.keep)
        self.assertEqual(self.read("log.md"), "again")
        self.assertEqual(os.listdir(self.keep), [])

    def test_a_file_that_is_not_as_expected_stays(self):
        for new, old in ((b"new", b"other"), (None, b"other"), (b"new", None)):
            with self.assertRaises(files.Changed):
                files.put(self.path, new, old, self.keep)
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n")
        self.assertEqual(os.listdir(self.keep), [])

    def test_a_save_between_the_last_look_and_the_replacement_comes_back(self):
        old, real = self.read("log.md").encode(), os.replace
        for new in (b"new", None):
            self.write("log.md", old)

            def late(a, b):
                if b == self.path or a == self.path:
                    if not late.done:
                        late.done = True
                        with open(self.path, "ab") as f:
                            f.write(b"by hand")
                real(a, b)
            late.done = False
            with mock.patch.object(os, "replace", late), self.assertRaises(files.Changed):
                files.put(self.path, new, old, self.keep)
            self.assertEqual(self.read("log.md").encode(), old + b"by hand", new)

    def test_a_note_that_appears_at_the_last_moment_is_not_overwritten(self):
        path, real = self.at("new.md"), os.link

        def late(a, b):
            with open(path, "wb") as f:
                f.write(b"mine")
            real(a, b)
        with mock.patch.object(os, "link", late), self.assertRaises(files.Changed):
            files.put(path, b"new", None, self.keep)
        self.assertEqual(self.read("new.md"), "mine")

    def test_a_file_marked_as_read_only_is_left_alone(self):
        # The tests may run as an administrator, who may write everything. So the answer of the computer is played.
        with mock.patch("os.access", return_value=False), self.assertRaisesRegex(OSError, "read-only"):
            files.put(self.at("log.md"), b"new", self.read("log.md").encode(), self.folder)
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n")
        self.assertFalse([n for n in os.listdir(self.folder) if n.endswith(".tmp")])

    def test_the_rights_of_a_file_stay(self):
        os.chmod(self.path, 0o640)
        rights = os.stat(self.path).st_mode  # Windows keeps only whether a file is read-only
        files.put(self.path, b"new", self.read("log.md").encode(), self.keep)
        self.assertEqual(os.stat(self.path).st_mode, rights)

    @unittest.skipUnless(os.name == "nt", "only Windows keeps this date")
    def test_the_created_date_stays(self):
        long_ago = 1_600_000_000_000_000_000
        files.set_made_at(self.path, long_ago)
        self.assertEqual(files.made_at(self.path), long_ago)
        files.put(self.path, b"new", self.read("log.md").encode(), self.keep)
        self.assertEqual((self.read("log.md"), files.made_at(self.path)), ("new", long_ago))

    @unittest.skipUnless(os.name == "nt", "only Windows refuses this")
    def test_a_file_that_is_really_held_open(self):
        text = self.read("log.md")
        with open(self.path, "rb"), self.assertRaises(PermissionError):
            files.put(self.path, b"new", text.encode(), self.keep)
        self.assertEqual(self.read("log.md"), text)
        files.put(self.path, b"new", text.encode(), self.keep)
        self.assertEqual(self.read("log.md"), "new")



class Records(VaultTest):
    def test_a_record_that_cannot_be_used_stops_everything_in_words(self):
        self.apply(*THREE)
        path = os.path.join(self.guard.keep, "sets", "0001", "set.json")
        with open(path, "rb") as f:
            good = f.read()
        for bad, word in ((b"{", "damaged"), (b"[]", "damaged"), (b'{"version": 1}', "damaged"), (good.replace(b'"version": 1', b'"version": 2'), "newer")):
            with open(path, "wb") as f:
                f.write(bad)
            for act in (self.guard.history, self.guard.undo, lambda: self.apply({"note": "index.md", "action": "edit", "changes": [{"at_end": "x"}]})):
                with self.assertRaisesRegex(Problem, word):
                    act()


if __name__ == "__main__":
    unittest.main()
