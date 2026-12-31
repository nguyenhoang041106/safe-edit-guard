# The plan file

A plan is a UTF-8 text file with JSON in it. It lists every change to every note. A program or a chat writes it,
the safe-edit guard shows it, and a person approves it. Nothing in a plan can approve itself.

```json
{
  "format": "edit-plan",
  "version": 1,
  "title": "Record the second pump test",
  "made_by": "A made-up chat",
  "generated": "2026-12-31",
  "notes": [
    {
      "note": "wiki/projects/Pump.md",
      "action": "edit",
      "fingerprint": "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "why": "The second test gave other numbers.",
      "changes": [
        { "property": "status", "set": "testing" },
        { "find": "needs 1.2 A", "replace": "needs 1.4 A" },
        { "at_end": "- Tested again" }
      ]
    }
  ]
}
```

`examples/plan.json` is a whole plan that fits `examples/Made-up vault`.

## The plan

| Field | | What it holds |
|---|---|---|
| `format` | needed | `"edit-plan"` |
| `version` | needed | `1` |
| `title` | needed | What the set is for, in one line |
| `notes` | needed | One entry for each note. The same note cannot come twice |
| `made_by` | | The program or chat that wrote the plan |
| `generated` | | The day, as `YYYY-MM-DD` |

## An entry for a note

| Field | What it holds |
|---|---|
| `note` | Its place in the vault, with `/`, for example `wiki/projects/Pump.md`. It ends with `.md`, `.canvas` or `.base` |
| `action` | `edit`, `create`, `rewrite` or `delete` |
| `why` | The reason in one or two sentences. Not needed, but the person sees it next to the change |
| `fingerprint` | Which version of the note the plan was made for, see below |
| `changes` | For `edit`: the list of changes |
| `text` | For `create` and `rewrite`: the whole new text |
| `base` | For `rewrite`: the whole text the new one was made from. With it, the plan can be joined with what a person wrote in the note since |

| Action | What it does | Fingerprint |
|---|---|---|
| `edit` | Changes some places in a note. Everything else stays byte for byte | Should be there. Without it the preview shows a warning |
| `create` | Makes a new note, and the folders it needs. Refused if there is a note with that name, also with other capital letters | None |
| `rewrite` | Replaces the whole text. Lines that stay the same keep their line endings | Needed |
| `delete` | Deletes the note. Undo brings it back | Needed |

There is no action for moving or renaming. Obsidian does that better, because it also changes the links.

## The changes of `edit`

| Change | What it does |
|---|---|
| `{ "find": "…", "replace": "…" }` | Replaces a passage, which can go over several lines. It has to be in the note exactly once. An empty `replace` removes it |
| `{ "after": "…", "add": "…" }` | Adds lines after the line that says exactly this. The line has to be there exactly once |
| `{ "before": "…", "add": "…" }` | The same, before that line |
| `{ "at_end": "…" }` | Adds lines at the end of the note |
| `{ "property": "…", "set": … }` | Sets one property at the top of the note to a text, a number, `true` or `false`. Makes the property, or the whole block, if it is missing |

- Every change is looked up in the note as it was, not in the result of another change. Two changes that touch
  the same place are refused.
- Quotes that a property needs are added by the guard. Give the plain value.
- For properties that are lists, or to remove a property, use `find` and `replace`.
- Line endings: write `\n`. The guard uses the line endings that the note has.

## The fingerprint

`sha256:` and the SHA-256 of the file as it is on the disk, in 64 hexadecimal digits. Take it at the moment the
note is read, not later. It tells the guard whether the note has changed since, see below.

In Python: `"sha256:" + hashlib.sha256(open(path, "rb").read()).hexdigest()`.
With the guard: `python safe_edit_guard.py fingerprint FILE`.

## When a note changed since the plan was made

| Entry | What happens |
|---|---|
| `edit` | Each change is looked up in the note as it is now. Those that find their place exactly once still fit |
| `rewrite` with `base` | The plan and what was written since are joined line by line. Lines that both changed do not fit |
| `rewrite` without `base`, `delete` | Does not fit. The chat has to read the note again and make a new plan |

Where it fits, the preview shows how both look together and says so. It needs a yes like every other preview.

## What does not fit, and what is refused

An entry or a single change **does not fit** if its passage is not there or is there twice, if the note is missing, or if the note
changed in the same place. The guard names each one with its number, for example `2` for the second note or `2.1` for its first change. The
person can leave these out, or any others, and gets a new preview of the rest. As long as nothing is left out, nothing is applied.

The whole plan **is refused**, with all reasons at once, if it is not built as described here: a name outside the vault or in a hidden
folder such as `.obsidian`, a new name that Windows cannot hold, a field written twice, control characters, an unknown action or
change. Fields the guard does not know are ignored, and the preview says so.

## Without writing JSON by hand

A chat that edits copies of notes in its own workspace can let the guard write the plan:

```
python safe_edit_guard.py make COPIES EDITED plan.json --title "Record the second pump test" --by "Chat about the pump"
```

`COPIES` holds the notes as they were read, `EDITED` the same notes after editing, both with the folders of the vault.
Fingerprints and `base` are added, new files become `create`, changed ones `rewrite`. A note that is missing in `EDITED` is
only deleted if it is named: `--delete "inbox/old idea.md"`.

## For programs that suggest fixes

A program such as the fact freshness engine can write one plan for all its suggestions, with one `edit` entry per
note, `find` and `replace` for each fix, the source of the new fact in `why`, and the fingerprint from the moment
it read the note. The person can then leave out single suggestions and apply the others.
