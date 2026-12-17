# Line-level minimal fix on blind tests: predictions stated in advance

Written 2026-12-16, before any line-level or blind hunk-level reduction was run.
Script: `scripts/fix_transfer/l2/minimal_fix_blind.py`. Discussed with Prof. Zhai.

## Question

Take the smallest set of changed lines in A's fix that still makes A's blind test pass and keeps
the code type-checking. Apply only those lines to A's parent commit. Does B's blind test pass?

## Method (fixed before running)

- Tests: the blind L2 tests (`~/vscode-l2/blind-tasks/`, mapped through the key in
  `~/Documents/vscode-dupe-key/`), each run with its own `run.sh bug` / `run.sh control`.
  A is reduced in A's task checkout; B is run in B's task checkout. Both are at A's parent commit.
- Units: test files in the fix are left out (same exclude rule as `minimal_fix.py`).
  - line level: every changed line is a unit. Leaving out a `+` line drops it. Leaving out a `-`
    line keeps the original line.
  - hunk level: every hunk is a unit (the Dec 3 granularity).
- Keep-condition while reducing: the candidate type-checks (tsgo, no error that is not already
  present at the parent with the blind tests installed) AND A's blind bug test passes.
- Reduction: the same greedy, repeated-to-fixpoint 1-minimal search as `minimal_fix.py` (drop one
  unit at a time in diff order; repeat passes until nothing can be dropped). 1-minimal means no
  single unit can be removed; it is not guaranteed to be the globally smallest set.
- Validity checks: A's bug test fails and control passes at the parent; the full non-test fix
  passes A's bug and control; A's control passes on the minimal set; B's control passes on the
  minimal set. Otherwise `cannot_evaluate`.
- Pairs: P05, P21, P35, P18, P25. P41 skipped: A's own fix does not fix A's blind test.
- Arms: line level on blind tests (the requested experiment) and hunk level on blind tests (added
  so that line vs hunk differs in one variable only). The Dec 3 hunk-level results used non-blind
  tests; they are shown beside these but are not a paired comparison.

## Predictions (line level; the same predictions apply to hunk level on blind tests)

| Pair | Group | Prediction | Basis |
|---|---|---|---|
| P05 | non-dup (co-fix) | B fails | co-fix: one PR fixed two separate defects |
| P21 | non-dup (co-fix) | B passes | one underlying bug, per Prof. Zhai |
| P35 | duplicate | B passes | same defect |
| P18 | non-dup label, human-checked dup | B passes | same defect |
| P25 | duplicate | B passes | same defect |

Note: on Dec 3 (hunk level, non-blind tests) P21's B failed. The P21 prediction here therefore
disagrees with the earlier result.

## What each outcome would mean

| Outcome | Meaning |
|---|---|
| All as predicted | Line-level minimal transfer separates same-defect pairs from co-fixes, and supports Prof. Zhai's reading of P21 as one bug. |
| P21 B fails at line level | The lines A needs do not fix B. Either P21 is two bugs fixed in one PR (the Dec 3 reading), or A's blind test is narrower than A's report. Read the minimal lines before choosing. |
| P05 B passes | The lines A needs also fix B: shared root cause, or B's blind test is weak. Read B's test. |
| A duplicate (P35, P18, P25) B fails | The fix did more than A's defect needs, and B depends on the extra part: a partial duplicate, or A's blind test covers less than A's report. |
| Line and hunk level give the same B result on every pair | Finer granularity changes nothing here; the hunk-level conclusion stands. This null result is data. |
| Line and hunk level differ on a pair | Some hunk mixed A-needed and B-needed lines; report which lines. |
| cannot_evaluate | A validity check failed (e.g. no type-checking subset, control fails); no transfer verdict for that pair. |

Caveats fixed in advance: n = 5 pairs, so no rate is estimated. The blind tests were written by
Claude sessions, not humans. The minimal set depends on the reduction order and on how much A's
blind test covers. Type-checking stands in for "compiles"; transpile alone does not type-check.
