# Progress

Last updated: 2026-11-22

## Latest: canonical-fix feasibility test (uncommitted)
- New: `scripts/analysis/fetch_canonical_fixes.py` (GitHub API only) →
  `data/analysis/canonical-fixes.jsonl`, `data/analysis/canonical-fixes-summary.md`.
- 264/265 canonicals fetched (#310079 returns 404; 1 pair lost).
- Fix found (merged closing PR, closing commit, or linked merged PR): 66/264
  canonicals (25.0%, Wilson 20.2–30.6); 56 PR closer, 2 commit, 8 linked PR.
- Pairs: 108/386 (28.0%, 23.7–32.7); excluding non-defect canonicals 88/339 (26.0%).
- 53 of 118 `COMPLETED` canonicals have no recorded fix; 14 unfixed have weak evidence only.
- Sample: `scripts/analysis/select_fix_transfer_sample.py` → `data/analysis/fix-transfer-sample.{jsonl,md}`.
  25 pairs, one per canonical. Fix in microsoft/vscode, `bug` canonical, fix <= 300 lines,
  top by embedding similarity (0.999–0.548).
- Review of #7, #9, #13, #18: kept #7 (same stack, one-line fix); swapped #9, #13, #18
  (installer-only fixes in build/win32/code.iss). 7 canonicals in MANUAL_EXCLUDE with reasons.
  Added #290716, #293128, #319414. Review was model-assisted, not a human verdict.
- Review sheet: `scripts/analysis/make_review_fix_transfer.py` →
  `data/analysis/review-fix-transfer.jsonl` (fill in) + `.md` (read-only). 25 rows, all
  check_*/human_verdict/human_notes blank. Order: duplicate → fix → canonical; no similarity.
- Next: human review of all 25, then write failing tests for the kept pairs.

## Earlier

### What changed (commit 3c7f381)
- `scripts/analysis/base_rate.py` → `data/analysis/base-rate.md`
- `scripts/analysis/calibration_baseline.py` → `data/analysis/calibration-baseline.md`
- `docs/results.md`: new sections "Base rate and action precision" and
  "Calibration baseline versus the deterministic gate"; items 5–6 added to
  "What the results point to".
- No API calls. `scripts/pipeline/` and original `data/` files untouched.

### Current results
Labeled duplicate base rate (`duplicate` or `*duplicate`), Nov 2025 – Oct 2026:
2,366 / 43,840 = 5.4% (Wilson 95% 5.2–5.6%). Lower bound.

Flag precision at that base rate (Cat-3 recall 47/100):

| Cat-1 FP rate | Precision |
|---|---:|
| raw 58/200 | 8.5% |
| corrected 20/200 | 21.1% |
| corrected 20/179 (as requested; no source for 179) | 19.4% |

Calibration vs fixed gate (query_only, 0.90), matched precision, 300 queries:
- Raw (67 reachable): gate recall 35/67; logreg 38/67; McNemar p = 0.74.
- Corrected, Cat-1 only (88 reachable): gate 43/88; logreg 55/88; McNemar p = 0.30.
- **No gain over the gate.** No method differs significantly from it.

### Open problems
- Cat-3 has no top-5 corrections (existing ones are `cat3_top20`), so corrected = Cat-1 only.
- Gate threshold 0.90 and degeneracy rules were tuned on the same queries (in-sample).
- BM25 agreement unavailable: `bm25-candidates.jsonl` covers 100 of 330 eval issues.
- March 2026 base-rate spike (10.1%) not investigated.
- Item 4 in `docs/results.md` "What the results point to" says there is no input-quality gate; now outdated.

### Next steps
- Test on fresh issues not used for tuning, if a learned gate is still of interest.
- Review top-5 Cat-3 failures to extend corrections to the top-5 run.
- Decide whether to fix the outdated item 4 in `docs/results.md`.
