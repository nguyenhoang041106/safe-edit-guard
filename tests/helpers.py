import json
import os
import shutil
import tempfile
import unittest

from guard.plan import load
from guard import files
from guard.sets import Guard

files.WAITS = (0.001,) * 4  # the tests need not wait


class VaultTest(unittest.TestCase):
    """A small vault in a new folder, and the guard for it."""

    def setUp(self):
        self.folder = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.vault = os.path.join(self.folder, "Não thử")
        os.makedirs(os.path.join(self.vault, ".obsidian"))
        self.write("log.md", "# Log\r\n- first\r\n")
        self.write("index.md", "# Index\n- [[Đồ án]]\n")
        self.write("wiki/Đồ án.md", "---\nstatus: building\n---\nText\n")
        self.guard = Guard(self.vault)

    def at(self, note):
        return os.path.join(self.vault, *note.split("/"))

    def write(self, note, text):
        os.makedirs(os.path.dirname(self.at(note)), exist_ok=True)
        with open(self.at(note), "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode("utf-8"))

    def read(self, note):
        with open(self.at(note), "rb") as f:
            return f.read().decode("utf-8")

    def state(self):
        """Everything in the vault: folders, files, contents and dates."""
        found = {}
        for folder, below, names in os.walk(self.vault):
            for name in below:
                found[os.path.relpath(os.path.join(folder, name), self.vault) + os.sep] = None
            for name in names:
                path = os.path.join(folder, name)
                with open(path, "rb") as f:
                    found[os.path.relpath(path, self.vault)] = (f.read(), os.stat(path).st_mtime_ns)
        return found

    def plan(self, *notes, **more):
        return load(json.dumps({"format": "edit-plan", "version": 1, "title": "Test", "notes": list(notes), **more}).encode("utf-8"))

    def apply(self, *notes):
        work = self.guard.look(self.plan(*notes))
        return self.guard.apply(work.plan, work.code)


THREE = ({"note": "log.md", "action": "edit", "changes": [{"at_end": "- second"}]},
         {"note": "wiki/new/Mới.md", "action": "create", "text": "# Mới\n"},
         {"note": "wiki/Đồ án.md", "action": "edit", "changes": [{"property": "status", "set": "done"}]})
