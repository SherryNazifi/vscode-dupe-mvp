# Progress

Last updated: 2026-12-03

## Latest: repository reorganized (uncommitted)
- `data/` split into `raw/`, `processed/`, `ground_truth/`, `retrieval/`, `judge_runs/`,
  `reviews/`, `analysis/`, `fix_transfer/`, `archive/`. Layout in README "Repository layout".
- New `scripts/paths.py`: every script opens data via `data_path("<file name>")`.
  Moving a file = `git mv` + one line in `paths.py`.
- Scripts: fix-transfer scripts → `scripts/fix_transfer/`; `scripts/debug/` → `scripts/archive/debug/`.
- `scripts/pipeline/`: path-only edits (header +2 lines, filenames wrapped in `data_path`).
- Verified: 14 read-only scripts run old vs new layout; all 19 written outputs byte-identical;
  stdout differs only in printed paths. All 65 data files unchanged in content.
- Backup of pre-move `data/`: session scratchpad `data-backup/`.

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
