"""One file on a computer where other programs are at work too, as on Windows."""
import errno
import os
from unittest import mock

from guard import files
from guard.sets import Guard
from tests.helpers import THREE, VaultTest


class Busy(VaultTest):
    """Another program holds a file for a moment. Windows says no then, so that is played here."""

    def setUp(self):
        super().setUp()
        self.keep = os.path.join(self.folder, "keep")
        os.makedirs(self.keep)
        self.path, self.old = self.at("log.md"), self.read("log.md").encode()

    def busy(self, name, times, only=lambda *a: True, error=PermissionError(errno.EACCES, "The process cannot access the file")):
        real, left = getattr(os, name), [times]

        def call(*args, **more):
            if only(*args) and left[0]:
                left[0] -= 1
                raise error
            return real(*args, **more)
        return mock.patch.object(os, name, call)

    def test_waits_for_a_program_that_lets_go(self):
        for name in ("link", "replace"):
            with self.busy(name, 2):
                files.put(self.path, b"new", self.old, self.keep)
            self.assertEqual(self.read("log.md"), "new")
            files.put(self.path, self.old, b"new", self.keep)
        with self.busy("replace", 2):
            files.put(self.path, None, self.old, self.keep)
        self.assertFalse(os.path.exists(self.path))
        self.assertEqual(os.listdir(self.keep), [])

    def test_gives_up_after_a_while_and_the_note_is_as_before(self):
        for new in (b"new", None):
            with self.busy("replace", 99), self.assertRaises(PermissionError):
                files.put(self.path, new, self.old, self.keep)
            self.assertEqual(self.read("log.md").encode(), self.old)
            self.assertEqual(os.listdir(self.keep), [])

    def test_a_note_that_is_saved_while_it_waits_is_not_overwritten(self):
        real, count = os.replace, []

        def replace(a, b):
            count.append(1)
            if len(count) == 1:
                self.write("log.md", "mine")
                raise PermissionError(errno.EACCES, "busy")
            real(a, b)
        with mock.patch.object(os, "replace", replace), self.assertRaises(files.Changed):
            files.put(self.path, b"new", self.old, self.keep)
        self.assertEqual(self.read("log.md"), "mine")

    def test_reading_waits_too(self):
        import builtins
        real, left = builtins.open, [2]

        def busy(path, *rest, **more):
            if path == self.path and left[0]:
                left[0] -= 1
                raise PermissionError(errno.EACCES, "busy")
            return real(path, *rest, **more)
        with mock.patch("builtins.open", busy):
            self.assertEqual(files.read(self.path), self.old)

    def test_a_copy_that_cannot_be_removed_does_not_spoil_a_replacement_that_worked(self):
        with self.busy("remove", 99):
            files.put(self.path, b"new", self.old, self.keep)
            files.put(self.path, b"newer", b"new", self.keep)
        self.assertEqual(self.read("log.md"), "newer")

    def test_a_drive_without_second_names_works_too(self):
        for error in (OSError(errno.EINVAL, "Incorrect function"), PermissionError(errno.EPERM, "Operation not permitted")):
            with self.busy("link", 99, error=error):
                files.put(self.path, b"new", self.old, self.keep)
                self.assertEqual(self.read("log.md"), "new")
                with self.assertRaises(files.Changed):
                    files.put(self.path, b"x", self.old, self.keep)
                files.put(self.path, None, b"new", self.keep)
                self.assertFalse(os.path.exists(self.path))
                files.put(self.path, self.old, None, self.keep)
                self.assertEqual(self.read("log.md").encode(), self.old)
                with self.assertRaises(files.Changed):
                    files.put(self.path, b"x", None, self.keep)
            self.assertEqual(os.listdir(self.keep), [])

    def test_a_deleted_note_that_is_saved_twice_at_that_moment_keeps_both(self):
        real = os.replace

        def replace(a, b):
            if a == self.path:
                self.write("log.md", "first save")
            real(a, b)
            if a == self.path:
                self.write("log.md", "second save")
        with mock.patch.object(os, "replace", replace), self.assertRaises(files.Changed):
            files.put(self.path, None, self.old, self.keep)
        self.assertEqual(self.read("log.md"), "second save")
        left = os.listdir(self.keep)
        self.assertEqual(len(left), 1)
        with open(os.path.join(self.keep, left[0]), "rb") as f:
            self.assertEqual(f.read(), b"first save")

    def test_the_whole_set_on_such_a_drive(self):
        before = self.state()
        with self.busy("link", 99, error=OSError(errno.EINVAL, "Incorrect function")):
            self.apply(*THREE)
            self.guard.undo()
        self.assertEqual(self.state(), before)


class LateSave(VaultTest):
    """The program was cut while it held a version of a note by a second name."""

    def left_behind(self, data):
        os.makedirs(self.guard.keep, exist_ok=True)
        with open(os.path.join(self.guard.keep, "held 123 log.md.tmp"), "wb") as f:
            f.write(data)

    def test_a_version_nobody_else_has_is_kept_and_named(self):
        self.left_behind(b"written at the last moment")
        self.assertEqual(self.guard.rescued(), [])
        self.apply(*THREE)
        found = self.guard.rescued()
        self.assertEqual([os.path.basename(p) for p in found], ["rescued 123 log.md"])
        with open(found[0], "rb") as f:
            self.assertEqual(f.read(), b"written at the last moment")

    def test_a_version_that_a_set_has_anyway_is_cleared_away(self):
        old = self.read("log.md").encode()
        self.apply(*THREE)
        self.left_behind(old)
        self.guard.undo()
        self.assertEqual(self.guard.rescued(), [])
        self.assertFalse([n for n in os.listdir(self.guard.keep) if n.endswith(".tmp")])

    def test_nothing_is_thrown_away_if_the_records_cannot_be_read(self):
        self.apply(*THREE)
        self.left_behind(b"x")
        with open(os.path.join(self.guard.keep, "sets", "0001", "set.json"), "wb") as f:
            f.write(b"{")
        with self.assertRaises(Exception):
            self.guard.undo()
        self.assertTrue(self.guard.rescued() or os.path.exists(os.path.join(self.guard.keep, "held 123 log.md.tmp")))


class Windows(VaultTest):
    def test_the_time_a_file_was_made_in_the_way_windows_counts(self):
        self.assertEqual(files.windows_time(0), 116444736000000000)
        self.assertEqual(files.windows_time(1_000_000_000), 116444736010000000)

    def test_a_new_name_that_is_too_long_for_windows(self):
        self.assertIsNone(files.too_long("C:\\" + "a" * 200 + ".md", True))
        self.assertIn("260", files.too_long("C:\\" + "a" * 260 + ".md", True))
        self.assertIsNone(files.too_long("/" + "a" * 260, False))

    def test_the_date_a_file_was_made_is_handed_over_for_changed_and_for_restored_notes(self):
        given = []
        with mock.patch.object(files, "made_at", lambda path: 77), mock.patch.object(files, "set_made_at", lambda path, when: given.append(when)):
            mark = "sha256:" + files.sha(self.read("index.md").encode())
            self.apply(THREE[0], {"note": "index.md", "action": "delete", "fingerprint": mark})
            self.assertEqual(given, [77])
            Guard(self.vault).undo()
        self.assertEqual(given, [77, 77, 77])


if __name__ == "__main__":
    import unittest
    unittest.main()
