# Result: safe-edit guard 0.2.0

31 December 2026. Part 2 of 3. For made-up vaults and copies, not for the real vault yet.

## What works

- A plan file for all changes to all notes: change places in a note, make, rewrite and delete notes (`docs/PLAN-FORMAT.md`).
- A preview as text and as a page, with every line that goes or comes, the reason for each note, and warnings: a changed `CLAUDE.md`, most of a note removed,
  links that will lead nowhere, invisible signs, hidden comments, a missing fingerprint.
- Applying the approved set as a whole. If one note cannot be written or was changed meanwhile, the others go back.
- Fitting the plan to notes that changed since it was made, with a new preview, and naming what does not fit. Notes and single changes can be left out.
- Stopping when a note changed since the preview.
- Undo of a whole set, with file dates. Lines written since stay. After an interruption, undo also puts a half-done set back.
- A plan can be made from two folders, so that a chat can edit copies.
- Questions after F5 in Thonny, and commands for programs.

## Tests

| Test | Result |
|---|---|
| Own tests | 182 of 182 pass, on Python 3.11, 3.12 and 3.13 |
| Vault test lab 1.0.0, two made-up vaults, all 11 situations each | No damage. 10 situations fine, 1 to look at, the same in both |
| The set in those trials | 51 notes at once: changed, made, rewritten and deleted |
| Large vault of 5,418 files | 2.3 seconds, from plan to applied |
| Random edits made into plans, applied and taken back | 201 plans, every byte and file date the same after undo |
| Lines written by hand before and after a set, then undo | 423 sets, no line lost, and without those lines the old text. 111 more stopped because both were in the same lines |
| The program killed at a random moment of applying or undo | 69 times, 68 of them in the middle of a set, every byte and date back |
| Somebody saves a note again and again while sets are applied and taken back | 274 saves, none lost |
| Plans with random mistakes (version 0.1.0) | More than 130,000, each refused in words or shown, no crash |

The situation to look at is "It is taken back after you wrote more". The lines in the old notes are kept and the set goes. But the lab also writes in a note
that the set had made. Undo does not delete such a note without asking. It names it, and `--leave-changed` takes back the rest.

## Not tested

- **Windows and Thonny.** Written for them, but run on Linux only. Locked files were imitated, not met.
- **Obsidian.** Saves were imitated by writing into the files.
- **The real vault or a copy of it.**
- Python 3.10, OneDrive folders, paths longer than 260 signs, a real power cut.

## Known limits

- On Windows the created date is copied to the new version of a file. That is written but was not tried on Windows.
- A program that saves by replacing a file, in the thousandths of a second before the guard moves its own version there, can lose that save.
- The guard protects only what goes through it. An AI that can write into the vault directly can go around it.
- On a drive without hard links, such as some USB sticks, a save in the moment of the swap is noticed less surely.

## Choices made

- Nothing skips approval, and there is no switch for it.
- No action for moving or renaming, because Obsidian also changes the links.
- The copies for undo are next to the vault, not in it.
- `rewrite` and `delete` need a fingerprint. `edit` works without one and shows a warning.
- The same plan is not applied a second time.

## Open

- Whether any kind of change may skip approval later. Hoàng decides.
- Part 3: a window where single changes can be left out, guide with pictures, review, version 1.0.0.
