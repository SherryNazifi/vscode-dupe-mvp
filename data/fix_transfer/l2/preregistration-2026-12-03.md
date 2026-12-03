# L2 follow-up experiments: outcomes stated in advance

Written 2026-12-03 ~11:52 local, before any negative-control or minimal-fix test was run.

## Experiment 1: negative controls (non-duplicates the blind review called "does_not_transfer")

Pairs: P33 and P42 (builds started 11:52). Same rule as before: B's test must fail on A's parent,
with a passing control; otherwise the pair is `cannot_evaluate`.

| Outcome | What it would mean |
|---|---|
| B still fails after A's fix (does_not_transfer) | L2 can produce a negative result; it agrees with the blind reviewer, and the earlier 6/6 "transfers" were not an artifact of the method always passing. |
| B passes after A's fix (transfers) | Either the reviewer missed a co-fix / unlabelled duplicate, or the B test is too weak (passes for an unrelated reason). Would need a manual look at why before trusting any L2 "transfers". |
| cannot_evaluate (B's test cannot be made to fail before the fix) | B's report is not a defect a unit test can express at that commit (e.g. a feature request, or needs a live agent host). Says nothing about transfer; shows a limit of L2 for this kind of pair. |

## Experiment 2: minimal-fix test on P41, P25, P35, P18, P05, P21

Method: split A's fix into hunks (test files left out). Starting from all hunks, drop one hunk at
a time (in diff order) and keep it dropped if A's test still passes: a 1-minimal hunk set (no single
hunk can be removed). Apply only that set to A's parent and run B's test (same B test as before).
A's test = a test of A's reported behaviour that fails on A's parent. Where the fix's own test only
exercises a helper the fix adds (so it fails before only because the helper is missing), a
behaviour test for A is written instead and this is recorded.

Prediction: duplicates (P41, P25, P35) - B passes with the minimal fix. Co-fixes (P05, P21) - B fails.
P18 (likely unlabelled duplicate) - B passes.

| Outcome | What it would mean |
|---|---|
| As predicted | The minimal fix separates "same defect" from "same PR fixed two defects": a stricter transfer test than whole-PR transfer. |
| A co-fix still passes with the minimal fix | The code A needs also fixes B: the two reports share a root cause after all (closer to a duplicate than the review said), or B's test is too weak. |
| A duplicate fails with the minimal fix | B needs code A does not: the PR did more than A's defect, so the pair is a partial duplicate; or A's test is narrower than A's report (minimal set too small). Check which before concluding. |
| cannot_evaluate | No A test that fails before the fix, or hunks cannot be applied separately. |

Caveats fixed in advance: n = 6 (+2 controls); no rates are estimated; A's tests and B's tests are
written by the same model that knows the group labels for these 6 pairs (not blind).
