"""What the program asks when it is started without a command."""
import json
import os
import pathlib
import webbrowser

from . import VERSION, files
from .commands import describe, read_plan, rescued, taken_back
from .preview import as_text, save_page, show
from .plan import leave_out
from .problem import Changed, Conflicts, Problem, Stopped
from .sets import Guard


def open_page(path):
    webbrowser.open(pathlib.Path(path).as_uri())


def ask(settings, answer, say, open_page):
    """The three last arguments are input, print and the browser, so that the tests can stand in for the person."""
    say(f"Safe-edit guard {VERSION}. No note is changed before you type yes.")
    try:
        guard = _vault(settings, answer, say)
        while True:
            if any(s.state == "unfinished" for s in guard.history()):
                say("", "The last set was interrupted. Choose 2 to take it back.")
            for line in rescued(guard):
                say(line)
            say("\n1  Show a plan, and apply it if you say yes\n2  Take the last set back\n3  Show the history\n4  Quit")
            choice = answer("Your choice: ").strip()
            if choice == "4":
                return
            try:
                {"1": _apply, "2": _undo, "3": _history}.get(choice, _unknown)(guard, answer, say, open_page)
            except (Problem, OSError) as e:
                say(show(str(e)))
    except (EOFError, KeyboardInterrupt):
        return


def _unknown(guard, answer, say, open_page):
    say("Please type 1, 2, 3 or 4.")


def _path(text):
    return text.strip().strip("\"'").strip()


def _vault(settings, answer, say):
    try:
        last = json.loads(files.read(settings) or b"{}").get("vault", "")
    except (ValueError, AttributeError, OSError):
        last = ""
    while True:
        path = _path(answer(f"Folder of the vault{f' (Enter for {last})' if last else ''}: ")) or last
        try:
            guard = Guard(path)
        except Problem as e:
            say(show(str(e)))
            continue
        try:
            files.keep_whole(settings, json.dumps({"vault": guard.vault}, ensure_ascii=False).encode("utf-8"))
        except OSError:
            pass  # then it asks again next time
        return guard


def _yes(answer, question):
    return answer(f"{question} Type yes, or anything else for no: ").strip().casefold() == "yes"


def _apply(guard, answer, say, open_page):
    file = _path(answer("File with the plan: "))
    try:
        plan = read_plan(file)
        if guard.already(plan):
            say("This plan was already applied, and its notes are as it left them. Nothing was changed.")
        else:
            _decide(guard, plan, answer, say, open_page)
    except Stopped:
        raise
    except Problem as e:
        raise Problem("This plan cannot be applied. Nothing was changed.", *e.lines) from None


def _decide(guard, plan, answer, say, open_page):
    try:
        work = guard.look(plan)
    except Conflicts as e:
        say(show("\n".join(["This plan does not fit the notes as they are now:", *e.lines])))
        if not _yes(answer, "Look at the rest without that?"):
            say("Nothing was changed.")
            return
        _decide(guard, leave_out(plan, [*e.places]), answer, say, open_page)
        return
    page = save_page(guard, work)
    say(as_text(work, whole=False))
    say(f"\nEvery line that changes is on the page that opens now. If it does not open: {page}")
    open_page(page)
    if not _yes(answer, "Apply all of it?"):
        say("Nothing was changed.")
        return
    try:
        guard.apply(plan, work.code)
    except Changed as e:
        say(show(str(e)), "It is shown again as it would be now.")
        _decide(guard, plan, answer, say, open_page)
        return
    say("Applied. Choice 2 takes all of it back.")


def _undo(guard, answer, say, open_page):
    sets = guard.history()
    last = next((s for state in ("unfinished", "applied") for s in reversed(sets) if s.state == state), None)
    if last is None:
        raise Problem("There is nothing to undo.")
    say(describe(last))
    if not _yes(answer, "Take this whole set back?"):
        say("Nothing was changed.")
        return
    try:
        back = guard.undo(last.id)
    except Stopped as e:
        say(show(str(e)))
        if not e.lines[0].startswith("Not undone") or not _yes(answer, "Leave these as they are and take back the others?"):
            return
        back = guard.undo(last.id, leave_changed=True)
    say(taken_back(back))


def _history(guard, answer, say, open_page):
    say("\n".join(describe(s) for s in guard.history()) or "No set was applied yet.")
