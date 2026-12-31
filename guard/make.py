"""Makes a plan out of copies of notes that were edited somewhere else, for example in the workspace of a chat."""
import json
import os

from .changes import read_text
from .files import read, sha
from .plan import ENDINGS, load
from .problem import Problem


def make(before, after, title, made_by="", generated="", delete=()):
    """The plan as a file, and sentences about what was left out of it."""
    old, new, left = _files(before, []), {}, []
    new = _files(after, left)
    wrong = [n for n in delete if n not in old or n in new]
    if wrong:
        raise Problem(*(f"{n}: only a note that is in the first folder and not in the second can be deleted" for n in wrong))
    notes = []
    for name in sorted({*old, *new}):
        was = read(old[name]) if name in old else None
        now = read(new[name]) if name in new else None
        if now is None and name not in delete:
            left.append(f"{name} is not in the second folder. It stays in the vault. To delete it there, name it with --delete")
        elif now is None:
            notes.append({"note": name, "action": "delete", "fingerprint": "sha256:" + sha(was)})
        elif was is None:
            notes.append({"note": name, "action": "create", "text": _text(name, now)})
        elif was != now:
            notes.append({"note": name, "action": "rewrite", "fingerprint": "sha256:" + sha(was), "text": _text(name, now), "base": _text(name, was)})
    if not notes:
        raise Problem("The notes in both folders are the same, so there is nothing to plan.", *left)
    plan = {"format": "edit-plan", "version": 1, "title": title, "made_by": made_by, "generated": generated, "notes": notes}
    raw = json.dumps({k: v for k, v in plan.items() if v}, ensure_ascii=False, indent=1).encode("utf-8")
    load(raw)
    return raw, left


def _text(name, data):
    try:
        return read_text(data).removeprefix("\ufeff")
    except Problem as e:
        raise Problem(f"{name}: {e}") from None


def _files(folder, left):
    if not os.path.isdir(folder):
        raise Problem(f"There is no folder here: {folder}")
    found = {}
    for place, below, names in os.walk(folder):
        below[:] = sorted(d for d in below if not d.startswith("."))
        for name in sorted(names):
            path = os.path.join(place, name)
            note = os.path.relpath(path, folder).replace(os.sep, "/")
            if name.startswith("."):
                continue
            if name.endswith(ENDINGS):
                found[note] = path
            else:
                left.append(f"{note} is not a note, so it is left out")
    return found
