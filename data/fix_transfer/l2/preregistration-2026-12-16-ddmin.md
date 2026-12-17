# Line-level minimal fix, v2 (ddmin): predictions stated in advance

Written 2026-12-16, before v2 was run. Script: `scripts/fix_transfer/l2/minimal_fix_blind_v2.py`.
v1 (`minimal_fix_blind.py`) and its results (`minimal-fix-blind-results.*`) stay unchanged.

## Question

Same as v1: take the smallest set of A's changed lines that type-checks and makes A's blind test
pass, apply only those lines at A's parent, and run B's blind test. v2 asks whether the v1 answers
change when the search can drop groups of lines, not only one line at a time.

## The one change from v1

v1 search: greedy, drop one line at a time in diff order, repeat to a fixpoint.
v2 search: standard delta debugging, ddmin (Zeller and Hildebrandt 2002). Split the current set
into n parts (start n = 2). Try keeping each part alone; if one works, keep it and reset n = 2.
Otherwise try dropping each part (keep its complement); if one works, keep that and set
n = max(n - 1, 2). Otherwise double n (at most the set size). Stop when n equals the set size and
no single line can be dropped. Both v1 and v2 end in a 1-minimal set (no single line can be
removed); v2 can also remove groups that v1 cannot remove one line at a time.

Unchanged: the 5 pairs (P05, P21, P35, P18, P25), the blind tests and their `run.sh`, line units
(an omitted `+` is dropped, an omitted `-` keeps the original line), the keep-condition (tsgo
type-check with no new error over the parent baseline, AND A's blind bug test passes), the
validity checks, and the result rule. No test is changed. Only the line level is run (v1's
hunk-level arm is not part of this question).

## Predictions

| Pair | v1 line result | v2 prediction | Basis |
|---|---|---|---|
| P05 | B_passes | B fails | v1 post-hoc: the dialog.ts underline line alone passes A and fails B; v1 kept the title lines only as an interdependent group |
| P21 | B_fails | B fails | the needed `case` lines differ per function (A's label vs B's icon), as v1 showed |
| P35 | B_passes | B passes | same defect |
| P18 | B_fails | B fails | B's blind test also rejects a raw '>', which A's minimal set need not escape, as v1 showed |
| P25 | B_passes | B passes | same defect |

Note on independence: the P05, P21 and P18 predictions were made after seeing v1 and its post-hoc
readings. They are not independent of v1. P05 is the only predicted change.

## What each outcome would mean

| Outcome | Meaning |
|---|---|
| All as predicted | ddmin removes the interdependent P05 title lines that greedy could not. With the true minimal set, the co-fix P05 does not transfer, as hypothesised. The P21 and P18 v1 results were not artefacts of greedy search. |
| Same as v1 on all 5 (P05 still B passes) | ddmin's partitions did not isolate the P05 title-line group, or a different 1-minimal set was reached. The search method did not change any answer. Read the P05 minimal lines; the v1 post-hoc one-line check still stands but is not reproduced by a standard search. This null result is data. |
| P05 B fails, other 4 same as v1 | The search method matters only where lines are interdependent. Same as "all as predicted". |
| P21 B passes | The ddmin set for A happens to include B's icon `case`. Read the set: if it is larger than v1's, this reflects search order, not transfer. |
| P18 B passes | ddmin kept the '>' escape for A. Read the set; likely search order, not a defect-level change. |
| P35 or P25 B fails | The smaller ddmin set for A leaves out lines B needs: a partial duplicate, or A's blind test covers less than A's report. Read B's test. |
| v2 set smaller than v1 on some pair | Expected where v1 kept -/+ or comment pairs. A smaller set with the same B result is a robustness check passed. |
| cannot_evaluate | A validity check failed; no verdict for that pair. |

Caveats fixed in advance: n = 5 pairs, so no rate is estimated. ddmin's result depends on the diff
order and partition boundaries; it is 1-minimal, not globally smallest. The blind tests were
written by Claude sessions, not humans. Type-checking stands in for "compiles".
