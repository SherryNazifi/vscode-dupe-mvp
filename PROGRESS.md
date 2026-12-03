# Progress

Last updated: 2026-12-03

## Repository layout (commit 52b1ce3)
- `data/` split into subfolders (README "Repository layout"); scripts open data only via
  `data_path()` in `scripts/paths.py`. Outputs verified byte-identical before/after the move.

## Fix-transfer feasibility test
- Canonical fixes: 66/264 canonicals have one (25.0%, Wilson 20.2–30.6); 56 PR closer,
  2 commit, 8 linked PR. Pairs: 108/386 (28.0%); excluding non-defect canonicals 88/339 (26.0%).
- 53 of 118 `COMPLETED` canonicals have no recorded fix; #310079 returns 404.
- Sample: 25 pairs, one per canonical, fix in microsoft/vscode, `bug` canonical, fix <= 300 lines,
  top by embedding similarity (0.999–0.548). 7 canonicals in `MANUAL_EXCLUDE` with reasons
  (3 installer-only fixes swapped out). Model-assisted, not a human verdict.
- Review sheet `data/fix_transfer/review-fix-transfer.jsonl` now filled by Claude (2026-12-03,
  at user's request): `human_verdict`/`human_notes` renamed to `verdict`/`notes`; all check_*
  filled. **All verdicts are model judgments, not human labels**; every row carries
  `"reviewer": "claude-model"` and the .md opens with the same statement.
  Generator script + .md header renamed to match.
  CLAUDE.md has a temporary exception for this file; remove it when the user says so.
- Verdicts: keep 7, keep_hard_to_test 13, partial 1 (#8), unclear 3 (#7, #17, #20), swap 1
  (#10: different leak site). Usable (keep*) 20/25 = 80% (Wilson 61–91%).
  Pairs 1–2 are double-submissions. All 4 "filed after fix" flags checked: versions predate fix.
- Next: replace #10 (and possibly #7, #17, #20); write failing tests for the 7 `keep` pairs first.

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
- Next: human check of P18, P20; failing tests for "transfers" duplicate pairs.

## Duplicate-detection results (commit 3c7f381)
- Labeled duplicate base rate, Nov 2025 – Oct 2026: 2,366 / 43,840 = 5.4% (5.2–5.6%). Lower bound.
- Flag precision at that rate (Cat-3 recall 47/100): raw FP 58/200 → 8.5%;
  corrected FP 20/200 → 21.1%.
- Calibration vs fixed gate (query_only, 0.90): no method differs significantly.
  Raw gate 35/67 vs logreg 38/67 (p = 0.74); corrected 43/88 vs 55/88 (p = 0.30).

## Open problems
- Cat-3 has no top-5 corrections (existing ones are `cat3_top20`).
- Gate threshold 0.90 and degeneracy rules were tuned on the same queries.
- BM25 agreement unavailable: `bm25-candidates.jsonl` covers 100 of 330 eval issues.
- March 2026 base-rate spike (10.1%) not investigated.
- `docs/results.md` item 4 ("no input-quality gate") is outdated.
