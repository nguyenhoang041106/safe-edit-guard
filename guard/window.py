"""The window: choose a vault and a plan, take away ticks, read every line, apply, take back."""
import contextlib
import os
import tkinter
from tkinter import filedialog, font, messagebox, ttk

from . import VERSION
from .commands import describe, rescued, taken_back
from .desk import FITS_NOT, OFF, ON, PARTLY, Desk
from .last import remember, remembered
from .preview import VERBS, blocks, show, summary
from .problem import NoScreen, Problem, Stopped, place

OLD, NEW, WARN, SOFT = "#fdeceb", "#e7f5ea", "#fff3d1", "#63635e"
WELCOME = """Choose the folder of your vault, then the file with the plan.

Nothing in your notes changes until you press “Apply” and say yes."""


class Dialogs:
    """The small windows that ask something. The tests put something else here."""

    def folder(self, start):
        return filedialog.askdirectory(title="The folder of the vault", mustexist=True, initialdir=start or None)

    def file(self, start):
        return filedialog.askopenfilename(title="The file with the plan", filetypes=[("Plans", "*.json"), ("All files", "*")], initialdir=start or None)

    def yes(self, title, text):
        return messagebox.askyesno(title, text, default=messagebox.NO)

    def tell(self, title, text):
        messagebox.showinfo(title, text)


class Window:
    def __init__(self, root, settings, dialogs=None):
        self.root, self.settings, self.ask, self.desk, self.places = root, settings, dialogs or Dialogs(), Desk(), {}
        root.title(f"Safe-edit guard {VERSION}")
        root.report_callback_exception = lambda kind, error, trace: self.ask.tell("Something went wrong", f"{kind.__name__}: {error}")
        self._draw()
        with contextlib.suppress(Problem, OSError):
            self._use(remembered(settings))
        self._show()

    # How it looks

    def _draw(self):
        plain = font.nametofont("TkDefaultFont")
        high = plain.metrics("linespace")
        self.boxes = {tick: _box(self.root, tick, max(13, high * 4 // 5)) for tick in (ON, OFF, PARTLY, FITS_NOT)}
        ttk.Style(self.root).configure("Treeview", rowheight=high + 8)
        self.root.geometry(f"{high * 62}x{high * 40}")
        self.root.minsize(high * 36, high * 20)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        top, bottom = ttk.Frame(self.root, padding=(10, 10, 10, 4)), ttk.Frame(self.root, padding=10)
        top.grid(row=0, sticky="ew")
        bottom.grid(row=2, sticky="ew")
        top.columnconfigure(1, weight=1)
        self.vault, self.plan = ttk.Label(top), ttk.Label(top)
        self.buttons = {}
        for row, (name, text, label) in enumerate((("vault", "Vault…", self.vault), ("plan", "Plan…", self.plan))):
            self.buttons[name] = ttk.Button(top, text=text, command=getattr(self, "_" + name))
            self.buttons[name].grid(row=row, column=0, sticky="ew", pady=2)
            label.grid(row=row, column=1, sticky="w", padx=8)
        for name, text, side in (("undo", "Take the last set back…", "left"), ("history", "History", "left"), ("apply", "Apply what is ticked…", "right")):
            self.buttons[name] = ttk.Button(bottom, text=text, command=getattr(self, "_" + name))
            self.buttons[name].pack(side=side, padx=(0, 8) if side == "left" else 0)
        self.sum = ttk.Label(bottom)
        self.sum.pack(side="right", padx=12)

        middle = ttk.PanedWindow(self.root, orient="horizontal")
        middle.grid(row=1, sticky="nsew", padx=10)
        left, right = ttk.Frame(middle), ttk.Frame(middle)
        middle.add(left, weight=2)
        middle.add(right, weight=3)
        self.list = ttk.Treeview(left, show="tree", selectmode="browse")
        self.list.tag_configure("soft", foreground=SOFT)
        self.list.bind("<Button-1>", self._click)
        self.list.bind("<space>", self._space)
        self.list.bind("<<TreeviewSelect>>", self._selected)
        mono = font.Font(root=self.root, family="Consolas" if "Consolas" in font.families(self.root) else font.nametofont("TkFixedFont").actual("family"), size=plain.actual("size"))
        self.text = tkinter.Text(right, wrap="word", font=mono, state="disabled", relief="flat", padx=10, pady=8, width=20, height=5, cursor="arrow", tabs=mono.measure("    "))
        bold = font.Font(root=self.root, **{**plain.actual(), "weight": "bold"})
        for tag, look in {"head": {"font": bold, "spacing1": 14, "spacing3": 3}, "say": {"font": plain, "spacing3": 3}, "soft": {"font": plain, "foreground": SOFT, "spacing3": 3},
                          "warn": {"font": plain, "background": WARN, "spacing1": 2, "spacing3": 4}, "-": {"background": OLD}, "+": {"background": NEW}, " ": {},
                          "old": {"background": "#f5b5b0"}, "new": {"background": "#a4dab0"}}.items():
            self.text.tag_configure(tag, **look)
        for tag in "-+ ":
            self.text.tag_configure(tag, lmargin2=mono.measure("- "))
        for frame, thing in ((left, self.list), (right, self.text)):
            frame.columnconfigure(0, weight=1)
            frame.rowconfigure(0, weight=1)
            bar = ttk.Scrollbar(frame, command=thing.yview)
            thing.configure(yscrollcommand=bar.set)
            thing.grid(row=0, column=0, sticky="nsew")
            bar.grid(row=0, column=1, sticky="ns")

    def _show(self, *said):
        """Draws everything anew from what the desk knows. `said` stands on top."""
        desk, picked, closed = self.desk, self.list.selection(), {i for i in self.list.get_children() if not self.list.item(i, "open")}
        top = self.list.yview()[0]
        self.vault.configure(text=desk.guard.vault if desk.guard else "No vault chosen")
        self.plan.configure(text=show(desk.plan.title) if desk.plan else "No plan opened")
        self.list.delete(*self.list.get_children())
        for row in desk.rows():
            note = self.item((row.at[0], None))
            parent = "" if row.at[1] is None else note
            self.list.insert(parent, "end", self.item(row.at), text=f" {row.text}" + (f"  ({row.verb})" if row.verb else ""), image=self.boxes[row.tick],
                             open=note not in closed, tags=() if row.tick in (ON, PARTLY) else ("soft",))
        if picked and self.list.exists(picked[0]):
            self.list.selection_set(picked)
            self.list.focus(picked[0])
        self.list.yview_moveto(top)
        last, self.trouble = None, ""
        try:
            last = desk.last()
        except (Problem, OSError) as e:
            self.trouble = show(str(e))
        self._write(said, last)
        self.sum.configure(text=f"{summary(desk.work)}" if desk.work else "")
        for name, can in (("plan", desk.guard), ("history", desk.guard and not self.trouble), ("apply", desk.work), ("undo", last)):
            self.buttons[name].state(["!disabled" if can else "disabled"])

    def _write(self, said, last):
        desk, text = self.desk, self.text
        text.configure(state="normal")
        text.delete("1.0", "end")
        self.places = {}
        for line in said:
            text.insert("end", line + "\n", "say")
        if self.trouble:
            text.insert("end", self.trouble + "\n", "warn")
        elif desk.guard:
            if last and last.state == "unfinished":
                text.insert("end", "The last set was interrupted. Press “Take the last set back” first.\n", "warn")
            for line in rescued(desk.guard):
                text.insert("end", line + "\n", "warn")
        if not desk.plan:
            text.insert("end", "" if said else WELCOME, "say")
        else:
            self._write_plan()
        text.configure(state="disabled")

    def _write_plan(self):
        desk, text = self.desk, self.text
        source = " ".join(filter(None, [desk.plan.made_by, desk.plan.generated]))
        if source:
            text.insert("end", f"From: {show(source)}\n", "soft")
        for notice in desk.work.notices if desk.work else []:
            text.insert("end", show(notice) + "\n", "warn")
        for row in desk.rows():
            if row.tick == FITS_NOT and row.why:
                text.insert("end", show(f"Does not fit and is left out: {row.text if row.at[1] is None else f'{place(row.at)}  {row.text}'}: {row.why}") + "\n", "warn")
            elif row.tick == OFF and row.why:
                text.insert("end", f"{row.text if row.at[1] is None else f'{place(row.at)}  {row.text}'}: {row.why} Tick it if you want it once more.\n", "soft")
        if not desk.work:
            nothing = all(row.tick == OFF for row in desk.rows())
            text.insert("end", "Nothing is ticked, so there is nothing to apply." if nothing else show(desk.trouble), "say")
            return
        for step in desk.work.steps:
            self.places[step.number] = text.index("end - 1c")
            text.insert("end", f"{step.number}. {show(step.note)}  ({VERBS[step.action]})\n", "head")
            if step.why:
                text.insert("end", show(step.why) + "\n", "soft")
            for notice in step.notices:
                text.insert("end", show(notice) + "\n", "warn")
            for i, block in enumerate(blocks(step)):
                if isinstance(block, str):
                    text.insert("end", block + "\n", "soft")
                    continue
                if i:
                    text.insert("end", "…\n", "soft")
                for sign, _, _, parts in block:
                    text.insert("end", sign + " ", sign)
                    for words, marked in parts:
                        text.insert("end", words, (sign, {"-": "old", "+": "new"}[sign]) if marked else sign)
                    text.insert("end", "\n", sign)

    # The list

    def item(self, at):
        return f"{at[0]}.{at[1] or ''}"

    def _click(self, event):
        item = self.list.identify_row(event.y)
        if item and "image" in self.list.identify_element(event.x, event.y):
            self._tick(item)
            return "break"

    def _space(self, event):
        if self.list.focus():
            self._tick(self.list.focus())
        return "break"

    def _tick(self, item):
        note, change = item.split(".")
        self.list.selection_set(item)
        self.list.focus(item)
        self.desk.tick((int(note), int(change) if change else None))
        top = self.text.index("@0,0")
        self._show()
        self.text.yview(top)

    def _selected(self, event):
        for item in self.list.selection():
            if spot := self.places.get(int(item.split(".")[0])):
                self.text.yview(spot)

    # The buttons

    @contextlib.contextmanager
    def _telling(self, title):
        try:
            yield
        except (Problem, OSError) as e:
            self.ask.tell(title, _brief(e))

    @contextlib.contextmanager
    def _busy(self, text):
        """A large set takes some seconds, and the window cannot be used meanwhile."""
        self.sum.configure(text=text)
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            yield
        finally:
            self.root.configure(cursor="")

    def _use(self, vault):
        self.desk.open_vault(vault)
        remember(self.settings, self.desk.guard.vault)

    def _vault(self):
        vault = self.ask.folder(self.desk.guard.vault if self.desk.guard else "")
        if vault:
            with self._telling("This folder cannot be used"):
                self._use(vault)
            self._show()

    def _plan(self):
        file = self.ask.file("")
        if file:
            with self._telling("This plan cannot be used"):
                self.desk.open_plan(file)
            self._show()

    def _apply(self):
        work = self.desk.work
        out = [place(row.at) for row in self.desk.rows() if row.tick in (OFF, FITS_NOT)]
        if not self.ask.yes("Apply this set?", f"{summary(work)}.\n" + (f"Left out: {', '.join(out[:20])}{f' and {len(out) - 20} more' if len(out) > 20 else ''}.\n" if out else "") + "\nApply it now? You can take all of it back."):
            return
        said = []
        with self._telling("Not applied"):
            with self._busy("Applying…"):
                number = self.desk.apply()
            if number:
                said = [f"Applied as set {number}: {summary(work)}.", "“Take the last set back” undoes all of it."]
            else:
                self.ask.tell("Not applied", "A note has changed while you were reading. Nothing was applied. The plan is shown again as it would be now.")
        self._show(*said)

    def _undo(self):
        last = self.desk.last()
        if not self.ask.yes("Take this set back?", f"{describe(last)}\n\nTake this whole set back?"):
            return
        said = []
        with self._telling("Not taken back"):
            try:
                with self._busy("Taking it back…"):
                    back = self.desk.undo(last.id)
            except Stopped as e:
                if not e.lines[0].startswith("Not undone"):
                    raise
                if not self.ask.yes("Some notes cannot go back", _brief(e) + "\n\nLeave these as they are and take back the others?"):
                    return
                with self._busy("Taking it back…"):
                    back = self.desk.undo(last.id, leave_changed=True)
            said = [taken_back(back)]
        self._show(*said)

    def _history(self):
        self._show(*[describe(s) for s in self.desk.guard.history()] or ["No set was applied yet."])


def _brief(error, most=15):
    """A message that fits on the screen. The first lines say what happened, the last ones what can be done."""
    lines = str(error).split("\n")
    if len(lines) > most:
        lines[most - 2:-1] = [f"… and {len(lines) - most + 1} more"]
    return show("\n".join(lines))


def _box(root, tick, size):
    """A box with a tick, empty, half full, or with a cross. Drawn here, because not every font has the signs."""
    image = tkinter.PhotoImage(master=root, width=size, height=size)
    line, fill = {ON: ("#1f6f3a", "#1f6f3a"), PARTLY: ("#1f6f3a", "#ffffff"), OFF: ("#7a7a74", "#ffffff"), FITS_NOT: ("#b3261e", "#ffffff")}[tick]
    image.put(line, to=(0, 0, size, size))
    if fill != line:
        image.put(fill, to=(1, 1, size - 1, size - 1))
    wide = max(2, size // 7)

    def dot(x, y, color):
        image.put(color, to=(x, y, min(size - 1, x + wide), min(size - 1, y + wide)))

    if tick == ON:
        low = size * 3 // 10, size // 2
        for i in range(size // 4):
            dot(low[0] - size // 10 + i, low[1] + i, "#ffffff")
        for i in range(size // 2):
            dot(low[0] - size // 10 + size // 4 + i, low[1] + size // 4 - i, "#ffffff")
    elif tick == PARTLY:
        image.put(line, to=(size // 4, size // 2 - wide // 2, size - size // 4, size // 2 - wide // 2 + wide))
    elif tick == FITS_NOT:
        for i in range(size // 4, size - size // 4 - wide + 1):
            dot(i, i, line)
            dot(size - wide - i, i, line)
    return image


def run(settings):
    if os.name == "nt":  # sharp letters on screens with small dots
        import ctypes
        with contextlib.suppress(AttributeError, OSError):
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
    try:
        root = tkinter.Tk()
    except tkinter.TclError as e:
        raise NoScreen(str(e)) from None
    Window(root, settings)
    root.mainloop()
