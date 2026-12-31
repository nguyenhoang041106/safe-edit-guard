"""Works out what a note will hold after the changes a plan asks for. Writes nothing.

Everything outside the changed places stays byte for byte, line endings included. Every change is looked up in the
note as it was, never in the result of another change, so the order in the plan does not matter for finding things.
"""
import json
import re
import unicodedata
from difflib import SequenceMatcher

from .problem import Problem

MARK = "\ufeff"  # some Windows programs put it at the start of a text file
KINDS = [{"find", "replace"}, {"after", "add"}, {"before", "add"}, {"at_end"}, {"property", "set"}]
LINE_END = r"(?:\r\n|(?<!\r)\n)"


class Misfits(Problem):
    """Changes that do not fit the note: the reason for each, by its place in the list."""

    def __init__(self, places):
        super().__init__(*places.values())
        self.places = places


def read_text(data):
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise Problem("the note is not stored as UTF-8, so its letters could be damaged") from None


def clean(text, what="text"):
    """Text from a plan, with plain line ends. Refuses what cannot be a part of a note."""
    if not isinstance(text, str):
        raise Problem(f"“{what}” has to be text")
    text = text.replace("\r\n", "\n")
    if any((unicodedata.category(c) in ("Cc", "Cs") and c not in "\n\t") for c in text):
        raise Problem(f"“{what}” holds signs that cannot stand in a note")
    return text


def edit(data, changes):
    text = read_text(data)
    start = len(MARK) if text.startswith(MARK) else 0
    note, misfits = _Note(text[start:]), {}
    for i, change in enumerate(changes):
        try:
            note.number = i + 1
            note.add(change)
        except Problem as e:
            misfits[i] = str(e)
    if misfits:
        raise Misfits(misfits)
    return (text[:start] + note.result()).encode("utf-8")


def rewrite(data, new):
    """The new text, but every line that was there before keeps its own line ending."""
    text = read_text(data)
    start = len(MARK) if text.startswith(MARK) else 0
    old, end = _split(text[start:]), _usual_end(text)
    new = _split(clean(new).removeprefix(MARK))
    out = []
    for kind, a, b, c, d in opcodes([line for line, _ in old], [line for line, _ in new]):
        for k in range(d - c):
            line, ends = new[c + k]
            own = old[a + k][1] if kind == "equal" else ""
            out.append(line + ((own or end) if ends else ""))
    return (text[:start] + "".join(out)).encode("utf-8")


def opcodes(old, new):
    """What difflib finds, without spending time on the same beginning and end."""
    first = 0
    while first < min(len(old), len(new)) and old[first] == new[first]:
        first += 1
    last = 0
    while last < min(len(old), len(new)) - first and old[-1 - last] == new[-1 - last]:
        last += 1
    found = [("equal", 0, first, 0, first)] if first else []
    middle = SequenceMatcher(None, old[first:len(old) - last], new[first:len(new) - last], autojunk=False)
    found += [(kind, a + first, b + first, c + first, d + first) for kind, a, b, c, d in middle.get_opcodes()]
    if last:
        found.append(("equal", len(old) - last, len(old), len(new) - last, len(new)))
    return found


def _split(text):
    """Pairs of a line and its line ending. Only real line ends count, not the rarer signs that splitlines() knows."""
    parts = re.split(r"(\r\n|\n)", text)
    pairs = list(zip(parts[0::2], parts[1::2] + [""]))
    return pairs[:-1] if pairs[-1][0] == "" else pairs


def _usual_end(text):
    windows = text.count("\r\n")
    return "\r\n" if windows and windows * 2 >= text.count("\n") else "\n"


class _Note:
    def __init__(self, text):
        self.text, self.end = text, _usual_end(text)
        self.places = []      # start, end, number of the change, new text
        self.number = 0
        self.properties = []  # for a note that has none yet

    def add(self, change):
        keys = set(change) if isinstance(change, dict) else None
        known = keys & set().union(*KINDS) if keys else set()
        if known not in KINDS:
            raise Problem("a change is of no known kind. Known: find + replace, after + add, before + add, at_end, property + set")
        if "property" in known:
            self._property(change["property"], change["set"])
        elif "find" in known:
            self._find(clean(change["find"], "find"), clean(change["replace"], "replace"))
        elif "at_end" in known:
            self._insert(len(self.text), clean(change["at_end"], "at_end"))
        else:
            side = "after" if "after" in known else "before"
            start, end = self._line(clean(change[side], side), side)
            self._insert(end if side == "after" else start, clean(change["add"], "add"))

    def result(self):
        if self.properties:
            block = ["---", *self.properties, "---", ""]
            self.places.append((0, 0, -1, self.end.join(block)))
        out, at = [], 0
        for start, end, _, new in sorted(self.places):
            out += [self.text[at:start], new]
            at = end
        return "".join(out) + self.text[at:]

    def _put(self, start, end, new):
        for a, b, number, _ in self.places:
            if start < b and a < end or a < start == end < b or start < a == b < end:
                raise Problem(f"it touches the same place as change {number}")
        self.places.append((start, end, self.number, new))

    def _find(self, old, new):
        if not old:
            raise Problem("“find” is empty")
        pattern = LINE_END.join(re.escape(part) for part in old.split("\n"))
        found = [m.span(1) for m in re.finditer(f"(?=({pattern}))", self.text)]
        if not found:
            hint = ""
            if unicodedata.normalize("NFC", old) in unicodedata.normalize("NFC", self.text.replace("\r\n", "\n")):
                hint = " It is there with the accents stored in another way: copy the passage from the note itself"
            raise Problem(f"this passage is not in the note: {short(old)}.{hint}")
        if len(found) > 1:
            raise Problem(f"this passage is in the note {len(found)} times: {short(old)}. Take more of the text around it")
        start, end = found[0]
        own = re.search(LINE_END, self.text[start:end])
        self._put(start, end, new.replace("\n", own.group() if own else self.end))

    def _line(self, wanted, side):
        if "\n" in wanted:
            raise Problem(f"“{side}” has to be one line")
        found, at = [], 0
        for line, end in _split(self.text):
            if line.rstrip() == wanted.rstrip():
                found.append((at, at + len(line) + len(end)))
            at += len(line) + len(end)
        if not found:
            raise Problem(f"there is no line that says exactly: {short(wanted)}")
        if len(found) > 1:
            raise Problem(f"this line is in the note {len(found)} times: {short(wanted)}. Use find and replace with more of the text around it")
        return found[0]

    def _insert(self, at, new):
        new = new.removesuffix("\n").replace("\n", self.end)
        whole = not self.text or (at < len(self.text)) or self.text.endswith("\n")
        self._put(at, at, new + self.end if whole else self.end + new)

    def _property(self, name, value):
        if not isinstance(name, str) or not re.fullmatch(r"\w[\w \-]*(?<! )", unicodedata.normalize("NFC", name)):
            raise Problem(f"this cannot be the name of a property: {short(name)}")
        written = f"{name}: {_value(name, value)}"
        lines = _split(self.text)
        if not lines or lines[0][0].rstrip() != "---":
            self.properties.append(written)
            return
        close = next((i for i, (line, _) in enumerate(lines) if i and line.rstrip() == "---"), None)
        if close is None:
            raise Problem("the properties at the top of the note have no end")
        spelled = [re.match(r"""(["']?)(.+?)\1[ \t]*:(?=\s|$)[ \t]*(.*)""", line) for line, _ in lines[:close]]
        found = [i for i, m in enumerate(spelled) if i and m and m[2] == name]
        other = [m[2] for i, m in enumerate(spelled) if i and m and m[2] != name and m[2].casefold() == name.casefold()]
        at = [0]
        for line, end in lines:
            at.append(at[-1] + len(line) + len(end))
        if len(found) > 1:
            raise Problem(f"the property “{name}” is in the note {len(found)} times")
        if not found:
            if other:
                raise Problem(f"the note has no property “{name}”, but one that is written “{other[0]}”")
            self._put(at[close], at[close], written + self.end)
            return
        i, now = found[0], spelled[found[0]][3].rstrip()
        if re.match(r"\s+\S|-(\s|$)", lines[i + 1][0]) or now[:1] in ("|", ">"):
            raise Problem(f"the property “{name}” goes over several lines. Use find and replace for it")
        if now[:1] in ("[", "{"):
            raise Problem(f"the property “{name}” holds a list. Use find and replace for it")
        self._put(at[i], at[i] + len(lines[i][0]), written)


def _value(name, value):
    if isinstance(value, (bool, int, float)):
        return json.dumps(value)
    if not isinstance(value, str):
        raise Problem(f"the property “{name}” can only be set to one text, number, true or false. Use find and replace for lists or to remove it")
    value = clean(value, "set")
    if "\n" in value:
        raise Problem(f"the new value of the property “{name}” has to be one line")
    number = r"[-+]?[\d_]*\.?[\d_]*([eE][-+]?\d+)?|0[xob][\da-fA-F_]+|[-+]?\.(inf|nan)|\d+(:\d+)+(\.\d*)?"
    risky = (not value or value != value.strip() or value[0] in "?:,[]{}#&*!|>'\"%@`=" or value.startswith(("- ", "---", "<<"))
             or value == "-" or ": " in value or " #" in value or value.endswith(":") or "\t" in value
             or re.fullmatch(r"true|false|yes|no|on|off|y|n|null|~|" + number, value, re.I))
    return json.dumps(value, ensure_ascii=False) if risky else value


def tell(change):
    """One change in one line, for the person who decides about it."""
    if "property" in change:
        return f"{change['property']}: {change['set']}"
    if "find" in change:
        return f"{short(change['find'], 60)} becomes {short(change['replace'], 60)}" if change["replace"] else f"removes {short(change['find'], 60)}"
    if "at_end" in change:
        return f"adds at the end {short(change['at_end'], 60)}"
    side = "after" if "after" in change else "before"
    return f"adds {side} {short(change[side], 40)} {short(change['add'], 60)}"


def short(text, most=80):
    """A passage on one line, for a message."""
    text = str(text).replace("\n", " ⏎ ")
    return f"“{text if len(text) <= most else text[:most].rstrip() + '…'}”"
