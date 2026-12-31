"""The commands, and the questions that come without one."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import unittest
from unittest import mock

from guard.commands import main
from guard.problem import NoScreen
from tests.helpers import THREE, VaultTest

PROGRAM = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "safe_edit_guard.py")


class Commands(VaultTest):
    def setUp(self):
        super().setUp()
        self.file = os.path.join(self.folder, "plan.json")
        self.save(*THREE)

    def save(self, *notes):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"format": "edit-plan", "version": 1, "title": "Three notes", "notes": notes}, f)

    def run_it(self, *args):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = main([str(a) for a in args])
        return code, said.getvalue()

    def code(self):
        return re.search(r"\b[0-9A-F]{4}-[0-9A-F]{4}\b", self.run_it("preview", self.vault, self.file)[1]).group()

    def test_preview_apply_history_undo(self):
        before = self.state()
        code, said = self.run_it("preview", self.vault, self.file)
        self.assertEqual(code, 0)
        self.assertEqual(self.state(), before)
        page = re.search(r"\S.*\.html", said).group().split(": ", 1)[1]
        self.assertTrue(os.path.isfile(page), page)
        code, said = self.run_it("apply", self.vault, self.file, "--approve", self.code())
        self.assertEqual(code, 0, said)
        self.assertIn("undo", said)
        self.assertIn("- second", self.read("log.md"))
        self.assertRegex(self.run_it("history", self.vault)[1], r"0001.*applied.*Three notes")
        code, said = self.run_it("undo", self.vault)
        self.assertEqual(code, 0, said)
        self.assertEqual(self.state(), before)

    def test_apply_needs_the_code(self):
        before = self.state()
        self.assertEqual(self.run_it("apply", self.vault, self.file)[0], 2)
        self.assertEqual(self.run_it("apply", self.vault, self.file, "--approve", "0000-0000")[0], 1)
        self.assertEqual(self.state(), before)

    def test_a_second_apply_says_that_it_is_done(self):
        code = self.code()
        self.run_it("apply", self.vault, self.file, "--approve", code)
        after = self.state()
        again, said = self.run_it("apply", self.vault, self.file, "--approve", code)
        self.assertEqual(again, 0)
        self.assertIn("already applied", said)
        self.assertEqual(self.state(), after)

    def test_a_preview_of_an_applied_plan_says_so(self):
        self.save(THREE[0])  # its text would fit a second time
        self.run_it("apply", self.vault, self.file, "--approve", self.code())
        self.assertIn("already applied", self.run_it("preview", self.vault, self.file)[1])

    def test_parts_can_be_left_out(self):
        self.save(THREE[0], {**THREE[1], "note": "index.md"}, THREE[2])
        code, said = self.run_it("preview", self.vault, self.file)
        self.assertEqual(code, 2)
        self.assertIn("--leave-out 2", said)
        code, said = self.run_it("preview", self.vault, self.file, "--leave-out", "2", "--leave-out", "3.1")
        self.assertEqual(code, 0, said)
        self.assertIn("1 note changes", said)
        given = re.search(r"\b[0-9A-F]{4}-[0-9A-F]{4}\b", said).group()
        self.assertEqual(self.run_it("apply", self.vault, self.file, "--approve", given, "--leave-out", "2")[0], 1, "another choice, another code")
        self.assertEqual(self.run_it("apply", self.vault, self.file, "--approve", given, "--leave-out", "2", "--leave-out", "3.1")[0], 0)
        self.assertIn("building", self.read("wiki/Đồ án.md"))
        self.assertEqual(self.run_it("preview", self.vault, self.file, "--leave-out", "x")[0], 2)

    def test_undo_can_leave_what_was_changed_since(self):
        self.run_it("apply", self.vault, self.file, "--approve", self.code())
        self.write("log.md", "by hand")
        self.write("wiki/Đồ án.md", self.read("wiki/Đồ án.md") + "later\n")
        code, said = self.run_it("undo", self.vault)
        self.assertEqual(code, 1)
        self.assertIn("log.md", said)
        self.assertIn("--leave-changed", said)
        code, said = self.run_it("undo", self.vault, "--leave-changed")
        self.assertEqual(code, 3)
        self.assertRegex(said, "your own lines.*wiki/Đồ án.md")
        self.assertIn("building", self.read("wiki/Đồ án.md"))
        self.assertEqual(self.read("log.md"), "by hand")
        self.assertFalse(os.path.exists(self.at("wiki/new/Mới.md")))

    def test_bad_input_is_told_in_words(self):
        self.assertEqual(self.run_it("preview", self.vault, self.file + "x")[0], 2)
        self.assertEqual(self.run_it("preview", self.vault + "x", self.file)[0], 2)
        self.save({"note": "gone.md", "action": "edit", "changes": [{"at_end": "x"}]})
        code, said = self.run_it("preview", self.vault, self.file)
        self.assertEqual(code, 2)
        self.assertIn("gone.md: this note is not in the vault", said)

    def test_fingerprint_and_make(self):
        code, said = self.run_it("fingerprint", self.at("log.md"), self.at("index.md"))
        self.assertEqual((code, len(re.findall(r"sha256:[0-9a-f]{64}  \S+", said))), (0, 2))
        old, new, out = (os.path.join(self.folder, n) for n in ("a", "b", "made.json"))
        for folder, text in ((old, self.read("log.md")), (new, "# Log\nnew\n")):
            os.mkdir(folder)
            with open(os.path.join(folder, "log.md"), "wb") as f:
                f.write(text.encode())
        self.assertEqual(self.run_it("make", old, new, out, "--title", "Log")[0], 0)
        self.assertEqual(self.run_it("preview", self.vault, out)[0], 0)
        self.assertEqual(self.run_it("make", old, new, out, "--title", "Log")[0], 2, "an existing file is not overwritten")

    def test_as_a_program_with_letters_the_window_does_not_know(self):
        run = subprocess.run([sys.executable, PROGRAM, "preview", self.vault, self.file], capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"})
        self.assertEqual(run.returncode, 0, run.stderr)


class Start(unittest.TestCase):
    """Without a command: the window, and the questions where no window can be opened."""

    def start(self, window):
        from guard.commands import start
        said = io.StringIO()
        with mock.patch.dict(sys.modules, {"guard.window": window}), mock.patch.object(sys, "argv", ["x"]), mock.patch("builtins.input", side_effect=EOFError), contextlib.redirect_stdout(said):
            self.assertEqual(start(), 0)
        return said.getvalue()

    def test_the_window(self):
        window = mock.Mock()
        self.assertEqual(self.start(window), "")
        self.assertTrue(window.run.call_args[0][0].endswith("settings.json"))

    def test_questions_where_python_has_no_windows(self):
        self.assertIn("No note is changed before you type yes", self.start(None))

    def test_questions_where_there_is_no_screen(self):
        self.assertIn("No note is changed before you type yes", self.start(mock.Mock(run=mock.Mock(side_effect=NoScreen("no display")))))

    def test_other_mistakes_are_not_hidden(self):
        with self.assertRaises(ValueError):
            self.start(mock.Mock(run=mock.Mock(side_effect=ValueError)))


class Questions(VaultTest):
    """F5 in Thonny: no command, only questions."""

    def setUp(self):
        super().setUp()
        self.file = os.path.join(self.folder, "plan.json")
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"format": "edit-plan", "version": 1, "title": "Three notes", "notes": THREE}, f)
        self.settings = os.path.join(self.folder, "settings.json")
        self.opened = []

    def talk(self, *answers):
        from guard.questions import ask
        left, said = list(answers), []

        def answer(question):
            said.append(question)
            if not left:
                raise EOFError
            return left.pop(0)

        ask(self.settings, answer, lambda *words: said.append(" ".join(words)), self.opened.append)
        self.assertEqual(left, [], "\n".join(said))
        return "\n".join(said)

    def test_apply_after_yes_then_undo(self):
        before = self.state()
        said = self.talk(f'"{self.vault}"', "1", self.file, "yes", "4")
        self.assertIn("- second", self.read("log.md"))
        self.assertEqual(len(self.opened), 1)
        self.assertIn("2 notes change", said)
        self.talk("", "2", "yes", "4")  # the vault is remembered
        self.assertEqual(self.state(), before)

    def test_anything_but_yes_changes_nothing(self):
        before = self.state()
        for word in ("", "no", "y", "1"):
            self.assertIn("Nothing was changed", self.talk(self.vault, "1", self.file, word, "4"))
        self.assertEqual(self.state(), before)

    def test_a_note_that_changes_while_the_person_reads_is_shown_again(self):
        self.change_while_reading("yes", "yes", "4")
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n- by hand\r\n- second\r\n")
        self.assertEqual(len(self.opened), 2)

    def test_and_is_not_changed_without_a_new_yes(self):
        said = self.change_while_reading("yes", "no", "4")
        self.assertIn("Not applied", said)
        self.assertNotIn("second", self.read("log.md"))
        self.assertFalse(os.path.exists(self.at("wiki/new/Mới.md")))

    def change_while_reading(self, *words):
        from guard.questions import ask
        answers = iter([self.vault, "1", self.file, *words])
        said = []

        def answer(question):
            word = next(answers)
            if word == "yes" and "by hand" not in self.read("log.md"):
                self.write("log.md", "# Log\r\n- first\r\n- by hand\r\n")
            return word

        ask(self.settings, answer, lambda *words: said.append(" ".join(words)), self.opened.append)
        return "\n".join(said)

    def test_mistakes_are_asked_again(self):
        said = self.talk("", self.vault + "x", self.vault, "9", "1", self.file + "x", "2", "3", "4")
        self.assertIn("There is no folder here", said)
        self.assertIn("nothing to undo", said)

    def test_a_plan_that_does_not_fit_says_that_nothing_was_changed(self):
        self.write("wiki/new/Mới.md", "by hand")
        said = self.talk(self.vault, "1", self.file, "no", "4")
        self.assertIn("already a note with this name", said)
        self.assertIn("Nothing was changed", said)

    def test_the_rest_of_such_a_plan_can_be_applied(self):
        self.write("wiki/new/Mới.md", "by hand")
        said = self.talk(self.vault, "1", self.file, "yes", "yes", "4")
        self.assertIn("Left out: 2", said)
        self.assertEqual(self.read("wiki/new/Mới.md"), "by hand")
        self.assertIn("- second", self.read("log.md"))

    def test_a_plan_of_which_nothing_fits(self):
        self.write("wiki/new/Mới.md", "by hand")
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"format": "edit-plan", "version": 1, "title": "One", "notes": [THREE[1]]}, f)
        said = self.talk(self.vault, "1", self.file, "yes", "4")
        self.assertIn("Nothing is left of the plan", said)

    def test_the_code_for_programs_is_not_shown_to_a_person_who_types_yes(self):
        self.assertNotIn("Code of this preview", self.talk(self.vault, "1", self.file, "no", "4"))

    def test_undo_names_notes_changed_since_and_offers_to_leave_them(self):
        self.talk(self.vault, "1", self.file, "yes", "4")
        self.write("log.md", "by hand")
        said = self.talk("", "2", "yes", "yes", "4")
        self.assertIn("log.md", said)
        self.assertEqual(self.read("log.md"), "by hand")
        self.assertFalse(os.path.exists(self.at("wiki/new/Mới.md")))

    def test_a_closed_window_ends_quietly(self):
        self.talk(self.vault)
