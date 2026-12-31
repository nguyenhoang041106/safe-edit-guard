"""Making a plan from two folders: copies of the notes, and the same copies after editing."""
import json
import os

from guard.make import make
from guard.plan import load
from guard.problem import Problem
from tests.helpers import VaultTest


class Make(VaultTest):
    def setUp(self):
        super().setUp()
        self.old, self.new = os.path.join(self.folder, "old"), os.path.join(self.folder, "new")
        for folder in (self.old, self.new):
            for note in ("log.md", "index.md", "wiki/Đồ án.md"):
                self.put(folder, note, self.read(note))

    def put(self, folder, note, text):
        path = os.path.join(folder, *note.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(text.encode("utf-8"))

    def test_the_plan_does_to_the_vault_what_was_done_to_the_copies(self):
        self.put(self.new, "log.md", "# Log\n- first\n- second\n")
        self.put(self.new, "wiki/new.md", "# New\n")
        raw, left = make(self.old, self.new, "From a chat", "A chat")
        self.assertEqual(left, [])
        plan = load(raw)
        self.assertEqual([(n.note, n.action) for n in plan.notes], [("log.md", "rewrite"), ("wiki/new.md", "create")])
        self.guard.apply(plan, self.guard.look(plan).code)
        self.assertEqual(self.read("log.md"), "# Log\r\n- first\r\n- second\r\n")
        self.assertEqual(self.read("wiki/new.md"), "# New\n")

    def test_the_plan_stops_if_the_vault_has_moved_on(self):
        self.put(self.new, "log.md", "# Log\n- changed\n- second\n")
        self.write("log.md", "# Log\r\n- by hand\r\n")
        plan = load(make(self.old, self.new, "T")[0])
        with self.assertRaisesRegex(Problem, "changed since the plan was made"):
            self.guard.look(plan)

    def test_new_lines_in_the_vault_are_kept_where_the_plan_changes_something_else(self):
        self.put(self.new, "log.md", "# Log of the pump\n- first\n")
        self.write("log.md", "# Log\r\n- first\r\n- by hand\r\n")
        step = self.guard.look(load(make(self.old, self.new, "T")[0])).steps[0]
        self.assertEqual(step.after.decode(), "# Log of the pump\r\n- first\r\n- by hand\r\n")

    def test_a_copy_that_is_gone_is_only_deleted_when_named(self):
        os.remove(os.path.join(self.new, "index.md"))
        self.put(self.new, "log.md", "# Log\n")
        raw, left = make(self.old, self.new, "T")
        self.assertEqual([n["note"] for n in json.loads(raw)["notes"]], ["log.md"])
        self.assertRegex(" ".join(left), "index.md.*--delete")
        raw, left = make(self.old, self.new, "T", delete=["index.md"])
        self.assertEqual([(n["note"], n["action"]) for n in json.loads(raw)["notes"]], [("index.md", "delete"), ("log.md", "rewrite")])

    def test_only_notes_that_were_copied_can_be_deleted(self):
        for note in ("other.md", "log.md"):
            with self.assertRaisesRegex(Problem, note):
                make(self.old, self.new, "T", delete=[note])

    def test_files_that_are_no_notes_are_left_out_and_named(self):
        self.put(self.new, "picture.png", "x")
        self.put(self.new, ".obsidian/app.json", "{}")
        self.put(self.new, "log.md", "# Log\n")
        raw, left = make(self.old, self.new, "T")
        self.assertEqual(len(json.loads(raw)["notes"]), 1)
        self.assertIn("picture.png", " ".join(left))

    def test_nothing_to_do(self):
        with self.assertRaisesRegex(Problem, "same"):
            make(self.old, self.new, "T")
        with self.assertRaisesRegex(Problem, "no folder"):
            make(self.old, self.new + "x", "T")
