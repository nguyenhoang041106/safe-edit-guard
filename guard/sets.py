"""Applies a plan as one set and takes a set back as one set.

Before the first note is touched, the old and the new bytes of all of them and a record of the set are outside the
vault. So whatever happens then, it can be seen which notes are done, and every one can go back.
"""
import contextlib
import datetime
import json
import os
import re
import shutil
import stat
import unicodedata
from dataclasses import dataclass, field

from . import files
from .changes import MARK, Misfits, edit, opcodes, read_text, rewrite, short, tell
from .merge import Clash, merge
from .place import Places
from .problem import Changed, Conflicts, Problem, Stopped, place

UNFINISHED = ("applying", "undoing")


@dataclass
class Step:
    note: str      # as it is spelled on the disk
    path: str
    action: str
    why: str
    before: bytes  # None: there is no note
    after: bytes
    date: int = None
    mode: int = None
    notices: list = field(default_factory=list)
    number: int = 0
    created: int = None
    parts: list = field(default_factory=list)  # the number of each change and what it does


@dataclass
class Work:
    plan: object
    steps: list
    notices: list
    code: str


@dataclass
class Set:
    id: str
    title: str
    made: str
    state: str
    notes: list


@dataclass
class Back:
    left: list    # notes that could not go back and stay as they are
    joined: list  # notes that went back and keep what was written in them since


class Guard:
    def __init__(self, vault, keep=None):
        self.vault = os.path.abspath(vault)
        if not vault.strip() or not os.path.isdir(self.vault):
            raise Problem(f"There is no folder here: {self.vault}")
        self.keep = os.path.abspath(keep or self.vault.rstrip("/\\") + " - safe edits")
        inside, outside = (os.path.normcase(os.path.realpath(p)) for p in (self.keep, self.vault))
        if inside == outside or inside.startswith(outside.rstrip(os.sep) + os.sep):
            raise Problem("The folder for undo has to be outside the vault.")

    # Looking

    def look(self, plan):
        """Works out every note before and after. Writes nothing."""
        places, steps, conflicts, open_notes = Places(self.vault), [], {}, self._open()
        for entry in plan.notes:
            try:
                step = self._step(places, entry)
                step.number, step.parts = entry.number, [(n, tell(c)) for n, c in zip(entry.numbers, entry.changes)]
                if step.note in open_notes:
                    step.notices.append("This note was last open in Obsidian. If it still is, do not type in it while the set is applied or taken back.")
                steps.append(step)
            except OSError as e:
                conflicts[entry.number, None] = f"it cannot be read ({e.strerror})"
            except Misfits as e:
                conflicts.update({(entry.number, entry.numbers[i]): why for i, why in e.places.items()})
            except Problem as e:
                conflicts[entry.number, None] = str(e)
        if conflicts:
            raise Conflicts(conflicts, {e.number: e.note for e in plan.notes})
        steps = [s for s in steps if s.before != s.after]
        if not steps:
            raise Problem("This plan changes nothing: the notes already are as it wants them.")
        notices = list(plan.notices)
        if len(steps) < len(plan.notes):
            notices.append(f"{len(plan.notes) - len(steps)} of the notes in the plan already are as it wants them, so they are not shown.")
        if not os.path.isdir(os.path.join(self.vault, ".obsidian")):
            notices.append("This folder has no Obsidian settings in it. Is it really the vault?")
        done = self.already(plan)
        if done:
            notices.append(f"This very plan was already applied, as set {done}. The guard does not apply it a second time.")
        else:
            before = self.done(plan)
            for number in dict.fromkeys(before.values()):
                notices.append(f"Already applied, as set {number}: {', '.join(place(at) for at in before if before[at] == number)}. Look whether it would come in twice.")
        self._warn_about_links(steps)
        what = [os.path.realpath(self.vault), plan.sha]
        what += [part for s in steps for part in (s.note, _sha(s.before), _sha(s.after))]
        code = files.sha(json.dumps(what).encode("utf-8"))[:8].upper()
        return Work(plan, steps, notices, f"{code[:4]}-{code[4:]}")

    def _step(self, places, entry):
        path, note, there = places.find(entry.note)
        if there and entry.action == "create":
            raise Problem("there is already a note with this name")
        if not there and entry.action != "create":
            raise Problem("this note is not in the vault")
        if not there:
            if long := files.too_long(path):
                raise Problem(long)
            return Step(note, path, entry.action, entry.why, None, entry.text.encode("utf-8"), notices=_warnings(note, "", entry.text))
        before, info = files.read(path), os.stat(path)
        changed = bool(entry.fingerprint) and entry.fingerprint != "sha256:" + files.sha(before)
        after = self._changed(entry, before) if changed else _after(entry, before, entry.text)
        notices = [] if after is None else _warnings(note, before.decode("utf-8"), after.decode("utf-8"))
        if changed:
            notices.append("This note has changed since the plan was made. The plan still fits it, and this is how both would look together. Look at it closely.")
        if not entry.fingerprint:
            notices.append("The plan has no fingerprint of this note, so nobody can tell whether the note changed since the plan was made.")
        return Step(note, path, entry.action, entry.why, before, after, info.st_mtime_ns, stat.S_IMODE(info.st_mode), notices, created=files.made_at(path))

    def _changed(self, entry, before):
        """The plan fitted to a note that is not the one it was made for."""
        since = "this note has changed since the plan was made"
        if entry.action == "edit":
            try:
                return edit(before, entry.changes)
            except Misfits as e:
                raise Misfits({i: f"{why} ({since})" for i, why in e.places.items()}) from None
        if entry.base is None:
            raise Problem(f"{since}. Ask for a new plan")
        try:
            return _after(entry, before, merge(entry.base, _plain(before), entry.text))
        except Clash as e:
            raise Problem(f"{since}, and in the same place as the plan: {short(' ⏎ '.join(e.lines) or 'lines were removed')}. Ask for a new plan") from None

    def _open(self):
        """The notes that Obsidian had open when it last wrote that down."""
        try:
            left = [json.loads(files.read(os.path.join(self.vault, ".obsidian", "workspace.json")) or b"{}")]
        except (ValueError, OSError, RecursionError):
            return set()
        found = set()
        while left:
            item = left.pop()
            if isinstance(item, dict) and isinstance(item.get("file"), str):
                found.add(item["file"])
            left += item.values() if isinstance(item, dict) else item if isinstance(item, list) else []
        return found

    def _warn_about_links(self, steps):
        gone = [s for s in steps if s.after is None and s.note.endswith(".md")]
        if not gone:
            return
        mine = {s.path: s.after or b"" for s in steps}
        counts = [0] * len(gone)
        names = [re.compile(r"\[\[(?:[^\[\]|#]*/)?" + re.escape(_same(s.note.split("/")[-1][:-3])) + r"(?:\.md)?\s*[\]|#]") for s in gone]
        for folder, below, found in os.walk(self.vault):
            below[:] = [d for d in below if not d.startswith(".")]
            for path in (os.path.join(folder, name) for name in found if name.endswith(".md")):
                text = _same((mine[path] if path in mine else files.read(path) or b"").decode("utf-8", "replace"))
                for i, name in enumerate(names):
                    counts[i] += bool(name.search(text))
        for step, count in zip(gone, counts):
            if count:
                step.notices.append(f"{count} other note{'s link' if count > 1 else ' links'} to it. Those links will lead nowhere.")

    def already(self, plan):
        """The set in which this very plan was applied, if all its notes still are as it left them."""
        for s in reversed(self._records()):
            if s["plan"] == plan.sha and s["state"] == "applied" and all(_sha(files.read(self._at(n))) == n["after"] for n in s["notes"]):
                return s["id"]
        return None

    def done(self, plan):
        """The parts of the plan that are in the vault from an earlier set, each with the number of that set."""
        found = {}
        for s in self._records():
            if s["state"] == "applied" and s.get("file") == files.sha(plan.raw):
                out = {tuple(at) for at in s["left_out"]}
                found.update({at: s["id"] for e in plan.notes for at in e.parts if at not in out and (e.number, None) not in out})
        return found

    # Applying

    def apply(self, plan, code):
        with self.alone():
            open_sets = [s for s in self._records() if s["state"] in UNFINISHED]
            if open_sets:
                raise Stopped(f"The last set, “{open_sets[0]['title']}”, was interrupted. Use undo first. Then this plan can be applied.")
            work = self.look(plan)
            if work.code != code:
                raise Changed("Not applied. A note or the plan has changed since this was approved, or the code is not the one from the preview. "
                              "Look at a new preview.")
            record = self._record(work)
            return self._write(work, record)

    def _record(self, work):
        work.steps.sort(key=lambda s: (s.after is None) - (s.before is None))  # new notes first, so no link leads nowhere for a moment
        os.makedirs(os.path.join(self.keep, "sets"), exist_ok=True)
        if os.stat(self.keep).st_dev != os.stat(self.vault).st_dev:
            raise Problem(f"The folder for undo has to be on the same drive as the vault: {self.keep}")
        numbers = [int(name[:4]) for name in os.listdir(self._sets()) if re.match(r"\d{4}$", name)]
        record = {"format": "edit-set", "version": 1, "id": f"{max(numbers, default=0) + 1:04d}", "title": work.plan.title, "made_by": work.plan.made_by,
                  "made": datetime.datetime.now().isoformat(" ", "seconds"), "state": "applying", "plan": work.plan.sha, "file": files.sha(work.plan.raw), "left_out": work.plan.left_out,
                  "vault": self.vault, "folders": self._missing_folders(work.steps),
                  "notes": [{"note": s.note, "action": s.action, "why": s.why, "before": _sha(s.before), "after": _sha(s.after),
                             "date": s.date, "mode": s.mode, "created": s.created} for s in work.steps]}
        folder = os.path.join(self._sets(), record["id"])
        os.makedirs(folder)
        files.keep_whole(os.path.join(folder, "plan.json"), work.plan.raw)
        for i, s in enumerate(work.steps):
            for name, data in (("before", s.before), ("after", s.after)):
                if data is not None:
                    files.keep_whole(self._copy(record, i, name), data)
        self._save(record)  # last: without this file the set does not exist
        return record

    def _write(self, work, record):
        why, name, done, number = None, None, [], len(work.steps)
        try:
            for folder in record["folders"]:
                os.makedirs(os.path.join(self.vault, *folder.split("/")), exist_ok=True)
            for s in work.steps:
                name = s.note
                files.put(s.path, s.after, s.before, self.keep)
                done.append(s)
        except files.Changed:
            why = f"{name} was changed by somebody else at this moment."
        except OSError as e:
            why = f"{name or 'A folder'} could not be written ({e.strerror})."
            number = len(done)
            if "read-only" not in str(e.strerror):
                why += " Close programs that use it."
        if why is None:
            self._save(record, "applied")
            return record["id"]
        turned = list(range(len(done)))
        with contextlib.suppress(OSError):  # the computer can say no although it did it
            if name and number < len(work.steps) and _sha(files.read(work.steps[number].path)) == record["notes"][number]["after"]:
                turned.append(number)
        left, joined, stuck = self._back(record, turned)
        if stuck:
            raise Stopped(f"Not applied. {why}", f"These notes could not go back yet: {', '.join(stuck)}. Use undo to finish that.")
        if left:
            self._save(record, "partly undone")
            raise Stopped(f"Not applied. {why}", "The other notes are as they were, except these, which were edited in the meantime and keep both "
                          f"the edit and the change from the plan: {', '.join(left)}.",
                          f"How they were before is in {os.path.join(self._sets(), record['id'])}")
        self._save(record, "undone")
        if joined:
            raise Stopped(f"Not applied. {why} Nothing of the plan is left.", f"These notes were edited in the meantime and keep that edit: {', '.join(joined)}.")
        shutil.rmtree(os.path.join(self._sets(), record["id"]), ignore_errors=True)
        raise Stopped(f"Not applied. {why} Nothing was changed.")

    # Taking back

    def undo(self, id=None, leave_changed=False):
        """Takes a whole set back, the last one if none is named.

        What was written in its notes since stays, where it is in other lines than the set. Notes where it is in the same
        lines stop undo, or are left alone if the person wants that.
        """
        with self.alone():
            records = self._records()
            unfinished = [s for s in records if s["state"] in UNFINISHED]
            can = unfinished or [s for s in records if s["state"] == "applied"]
            if id is not None:
                can = [s for s in can if s["id"] == str(id).zfill(4)]
            if not can:
                raise Problem("There is nothing to undo." if id is None else f"There is no set {id} that could be taken back now.")
            record = can[-1]
            alone = {}
            for i, n in enumerate(record["notes"]):
                try:
                    self._without(record, i, files.read(self._at(n)))
                except Problem as e:
                    alone[i] = f"{n['note']}: {e}"
                except OSError as e:
                    raise Stopped(f"Not undone, and nothing was touched. {n['note']} cannot be read now ({e.strerror}). Close programs that use it.") from None
            if alone and not leave_changed:
                raise Stopped(f"Not undone, and nothing was touched. Some notes of the set “{record['title']}” cannot go back:", *alone.values(),
                              "If a newer set changed them, undo that one first. Or take back all the others and leave these as they are.")
            self._save(record, "undoing")
            left, joined, stuck = self._back(record, [i for i in range(len(record["notes"])) if i not in alone])
            if stuck:
                raise Stopped(f"Not finished. These notes could not be written: {', '.join(stuck)}. Close programs that use them and use undo again.")
            left = [n["note"] for i, n in enumerate(record["notes"]) if i in alone or n["note"] in left]
            self._save(record, "partly undone" if left else "undone")
            return Back(left, joined)

    def _without(self, record, i, now):
        """What a note should hold after the set is taken out of it, if this is what it holds now."""
        n = record["notes"][i]
        if _sha(now) in (n["before"], n.get("joined", "")):
            return now
        before, after = (files.read(self._copy(record, i, name)) if n[name] else None for name in ("before", "after"))
        if (_sha(before), _sha(after)) != (n["before"], n["after"]):
            raise Problem("the copy that undo needs is damaged")
        if now == after:
            return before
        if now is None:
            raise Problem("it was deleted after the set")
        if after is None:
            raise Problem("the set deleted it, and it was made again")
        if before is None:
            raise Problem("the set made it, and something was written in it since")
        try:
            return rewrite(now, merge(_plain(after), _plain(now), _plain(before)))
        except Clash as e:
            raise Problem(f"it was changed after the set in the same place: {short(' ⏎ '.join(e.lines) or 'lines were removed')}") from None

    def _back(self, record, numbers):
        """Notes back to how they were, the last one first. Gives those that stay, those that keep later lines, and those that could not be written."""
        left, joined, stuck = [], [], []
        for i in reversed(numbers):
            n, path = record["notes"][i], self._at(record["notes"][i])
            for _ in range(5):  # again if somebody saves the note at this very moment
                try:
                    now = files.read(path)
                    want = self._without(record, i, now)
                    later = _sha(now) != n["after"] and _sha(now) != n["before"]
                    if later:
                        joined.append(n["note"])
                    if want == now:
                        break
                    if later:
                        files.keep_whole(self._copy(record, i, "now"), now)
                        n.update(now=_sha(now), joined=_sha(want))
                        self._save(record)
                    if want is not None:
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                    files.put(path, want, now, self.keep, None if later else n["date"], n["mode"], n.get("created"))
                    break
                except files.Changed:
                    continue
                except Problem:
                    left.append(n["note"])
                    break
                except OSError:
                    stuck.append(n["note"])
                    break
            else:
                left.append(n["note"])
        for folder in reversed(record["folders"]):
            with contextlib.suppress(OSError):
                os.rmdir(os.path.join(self.vault, *folder.split("/")))
        return left, [n["note"] for n in record["notes"] if n["note"] in joined and n["note"] not in left], stuck

    # What an interruption left behind

    def tidy(self):
        """Clears the folder for undo. A late save of a note that nobody else has is kept under the name “rescued”."""
        left = [n for n in os.listdir(self.keep) if n.endswith(".tmp") and n.startswith(("ready ", "held "))]
        if any(n.startswith("held ") for n in left):
            known = {n.get(what) for s in self._records() for n in s["notes"] for what in ("before", "after", "now", "joined")}
        for name in left:
            path = os.path.join(self.keep, name)
            with contextlib.suppress(OSError):
                if name.startswith("ready ") or _sha(files.read(path)) in known:
                    files.drop(path)
                else:
                    os.replace(path, os.path.join(self.keep, "rescued" + name[4:-4]))

    def rescued(self):
        names = sorted(os.listdir(self.keep)) if os.path.isdir(self.keep) else []
        return [os.path.join(self.keep, n) for n in names if n.startswith("rescued ")]

    # The records

    def history(self):
        return [Set(s["id"], s["title"], s["made"], "unfinished" if s["state"] in UNFINISHED else s["state"], [n["note"] for n in s["notes"]])
                for s in self._records()]

    def _records(self):
        found = []
        for name in sorted(os.listdir(self._sets())) if os.path.isdir(self._sets()) else []:
            data = files.read(os.path.join(self._sets(), name, "set.json"))
            if data is not None:
                try:
                    record = json.loads(data)
                    known = record["version"]
                    if known == 1:  # is everything there?
                        [record[what] for what in ("id", "title", "made", "state", "plan", "folders")] + [n["note"] for n in record["notes"]]
                except (ValueError, TypeError, KeyError):
                    raise Problem(f"The record of set {name} is damaged: {os.path.join(self._sets(), name)}") from None
                if known != 1:
                    raise Problem(f"Set {name} was made by a newer version of the safe-edit guard. Use that version.")
                found.append(record)
        return found

    def _save(self, record, state=None):
        record["state"] = state or record["state"]
        files.keep_whole(os.path.join(self._sets(), record["id"], "set.json"), json.dumps(record, ensure_ascii=False, indent=1).encode("utf-8"))

    def _sets(self):
        return os.path.join(self.keep, "sets")

    def _copy(self, record, number, name):
        return os.path.join(self._sets(), record["id"], f"{number + 1} {name}{os.path.splitext(record['notes'][number]['note'])[1]}")

    def _at(self, n):
        return os.path.join(self.vault, *n["note"].split("/"))

    def _missing_folders(self, steps):
        found = []
        for s in steps:
            parts = s.note.split("/")[:-1]
            for i in range(1, len(parts) + 1):
                folder = "/".join(parts[:i])
                if folder not in found and not os.path.isdir(os.path.join(self.vault, *parts[:i])):
                    found.append(folder)
        return found

    @contextlib.contextmanager
    def alone(self):
        """Only one guard at a time works on a vault. The computer lets go of the lock by itself if the program ends."""
        os.makedirs(self.keep, exist_ok=True)
        with open(os.path.join(self.keep, "lock"), "a+b") as f:
            try:
                if os.name == "nt":
                    import msvcrt
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise Stopped("The safe-edit guard is already running for this vault.") from None
            try:
                self.tidy()
                yield
            finally:
                if os.name == "nt":
                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def _after(entry, before, text):
    if entry.action == "edit":
        return edit(before, entry.changes)
    return rewrite(before, text) if entry.action == "rewrite" else None


def _plain(data):
    """The text of a note with plain line ends, for comparing."""
    return read_text(data).removeprefix(MARK).replace("\r\n", "\n")


def _sha(data):
    return None if data is None else files.sha(data)


def _same(text):
    return unicodedata.normalize("NFC", text).casefold()


def _warnings(note, before, after):
    """What is easily missed in a preview."""
    found = []
    if note.split("/")[-1].casefold() in ("claude.md", "agents.md"):
        found.append("This note holds the rules for Claude. A change here changes how Claude works with the vault.")
    old = before.replace("\r\n", "\n").split("\n")
    gone = sum(b - a for kind, a, b, _, _ in opcodes(old, after.replace("\r\n", "\n").split("\n")) if kind in ("delete", "replace"))
    if len(old) > 2 and gone * 2 > len(old):
        found.append("It takes away most of the old text.")
    hidden = [c for c in set(after) if unicodedata.category(c) == "Cf" and c != "\u200d" and after.count(c) > before.count(c)]
    if hidden:
        found.append(f"It adds signs that cannot be seen: {', '.join(sorted(f'U+{ord(c):04X}' for c in hidden))}.")
    if any(after.count(sign) > before.count(sign) for sign in ("%%", "<!--")):
        found.append("It adds a comment, which Obsidian does not show when you read the note.")
    return found
