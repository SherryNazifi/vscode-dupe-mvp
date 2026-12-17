# Fix transfer

**Question:** when issue A's fix is applied, does issue B's problem go away too? If two issues
are true duplicates, one fix should cover both. If they are look-alikes, it should not. Fix
transfer is therefore a behavioural check on duplicate labels that does not rely on the text of
the issues.

**Main takeaway so far:** fix transfer separates duplicates from hard non-duplicates, both when
judged by reading (blind review) and when tested by running code (L2 tests). The non-duplicates
that do transfer are mostly unlabelled duplicates or PRs that fixed two bugs at once (co-fixes).
At the minimal-fix level, co-fixes stop transferring and duplicates keep transferring (5 pairs).

**Who judged what.** Unless marked "human", every verdict and test here was produced by Claude
(`reviewer` / `evaluator` = `claude-model` or `claude-blind`), not by a human. Sample sizes are
small (2–49 pairs), so every rate is shown with n and a Wilson 95% interval, and most
single-pair results should be read as cases, not rates.

Scripts: `scripts/fix_transfer/`. Data and result files: `data/fix_transfer/`.

## 1. Feasibility: how many canonicals have a fix?

`fetch_canonical_fixes.py` → `canonical-fixes-summary.md`

- Canonicals with a findable fix (PR or commit): **66/264 = 25.0% (20.2–30.6%)**.
- Pairs whose canonical has a fix: 108/386 = 28.0% (23.7–32.7%).
- So fix transfer can only ever check about a quarter of labelled pairs.

A 25-pair sample was reviewed by Claude (`review-fix-transfer.md`): 20/25 = 80% (61–91%) usable
(fix addresses both issues and a test is possible in principle).

## 2. Blind review (reading only)

`select_hard_negatives.py`, `make_review_fix_transfer_blind.py`, `score_blind_review.py` →
`blind-review-results.md`

24 labelled duplicates and 25 hard non-duplicates (similar text, not labelled), shuffled. A fresh
Claude session, blind to the labels, read both issues and A's fix and answered "would this fix
make B's problem go away?".

| Group | transfers / evaluable | interval |
|---|---|---|
| duplicate | 17/21 = 81% | 60–92% |
| non-duplicate | 4/24 = 17% | 7–36% |

Fisher's exact p < 0.0001. Restricted to the similarity range both groups share (0.55–0.77):
10/13 vs 2/16, p = 0.0007, so the gap is not explained by text similarity alone.

The 4 non-duplicates that "transfer" (P05, P18, P20, P21) were all unverified. A human checked P18
and P20 and judged both real duplicates (added to `label_corrections.jsonl`, commit 93c2c18).
Corrected non-duplicate transfer rate: 2/22 = 9% (3–28%). P05 and P21 are co-fixes (one PR fixed
two issues).

**Judge baseline** (`judge-baseline-results.md`, 98 `gpt-5.4-mini` calls): does giving the
production judge the fix diff help? Same-bug gate 0.90, raw: text only 32/46 = 70% (55–81%) correct vs
text + diff 35/46 = 76% (62–86%), paired McNemar p = 0.51 (3 vs 6 discordant). **No significant difference.** The corrected all-49 comparison
(32 vs 40, p = 0.039) is driven by P18 flipping label and is not treated as a finding.

## 3. L2: executable tests

`scripts/fix_transfer/l2/` → `l2/l2-results.md`. Predictions: `l2/preregistration-2026-12-03.md`.

For each pair, a unit test reproduces issue B. The test must **fail** at the commit before A's
fix and its control test must pass. Then A's fix is applied: if B's test passes, the fix transfers.
Pairs where no such test can be written are `cannot_evaluate`.

| Selection | Group | transfers / evaluable | interval |
|---|---|---|---|
| first 6 (chosen as easy to test) | duplicate (P41, P25, P35) | 3/3 | 44–100% |
| first 6 | non-duplicate (P18, P05, P21) | 3/3 | 44–100% |
| negative controls | non-duplicate (P40, P29) | 0/2 | 0–66% |

4 of 6 negative controls were `cannot_evaluate` (P33, P42, P39, P16: the B state could not be
reproduced in a unit test). L2 agrees with the blind reading on 8/8 evaluable pairs.

### Blind L2

`l2/blind/` → `l2/blind-l2-results.md`. The original tests were written by a session that knew
the group. To rule that out, 16 fresh Claude sessions each wrote one fail-before test for one
issue, without knowing the pair, the partner or the group. All 16 reproduced their issue.

- Blind result = original L2 result on **8/8 pairs (68–100%)**; 0 discordant pairs, exact McNemar
  p = 1.00. Knowing the group did not produce the original results.
- A check (A's own fix fixes A's blind test): 7/8. P41 fails it: A's blind test targets a
  different behaviour than A's fix, so P41 is excluded from the minimal-fix runs.
- The task key mapping blind tasks to pairs is kept outside the repo
  (`~/Documents/vscode-dupe-key/`) so the task files stay blind.

## 4. Minimal fix: do co-fixes still transfer?

A PR that fixes two bugs will "transfer" even if the bugs are different. To separate those cases,
A's fix is reduced to the smallest part A's own test needs. Then B's test runs with only that part.

- **1-minimal set:** a set of changed lines (or hunks) from which no single unit can be removed
  without A's test failing or the code failing to type-check (tsgo). It is not guaranteed to be
  the smallest possible set.
- Test files in the fix are always left out.

Three runs, each changing one thing:

| Run | Script | Tests | Unit | Search |
|---|---|---|---|---|
| Dec 3 | `minimal_fix.py` | original (non-blind) | hunk | greedy, one unit at a time |
| v1 | `minimal_fix_blind.py` | blind | line and hunk | greedy, one unit at a time |
| v2 | `minimal_fix_blind_v2.py` | blind | line | ddmin (delta debugging, Zeller): drops halves, quarters, … before single lines |

Results: does B's blind test pass with A's minimal set? (lines kept / changed non-test lines)

| Pair | Group | v1 line | v1 hunk | v2 line (ddmin) | v2 predicted |
|---|---|---|---|---|---|
| P05 | non-dup, co-fix | passes (5/10) | passes | **fails (1/10)** | fails |
| P21 | non-dup, co-fix | fails (4/15) | fails | fails (4/15) | fails |
| P35 | duplicate | passes (10/23) | passes | passes (1/23) | passes |
| P18 | non-dup label, human-checked dup | fails (12/19) | passes | fails (6/19) | fails |
| P25 | duplicate | passes (13/26) | passes | passes (13/26) | passes |

- v1 line level matched its predictions on 2/5 (12–77%). v2 matched on 5/5 (57–100%).
  But the v2 predictions for P21 and P18 were made after seeing v1, so only P05 was a real test.
- **P05:** v1's greedy search kept four interdependent lines, because removing any one alone
  breaks type-checking. ddmin removes them as a group. The remaining line (`dialog.ts` underline)
  fixes A and not B. So v1's "B passes" was caused by the search method.
- **P21:** one missing enum member is the shared root cause, but A (filter label) and B (picker
  icon) each need their own `case` line. Same root cause, separate symptom sites.
- **P35:** one removed line (`untitledTextModel?.revert();`) fixes both A and B.
- **P18:** A's minimal set escapes `<` only. B's blind test also rejects a raw `>`, which is
  stricter than XML requires, so B fails. Whether that check is fair is an open question.

Reading: at the minimal level, the two co-fixes do not transfer and the two clean duplicates do.
n = 5, so these are cases, not a rate.

Files: `l2/preregistration-2026-12-16-line-minimal.md`, `l2/preregistration-2026-12-16-ddmin.md`,
`l2/minimal-fix-blind-results.{jsonl,md}`, `l2/minimal-fix-blind-v2-results.{jsonl,md}`,
`l2/minimal-fix-results.jsonl` (Dec 3).

## 5. Co-fix census: how common are PRs that fix several issues?

`fetch_cofix_issues.py`, `analyze_cofix.py` → `cofix/cofix-results.md`

- 20,360 issues closed 2025-12-30 to 2026-07-13. 2,521 PRs fix at least one of them.
- **165 PRs fix 2+ issues** (6.5% of fixing PRs, 5.6–7.6%), giving 663 issue pairs.
- Labelled duplicate in ground truth: 0/663 (0–0.6%). This says little, because **no pair has an
  issue in pile1**, and ground-truth edges always start in pile1. Marked duplicate on GitHub: 3/663.
- 15-pair random sample of the 418 unlabelled bug-vs-bug pairs, reviewed by Claude (model, not
  human): duplicate 3/15 = 20% (7–45%), different bug 11, unclear 1.

So most co-fix pairs are different bugs batched into one PR, and a plain "fix transfers" verdict
would wrongly call them duplicates. The minimal-fix test (section 4) is the check against that.

## Open problems and next steps

- Decide whether P18's B test (rejects raw `>`) is a fair reproduction of issue B.
- More evaluable pairs, especially duplicates (P03 next) and negative controls; 4 of 6 controls
  were `cannot_evaluate`.
- A human check of the blind tests' realism. All tests so far were written by Claude.
- Only 25% of canonicals have a findable fix, which limits how many labels this can check.
