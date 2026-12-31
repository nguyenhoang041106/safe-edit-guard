# Progress

**31 December 2026: all three batches are done, version 1.0.0. 1 January 2027: checked on Windows, tests corrected, version 1.0.1.**

## Rules of the project

- Never touch the real vault. Made-up data only.
- Hoàng is the only author. No co-author lines. Nothing is pushed or published unless he asks.
- Python only, no packages, no internet.
- Every new behaviour gets a failing test first. Every version goes through the vault test lab.
- Nothing skips approval until he decides otherwise.

## Done in batch 1

- Plan format version 1, preview, apply, undo, history, plans from two folders, commands, questions after F5
- Stopping when a note changed since the plan or the preview, and going back when a file cannot be written
- 124 tests, longer random checks, two full trials in the vault test lab. `RESULT.md` has the numbers

## Done in batch 2

- A plan is fitted to notes that changed since it was made (`guard/merge.py`, `base` in plans), always with a new preview
- What does not fit is named with its number, and notes or single changes can be left out
- Undo keeps lines written since
- Locked files are tried again, a killed program is cleared up at the next start, late saves are kept, created date on Windows
- 182 tests, longer checks with hand lines and kills at random moments, two full trials in the lab. One situation stays "look" on purpose: a
  note that the set made and somebody wrote in is not deleted by undo without a word from the person

## Done in batch 3

- A window with a tick for each note and each change (tkinter, F5 opens it), with the questions as a second way
- What was applied before from the same plan starts without a tick
- A review of all code: a change that clashes names the other one, a damaged record is told in words, the window says when it is at work
- `docs/GUIDE.md` with pictures, 233 tests, longer checks and two full trials in the lab on the final version

## Left

- The first try on the laptop and with Obsidian, on the made-up vault and then on a copy
- Hoàng decides whether some kinds of change may skip approval later

## Good to know

- `python3 -m unittest discover -s tests -t .` runs the tests, `python3 tests/check_long.py 60 1` the longer checks.
- Trial in the lab: `try TRIAL --rules lab/upgrade-rules.json --run "python3 /full/path/lab/drive.py {vault} --keep {work}" --undo "python3 /full/path/lab/drive.py {vault} --keep {work} --undo"`
- `python3 lab/pictures.py` makes the pictures again (needs a screen and ImageMagick).
- `python3 pack.py` makes the ZIP in `dist/`.
- The plan and the record of a set have a version number. Later versions have to read version 1.
