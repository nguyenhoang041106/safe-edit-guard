"""What the window knows: the vault, the plan, and what is ticked. Nothing here draws anything, so it can be tested without a screen."""
from dataclasses import dataclass

from .changes import tell
from .commands import read_plan
from .plan import leave_out
from .preview import VERBS, show
from .problem import Changed, Conflicts, Problem
from .sets import Guard

ON, OFF, PARTLY, FITS_NOT = "on", "off", "partly", "fits not"


@dataclass
class Row:
    at: tuple  # (number of the note, number of the change or None)
    text: str
    tick: str
    why: str = ""
    verb: str = ""


class Desk:
    def __init__(self):
        self.guard = self.plan = self.work = None
        self._put_away()

    def _put_away(self):
        self.plan, self.work, self.off, self.misfits, self.done, self.trouble = None, None, set(), {}, {}, ""

    def open_vault(self, path):
        self.guard = Guard(path)
        self._put_away()

    def open_plan(self, path):
        if not self.guard:
            raise Problem("Choose the folder of the vault first.")
        plan = read_plan(path)
        if number := self.guard.already(plan):
            self._put_away()
            raise Problem(f"This plan was already applied as set {number}, and its notes are as it left them.")
        self._put_away()
        self.plan, self.done = plan, self.guard.done(plan)
        self.off = set(self.done)
        self.look()

    def look(self):
        """Works out what the ticked part would do now, and sets aside what does not fit."""
        self.misfits, self.work, self.trouble = {}, None, ""
        while self.plan:
            left = self.off | {at for e in self.plan.notes for at in e.parts if at in self.misfits or (e.number, None) in self.misfits}
            try:
                self.work = self.guard.look(leave_out(self.plan, left) if left else self.plan)
            except Conflicts as e:
                self.misfits.update(e.places)
                continue
            except Problem as e:
                self.trouble = str(e)
            return

    def rows(self):
        found = []
        for e in self.plan.notes if self.plan else []:
            ticks = {at: self._tick(at) for at in e.parts}
            tick = ticks[e.parts[0]] if len(set(ticks.values())) == 1 else PARTLY
            whole = (e.number, None)
            why = [self._why(at) for at in dict.fromkeys([whole, *e.parts] if len(e.parts) == 1 else [whole])]
            found.append(Row(whole, show(f"{e.number}. {e.note}"), tick, " ".join(filter(None, why)), VERBS[e.action]))
            if len(e.parts) > 1:
                found += [Row(at, show(tell(change)), ticks[at], self._why(at)) for at, change in zip(e.parts, e.changes)]
        return found

    def _tick(self, at):
        return OFF if at in self.off else FITS_NOT if at in self.misfits or (at[0], None) in self.misfits else ON

    def _why(self, at):
        if at in self.off:
            return f"Already applied, as set {self.done[at]}." if at in self.done else ""
        return self.misfits.get(at, "")

    def tick(self, at):
        """Turns the tick of a note or of one change around."""
        parts = next(e.parts for e in self.plan.notes if e.number == at[0])
        if at in parts:
            self.off ^= {at}
        elif self.off.isdisjoint(parts):
            self.off |= {*parts}
        else:
            self.off -= {*parts}
        self.look()

    def apply(self):
        """Applies what is ticked. Gives None if a note changed since the last look: then the new state is there to look at."""
        if not self.work:
            raise Problem(self.trouble or "There is nothing to apply.")
        try:
            number = self.guard.apply(self.work.plan, self.work.code)
        except Changed:
            self.look()
            return None
        self._put_away()
        return number

    def last(self):
        """The set that undo would take back."""
        sets = self.guard.history() if self.guard else []
        return next((s for state in ("unfinished", "applied") for s in reversed(sets) if s.state == state), None)

    def undo(self, id, leave_changed=False):
        try:
            return self.guard.undo(id, leave_changed)
        finally:
            if self.plan:
                self.done = self.guard.done(self.plan)
                self.look()
