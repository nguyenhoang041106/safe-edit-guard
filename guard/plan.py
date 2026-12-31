"""Reads a plan. docs/PLAN-FORMAT.md describes the format."""
import hashlib
import json
import math
import re
import unicodedata
from dataclasses import dataclass, field, replace

from .changes import KINDS, clean
from .problem import Problem, place

ENDINGS = (".md", ".canvas", ".base")
NEEDS = {"edit": ("changes",), "create": ("text",), "rewrite": ("text", "fingerprint"), "delete": ("fingerprint",)}
FIELDS = {"format", "version", "title", "made_by", "generated", "notes"}
NOTE_FIELDS = {"note", "action", "why", "fingerprint", "changes", "text", "base"}
RESERVED = {"con", "prn", "aux", "nul"} | {f"{name}{n}" for name in ("com", "lpt") for n in range(1, 10)}


@dataclass
class Entry:
    note: str
    action: str
    why: str = ""
    fingerprint: str = ""
    changes: list = field(default_factory=list)
    text: str = ""
    base: str = None    # the text that `rewrite` was made from
    number: int = 0     # its place in the plan, and those of its changes, as the person sees them
    numbers: list = field(default_factory=list)

    @property
    def parts(self):
        """What a person can leave out one by one: the changes, or the whole note if it has none."""
        return [(self.number, n) for n in self.numbers] or [(self.number, None)]


@dataclass
class Plan:
    title: str
    made_by: str
    generated: str
    notes: list
    notices: list
    raw: bytes
    left_out: tuple = ()

    @property
    def sha(self):
        return hashlib.sha256(self.raw + "".join(f"\n{place(at)}" for at in self.left_out).encode()).hexdigest()


def leave_out(plan, places):
    """The plan without some notes or changes, named as (number of the note, number of the change or None)."""
    known = {(e.number, n) for e in plan.notes for n in (None, *e.numbers)}
    for at in places:
        if at not in known:
            raise Problem(f"There is no {place(at)} in the plan.")
    notes = []
    for e in plan.notes:
        keep = [i for i, n in enumerate(e.numbers) if (e.number, n) not in places]
        if (e.number, None) not in places and (keep or not e.numbers):
            notes.append(replace(e, changes=[e.changes[i] for i in keep], numbers=[e.numbers[i] for i in keep]))
    if not notes:
        raise Problem("Nothing is left of the plan.")
    left = {*plan.left_out, *places}
    return replace(plan, notes=notes, left_out=tuple(sorted(left, key=lambda at: (at[0], at[1] or 0))))


def load(raw):
    def once(pairs):
        found = dict(pairs)
        if len(found) != len(pairs):
            names = [name for name, _ in pairs]
            raise Problem(f"The plan says “{next(n for n in names if names.count(n) > 1)}” twice in one place, so it is not clear what it means.")
        return found

    def no_number(text):
        raise ValueError(text)

    def number(text):
        return float(text) if math.isfinite(float(text)) else no_number(text)

    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=once, parse_constant=no_number, parse_float=number)
    except (ValueError, RecursionError) as e:
        raise Problem(f"This file is not a plan that can be read. {_where(e)}".strip()) from None
    if not isinstance(data, dict) or data.get("format") != "edit-plan":
        raise Problem("This file is not a plan: it does not say “format”: “edit-plan”.")
    if data.get("version") != 1 or isinstance(data["version"], bool):
        raise Problem("This plan was made for a newer version of the safe-edit guard, or its version is missing.")
    problems, notices, entries = [], [], []
    words = {}
    for name in ("title", "made_by", "generated"):
        try:
            words[name] = clean(data.get(name) or "", name).replace("\n", " ").strip()
        except Problem as e:
            problems += e.lines
    if not words.get("title"):
        problems.append("The plan has no title.")
    _unknown(set(data) - FIELDS, "The plan", notices)
    notes = data.get("notes")
    if not isinstance(notes, list) or not notes:
        raise Problem("The plan has no notes in it.")
    seen = {}
    for number, item in enumerate(notes, 1):
        name = item.get("note") if isinstance(item, dict) else None
        label = f"note {number}" if not isinstance(name, str) or not name.strip() else name.replace("\n", " ")
        try:
            entry = _entry(item)
            entry.number, entry.numbers = number, [n for n, _ in enumerate(entry.changes, 1)]
            _unknown(set(item) - NOTE_FIELDS, label, notices)
            for change in entry.changes:
                if isinstance(change, dict):
                    _unknown(set(change) - set().union(*KINDS), label, notices)
            same = unicodedata.normalize("NFC", entry.note).casefold()
            if same in seen:
                raise Problem("the plan names this note twice. Put all its changes into one entry")
            seen[same] = entry
            entries.append(entry)
        except Problem as e:
            problems += [f"{label}: {line}" for line in e.lines]
    if problems:
        raise Problem(*problems)
    return Plan(words["title"], words["made_by"], words["generated"], entries, list(dict.fromkeys(notices)), raw)


def _where(error):
    return f"The mistake is in line {error.lineno}, near sign {error.colno}." if isinstance(error, json.JSONDecodeError) else ""


def _unknown(names, label, notices):
    if names:
        listed = ", ".join(sorted(repr(n) for n in names))
        notices.append(f"{label}: the plan has something this version does not know and leaves out: {listed}")


def _entry(item):
    if not isinstance(item, dict):
        raise Problem("this entry cannot be read")
    note, action = item.get("note"), item.get("action")
    check_name(note)
    if not isinstance(action, str) or action not in NEEDS:
        raise Problem(f"unknown action {action!r}. Known: {', '.join(NEEDS)}")
    entry = Entry(note, action, why=clean(item.get("why") or "", "why"))
    problems = []
    if "changes" in NEEDS[action]:
        entry.changes = item.get("changes")
        if not isinstance(entry.changes, list) or not entry.changes:
            problems.append("no changes are listed for it")
    if "text" in NEEDS[action]:
        try:
            entry.text = clean(item.get("text"), "text")
        except Problem as e:
            problems += e.lines
    if action == "rewrite" and item.get("base") is not None:
        try:
            entry.base = clean(item["base"], "base")
        except Problem as e:
            problems += e.lines
    mark = item.get("fingerprint")
    if mark is not None or "fingerprint" in NEEDS[action]:
        if not isinstance(mark, str) or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", mark):
            problems.append("it needs a fingerprint of the note as it was read: “sha256:” and 64 signs")
        else:
            entry.fingerprint = mark.lower()
    if action == "create":
        problems += check_windows(note)
    if problems:
        raise Problem(*problems)
    return entry


def check_name(note):
    """The place of a note inside the vault, with / between folders. Nothing hidden, nothing outside."""
    parts = note.split("/") if isinstance(note, str) else []
    fine = (parts and all(p and not p.startswith(".") for p in parts) and note.endswith(ENDINGS)
            and not any(c in '\\:' or unicodedata.category(c) in ("Cc", "Cs") for c in note))
    if not fine:
        raise Problem("this is not the name of a note in the vault, such as wiki/projects/Example.md")


def check_windows(note):
    for part in note.split("/"):
        if re.search(r'[<>"|?*]', part) or part[-1] in " ." or part.split(".")[0].strip().casefold() in RESERVED:
            return [f"Windows cannot hold a file or folder called “{part}”"]
    return []
