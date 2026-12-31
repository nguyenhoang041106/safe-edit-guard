"""The commands. Without one, the program opens its window instead."""
import argparse
import datetime
import os
import re
import sys

from . import VERSION, files
from .make import make
from .plan import leave_out, load
from .preview import as_text, save_page, show
from .problem import Conflicts, NoScreen, Problem, Stopped, place
from .sets import Guard

DONE, STOPPED, UNUSABLE, PARTLY = 0, 1, 2, 3
HELP = """Shows every change an AI wants to make to your notes as one plan, applies it as one set, and takes it back as one set.

Without a command (F5 in Thonny) it opens a window.
Ends with 0: done, 1: stopped and nothing changed, 2: this plan or command cannot be used, 3: undone except notes that changed since."""


def main(words):
    parser = _Parser(prog="safe_edit_guard.py", description=HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, text, *places, vault=True):
        c = commands.add_parser(name, help=text, description=text)
        if vault:
            c.add_argument("vault", help="the folder of the vault")
            c.add_argument("--keep", help="where the copies for undo go (normally next to the vault)")
        for place in places:
            c.add_argument(place)
        return c

    shown, applied = command("preview", "Shows what a plan would do. Changes no note.", "plan"), command("apply", "Applies a plan that was approved.", "plan")
    applied.add_argument("--approve", metavar="CODE", required=True, help="the code from the preview")
    for c in (shown, applied):
        c.add_argument("--leave-out", action="append", default=[], metavar="NUMBER", help="a note (2) or one change (2.1) to leave out, by its number in the preview")
    undo = command("undo", "Takes a whole set back, normally the last one.")
    undo.add_argument("set", nargs="?", help="the number of the set, from the history")
    undo.add_argument("--leave-changed", action="store_true", help="leave notes alone that were changed since, and take back the others")
    command("history", "Lists the sets.")
    made = command("make", "Makes a plan from two folders: copies of notes, and the same copies after editing.", "before", "after", "plan", vault=False)
    made.add_argument("--title", required=True)
    made.add_argument("--by", default="", help="who made the changes")
    made.add_argument("--delete", action="append", default=[], metavar="NOTE", help="a note that is gone in the second folder and should go in the vault too")
    commands.add_parser("fingerprint", help="Prints the fingerprint of files, for a plan.").add_argument("files", nargs="+")
    try:
        args = parser.parse_args(words)
        return globals()["_" + args.command](args)
    except Stopped as e:
        print(show(str(e)))
        return STOPPED
    except Problem as e:
        print(show(str(e)))
        return UNUSABLE
    except OSError as e:
        print(f"{e.strerror}: {e.filename}")
        return UNUSABLE


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Problem(f"{message}. Help: {self.prog} --help")


def read_plan(path):
    raw = files.read(path)
    if raw is None:
        raise Problem(f"There is no plan here: {path}")
    return load(raw)


def _chosen(args):
    if wrong := [n for n in args.leave_out if not re.fullmatch(r"[1-9]\d{0,5}(\.[1-9]\d{0,5})?", n, re.A)]:
        raise Problem(f"This is not a number from a preview, such as 2 or 2.1: {wrong[0]}")
    plan = read_plan(args.plan)
    places = [(int(note), int(change) if change else None) for note, _, change in (n.partition(".") for n in args.leave_out)]
    return leave_out(plan, places) if places else plan


def _preview(args):
    guard = Guard(args.vault, args.keep)
    try:
        work = guard.look(_chosen(args))
    except Conflicts as e:
        rest = " ".join(f"--leave-out {n}" for n in [*args.leave_out, *map(place, e.places)])
        raise Problem("This plan does not fit the notes as they are now:", *e.lines, f"To see the rest without that, add: {rest}") from None
    print(as_text(work))
    print(f"The same as a page: {save_page(guard, work)}")
    print("Nothing has been changed. To apply it: apply VAULT PLAN --approve CODE" + "".join(f" --leave-out {n}" for n in args.leave_out))
    return DONE


def _apply(args):
    guard, plan = Guard(args.vault, args.keep), _chosen(args)
    done = guard.already(plan)
    if done:
        print(f"This plan was already applied as set {done}, and its notes are as it left them. Nothing was changed.")
        return DONE
    print(f"Applied as set {guard.apply(plan, args.approve.strip().upper())}. To take it all back: undo VAULT")
    return DONE


def _undo(args):
    try:
        back = Guard(args.vault, args.keep).undo(args.set, args.leave_changed)
    except Stopped as e:
        raise Stopped(*e.lines, *["To do that: undo VAULT --leave-changed"] * ("Not undone" in e.lines[0])) from None
    print(taken_back(back))
    return PARTLY if back.left else DONE


def taken_back(back):
    said = [f"Taken back, except these notes, which stay as they are: {', '.join(back.left)}" if back.left else "The whole set is taken back."]
    if back.joined:
        said.append(f"What you wrote since is still there, your own lines are untouched: {', '.join(back.joined)}")
    elif not back.left:
        said.append("The notes are as they were before it.")
    return show("\n".join(said))


def _history(args):
    guard = Guard(args.vault, args.keep)
    sets = guard.history()
    print("\n".join(describe(s) for s in sets) or "No set was applied yet.")
    for line in rescued(guard):
        print(line)
    return DONE


def rescued(guard):
    return [show(f"This version of a note was saved in the middle of an interruption, and only this copy has it: {path}") for path in guard.rescued()]


def describe(s):
    names = ", ".join(s.notes[:5]) + (f" and {len(s.notes) - 5} more" if len(s.notes) > 5 else "")
    return show(f"{s.id}  {s.made}  {s.state}  {s.title} ({names})")


def _make(args):
    raw, left = make(args.before, args.after, args.title, args.by, datetime.date.today().isoformat(), args.delete)
    try:
        with open(args.plan, "xb") as f:
            f.write(raw)
    except FileExistsError:
        raise Problem(f"There is already a file here, and it was left alone: {args.plan}") from None
    print(show("\n".join([f"The plan is in {args.plan}", *left])))
    return DONE


def _fingerprint(args):
    for path in args.files:
        data = files.read(path)
        if data is None:
            raise Problem(f"There is no file here: {path}")
        print(f"sha256:{files.sha(data)}  {path}")
    return DONE


def start():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if sys.argv[1:]:
        return main(sys.argv[1:])
    settings = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "settings.json")
    try:
        from .window import run
        run(settings)
    except (ImportError, NoScreen):  # then the same with questions
        from .questions import ask, open_page
        ask(settings, input, print, open_page)
    return DONE
