"""Finds a note of a plan in the vault."""
import os
import stat
import unicodedata

from .problem import Problem


class Places:
    def __init__(self, vault):
        self.vault, self._names = vault, {}

    def find(self, note):
        """The path a note has or would have, its spelling on the disk, and whether it is there."""
        parts, path, spelled = note.split("/"), self.vault, []
        for i, part in enumerate(parts):
            name = self._name(path, part)
            if name is None:
                spelled += parts[i:]
                return os.path.join(path, *parts[i:]), "/".join(spelled), False
            path = os.path.join(path, name)
            spelled.append(name)
            if _is_link(path):
                raise Problem(f"“{name}” is a link to another place. Only what is really in the vault is changed")
            if os.path.isdir(path) != (i < len(parts) - 1):
                raise Problem(f"“{name}” is a file, not a folder" if i < len(parts) - 1 else f"“{name}” is a folder, not a note")
        return path, "/".join(spelled), True

    def _name(self, folder, wanted):
        if folder not in self._names:
            self._names[folder] = os.listdir(folder)
        names = self._names[folder]
        if wanted in names:
            return wanted
        same = [n for n in names if _nfc(n) == _nfc(wanted)]
        if len(same) > 1:
            raise Problem(f"“{wanted}” is there {len(same)} times, with the accents stored in different ways")
        if same:
            return same[0]
        other = [n for n in names if _nfc(n).casefold() == _nfc(wanted).casefold()]
        if other:
            raise Problem(f"“{wanted}” is already there, but written “{other[0]}”")
        return None


def _nfc(text):
    return unicodedata.normalize("NFC", text)


def _is_link(path):
    info = os.lstat(path)
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_reparse_tag", 0) == 0xA0000003  # a Windows junction
