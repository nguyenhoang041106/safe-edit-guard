"""Joins two changes of the same text, line by line.

Lines that one side adds right next to a change of the other side are kept. Only when both changed the same lines
in different ways, nobody but a person can decide.
"""
from .changes import opcodes


class Clash(Exception):
    """Both sides changed the same lines. `lines` holds what stands there on my side."""

    def __init__(self, lines):
        super().__init__(lines)
        self.lines = lines


def merge(base, mine, other):
    base, mine, other = (text.split("\n") for text in (base, mine, other))
    last = []
    while base and mine and other and base[-1] == mine[-1] == other[-1]:  # so that a line written at the end stands behind what goes
        last.insert(0, base[-1])
        del base[-1], mine[-1], other[-1]
    edits = sorted([(*e, 0) for e in _edits(base, mine)] + [(*e, 1) for e in _edits(base, other)], key=lambda e: (e[0], e[1], e[3]))
    out, at, before = [], 0, None
    for i, (start, end, new, side) in enumerate(edits):
        if before and before[:3] == (start, end, new):
            continue
        if start < at:
            touched = [e for e in edits[:i + 1] if e[1] >= start and e[3] == 0]
            raise Clash([line for e in touched for line in (e[2] or base[e[0]:e[1]])])
        out += base[at:start] + new
        at, before = end, (start, end, new, side)
    return "\n".join(out + base[at:] + last)


def _edits(base, new):
    return [(a, b, new[c:d]) for kind, a, b, c, d in opcodes(base, new) if kind != "equal"]
