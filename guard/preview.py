"""Shows a plan to the person who decides: as text, and as a page for the browser."""
import html
import os
import re
import unicodedata
from difflib import SequenceMatcher

from . import files
from .changes import opcodes
from .problem import place

AROUND = 3  # unchanged lines shown before and after a change
VERBS = {"edit": "changes", "rewrite": "changes", "create": "new", "delete": "deleted"}


def summary(work):
    actions = [VERBS[s.action] for s in work.steps]
    changes, new, deleted = (actions.count(v) for v in ("changes", "new", "deleted"))
    parts = [f"{changes} note{'s change' if changes > 1 else ' changes'}"] if changes else []
    parts += [f"{n} {'are' if n > 1 else 'is'} {word}" for n, word in ((new, "new"), (deleted, "deleted")) if n]
    return ", ".join(parts)


def numbered(step):
    """The changes of a note with their numbers. A single change needs none."""
    return [f"{step.number}.{n}  {show(what)}" for n, what in step.parts] if len(step.parts) > 1 else []


def left_out(plan):
    return f"Left out: {', '.join(place(at) for at in plan.left_out)}" if plan.left_out else ""


def as_text(work, whole=True):
    plan = work.plan
    out = [f"Plan: {show(plan.title)}", *[f"From: {show(' '.join(filter(None, [plan.made_by, plan.generated])))}"] * bool(plan.made_by or plan.generated),
           f"{summary(work)}.", *filter(None, [left_out(plan)]), *(f"! {show(n)}" for n in work.notices)]
    for s in work.steps:
        out += ["", f"{s.number}. {show(s.note)} ({VERBS[s.action]})", *[f"   {show(s.why)}"] * bool(s.why), *(f"   {n}" for n in numbered(s)), *(f"   ! {show(n)}" for n in s.notices)]
        for block in _blocks(s) if whole else []:
            if isinstance(block, str):
                out.append(f"   {block}")
                continue
            out.append(f"   … from line {block[0][1] or block[0][2]} on")
            out += [f"   {sign} {''.join(text for text, _ in parts)}".rstrip() for sign, _, _, parts in block]
    return "\n".join([*out, *["", f"Code of this preview: {work.code}"] * whole])


def as_page(work, vault):
    e = lambda text: html.escape(show(text)).replace("\n", "<br>")
    plan, out = work.plan, []
    for s in work.steps:
        rows = []
        for block in _blocks(s):
            if isinstance(block, str):
                rows.append(f'<tr class="gap"><td colspan="4">{e(block)}</td></tr>')
                continue
            if rows:
                rows.append('<tr class="gap"><td colspan="4">…</td></tr>')
            for sign, old, new, parts in block:
                text = "".join(f"<b>{html.escape(t)}</b>" if marked else html.escape(t) for t, marked in parts)
                rows.append(f'<tr class="{ {"-": "old", "+": "new", " ": "same"}[sign] }"><td>{old or ""}</td><td>{new or ""}</td><td>{sign}</td><td class="text">{text}</td></tr>')
        notices = "".join(f'<p class="notice">{e(n)}</p>' for n in s.notices)
        why = f"<p>{e(s.why)}</p>" if s.why else ""
        why += "".join(f'<p class="soft">{e(n)}</p>' for n in numbered(s))
        out.append(f'<details open><summary><span>{s.number}. {e(s.note)}</span> <em class="{VERBS[s.action]}">{VERBS[s.action]}</em></summary>'
                   f'{why}{notices}<div class="lines"><table>{"".join(rows)}</table></div></details>')
    source = " ".join(filter(None, [plan.made_by, plan.generated]))
    return PAGE.format(title=e(plan.title), source=f"<p>From: {e(source)}</p>" if source else "", summary=e(". ".join(filter(None, [summary(work), left_out(plan)]))), vault=e(vault), code=work.code,
                       notices="".join(f'<p class="notice">{e(n)}</p>' for n in work.notices), notes="\n".join(out))


def save_page(guard, work):
    """Puts the page next to the copies for undo, never into the vault. Only the newest one stays."""
    folder = os.path.join(guard.keep, "previews")
    os.makedirs(folder, exist_ok=True)
    for name in os.listdir(folder):
        if re.fullmatch(r"preview [0-9A-F]{4}-[0-9A-F]{4}\.html", name):
            os.remove(os.path.join(folder, name))
    path = os.path.join(folder, f"preview {work.code}.html")
    files.keep_whole(path, as_page(work, guard.vault).encode("utf-8"))
    return path


def show(text):
    """Text with the signs made visible that would hide or turn around something."""
    return "".join(f"[U+{ord(c):04X}]" if unicodedata.category(c) in ("Cf", "Cc", "Co", "Zl", "Zp") and c not in "\n\t\u200d" else c for c in text)


def _line(text):
    end = len(text.rstrip(" \t"))
    return show(text[:end].replace("\t", "⇥\t") + text[end:].replace(" ", "·").replace("\t", "⇥"))


def _lines(data):
    lines = (data or b"").decode("utf-8", "replace").replace("\r\n", "\n").split("\n")
    return lines[:-1] if lines[-1] == "" else lines


def _blocks(step):
    """Groups of rows (sign, old line number, new line number, parts), or a sentence where no lines can be shown."""
    old, new = _lines(step.before), _lines(step.after)
    rows = []
    for kind, a, b, c, d in opcodes(old, new):
        if kind == "equal":
            rows += [(" ", a + k + 1, c + k + 1, [(show(old[a + k]), False)]) for k in range(b - a)]
            continue
        pairs = [_words(_line(x), _line(y)) for x, y in zip(old[a:b], new[c:d])]
        rows += [("-", a + k + 1, None, pairs[k][0] if k < len(pairs) else [(_line(old[a + k]), False)]) for k in range(b - a)]
        rows += [("+", None, c + k + 1, pairs[k][1] if k < len(pairs) else [(_line(new[c + k]), False)]) for k in range(d - c)]
    near = {j for i, row in enumerate(rows) if row[0] != " " for j in range(i - AROUND, i + AROUND + 1)}
    if not near:
        return ["The note is empty." if not (step.before and step.after) else "Only line ends change, no text."]
    blocks = []
    for i, row in enumerate(rows):
        if i in near:
            if not i or i - 1 not in near:
                blocks.append([])
            blocks[-1].append(row)
    return blocks


def _words(old, new):
    """The two lines cut into parts, with those marked that differ. Lines that have little in common stay whole."""
    a, b = (re.findall(r"\w+|\s+|[^\w\s]", line) for line in (old, new))
    match = SequenceMatcher(None, a, b, autojunk=False) if len(a) + len(b) < 2000 else None
    if match is None or match.ratio() < 0.5:
        return [(old, False)], [(new, False)]
    left, right = [], []
    for kind, i, j, k, m in match.get_opcodes():
        for parts, words in ((left, a[i:j]), (right, b[k:m])):
            if words:
                parts.append(("".join(words), kind != "equal"))
    return left, right


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title>
<style>
:root {{ color-scheme: light dark; --back: #f7f7f5; --card: #fff; --text: #1d1d1b; --soft: #63635e; --line: #dcdcd6;
  --old: #fdeceb; --oldb: #f5b5b0; --new: #e7f5ea; --newb: #a4dab0; --warn: #fff3d1; --warnt: #5c4300; }}
@media (prefers-color-scheme: dark) {{ :root {{ --back: #191918; --card: #232322; --text: #ececea; --soft: #a5a59e; --line: #3b3b38;
  --old: #3c2221; --oldb: #7c3430; --new: #1d3324; --newb: #2c6a3d; --warn: #41350f; --warnt: #f6dd97; }} }}
body {{ margin: 0 auto; max-width: 62rem; padding: 1.5rem 1rem 4rem; background: var(--back); color: var(--text); font: 16px/1.5 system-ui, "Segoe UI", sans-serif; }}
h1 {{ font-size: 1.5rem; margin: 0 0 .25rem; overflow-wrap: anywhere; }}
p {{ margin: .4rem 0; overflow-wrap: anywhere; }}
.soft {{ color: var(--soft); }}
.notice {{ background: var(--warn); color: var(--warnt); padding: .4rem .7rem; border-radius: .4rem; }}
details {{ background: var(--card); border: 1px solid var(--line); border-radius: .6rem; margin: 1rem 0; padding: .6rem .8rem; }}
summary {{ cursor: pointer; font-weight: 600; overflow-wrap: anywhere; }}
summary em {{ font: 500 .8rem system-ui, sans-serif; border: 1px solid var(--line); border-radius: 1rem; padding: .1rem .55rem; margin-left: .3rem; }}
em.new {{ background: var(--new); }} em.deleted {{ background: var(--old); }}
.lines {{ overflow-x: auto; margin-top: .5rem; }}
table {{ border-collapse: collapse; width: 100%; font: 14px/1.45 Consolas, ui-monospace, Menlo, monospace; }}
td {{ padding: .05rem .45rem; vertical-align: top; color: var(--soft); text-align: right; user-select: none; }}
td.text {{ width: 100%; color: var(--text); text-align: left; white-space: pre-wrap; overflow-wrap: anywhere; user-select: text; tab-size: 2; }}
tr.old {{ background: var(--old); }} tr.new {{ background: var(--new); }}
tr.old b {{ background: var(--oldb); font-weight: inherit; }} tr.new b {{ background: var(--newb); font-weight: inherit; }}
tr.gap td {{ text-align: center; }}
code {{ font: 600 1.05rem Consolas, ui-monospace, monospace; }}
</style></head><body>
<h1>{title}</h1>
<p>{summary}. Nothing has been changed yet.</p>
{source}
<p class="soft">Vault: {vault}</p>
{notices}
{notes}
<p>To apply all of this, go back to the window of the safe-edit guard and type <code>yes</code>.</p>
<p class="soft">If the guard is used with commands, the code of this preview is <code>{code}</code>. Give it to nobody but the program that should apply exactly this.</p>
</body></html>
"""
