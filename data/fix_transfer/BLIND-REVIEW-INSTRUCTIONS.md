# Blind fix-transfer review: instructions

You are reviewing 49 issue pairs from microsoft/vscode. For each pair, issue A has a
merged fix. Decide whether that fix, applied as-is, would make issue B's reported problem go
away. Some pairs are true duplicates and some are not; you are not told which, or how many.

## Work only in this folder
This folder holds everything you need:
- `review-fix-transfer-blind.jsonl` (the sheet; one row per pair)
- `review-fix-transfer-blind.md` (the same content, easier to read)
- this file

## Do not
- read, list, or search any file outside this folder
- look for an answer key (it exists elsewhere; do not search for it)
- open GitHub or any web page, or search for these issue titles (issue pages show
  duplicate links)
- edit the sheet

If you see answer information by accident, stop and say so in your report.

## What to record
Write one row per pair to `fix-transfer-blind-verdicts.jsonl` in this folder (create it), in the sheet's
order, with exactly these fields:

| Field | Values |
|---|---|
| `pair_id` | P01 ... |
| `check_same_bug` | yes / no / unclear: A and B describe the same defect |
| `check_fix_addresses_a` | yes / no / unclear: the fix plausibly explains A's bug |
| `check_fix_addresses_b` | yes / partial / no / unclear: B's symptom traces to the changed lines |
| `check_testable` | yes / hard / no: unit-testable code, small reproducible input |
| `check_timing` | ok / warning / unclear: warning only if B's text reports a version that the texts show already has the fix (no dates are given) |
| `verdict` | transfers / partial / does_not_transfer / unclear |
| `notes` | one-line reason |
| `reviewer` | `claude-model-blind` |

Judge each pair on its own text and diff. Use `unclear` when the text is too thin; do not guess
to balance the counts. When done, report the verdict counts only.
