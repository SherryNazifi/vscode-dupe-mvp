# Progress

Last updated: 2026-12-03

## Fix-transfer feasibility test
- Canonical fixes: 66/264 have one (25.0%, 20.2–30.6); pairs 108/386 (28.0%); 53/118 COMPLETED lack one.
- Sample: 25 pairs, one per canonical, `bug`, fix <= 300 lines, top by similarity;
  7 canonicals in `MANUAL_EXCLUDE` with reasons. Model-assisted, not a human verdict.
- `review-fix-transfer.jsonl` filled by Claude at user's request (`reviewer: claude-model`;
  model judgments, not human labels; CLAUDE.md temporary exception). keep 7, keep_hard_to_test 13,
  partial 1, unclear 3, swap 1 → usable 20/25 = 80% (61–91%).

## L2 executable tests (2026-12-03; `scripts/fix_transfer/l2/`, `data/fix_transfer/l2/`)
- Clone + 7 worktrees in `~/vscode-l2/` (kept; reused); portable Node 22.22.1/24.15/24.17/24.18.
- Rule: B's test must fail on A's parent with a passing control (`record_result.py` enforces).
  Outcomes stated in advance: `preregistration-2026-12-03.md`. Summary: `l2-results.md`.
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
- Caveats: tests by Claude, not blind to group for these pairs; P41/P35 A and B tests nearly
  identical; P40 mechanism inferred from code; some runs reuse node_modules from nearby commits.
- Next: P03 duplicate; more evaluable negative controls; human check of B-test realism.

## Blind fix-transfer set (2026-12-03; scripts and outputs in `scripts/fix_transfer/`, `data/fix_transfer/`)
- 24 duplicates + 25 hard non-duplicates (3 human-verified, 22 unverified), 49 shuffled pairs;
  similarity matched (median 0.704 vs 0.702). Sheet has no dates, numbers or labels.
- Key: `~/Documents/vscode-dupe-key/fix-transfer-blind-key.jsonl` (not in repo; gitignored name).
- Blind review (fresh Claude session, not human) → `blind-review-results.md`.
  Transfers: dup 17/21 evaluable = 81% (60–92%) vs non-dup 4/24 = 17% (7–36%), Fisher p < 0.0001;
  in shared sim range 0.55–0.77: 10/13 vs 2/16, p = 0.0007. Cannot evaluate: dup 3, non-dup 1.
- All 4 non-dup "transfers" unverified: P18, P20 (same bug → likely unlabeled dups), P05, P21
  (different bug, co-fixed). Copy/paste pair P37: does not transfer.
- No sign verdicts follow the version cue or timing. Agreement with non-blind review on
  dups 22/24 (McNemar p = 0.50). Key timing: B after fix 4/24 dup vs 13/25 non-dup (p = 0.016).
- Judge baseline (98 gpt-5.4-mini calls): Arm A text only, Arm B + fix diff (150 lines);
  `judge_blind_pairs_text_only.py` / `_with_fix.py`, scored by `score_judge_baseline.py` →
  `judge-baseline-results.md`. Gate 0.90: A correct 32/46 vs B 35/46, McNemar p = 0.51
  (all 49: 32 vs 38, p = 0.15) — no significant difference. AUC A 0.85, B 0.84: the diff
  raises scores (non-dup median 0.24 → 0.79) rather than separating better. B ≈ review (38 vs 37).
- Next: human check of P18, P20 (L2 now supports P18 as a duplicate).

## Duplicate-detection results (commit 3c7f381)
- Labeled duplicate base rate, Nov 2025 – Oct 2026: 2,366 / 43,840 = 5.4% (5.2–5.6%). Lower bound.
- Flag precision at that rate (Cat-3 recall 47/100): raw FP 58/200 → 8.5%; corrected 20/200 → 21.1%.
- Calibration vs fixed gate (query_only, 0.90): no method differs significantly.
  Raw gate 35/67 vs logreg 38/67 (p = 0.74); corrected 43/88 vs 55/88 (p = 0.30).

## Open problems
- Cat-3 has no top-5 corrections (existing ones are `cat3_top20`).
- Gate threshold 0.90 and degeneracy rules were tuned on the same queries.
- BM25 agreement unavailable: `bm25-candidates.jsonl` covers 100 of 330 eval issues.
- March 2026 base-rate spike (10.1%) not investigated.
- `docs/results.md` item 4 ("no input-quality gate") is outdated.
