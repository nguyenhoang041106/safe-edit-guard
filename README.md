# Safe-edit guard

Version 1.0.1, 1 January 2027.

An AI writes down all the changes it wants to make to your Obsidian notes as one plan. The guard shows you every line,
applies what you tick as one set, and takes the whole set back if you change your mind. If you wrote in a note since
the plan was made, it shows how both fit together, or names what does not fit.

It installs nothing and needs no internet. It needs Python 3.10 or newer, which Thonny brings along.

It was tested on Linux and on a Windows test machine of GitHub, with made-up vaults. **On your laptop, try it with the made-up vault first, then with a copy of
your vault, and only then with the vault itself.** Keep a backup of the vault in any case.

## Try it on Windows, in five minutes

1. Unpack the ZIP into a normal folder, for example `Documents\safe-edit-guard`. The folder `examples` holds a small made-up
   vault and a plan for it.
2. Open `safe_edit_guard.py` in Thonny and press F5. A window opens.
3. Press **Vault…** and choose the folder `examples\Made-up vault`.
4. Press **Plan…** and choose `examples\plan.json`.

   ![The window with a plan](docs/pictures/1-the-plan.png)

5. Read the right side: red lines go, green lines come. Click a tick to leave a note or a single change out.
6. Press **Apply what is ticked…** and say yes. Look at the notes in Obsidian or in an editor.
7. Press **Take the last set back…** and say yes. All notes are as before.

`docs/GUIDE.md` shows the rest with pictures: a note that changed meanwhile, changes that do not fit, undo after you wrote more.

If no window can open, the same program asks its questions under Shell in Thonny. Answer with a number and Enter.

## Use it with your own vault

1. Make a copy of the vault first, and try a plan on the copy.
2. Give the chat `docs/PLAN-FORMAT.md` and this text:

   > Do not write into my notes. Read them, and give me all changes as one plan file in the format of
   > PLAN-FORMAT.md, with a fingerprint for every note you read and a short reason for each note.

3. Save the plan file, open it in the window, read, tick, apply.

A chat that can run Python can also edit copies of the notes and let `make` write the plan, see the end of `docs/PLAN-FORMAT.md`.

## Undo

**Take the last set back…** undoes the last set, then the one before, and so on. Lines you wrote since stay. If you changed the same
lines as the set, the guard names that note and touches nothing. You can then let it take back the others and leave
that one as it is.

The copies for undo are in a folder next to the vault, named like the vault with ` - safe edits` at the end. They hold text from
your notes, so treat that folder like the vault. It grows with every set. When you delete it, the notes stay as they
are, but older sets can no longer be taken back.

Undo is not a backup. Keep a copy of the vault as well.

## Remove it

Delete the folder of the program and the ` - safe edits` folder. Nothing else was put on the computer.

## With commands

```
python safe_edit_guard.py preview VAULT PLAN [--leave-out 2 --leave-out 3.1]
python safe_edit_guard.py apply   VAULT PLAN --approve CODE [--leave-out 2 --leave-out 3.1]
python safe_edit_guard.py undo    VAULT [NUMBER] [--leave-changed]
python safe_edit_guard.py history VAULT
python safe_edit_guard.py make    BEFORE AFTER PLAN --title TITLE [--by WHO] [--delete NOTE]
python safe_edit_guard.py fingerprint FILE
```

`CODE` stands in the preview and fits only that plan and those notes. There is no switch that skips it. An AI that runs
these commands should show the preview and wait for the person's yes.

They end with 0 (done), 1 (stopped, nothing changed), 2 (this plan or command cannot be used) or 3 (undone, except notes that
changed since). `--keep FOLDER` puts the copies for undo somewhere else, on the same drive.

## What it does not do

- It guards only what goes through it. An AI that can write into the vault directly can go around it.
- It does not move or rename notes. Do that in Obsidian, which also changes the links.
- It does not judge whether a change is true or wise. That is what the reading is for.

`RESULT.md` says what was tested and what was not. Licence: MIT, see `LICENSE`.
