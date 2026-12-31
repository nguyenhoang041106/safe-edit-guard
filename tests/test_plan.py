"""Reading a plan, and finding its notes in the vault."""
import hashlib
import json
import os
import unicodedata
import unittest

from guard.plan import load
from guard.problem import Problem
from tests.helpers import VaultTest


def raw(**changes):
    plan = {"format": "edit-plan", "version": 1, "title": "T", "notes": [{"note": "a.md", "action": "create", "text": "x"}], **changes}
    return json.dumps({k: v for k, v in plan.items() if v is not ...}).encode()


class Load(unittest.TestCase):
    def refused(self, data, why):
        with self.assertRaisesRegex(Problem, why):
            load(data)

    def test_reads_what_the_format_has(self):
        plan = load(b"\xef\xbb\xbf" + raw(made_by="Fact freshness 1.0.0", generated="2026-12-31"))
        self.assertEqual((plan.title, plan.made_by, plan.notes[0].note, plan.notes[0].action), ("T", "Fact freshness 1.0.0", "a.md", "create"))

    def test_refuses_what_is_not_a_plan(self):
        self.refused(b"hello", "not a plan")
        self.refused(b"\xff\xfe", "not a plan")
        self.refused(b"[" * 100000, "not a plan")
        self.refused(b"[1]", "not a plan")
        self.refused(raw(format="freshness"), "not a plan")
        self.refused(raw(version=2), "newer")
        self.refused(raw(title=...), "title")
        self.refused(raw(notes=[]), "no notes")
        self.refused(raw(notes="a"), "no notes")
        self.refused(raw().replace(b'"T"', b"NaN"), "not a plan")

    def test_refuses_a_field_that_is_written_twice(self):
        self.refused(raw().replace(b'"text": "x"', b'"text": "x", "text": "y"'), "twice")

    def test_refuses_incomplete_notes_and_tells_all_of_them(self):
        good = "sha256:" + "0" * 64
        with self.assertRaises(Problem) as caught:
            load(raw(notes=[{"note": "a.md", "action": "move"}, {"note": "b.md", "action": "create"}, {"action": "edit", "changes": []},
                            {"note": "c.md", "action": "edit", "changes": []}, {"note": "d.md", "action": "delete"},
                            {"note": "e.md", "action": "rewrite", "text": "x"}, {"note": "f.md", "action": "delete", "fingerprint": "abc"},
                            {"note": "g.md", "action": "delete", "fingerprint": good}, 7]))
        text = str(caught.exception)
        for part in ("a.md: unknown action", "b.md: “text”", "note 3: ", "c.md: no changes", "d.md: .*fingerprint", "e.md: .*fingerprint",
                     "f.md: .*fingerprint", "note 9: "):
            self.assertRegex(text, part)
        self.assertNotIn("g.md", text)

    def test_refuses_a_number_without_end(self):
        data = raw(notes=[{"note": "a.md", "action": "edit", "changes": [{"property": "p", "set": 7}]}]).replace(b"7}", b"1e999}")
        self.refused(data, "not a plan")

    def test_unknown_fields_are_ignored_but_mentioned(self):
        plan = load(raw(colour="red", notes=[{"note": "a.md", "action": "edit", "changes": [{"find": "a", "replace": "b", "nth": 2}]}]))
        self.assertEqual(len(plan.notices), 2)
        self.assertIn("nth", " ".join(plan.notices))

    def test_refuses_two_entries_for_one_note(self):
        one = {"note": "Đồ.md", "action": "create", "text": "x"}
        self.refused(raw(notes=[one, {**one, "note": unicodedata.normalize("NFD", "đồ.md")}]), "twice")

    def test_refuses_names_that_lead_elsewhere(self):
        for name in ("../a.md", "/a.md", "C:/a.md", "a\\b.md", "a//b.md", "./a.md", "a/../b.md", ".obsidian/a.md", "x/.git/a.md", "a.md:b.md",
                     "a.py", "a", "", "a.md/", "a\nb.md", "a.md ", ".md"):
            with self.subTest(name):
                self.refused(raw(notes=[{"note": name, "action": "create", "text": "x"}]), "name")

    def test_refuses_new_names_that_windows_cannot_hold(self):
        for name in ("what?.md", "CON.md", "x/aux.txt.md", "a*.md", "x /a.md", "x./a.md", 'a".md'):
            with self.subTest(name):
                self.refused(raw(notes=[{"note": name, "action": "create", "text": "x"}]), "Windows")
        load(raw(notes=[{"note": "what?.md", "action": "edit", "changes": [{"at_end": "x"}]}]))

    def test_random_damage_never_ends_in_a_crash(self):
        import random
        r, good = random.Random(3), raw(notes=[{"note": "a.md", "action": "edit", "changes": [{"find": "a", "replace": "b"}], "why": "w"}])
        for _ in range(3000):
            data = bytearray(good)
            for _ in range(r.randrange(1, 4)):
                data[r.randrange(len(data))] = r.choice(b'"{}[]:,0a\\\x00\xff')
            try:
                load(bytes(data))
            except Problem:
                pass


class Look(VaultTest):
    def refused(self, why, *notes):
        before = self.state()
        with self.assertRaisesRegex(Problem, why):
            self.guard.look(self.plan(*notes))
        self.assertEqual(self.state(), before)

    def test_shows_before_and_after_and_writes_nothing_in_the_vault(self):
        before = self.state()
        work = self.guard.look(self.plan({"note": "log.md", "action": "edit", "changes": [{"at_end": "- second"}]}))
        self.assertEqual((work.steps[0].before, work.steps[0].after), (b"# Log\r\n- first\r\n", b"# Log\r\n- first\r\n- second\r\n"))
        self.assertEqual(self.state(), before)

    def test_the_fingerprint_has_to_fit(self):
        right = "sha256:" + hashlib.sha256(b"# Log\r\n- first\r\n").hexdigest()
        self.guard.look(self.plan({"note": "log.md", "action": "delete", "fingerprint": right}))
        self.refused("changed since the plan was made", {"note": "log.md", "action": "delete", "fingerprint": "sha256:" + "0" * 64})

    def test_missing_and_existing_notes(self):
        self.refused("not in the vault", {"note": "no.md", "action": "edit", "changes": [{"at_end": "x"}]})
        self.refused("already", {"note": "log.md", "action": "create", "text": "x"})

    def test_a_name_in_other_letter_case_is_not_the_same(self):
        self.refused("Log.md.*log.md", {"note": "Log.md", "action": "edit", "changes": [{"at_end": "x"}]})
        self.refused("already", {"note": "LOG.md", "action": "create", "text": "x"})
        self.refused("Wiki.*wiki", {"note": "Wiki/New.md", "action": "create", "text": "x"})

    def test_a_name_with_accents_stored_in_another_way_is_found(self):
        self.write(unicodedata.normalize("NFD", "wiki/Tiếng.md"), "a\n")
        work = self.guard.look(self.plan({"note": "wiki/Tiếng.md", "action": "edit", "changes": [{"at_end": "x"}]}))
        self.assertEqual(work.steps[0].after, b"a\nx\n")
        self.refused("already", {"note": "wiki/Tiếng.md", "action": "create", "text": "x"})

    def test_links_that_lead_out_of_the_vault_are_refused(self):
        outside = os.path.join(self.folder, "outside")
        os.makedirs(outside)
        with open(os.path.join(outside, "a.md"), "w") as f:
            f.write("a\n")
        os.symlink(outside, self.at("out"))
        os.symlink(os.path.join(outside, "a.md"), self.at("a.md"))
        for note in ("out/a.md", "a.md"):
            self.refused("link", {"note": note, "action": "edit", "changes": [{"at_end": "x"}]})
        self.refused("link", {"note": "out/b.md", "action": "create", "text": "x"})

    def test_a_file_where_a_folder_should_be(self):
        self.refused("folder", {"note": "log.md/new.md", "action": "create", "text": "x"})
        os.makedirs(self.at("dir.md"))
        self.refused("folder", {"note": "dir.md", "action": "edit", "changes": [{"at_end": "x"}]})

    def test_problems_name_their_note_and_come_together(self):
        with self.assertRaises(Problem) as caught:
            self.guard.look(self.plan({"note": "log.md", "action": "edit", "changes": [{"find": "zzz", "replace": ""}]},
                                      {"note": "no.md", "action": "edit", "changes": [{"at_end": "x"}]}))
        self.assertEqual([line.split(":")[0] for line in caught.exception.lines], ["1.1  log.md", "2  no.md"])

    def test_a_plan_that_changes_nothing_is_refused(self):
        self.refused("nothing", {"note": "log.md", "action": "edit", "changes": [{"find": "first", "replace": "first"}]})

    def test_the_code_changes_with_the_plan_the_notes_and_the_vault(self):
        a = {"note": "log.md", "action": "edit", "changes": [{"at_end": "x"}]}
        codes = [self.guard.look(self.plan(a)).code, self.guard.look(self.plan(a)).code,
                 self.guard.look(self.plan({**a, "changes": [{"at_end": "y"}]})).code]
        self.write("log.md", "# Log\r\n- first!\r\n")
        codes.append(self.guard.look(self.plan(a)).code)
        self.assertEqual(codes[0], codes[1])
        self.assertEqual(len(set(codes)), 3)
        self.assertRegex(codes[0], r"^[0-9A-F]{4}-[0-9A-F]{4}$")

    def test_new_notes_come_first_and_deletions_last(self):
        """So a link in a changed note never leads nowhere, not even if applying is cut in the middle."""
        mark = "sha256:" + hashlib.sha256(self.read("index.md").encode()).hexdigest()
        work = self.guard.look(self.plan({"note": "index.md", "action": "delete", "fingerprint": mark},
                                         {"note": "log.md", "action": "edit", "changes": [{"at_end": "[[New]]"}]},
                                         {"note": "New.md", "action": "create", "text": "x"}))
        self.assertEqual([s.note for s in work.steps], ["index.md", "log.md", "New.md"], "the person sees the order of the plan")
        self.guard.apply(work.plan, work.code)
        self.assertEqual(self.guard.history()[0].notes, ["New.md", "log.md", "index.md"])

    def test_warnings(self):
        def said(*notes):
            return " ".join(n for s in self.guard.look(self.plan(*notes)).steps for n in s.notices)
        mark = "sha256:" + hashlib.sha256(self.read("wiki/Đồ án.md").encode()).hexdigest()
        self.assertIn("1 other note links to it", said({"note": "wiki/Đồ án.md", "action": "delete", "fingerprint": mark}))
        self.assertIn("no fingerprint", said({"note": "log.md", "action": "edit", "changes": [{"at_end": "x"}]}))
        self.assertIn("most of", said({"note": "log.md", "action": "edit", "changes": [{"find": "# Log\n- first\n", "replace": ""}]}))
        self.write("CLAUDE.md", "rules\n")
        self.assertIn("rules for Claude", said({"note": "CLAUDE.md", "action": "edit", "changes": [{"at_end": "x"}]}))
        self.assertIn("cannot be seen", said({"note": "log.md", "action": "edit", "changes": [{"at_end": "x\u200by\u202e"}]}))
        self.assertIn("comment", said({"note": "log.md", "action": "edit", "changes": [{"at_end": "%% hidden %%"}]}))


if __name__ == "__main__":
    unittest.main()
