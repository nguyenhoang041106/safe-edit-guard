# Result: safe-edit guard 0.1.0

31 December 2026. Part 1 of 3. For made-up vaults and copies, not for the real vault yet.

## What works

- A plan file for all changes to all notes: change places in a note, make, rewrite and delete notes (`docs/PLAN-FORMAT.md`).
- A preview as text and as a page, with every line that goes or comes, the reason for each note, and warnings: a changed `CLAUDE.md`, most of a note removed,
  links that will lead nowhere, invisible signs, hidden comments, a missing fingerprint.
- Applying the approved set as a whole. If one note cannot be written or was changed meanwhile, the others go back.
- Stopping when a note changed since the plan was made or since the preview.
- Undo of a whole set, with file dates. After an interruption, undo also puts a half-done set back.
- A plan can be made from two folders, so that a chat can edit copies.
- Questions after F5 in Thonny, and commands for programs.

## Tests

| Test | Result |
|---|---|
| Own tests | 122 of 122 pass, on Python 3.11, 3.12 and 3.13 |
| Vault test lab 1.0.0, two made-up vaults, all 11 situations each | No damage. 10 situations fine, 1 to look at, the same in both |
| The set in those trials | 51 notes at once: changed, made, rewritten and deleted |
| Large vault of 5,418 files | 2.2 seconds, from plan to applied |
| Random edits made into plans, applied and taken back | 398 plans, every byte and file date the same after undo |
| Somebody saves a note again and again while sets are applied and taken back | 548 saves, none lost |
| Plans with random mistakes | More than 130,000, each refused in words or shown, no crash |
| The preview page in Chromium | Looked at wide, narrow, light and dark |

The situation to look at is "It is taken back after you wrote more". Undo stops there, names the notes that were changed by hand and touches nothing.
The lab would like it to take the set back and keep those lines. That is part 2. Until then `--leave-changed` takes back the other notes.

## Not tested

- **Windows and Thonny.** Written for them, but run on Linux only. File locks of Windows were imitated, not met.
- **Obsidian.** Saves were imitated by writing into the files.
- **The real vault or a copy of it.**
- Python 3.10, OneDrive folders, paths longer than 260 signs, a real power cut.

## Known limits

- A set replaces the files it changes. On Windows that may give them a new "created" date, which Obsidian can show. Part 2 looks at it.
- A program that saves by replacing a file, in the thousandths of a second before the guard moves its own version there, can lose that save.
- The guard protects only what goes through it. An AI that can write into the vault directly can go around it.
- The drive has to know hard links. NTFS does, some USB sticks do not. Then the guard stops and changes nothing.

## Choices made

- Nothing skips approval, and there is no switch for it.
- No action for moving or renaming, because Obsidian also changes the links.
- The copies for undo are next to the vault, not in it.
- `rewrite` and `delete` need a fingerprint. `edit` works without one and shows a warning.
- The same plan is not applied a second time.

## Open

- Whether any kind of change may skip approval later. Hoàng decides.
- Part 2: merging when a note changed meanwhile, undo that keeps later lines, file locks and file dates on Windows.
- Part 3: a window where single changes can be left out, guide with pictures, review, version 1.0.0.
