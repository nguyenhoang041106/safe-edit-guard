"""What a person gets to see before they say yes."""
import re
import unittest

from guard.plan import leave_out
from guard.preview import as_page, as_text
from tests.helpers import THREE, VaultTest


class Preview(VaultTest):
    def both(self, *notes, **more):
        work = self.guard.look(self.plan(*notes, **more))
        return as_text(work), as_page(work, self.vault)

    def test_shows_every_note_with_its_old_and_new_lines(self):
        text, page = self.both(*THREE, title="Tidy up", made_by="A chat")
        for part in ("Tidy up", "A chat", "2 notes change, 1 is new", "log.md", "+ - second", "wiki/new/Mới.md", "+ # Mới", "- status: building", "+ status: done"):
            self.assertIn(part, text)
        for part in ("Tidy up", "A chat", "2 notes change, 1 is new", "log.md", "- second", "wiki/new/Mới.md", "# Mới"):
            self.assertIn(part, page)

    def test_shows_why_notices_and_the_code(self):
        work = self.guard.look(self.plan({"note": "log.md", "action": "edit", "why": "The log was behind", "changes": [{"at_end": "x"}]}))
        for shown in (as_text(work), as_page(work, self.vault)):
            self.assertIn("The log was behind", shown)
            self.assertIn("no fingerprint", shown)
            self.assertIn(work.code, shown)

    def test_changes_are_numbered_as_in_the_plan_so_that_one_can_be_left_out(self):
        plan = self.plan({"note": "log.md", "action": "edit", "changes": [{"at_end": "a"}, {"find": "first", "replace": "1"}, {"property": "status", "set": "done"},
                                                                          {"after": "# Log", "add": "b"}, {"find": "\n- ", "replace": ""}]},
                         {"note": "index.md", "action": "edit", "changes": [{"at_end": "a"}]})
        work = self.guard.look(leave_out(plan, [(1, 1), (1, 5)]))
        for shown in (as_text(work), as_page(work, self.vault)):
            for part in ("1.2 ", "“first” becomes “1”", "1.3 ", "status: done", "1.4 ", "adds after “# Log” “b”", "Left out: 1.1, 1.5"):
                self.assertIn(part, shown)
            self.assertNotIn("1.1  ", shown)
            self.assertNotIn("2.1  ", shown, "one change needs no number of its own")

    def test_a_deletion_shows_the_whole_old_text(self):
        self.write("old.md", "".join(f"line {i}\n" for i in range(50)))
        import hashlib
        mark = "sha256:" + hashlib.sha256(self.read("old.md").encode()).hexdigest()
        text, page = self.both({"note": "old.md", "action": "delete", "fingerprint": mark})
        self.assertIn("1 is deleted", text)
        self.assertEqual(len(re.findall(r"^\s*- line \d+$", text, re.M)), 50)
        self.assertEqual(page.count(">line "), 50)

    def test_far_apart_changes_show_only_the_lines_around_them(self):
        self.write("long.md", "".join(f"line {i}\n" for i in range(1, 101)))
        text, page = self.both({"note": "long.md", "action": "edit", "changes": [{"find": "line 10\n", "replace": "ten\n"}, {"find": "line 90\n", "replace": "ninety\n"}]})
        for shown in (text, page):
            self.assertIn("line 8", shown)
            self.assertIn("line 92", shown)
            self.assertNotIn("line 50", shown)
        self.assertIn("line 7 on", text)

    def test_text_of_a_note_cannot_become_a_part_of_the_page(self):
        evil = "<script>alert(1)</script><img src=x onerror=alert(1)>"
        _, page = self.both({"note": "a&b.md", "action": "create", "why": evil, "text": evil}, title=evil, made_by=evil)
        self.assertNotIn("<script", page)
        self.assertNotIn("<img", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("a&amp;b.md", page)
        self.assertIn("default-src 'none'", page)

    def test_the_text_cannot_steer_the_window_it_is_shown_in(self):
        text, _ = self.both({"note": "a.md", "action": "create", "text": "x"}, title="T\u202eevil")
        self.assertNotIn("\u202e", text)

    def test_shows_what_the_eye_would_miss(self):
        text, page = self.both({"note": "a.md", "action": "create", "text": "two spaces  \n\ttab\nzero\u200bwidth\nturned\u202eround\n"})
        for shown in (text, page):
            self.assertIn("two spaces··", shown)
            self.assertIn("⇥", shown)
            self.assertIn("[U+200B]", shown)
            self.assertIn("[U+202E]", shown)
            self.assertNotIn("\u202e", shown)

    def test_marks_the_words_that_differ(self):
        self.write("p.md", "The motor turns at 1500 rpm in the lab.\n")
        _, page = self.both({"note": "p.md", "action": "edit", "changes": [{"find": "1500", "replace": "3000"}]})
        self.assertIn("<b>1500</b>", page)
        self.assertIn("<b>3000</b>", page)

    def test_says_so_when_only_line_ends_change(self):
        import hashlib
        self.write("e.md", "a\nb")
        mark = "sha256:" + hashlib.sha256(b"a\nb").hexdigest()
        for shown in self.both({"note": "e.md", "action": "rewrite", "fingerprint": mark, "text": "a\nb\n"}):
            self.assertIn("Only line ends change", shown)

    def test_an_empty_new_note(self):
        for shown in self.both({"note": "empty.md", "action": "create", "text": ""}):
            self.assertIn("empty", shown.replace("empty.md", ""))


if __name__ == "__main__":
    unittest.main()
