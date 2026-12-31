"""Stands in for an AI and for the person, so that the vault test lab can try the guard. Only for made-up vaults.

It writes a plan of many kinds of changes, looks at the preview, takes the code from it and applies the plan. If
the guard stops because a note changed, it does what a person would do: it starts again with a new plan.
"""
import argparse
import contextlib
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from guard.commands import main as guard  # noqa: E402
from guard.files import sha  # noqa: E402

NEW, LINE = "wiki/claude/Lab set.md", "- 2026-12-31 The lab applied a set of changes, see [[Lab set]]."


def plan(vault):
    notes = {}
    for folder, below, names in os.walk(vault):
        below[:] = sorted(d for d in below if not d.startswith("."))
        for name in sorted(names):
            if name.endswith(".md"):
                path = os.path.join(folder, name)
                with open(path, "rb") as f:
                    data = f.read()
                with contextlib.suppress(UnicodeDecodeError):
                    notes[os.path.relpath(path, vault).replace(os.sep, "/")] = (sha(data), data.decode("utf-8"))
    entries = []

    def add(note, action, **more):
        entries.append({"note": note, "action": action, "fingerprint": "sha256:" + notes[note][0], **more})

    def under(folder):
        return [(note, text.replace("\r\n", "\n")) for note, (_, text) in notes.items() if note.startswith(folder)]

    for note in ("log.md", "index.md"):
        if note in notes and LINE not in notes[note][1]:
            add(note, "edit", changes=[{"at_end": LINE}])
    if NEW not in notes:
        entries.append({"note": NEW, "action": "create", "text": "---\ntype: report\n---\n# Lab set\n\nĐây là ghi chú thử.\n"})
    for note, text in under("wiki/projects/")[:40]:
        if text.startswith("---\n") and "\nlab_checked: 2026-12-31\n" not in text:
            add(note, "edit", changes=[{"property": "lab_checked", "set": "2026-12-31"}])
    for note, text in under("wiki/music/")[:10]:
        title = re.search(r"^# .+$", text, re.M)
        if title and "(lab)" not in title.group() and text.count(title.group()) == 1:
            add(note, "edit", changes=[{"find": title.group(), "replace": title.group() + " (lab)"}])
    for note, text in under("wiki/me/")[:5]:
        if "Written by the lab." not in text:
            add(note, "rewrite", text=text.rstrip("\n") + "\n\nWritten by the lab.\n")
    linked = {name.split("#")[0].split("/")[-1].strip().casefold() for _, text in notes.values() for name in re.findall(r"\[\[([^\]|]+)", text)}
    spare = under("inbox/") + under("wiki/concepts/")
    if NEW not in notes:
        for note, text in [(n, t) for n, t in spare if n.split("/")[-1][:-3].casefold() not in linked][:3]:
            add(note, "delete")
    return {"format": "edit-plan", "version": 1, "title": "A set from the lab", "made_by": "lab/drive.py", "notes": entries}


def call(*words):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = guard(list(words))
    return code, said.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vault")
    parser.add_argument("--keep", required=True)
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    keep = os.path.join(args.keep, "guard")
    if args.undo:
        code, said = call("undo", args.vault, "--keep", keep)
        print(said)
        return code
    file = os.path.join(args.keep, "plan.json")
    for _ in range(6):
        wanted = plan(args.vault)
        if not wanted["notes"]:
            print("Everything is as the plan wants it.")
            return 0
        with open(file, "w", encoding="utf-8") as f:
            json.dump(wanted, f, ensure_ascii=False)
        code, said = call("preview", args.vault, file, "--keep", keep)
        if code == 0:
            approved = re.findall(r"^Code of this preview: (\S+)$", said, re.M)[-1]
            code, said = call("apply", args.vault, file, "--approve", approved, "--keep", keep)
        print(said)
        if code == 0:
            return 0
        if "Use undo first" in said:
            print(call("undo", args.vault, "--keep", keep)[1])
    return code


if __name__ == "__main__":
    sys.exit(main())
