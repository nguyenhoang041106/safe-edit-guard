# Result: safe-edit guard 1.0.1

1 January 2027. Finished. Tested on Linux and on a Windows test machine with made-up vaults. On the laptop, try the made-up vault first, then a copy of the vault.

## What works

- A plan file for all changes to all notes: change places in a note, make, rewrite and delete notes (`docs/PLAN-FORMAT.md`).
- A preview as text and as a page, with every line that goes or comes, the reason for each note, and warnings: a changed `CLAUDE.md`, most of a note removed,
  links that will lead nowhere, invisible signs, hidden comments, a missing fingerprint.
- Applying the approved set as a whole. If one note cannot be written or was changed meanwhile, the others go back.
- Fitting the plan to notes that changed since it was made, with a new preview, and naming what does not fit. Notes and single changes can be left out.
- Stopping when a note changed since the preview.
- Undo of a whole set, with file dates. Lines written since stay. After an interruption, undo also puts a half-done set back.
- A plan can be made from two folders, so that a chat can edit copies.
- A window after F5: choose vault and plan, read, tick, apply, take back, history. Where no window can open, the same as questions. Commands for programs.
- A guide with pictures (`docs/GUIDE.md`).

## Tests

| Test | Result |
|---|---|
| Own tests on Windows | 235 of 235 pass on a Windows test machine of GitHub with Python 3.10, the version Thonny brings, window included |
| Longer checks on the same Windows machine | A minute of random edits, killed runs and saves in between: no line lost, every byte back |
| Own tests on Linux | 233 of 233 pass on Python 3.12. On 3.11 and 3.13, 211 pass and the 22 of the window are skipped, because those had no tkinter |
| The window | 22 of those tests press its buttons on a real screen (Linux) with the made-up vault, and it was looked at in pictures |
| Vault test lab 1.0.0, two made-up vaults, all 11 situations each | No damage. 10 situations fine, 1 to look at, the same in both |
| The set in those trials | 51 notes at once: changed, made, rewritten and deleted |
| Large vault of 5,418 files | 2.2 seconds, from plan to applied |
| Random edits made into plans, applied and taken back | 248 plans, every byte and file date the same after undo |
| Lines written by hand before and after a set, then undo | 531 sets, no line lost, and without those lines the old text. 147 more stopped because both were in the same lines |
| The program killed at a random moment of applying or undo | 81 times, 80 of them in the middle of a set, every byte and date back |
| Somebody saves a note again and again while sets are applied and taken back | 338 saves, none lost |
| Plans with random mistakes (version 0.1.0) | More than 130,000, each refused in words or shown, no crash |

The numbers on Linux are from version 1.0.0, whose program is the same, unless another version stands there. The reports are in `test-report`.

The situation to look at is "It is taken back after you wrote more". The lines in the old notes are kept and the set goes. But the lab also writes in a note
that the set had made. Undo does not delete such a note without asking. It names it, and `--leave-changed` takes back the rest.

## Not tested

- **Thonny and a real laptop.** The Windows tests ran on a test machine, not in Thonny and not on the laptop it is meant for.
- **Obsidian.** Saves were imitated by writing into the files.
- **The real vault or a copy of it.**
- OneDrive folders, paths longer than 260 signs, a real power cut.

## Known limits

- A program that saves by replacing a file, in the thousandths of a second before the guard moves its own version there, can lose that save.
- A set of 310 notes took 10 seconds in the window, and as long to take back. The window cannot be used meanwhile.
- The guard protects only what goes through it. An AI that can write into the vault directly can go around it.
- On a drive without hard links, such as some USB sticks, a save in the moment of the swap is noticed less surely.

## New in version 1.0.1

The program is the same as 1.0.0. One of its own tests assumed file rights that Windows does not have, and the longer check stopped a program in a way only Linux knows. Both are corrected. Two tests that only
Windows can run are new: the created date of a note stays, and a note that is really held open by another program stays as it is.

## Choices made

- Nothing skips approval, and there is no switch for it.
- No action for moving or renaming, because Obsidian also changes the links.
- The copies for undo are next to the vault, not in it.
- `rewrite` and `delete` need a fingerprint. `edit` works without one and shows a warning.
- The same plan is not applied a second time.

## Open

- Whether any kind of change may skip approval later. Hoàng decides.
- The first try on the laptop, with the steps in `README.md`.
