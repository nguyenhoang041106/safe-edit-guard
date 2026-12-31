# Progress

**31 December 2026: batch 1 of 3 is done, version 0.1.0. Batch 2 starts when Hoàng says "continue".**

## Rules of the project

- Never touch the real vault. Made-up data only.
- Hoàng is the only author. No co-author lines. Nothing is pushed or published unless he asks.
- Python only, no packages, no internet.
- Every new behaviour gets a failing test first. Every version goes through the vault test lab.
- Nothing skips approval until he decides otherwise.

## Done in batch 1

- Plan format version 1, preview, apply, undo, history, plans from two folders, commands, questions after F5
- Stopping when a note changed since the plan or the preview, and going back when a file cannot be written
- 122 tests, longer random checks, two full trials in the vault test lab. `RESULT.md` has the numbers

## Batch 2

- When a note changed since the plan was made: fit the plan to the new text where that is clear, show the rest as a conflict, and ask for a new yes
- Undo that keeps lines written by hand after the set (the lab's situation `undo-later`)
- Windows: `ReplaceFileW` for the created date and for programs that save by replacing, locked files with a
  short wait, paths over 260 signs, folders in OneDrive. Tests under Wine if it can be had
- Files that Obsidian has open, and more interruptions, also in the middle of undo
- An automatic look for copies of a late save that a crash left in the folder for undo (`held.tmp` in `guard/files.py`)

## Batch 3

- A window with a tick for each change, a guide with pictures, a review of everything, version 1.0.0

## Good to know

- `python3 -m unittest discover -s tests -t .` runs the tests, `python3 tests/check_long.py 60 1` the longer checks.
- Trial in the lab: `try TRIAL --rules lab/upgrade-rules.json --run "python3 /full/path/lab/drive.py {vault} --keep {work}" --undo "python3 /full/path/lab/drive.py {vault} --keep {work} --undo"`
- `python3 pack.py` makes the ZIP in `dist/`.
- The plan and the record of a set have a version number. Later versions have to read version 1.
