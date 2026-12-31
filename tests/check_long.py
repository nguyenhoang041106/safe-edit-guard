"""Longer checks with random notes, for about a minute: python3 tests/check_long.py [seconds] [seed]

1. Random edits of copies become a plan, the plan does the same to the vault, undo gives back every byte.
2. Somebody saves a note again and again while sets are applied to it and taken back. No saved line may be lost.
"""
import os
import random
import shutil
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from guard.files import read  # noqa: E402
from guard.make import make  # noqa: E402
from guard.plan import load  # noqa: E402
from guard.preview import as_page, as_text  # noqa: E402
from guard.problem import Problem  # noqa: E402
from guard.sets import Guard  # noqa: E402

LINES = ["", "- mục đích của động cơ", "# Tiêu đề", "text", "| a | b |", "```", "---", "status: done", "e\u0301 and é", "\u200b", "🙂 [[Đồ án]]", "  two  ", "\ttab"]


def text(rng, ends):
    lines = [rng.choice(LINES) + rng.choice(ends) for _ in range(rng.randrange(30))]
    return (rng.choice(["", "", "\ufeff"]) + "".join(lines) + rng.choice(["", "last"])).encode("utf-8")


def there(folder):
    return {os.path.relpath(os.path.join(d, n), folder): (read(os.path.join(d, n)), os.stat(os.path.join(d, n)).st_mtime_ns)
            for d, _, names in os.walk(folder) for n in names}


def write(folder, name, data):
    path = os.path.join(folder, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def random_plans(rng, until):
    rounds = 0
    while time.time() < until:
        top = tempfile.mkdtemp()
        vault, old, new = (os.path.join(top, n) for n in ("vault", "old", "new"))
        for folder in (vault, old, new):
            os.mkdir(folder)
        gone = []
        for i in range(rng.randrange(1, 5)):
            name, data = f"{rng.choice(['', 'a/', 'á/b/'])}n{i}.md", text(rng, rng.choice([["\n"], ["\r\n"], ["\n", "\r\n"]]))
            write(vault, name, data)
            write(old, name, data)
            what = rng.randrange(4)
            if what == 0:
                gone.append(name)
                continue
            lines = data.decode("utf-8").replace("\r\n", "\n").split("\n")
            for _ in range(what):
                at = rng.randrange(len(lines) + 1)
                lines[at:at + rng.randrange(3)] = [rng.choice(LINES)] * rng.randrange(3)
            write(new, name, "\n".join(lines).encode("utf-8"))
        if rng.randrange(2):
            write(new, "new/ü.md", text(rng, ["\n"]))
        before, guard = there(vault), Guard(vault)
        try:
            plan = load(make(old, new, "Random", delete=gone)[0])
            work = guard.look(plan)
        except Problem as e:
            assert "same" in str(e) or "changes nothing" in str(e), e
        else:
            as_text(work), as_page(work, vault)
            guard.apply(plan, work.code)
            plain = lambda folder: {n: d.decode("utf-8").removeprefix("\ufeff").replace("\r\n", "\n") for n, (d, _) in there(folder).items()}
            assert plain(vault) == plain(new), (plain(vault), plain(new))
            assert guard.undo().left == [] and there(vault) == before
            rounds += 1
        shutil.rmtree(top)
    return rounds


def busy_note(rng, until):
    top = tempfile.mkdtemp()
    vault = os.path.join(top, "vault")
    write(vault, "log.md", b"# Log\n")
    write(vault, "other.md", b"other\n")
    guard, path, saved, lost, sets = Guard(vault), os.path.join(vault, "log.md"), [], [], [0, 0]

    def editor():
        while time.time() < until:
            time.sleep(rng.random() * 0.12)
            mine = f"- by hand {len(saved)}\n"
            data = (read(path) or b"").decode("utf-8") + mine
            with open(path, "wb") as f:  # as Obsidian does: the same file gets new contents
                f.write(data.encode("utf-8"))
            saved.append(mine)
            time.sleep(0.05)  # by then the guard has looked again and put a late save back
            if mine not in (read(path) or b"").decode("utf-8"):
                time.sleep(0.2)
                if mine not in (read(path) or b"").decode("utf-8"):
                    lost.append(mine)

    person = threading.Thread(target=editor)
    person.start()
    number = 0
    while time.time() < until:
        number += 1
        raw = ('{"format":"edit-plan","version":1,"title":"T","notes":[{"note":"log.md","action":"edit","changes":[{"after":"# Log","add":"- set %d"}]},'
               '{"note":"other.md","action":"edit","changes":[{"at_end":"%d"}]}]}' % (number, number)).encode()
        for act in (lambda: guard.apply(load(raw), guard.look(load(raw)).code), lambda: guard.undo(leave_changed=True)):
            try:
                act()
                sets[0] += 1
            except Problem:
                sets[1] += 1
    person.join()
    shutil.rmtree(top)
    assert not lost, lost
    return len(saved), *sets


if __name__ == "__main__":
    seconds, seed = [int(x) for x in sys.argv[1:]] + [40, 1][len(sys.argv) - 1:]
    print(f"{random_plans(random.Random(seed), time.time() + seconds / 2)} random plans applied and taken back")
    print("%d saves by hand, %d steps of the guard done and %d stopped, no line lost" % busy_note(random.Random(seed), time.time() + seconds / 2))
