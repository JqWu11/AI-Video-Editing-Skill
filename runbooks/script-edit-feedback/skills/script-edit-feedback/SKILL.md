---
name: script-edit-feedback
description: Edit a pasted short-form script and write review.json, a line-diff review in which every change names one principle and gives one sentence of why. Use for a Script feedback request in the personal workspace.
---

# Script edit feedback

Work in the personal workspace. Open `references/principles.md` in this skill first; every change must name exactly one principle from it.

## Inputs

`records/script-feedback/<id>/script.md` is the script, `request.json` is `{ id, title, depth, createdAt }`. `depth` is `line` (line edits: keep order and voice, no restructuring) or `restructure` (you may reorder beats and rewrite the hook). If the task carries a script in its words instead, write both files first (title is the first non-empty line, cut to 60 characters).

## Edit

1. Read the script as a viewer. Number its lines from 1, counting the lines of `script.md` split on `\n`, ignoring the empty piece after a final newline.
2. Decide the fewest, strongest changes: about eight at most, unless depth is `restructure`.
3. Each change replaces a run of lines (`oldStart` to `oldEnd`, both inclusive, 1-based) with new lines. An insertion replaces zero lines: set `oldEnd` to `oldStart - 1` and `before` to `[]`. A deletion has `after: []`.
4. Changes must not overlap and must be in order. Lines outside every change stay byte-identical: the review is checked against the script.
5. Name exactly one principle per change: `{ id, name, set }` copied from the principles file (`set` is `short-form` or `line-edit`). Pick the one that most explains the change. Never invent one.
6. `why` is one sentence, plain, about this line, not the principle's definition.

## Write review.json

Write `records/script-feedback/<id>/review.json.tmp`, then rename it to `review.json`, so the panel never reads a half-written file.

```json
{
  "version": 1,
  "id": "<id>",
  "summary": "One sentence on what the edit did overall.",
  "revised": "The whole edited script, with every change applied.",
  "changes": [
    {
      "n": 1,
      "oldStart": 1,
      "oldEnd": 2,
      "before": ["exact old line 1", "exact old line 2"],
      "after": ["new line"],
      "principle": { "id": "lead-with-payoff", "name": "Lead with the payoff", "set": "short-form" },
      "why": "Lines 1 and 2 are setup; the result first gives a reason to stay."
    }
  ]
}
```

`before` must equal the script's lines `oldStart` to `oldEnd` exactly. `n` counts from 1. `revised` must equal the script with all changes applied. Keep the file under 200 KiB.

## Finish

Check the file parses and `before` matches. Do not commit or change other files. End with one line naming the script, such as: Reviewed "Same clip, three edits": 4 changes.
