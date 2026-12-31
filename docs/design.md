# Design

## What it is for

An AI that edits several notes can leave half of the work done, overwrite something written meanwhile, or change more
than one expects. The guard puts one step between: a plan that a person reads, applied as one set and taken back as one set.

## Decisions

| Decision | Reason |
|---|---|
| Nothing skips approval | Hoàng has not decided on exceptions, so there are none, and no switch for it |
| The approval is a code made from the vault, the plan and the notes before and after | If anything of that changes after the preview, the code no longer fits |
| The plan comes as a file, not through a server or plugin | Any chat or program can write one, and nothing has to be installed |
| Changes name passages, not line numbers | A language model copies a passage more reliably than it counts lines |
| A passage has to be there exactly once | Guessing which one was meant is how wrong places get changed |
| Copies for undo lie next to the vault, outside it | Obsidian does not index them, and sync does not mix them with notes. It has to be the same drive, because files are moved into place |
| Before the first note is touched, all old and new versions and the record of the set are on the disk | After a power cut the record shows what was done, and undo works |
| New notes are written first, deletions come last | An interrupted set does not leave links that lead nowhere |
| Undo keeps lines written since, where they are in other lines than the set | Otherwise one new line in `log.md` would make undo useless. Lines in the same place, and notes the set made and somebody wrote in, stop it: only a person can decide that. `--leave-changed` takes back the others |
| A plan is fitted to a note that changed meanwhile, but only with a new preview | Obsidian saves all the time, so asking for a new plan each time would be tiresome. The yes is still for exactly what gets written |
| Joining works on whole lines, and lines that both sides changed in different ways are never joined | A guess inside a line would look right and be wrong |
| An unfinished set blocks new ones until undo | Otherwise two half-done sets could pile up |
| Python alone, no packages | It runs in Thonny on the laptop and in the workspace of a chat |
| The window is made with tkinter | It comes with Python and Thonny. Where it or a screen is missing, the questions do the same work |
| What was applied before from the same plan starts without a tick | A plan is often applied in two goes, and the second must not bring lines in twice |

## Putting a file in place

`guard/files.py`, function `put`. It writes the new text to a file outside the vault, gives the old file a second name (a hard
link), looks whether it still holds what is expected, moves the new file over it, waits 0.03 seconds and looks at
the old file again. If a program saved into it at that moment, the old file with that save goes back and the set stops.
The idea comes from the example in the vault test lab.

- A file that Windows has locked is tried again for about two seconds. Then the set stops and what was done goes back.
- A drive or cloud folder without hard links gets a copy instead of a second name. The look after the move is then missing.
- On Windows the "created" date of the old file is set on the new one. If that fails, only the date is lost.
- `ReplaceFileW` of Windows was not used: it can stop half way in ways that could not be tried here.
- If the program is killed between two steps, the next start clears up. A late save that nobody else has is kept as `rescued …` in the folder for undo.

What is left: a program that saves by replacing the file, not by writing into it, in the
thousandths of a second between the last look and the move, can lose that save. Obsidian, as far as known, writes into the file.

## What it does not protect against

- A program that writes into the vault without the guard. An AI with full access to the vault can do that, or read
  the code of a preview and use it. The guard protects when the AI gives plans and the person applies them.
- A plan that is wrong but was approved. That is what the preview and undo are for.

## Earlier tools that were looked at

- claude-obsidian 3.1.0 binds approval to the content of a plan too, but does not change vaults on Windows.
- The Obsidian plugins Review Edit 1.1.2 and Agent Change Review 1.0.1 show changes after they were written.

No code was taken from them.

## The parts

| File | What it does |
|---|---|
| `guard/plan.py` | Reads and checks a plan |
| `guard/place.py` | Finds a note in the vault |
| `guard/changes.py` | Works out the new text of a note |
| `guard/merge.py` | Joins two changes of one text |
| `guard/sets.py` | Look, apply, undo, history |
| `guard/files.py` | Puts one file in place |
| `guard/preview.py` | The preview as text and page |
| `guard/make.py` | A plan from two folders |
| `guard/desk.py` | What the window knows and does, without drawing: vault, plan, ticks |
| `guard/window.py` | Draws the window that F5 opens |
| `guard/questions.py` | The same as questions, where no window can open |
| `guard/last.py` | Remembers the last vault, in `settings.json` next to the program |
| `guard/commands.py` | Commands, and the start with F5 |
| `lab/drive.py` | Stands in for AI and person in the vault test lab |
| `lab/pictures.py` | Makes the pictures of the guide |
| `tests/check_long.py` | Longer checks with random notes and saves |
