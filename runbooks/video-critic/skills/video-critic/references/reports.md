# Save and verify the report

## Where it goes

Save every critique as a new local Markdown file in `~/Videos/critiques/`, named `YYYY-MM-DD-HHMM-<video>-<mode>.md` in local time. `<video>` is a short lowercase slug of the title, file name or shortcode. Create the folder if it is missing. Never overwrite a report: if the name is taken, add `-2`, `-3`. A RECHECK looks for its baseline here first, by video slug, before asking for it.

## Header

Start with these lines, so a later RECHECK can match the version without re-reading the media:

```
# <Video title> · <MODE> critique
Date: 2026-12-26 04:40
Mode: DEEP
Rubric: v1
Input: <file path, verified URL or Rea-video folder>; sha256 <first 12 hex> when it is a file
Duration: 00:42
Audience and goal: <as given, or labeled inferred>
Checked: <picture, original mix, transcript, frames, timeline>; not checked: <what and why>
```

With two or more inputs, give each its own `Input (A):` and `Duration (A):` line, with a short label in the parentheses.

## Scores

One table, the seven bricks in rubric order, one row each:

```
| Brick | Score | Best evidence |
| --- | --- | --- |
| Topic | 7/10 | 00:01–00:04 names the problem in the first line |
| Angle | 6/10 | 00:04 distinguishes this approach |
| Hook | 8/10 | 00:01 shows the result |
| Story structure | 5/10 | 00:20 repeats the setup |
| Visual format | 7/10 | 00:30 keeps the demonstration readable |
| Key visuals | 6/10 | 00:35 shows the comparison |
| Audio | N/A | Original mix not heard: only the transcript was available for audio |

Overall: N/A /100 (6 of 7 bricks scorable)
```

Write a score as `N/10`, or `N/A` followed by the missing evidence. With any N/A, write `Overall: N/A /100 (n of 7 bricks scorable)`. For COMPARE and BENCHMARK, use the same label for each input’s `Duration (A):`, `Score (A)`, `Best evidence (A)` and `Overall (A):`. Use each label once per field. Give a missing-evidence reason in the N/A cell or that input’s evidence column, not a neighboring clip’s column. Keep fractional seconds when they matter, for example `00:03.120`.

Give each numeric score its own evidence, not a blank or `N/A`. In a RECHECK status table, include only the changed bricks if appropriate. Label times by input, for example `Before (A)` and `After (B)`, matching the duration labels. A stamp from the shorter clip must fit that clip even outside the scores table. Escape a literal pipe as `\|` so evidence stays in its own column. The checker can catch a missing cell, not decide whether the evidence supports a judgment.

## What each mode adds

- **QUICK:** the header, the scores, up to five ranked edits (edit, timestamp, impact, effort, why) and a short coverage and keep note.
- **DEEP:** the header and scores, then per brick the observations with timestamps, the five checks and three or more usable improvements; a script beat map (`time | line | beat | note`); the cross-brick pass; one ranked edit plan; risks; strengths to protect; and evidence gaps.
- **COMPARE, BENCHMARK, RECHECK:** the header for every input, then the matrix or status table from [comparisons](comparisons.md). A RECHECK names its baseline report's path and date.

## Verification readback

After saving, run `python3 -B scripts/check_report.py REPORT.md` from the skill folder. It checks that the seven bricks appear once each in order, each score is a whole number from 0 to 10 or N/A with a reason, every overall follows the rubric's formula and coverage rule, and timestamps in labeled columns respect that clip’s duration. Unlabeled prose uses the longest duration. Fix the file and run it again until it prints `ok`. Then read the saved file once from top to bottom, checking every quote against the transcript. Return the top findings, the report path and that the check passed.
