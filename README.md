# Safe-edit guard

Version 0.2.0, 31 December 2026. This is the second of three parts. **Use it on made-up vaults or on a copy, not on
the real vault yet.**

An AI writes down all the changes it wants to make to your Obsidian notes as one plan. The guard shows you every
line, applies the whole set if you say yes, and takes the whole set back if you change your mind. If you wrote in a note since the plan
was made, it shows how both fit together, or names what does not fit.

It installs nothing and needs no internet. It needs Python 3.10 or newer, which Thonny brings along.

## Try it on Windows, in five minutes

1. Unpack the ZIP into a normal folder, for example `Documents\safe-edit-guard`. The folder `examples` holds a
   small made-up vault and a plan for it.
2. Open `safe_edit_guard.py` in Thonny and press F5. The questions appear at the bottom, under Shell.
3. **Folder of the vault:** paste the path of `examples\Made-up vault`. In Explorer, Shift and a right click on the
   folder gives "Copy as path". The quotes may stay.
4. Type `1`. **File with the plan:** paste the path of `examples\plan.json`.
5. A page opens in the browser: red lines go, green lines come.
6. Back in Thonny, type `yes`. The five notes change together. Look at them in Obsidian or in an editor.
7. Type `2`, then `yes`. All five are as before.

To see it join: write a new line into `log.md` in the made-up vault, save, and try the plan again.

## Undo

Choice `2` takes the last set back. Lines you wrote since stay. If you changed the same lines as the set, the guard names
that note and touches nothing. You can then let it take back the others and leave that one as it is.

The copies for undo are in a folder next to the vault, named like the vault with ` - safe edits` at the end. They
hold text from your notes, so treat the folder like the vault. It grows with every set. When you delete it, the
notes stay as they are, but older sets can no longer be taken back.

Undo is not a backup. Keep a copy of the vault as well.

## Remove it

Delete the folder of the program and the ` - safe edits` folder. Nothing else was put on the computer.

## Let a chat write a plan

Give the chat `docs/PLAN-FORMAT.md` and this text:

> Do not write into my notes. Read them, and give me all changes as one plan file in the format of
> PLAN-FORMAT.md, with a fingerprint for every note you read and a short reason for each note.

A chat that can run Python can also edit copies and let `make` write the plan, see the end of that file.

## With commands

```
python safe_edit_guard.py preview VAULT PLAN [--leave-out 2 --leave-out 3.1]
python safe_edit_guard.py apply   VAULT PLAN --approve CODE [--leave-out 2 --leave-out 3.1]
python safe_edit_guard.py undo    VAULT [NUMBER] [--leave-changed]
python safe_edit_guard.py history VAULT
python safe_edit_guard.py make    BEFORE AFTER PLAN --title TITLE [--by WHO] [--delete NOTE]
python safe_edit_guard.py fingerprint FILE
```

`CODE` stands in the preview and fits only that plan and those notes. There is no switch that skips it. An AI that runs these
commands should show the preview and wait for the person's yes.

They end with 0 (done), 1 (stopped, nothing changed), 2 (this plan or command cannot be used) or 3 (undone,
except notes that changed since). `--keep FOLDER` puts the copies for undo somewhere else, on the same drive.

## What it does not do yet

- A window with a tick for each change comes in the third part. Until then, `--leave-out` does it with commands.
- It does not move or rename notes. Do that in Obsidian, which also changes the links.
- It guards only what goes through it. An AI that can write into the vault directly can go around it.

`RESULT.md` says what was tested and what was not. Licence: MIT, see `LICENSE`.
