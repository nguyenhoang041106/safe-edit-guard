"""Changes inside one note: what is asked for happens, nothing else, or it is refused."""
import unittest

from guard.changes import Misfits, edit, rewrite
from guard.problem import Problem


class Find(unittest.TestCase):
    def test_replaces_the_passage(self):
        self.assertEqual(edit(b"one\ntwo\nthree\n", [{"find": "two", "replace": "2"}]), b"one\n2\nthree\n")

    def test_refuses_a_passage_that_is_not_there(self):
        with self.assertRaisesRegex(Problem, "not in the note"):
            edit(b"one\n", [{"find": "two", "replace": "2"}])

    def test_refuses_a_passage_that_is_there_twice(self):
        with self.assertRaisesRegex(Problem, "2 times"):
            edit(b"- a\n- a\n", [{"find": "- a", "replace": "- b"}])

    def test_counts_passages_that_overlap(self):
        with self.assertRaisesRegex(Problem, "2 times"):
            edit(b"aaa\n", [{"find": "aa", "replace": "b"}])

    def test_refuses_an_empty_passage(self):
        with self.assertRaisesRegex(Problem, "empty"):
            edit(b"one\n", [{"find": "", "replace": "2"}])

    def test_signs_with_a_meaning_in_patterns_are_plain_text(self):
        self.assertEqual(edit(b"a.c (x) abc\n", [{"find": "a.c (x)", "replace": r"\1$&"}]), b"\\1$& abc\n")

    def test_windows_line_endings_stay_and_new_lines_get_them(self):
        self.assertEqual(edit(b"a\r\nb\r\nc\r\n", [{"find": "a\nb", "replace": "a\nx\nb"}]), b"a\r\nx\r\nb\r\nc\r\n")

    def test_a_passage_that_begins_with_a_line_end_is_found_once(self):
        self.assertEqual(edit(b"a\r\nb\r\n", [{"find": "\nb", "replace": "\nc"}]), b"a\r\nc\r\n")

    def test_mixed_line_endings_stay_as_they_are_elsewhere(self):
        self.assertEqual(edit(b"a\r\nb\nc\r\nd\n", [{"find": "c", "replace": "x"}]), b"a\r\nb\nx\r\nd\n")

    def test_the_mark_at_the_start_of_a_file_stays(self):
        self.assertEqual(edit(b"\xef\xbb\xbfone\n", [{"find": "one", "replace": "1"}]), b"\xef\xbb\xbf1\n")

    def test_several_changes_all_look_at_the_note_as_it_was(self):
        self.assertEqual(edit(b"a b\n", [{"find": "a", "replace": "b"}, {"find": "b", "replace": "c"}]), b"b c\n")

    def test_refuses_changes_that_overlap(self):
        with self.assertRaisesRegex(Problem, "same place"):
            edit(b"one two\n", [{"find": "one t", "replace": "x"}, {"find": "two", "replace": "y"}])

    def test_refuses_a_note_that_is_not_utf8(self):
        with self.assertRaisesRegex(Problem, "UTF-8"):
            edit("Tiếng".encode("cp1258", "replace") + b"\xff", [{"find": "T", "replace": "t"}])

    def test_says_when_only_the_accents_are_stored_differently(self):
        import unicodedata
        note = unicodedata.normalize("NFD", "Tiếng Việt\n").encode()
        with self.assertRaisesRegex(Problem, "accents"):
            edit(note, [{"find": "Tiếng Việt", "replace": "x"}])

    def test_all_problems_are_told_at_once(self):
        with self.assertRaises(Problem) as caught:
            edit(b"one\n", [{"find": "two", "replace": ""}, {"find": "three", "replace": ""}])
        self.assertEqual(len(caught.exception.lines), 2)


class Add(unittest.TestCase):
    def test_after_a_line(self):
        self.assertEqual(edit(b"# Log\nold\n", [{"after": "# Log", "add": "new"}]), b"# Log\nnew\nold\n")

    def test_before_a_line(self):
        self.assertEqual(edit(b"a\r\nc\r\n", [{"before": "c", "add": "b"}]), b"a\r\nb\r\nc\r\n")

    def test_after_the_last_line_without_a_line_end(self):
        self.assertEqual(edit(b"a", [{"after": "a", "add": "b"}]), b"a\nb")

    def test_the_line_has_to_be_the_whole_line(self):
        with self.assertRaisesRegex(Problem, "no line"):
            edit(b"## Log of things\n", [{"after": "## Log", "add": "new"}])

    def test_spaces_at_the_end_of_the_line_do_not_matter(self):
        self.assertEqual(edit(b"## Log  \nx\n", [{"after": "## Log", "add": "new"}]), b"## Log  \nnew\nx\n")

    def test_refuses_a_line_that_is_there_twice(self):
        with self.assertRaisesRegex(Problem, "2 times"):
            edit(b"---\na\n---\n", [{"after": "---", "add": "new"}])

    def test_at_the_end(self):
        self.assertEqual(edit(b"a\r\n", [{"at_end": "b\nc"}]), b"a\r\nb\r\nc\r\n")

    def test_at_the_end_without_a_line_end(self):
        self.assertEqual(edit(b"a", [{"at_end": "b"}]), b"a\nb")

    def test_at_the_end_of_an_empty_note(self):
        self.assertEqual(edit(b"", [{"at_end": "b"}]), b"b\n")

    def test_two_additions_at_one_place_keep_their_order(self):
        self.assertEqual(edit(b"a\n", [{"at_end": "b"}, {"at_end": "c"}]), b"a\nb\nc\n")
        self.assertEqual(edit(b"a", [{"at_end": "b"}, {"at_end": "c"}]), b"a\nb\nc")


class Property(unittest.TestCase):
    NOTE = b"---\r\nstatus: building\r\ntags: [a, b]\r\nlist:\r\n  - x\r\n---\r\nstatus: building\r\n"

    def test_is_set_only_in_the_properties(self):
        self.assertEqual(edit(self.NOTE, [{"property": "status", "set": "done"}]),
                         self.NOTE.replace(b"status: building", b"status: done", 1))

    def test_a_new_one_goes_to_the_end_of_the_properties(self):
        self.assertEqual(edit(b"---\na: 1\n---\nx\n", [{"property": "updated", "set": "2026-12-31"}]),
                         b"---\na: 1\nupdated: 2026-12-31\n---\nx\n")

    def test_a_note_without_properties_gets_them(self):
        self.assertEqual(edit(b"x\n", [{"property": "a", "set": 1}, {"property": "b", "set": True}]),
                         b"---\na: 1\nb: true\n---\nx\n")

    def test_an_empty_property_is_filled(self):
        self.assertEqual(edit(b"---\na:\nb: 1\n---\n", [{"property": "a", "set": "x"}]), b"---\na: x\nb: 1\n---\n")

    def test_text_that_would_be_read_as_something_else_gets_quotes(self):
        for value, written in {"a: b": '"a: b"', "x #y": '"x #y"', "[[Note]]": '"[[Note]]"', "yes": '"yes"', "12": '"12"',
                               "": '""', "- a": '"- a"', "Đồ án": "Đồ án", "a": "a", 'say "x"': 'say "x"', "null": '"null"',
                               "2026-12-31": "2026-12-31", " a": '" a"', "a:": '"a:"', "@a": '"@a"', "~": '"~"',
                               "*a": '"*a"', "1e3": '"1e3"', "0x1F": '"0x1F"', "=": '"="', ".5": '".5"', "---": '"---"'}.items():
            with self.subTest(value):
                self.assertEqual(edit(b"---\nk: 1\n---\n", [{"property": "k", "set": value}]), f"---\nk: {written}\n---\n".encode())

    def test_refuses_what_it_cannot_do_safely(self):
        for change, why in (({"property": "tags", "set": ["a"]}, "find"), ({"property": "tags", "set": "a"}, "list"),
                            ({"property": "list", "set": "a"}, "several lines"), ({"property": "a: b", "set": "a"}, "name"),
                            ({"property": "status", "set": "a\nb"}, "one line"), ({"property": "status", "set": None}, "find")):
            with self.subTest(change), self.assertRaisesRegex(Problem, why):
                edit(self.NOTE, [change])

    def test_refuses_properties_without_an_end(self):
        with self.assertRaisesRegex(Problem, "no end"):
            edit(b"---\na: 1\n", [{"property": "a", "set": "2"}])

    def test_refuses_a_property_that_is_there_twice(self):
        with self.assertRaisesRegex(Problem, "2 times"):
            edit(b"---\na: 1\na: 2\n---\n", [{"property": "a", "set": "3"}])


class Kinds(unittest.TestCase):
    def test_refuses_an_unknown_kind_and_a_mixed_one(self):
        for change in ({"swap": "a"}, {"find": "a"}, {"find": "a", "replace": "b", "at_end": "c"}, {"after": "a"}, "a", {}):
            with self.subTest(change), self.assertRaisesRegex(Problem, "kind"):
                edit(b"a\n", [change])

    def test_refuses_values_that_are_not_text(self):
        with self.assertRaisesRegex(Problem, "text"):
            edit(b"a\n", [{"find": "a", "replace": 5}])


class Rewrite(unittest.TestCase):
    def test_lines_that_stay_keep_their_bytes(self):
        self.assertEqual(rewrite(b"a\r\nb\nc\r\n", "a\nb\nx\nc\n"), b"a\r\nb\nx\r\nc\r\n")

    def test_windows_endings_in_the_new_text_do_not_double(self):
        self.assertEqual(rewrite(b"a\nb\n", "a\r\nx\r\n"), b"a\nx\n")

    def test_the_mark_at_the_start_stays(self):
        self.assertEqual(rewrite(b"\xef\xbb\xbfa\n", "b\n"), b"\xef\xbb\xbfb\n")

    def test_the_last_line_end_is_as_the_new_text_says(self):
        self.assertEqual(rewrite(b"a\nb\n", "a\nb"), b"a\nb")
        self.assertEqual(rewrite(b"a\nb", "a\nb\n"), b"a\nb\n")

    def test_random_texts_come_out_as_asked(self):
        import random
        r = random.Random(5)
        for _ in range(3000):
            old = "".join(r.choice("abc") + r.choice(["\n", "\r\n"]) for _ in range(r.randrange(8))) + r.choice(["", "a"])
            new = "".join(r.choice("abcd") + "\n" for _ in range(r.randrange(8))) + r.choice(["", "b"])
            self.assertEqual(rewrite(old.encode(), new).decode().replace("\r\n", "\n"), new, (old, new))



class SamePlace(unittest.TestCase):
    def test_the_later_changes_do_not_fit(self):
        changes = [{"find": "two", "replace": "2"}, {"property": "a", "set": 1}, {"find": "one two", "replace": "x"}, {"find": "three", "replace": "3"}, {"find": "wo", "replace": "y"}]
        with self.assertRaises(Misfits) as caught:
            edit(b"one two three\n", changes)
        self.assertEqual(caught.exception.places, {2: "it touches the same place as change 1", 4: "it touches the same place as change 1"})


if __name__ == "__main__":
    unittest.main()
