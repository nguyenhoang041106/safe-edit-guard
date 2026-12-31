# Guide to the window

Everything here uses the made-up vault in `examples`. The pictures were made on Linux. On Windows the frame and the letters look a
little different, the buttons are the same.

## 1. Open a plan

Press **Vault…** and choose the folder of the vault, then **Plan…** and choose the plan file. The vault is remembered for the next time.

![A plan with five notes](pictures/1-the-plan.png)

On the left are the notes of the plan, and under a note its single changes. On the right is what would happen: red lines
go, green lines come, grey text is the reason the AI gave. Click a note on the left and the right side jumps to it.
Text on yellow is a warning. Read those first.

Nothing in the notes has changed so far.

## 2. Leave things out

Click a tick, or select a line and press the space bar. The right side shows at once what is left.

![Two parts left out](pictures/2-two-parts-left-out.png)

Here one change of the first note and the deletion are left out. A note with some of its changes ticked shows a small bar instead of a tick.

What you leave out is not lost. Open the same plan again later, and what was applied before starts without a tick, so
that it does not come in twice.

## 3. A note that changed meanwhile

Suppose you wrote a line in `log.md` after the AI made the plan, and deleted `inbox/old idea.md` yourself.

![A note that changed and one that is gone](pictures/3-changed-meanwhile.png)

- `log.md` still fits. The yellow text says that it changed, and below you see both together: your line and the new one.
- `inbox/old idea.md` does not fit any more. It has a red cross and cannot be ticked. The reason is on the right.

If you save a note while you are reading the plan, the guard notices it when you press Apply. It then applies nothing and shows
the plan again.

## 4. Apply

Press **Apply what is ticked…**. A question says how many notes change, come and go. Yes applies all of it as one set.
If a single note cannot be written, the others go back too.

![After applying](pictures/4-applied.png)

A large set takes a few seconds. The window says "Applying…" and cannot be used meanwhile.

## 5. Take it back

**Take the last set back…** undoes the whole last set. Press it again for the set before. **History** lists all sets.

Lines that you wrote after the set stay where they are. In two cases the guard asks:

- You changed the same lines as the set.
- You wrote in a note that the set had made. Undo would delete that note, and your lines with it.

It names those notes and asks whether to take back everything else. No leaves everything as it is.

## 6. If something interrupts it

If the computer stops in the middle of a set, open the window again with the same vault. It says that the last set was interrupted.
**Take the last set back…** puts every note back as it was. Until then no new set can be applied.

If a program holds a note open, the guard tries again for about two seconds. If that does not help, it puts back what was done and names the note. Close
the program and apply again.
