# Blind L2 test writing

Written 2026-12-16, before any blind test was written.

Re-runs L2 on the 8 evaluable pairs (P41, P25, P35, P18, P05, P21, P40, P29) with test
writers who do not know the group, the partner issue, the fix, or that a pair exists.

- `make_blind_tasks.py` builds `~/vscode-l2/blind-tasks/T01..T16` (one issue each, shuffled
  with OS randomness, no seed) and writes the only mapping to
  `~/Documents/vscode-dupe-key/blind-l2-task-key.jsonl`. Already run; it refuses to re-run.
- `BLIND-TEST-INSTRUCTIONS.md` is copied into each task folder.
- `evaluate_blind_tasks.py` runs after all tasks are finished: re-checks each test at the task
  commit, applies A's fix, records the outcome and compares it with `l2-results.jsonl`.

## How to run a task

Start each session **with the task folder as its working directory**
(`cd ~/vscode-l2/blind-tasks/T07 && claude`), never from this repo: the repo's CLAUDE.md,
memory and data would unblind it. Use a new session per task, and do not resume one task's
session for another. Prompt: "Read BLIND-TEST-INSTRUCTIONS.md and do the task."

## What each outcome would mean (stated in advance)

| Outcome | Meaning |
|---|---|
| Blind results match the original L2 on every pair both evaluate | The original L2 results were not produced by the writer knowing the group or the fix. |
| Co-fix non-duplicates (P05, P21) now do not transfer | The original "transfers" partly reflected B tests aimed at what the fix changed. L2 with non-blind tests overstates transfer. |
| P18 still transfers | Further support that P18 is an unlabelled duplicate. |
| A duplicate (P41, P25, P35) does not transfer | B's report, read on its own, covers behaviour A's fix does not touch: a partial duplicate, or the blind reading of B differs from the one that made it a duplicate. Check the A check before concluding. |
| A negative control (P40, P29) now transfers | The blind B test is weaker or tests something else; read the test before trusting any blind "transfers". |
| Many cannot_evaluate | Writing a fail-before test is much harder without the fix as a hint; the original evaluable rate was helped by that knowledge. |
| A check fails (A's own fix does not fix A's blind test) | That blind test measures something other than what the fix addressed; the pair's B result is weaker evidence. |

Caveats fixed in advance: n = 8 pairs, so no rate is estimated with useful precision. The
two tasks of a pair share a commit, so they are linkable by anyone who sees both folders.
The writers are Claude sessions, not humans. They are blind to the pairing, but not to the
fact that this is a VS Code test-writing exercise.
