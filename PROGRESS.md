# Progress

Last updated: 2026-12-16

## Fix-transfer feasibility test
- Canonical fixes: 66/264 have one (25.0%, 20.2–30.6); pairs 108/386 (28.0%). Sample 25 pairs.
- `review-fix-transfer.jsonl` filled by Claude at user's request (`reviewer: claude-model`;
  model judgments, not human labels; CLAUDE.md temporary exception). keep 7, keep_hard_to_test 13,
  partial 1, unclear 3, swap 1 → usable 20/25 = 80% (61–91%).

## L2 executable tests (2026-12-03; `scripts/fix_transfer/l2/`, `data/fix_transfer/l2/`)
- Rule: B's test fails on A's parent, control passes (`record_result.py`). Summary `l2-results.md`.
- First 6 (picked for easy testing, all blind "transfers"): all transfer. Dup P41, P25, P35 3/3;
  non-dup P18, P05, P21 3/3 (each 44–100%).
- Negative controls (non-dups blind "does_not_transfer"): 6 tried, 2 evaluable, both do NOT
  transfer: P40, P29 (0/2, 0–66%). P29's B test passes on B's own later fix (validity check).
  cannot_evaluate 4: P33 (needs live agent host), P42 (no fail-before test in time box),
  P39 (missing feature), P16 (Chromium menu). L2 agrees with blind verdict 8/8 evaluable.
- Minimal-fix (`minimal_fix.py`, 1-minimal hunk set for A's test, then B): as predicted.
  Co-fixes P05 (3→1 hunk), P21 (8→4) → B fails. P41 (2→2), P25 (2→2), P35 (7→1), P18 (7→2)
  → B passes. P35 with the fix's own test (backup tabs, 7→1 other hunk) → B fails: the
  answer depends on whether A's test covers A's report.
- Caveat: tests not blind to group (addressed by blind L2 below).

## Blind L2 (2026-12-16; `scripts/fix_transfer/l2/blind/`, `data/fix_transfer/l2/blind-l2-results.*`)
- 16 fresh Claude sessions each wrote a fail-before test for one issue, blind to group, partner
  and fix (A and B of the 8 evaluable pairs). Key + task-level results in `~/Documents/vscode-dupe-key/`.
- All 16 reproduced (re-checked by evaluator: bug fails, control passes), then A's fix applied.
- Blind = original L2 on 8/8 pairs (68–100%), 0 discordant, exact McNemar p = 1.00. cannot_evaluate 0.
  Dup transfers 3/3 (44–100%); non-dup 3/5 (23–88%): co-fixes P05, P21 and P18 still transfer,
  negative controls P29, P40 still do not. So group knowledge did not produce the original results.
- A check 7/8 (53–98%). P41 fails it: A's blind test targets rename-provider ranking, A's fix the
  Copilot quota dialog (which is what B's test checks), so P41 B "transfers" stands.
- Evaluator now expands a short fix SHA (one key row) before fetch. Next: P03 duplicate; more evaluable negative controls; human check of blind-test realism.

## Blind fix-transfer set (2026-12-03; scripts and outputs in `scripts/fix_transfer/`, `data/fix_transfer/`)
- 24 dups + 25 hard non-dups (3 human-verified), 49 shuffled, similarity matched. Key in
  `~/Documents/vscode-dupe-key/`. Blind review (fresh Claude session) → `blind-review-results.md`.
  Transfers: dup 17/21 evaluable = 81% (60–92%) vs non-dup 4/24 = 17% (7–36%), Fisher p < 0.0001;
  in shared sim range 0.55–0.77: 10/13 vs 2/16, p = 0.0007. Cannot evaluate: dup 3, non-dup 1.
- P18, P20 human-checked → dups (overlay, 93c2c18). Corrected non-dup transfers 2/22 = 9% (3–28%).
- Judge baseline (98 gpt-5.4-mini calls; A text only, B + fix diff) → `judge-baseline-results.md`.
  Gate 0.90, raw: A 32/46 vs B 35/46, McNemar p = 0.51 — no significant difference;
  corrected all-49: 32 vs 40, p = 0.039, driven by P18 flipping; not a finding.

## Co-fix census (2026-12-16; `fetch_cofix_issues.py`, `analyze_cofix.py` → `data/fix_transfer/cofix/`)
- 20,360 issues closed 2025-12-30..2026-07-13 (300 GraphQL calls); 2,673 have a fixing PR.
  165 PRs fix 2+ issues (6.5% of 2,521 fixing PRs) → 663 pairs; 3 PRs with 10+ issues give 327.
- GT-labelled dup: 0/663 (0–0.6%), but 0 pairs have an issue in pile1, so GT cannot see them.
  GitHub-marked dup: 3/663. PR #316745 (19 issues, PATH injection) looks like one root cause.
- 15-pair sample, Claude review (model, not human): dup 3/15 = 20% (7–45%), diff bug 11, unclear 1.

## Duplicate-detection results (commit 3c7f381)
- Dup base rate 2,366/43,840 = 5.4% (5.2–5.6%, lower bound). Flag precision: raw 8.5%, corrected 21.1%.
- Calibration vs fixed gate (0.90): no method differs (raw 35/67 vs 38/67, p = 0.74).

## Open problems
- Cat-3 has no top-5 corrections; gate 0.90 and degeneracy rules tuned on the same queries.
- BM25 agreement unavailable: `bm25-candidates.jsonl` covers 100 of 330 eval issues.
- March 2026 base-rate spike (10.1%) not investigated; `docs/results.md` item 4 outdated.
