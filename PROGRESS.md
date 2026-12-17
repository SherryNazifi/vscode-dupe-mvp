# Progress

Last updated: 2026-12-16

## Fix-transfer feasibility test
- Docs: `docs/fix-transfer.md` + README section cover all fix-transfer stages; keep in sync.
- Canonical fixes 66/264 (25.0%, 20.2–30.6). 25-pair sample, Claude-filled review (model, not
  human; CLAUDE.md exception): usable 20/25 = 80% (61–91%).

## L2 executable tests (2026-12-03; `scripts/fix_transfer/l2/`, `data/fix_transfer/l2/`)
- Rule: B's test fails on A's parent, control passes (`record_result.py`). Summary `l2-results.md`.
- First 6 (picked for easy testing, all blind "transfers"): all transfer. Dup P41, P25, P35 3/3;
  non-dup P18, P05, P21 3/3 (each 44–100%).
- Negative controls: 6 tried, 2 evaluable (P40, P29), both do NOT transfer (0/2, 0–66%);
  cannot_evaluate P33, P42, P39, P16. L2 agrees with blind verdict 8/8 evaluable.
- Minimal-fix Dec 3 (`minimal_fix.py`, hunk level, non-blind tests): co-fixes P05, P21 → B fails;
  P41, P25, P35, P18 → B passes. Tests not blind to group; see blind line/hunk run below.

## Blind L2 (2026-12-16; `scripts/fix_transfer/l2/blind/`, `data/fix_transfer/l2/blind-l2-results.*`)
- 16 fresh Claude sessions wrote one fail-before test each, blind to group/partner/fix; all 16
  reproduced. Key + task-level results in `~/Documents/vscode-dupe-key/`.
- Blind = original L2 on 8/8 pairs (68–100%), 0 discordant, exact McNemar p = 1.00. cannot_evaluate 0.
  Dup transfers 3/3 (44–100%); non-dup 3/5 (23–88%): co-fixes P05, P21 and P18 still transfer,
  negative controls P29, P40 still do not. So group knowledge did not produce the original results.
- A check 7/8 (53–98%); P41 fails it (A's blind test targets another behaviour than A's fix).
- Next: P03 duplicate; more evaluable negative controls; human check of blind-test realism.

## Minimal fix on blind tests (2026-12-16; `l2/minimal_fix_blind.py` v1, `minimal_fix_blind_v2.py` v2)
- v1: greedy 1-minimal line removal (+ hunk rerun), prereg `preregistration-2026-12-16-line-minimal.md`,
  results `minimal-fix-blind-results.*`. Line matched prediction 2/5 (12–77%); B, line | hunk:
  P05 passes | passes; P21 fails | fails; P18 FAILS | passes; P35, P25 pass | pass.
- v2: only change is search = ddmin (Zeller); prereg `preregistration-2026-12-16-ddmin.md`, results `-v2-results.*`.
- v2 B result: P05 fails (1/10 lines; v1 passed with 5), P21 fails (same 4 lines), P35 passes
  (1/23 lines vs v1 10), P18 fails (6/19 vs 12), P25 passes (same 13 lines).
  Matches prediction 5/5 (57–100%); equals v1 on 4/5 (38–96%). P21/P18 predictions were made after
  v1, so only P05 was a real test: greedy's interdependent-line limit caused the v1 P05 result.
- Reading: co-fixes P05, P21 do not transfer at minimal level; duplicates P35, P25 do. P18 (human-checked
  dup) fails only because B's blind test also rejects raw '>'. Next: is that check fair? more pairs.

## Blind fix-transfer set (2026-12-03; scripts and outputs in `scripts/fix_transfer/`, `data/fix_transfer/`)
- 24 dups + 25 hard non-dups, shuffled; blind Claude review → `blind-review-results.md`.
  Transfers: dup 17/21 evaluable = 81% (60–92%) vs non-dup 4/24 = 17% (7–36%), Fisher p < 0.0001;
  in shared sim range 0.55–0.77: 10/13 vs 2/16, p = 0.0007. Cannot evaluate: dup 3, non-dup 1.
- P18, P20 human-checked → dups (overlay, 93c2c18). Corrected non-dup transfers 2/22 = 9% (3–28%).
- Judge baseline (98 gpt-5.4-mini calls; A text only, B + fix diff) → `judge-baseline-results.md`.
  Gate 0.90, raw: A 32/46 vs B 35/46, McNemar p = 0.51 — no significant difference;
  corrected all-49: 32 vs 40, p = 0.039, driven by P18 flipping; not a finding.

## Co-fix census (2026-12-16; `fetch_cofix_issues.py`, `analyze_cofix.py` → `data/fix_transfer/cofix/`)
- 20,360 closed issues; 165 PRs fix 2+ issues (6.5% of 2,521 fixing PRs) → 663 pairs.
- GT-labelled dup: 0/663 (0–0.6%), but 0 pairs have an issue in pile1, so GT cannot see them.
  GitHub-marked dup: 3/663. PR #316745 (19 issues, PATH injection) looks like one root cause.
- 15-pair sample, Claude review (model, not human): dup 3/15 = 20% (7–45%), diff bug 11, unclear 1.

## Duplicate-detection results (commit 3c7f381)
- Dup base rate 2,366/43,840 = 5.4% (5.2–5.6%, lower bound). Flag precision: raw 8.5%, corrected 21.1%.

## Open problems
- BM25 agreement unavailable: `bm25-candidates.jsonl` covers 100 of 330 eval issues.
- March 2026 base-rate spike (10.1%) not investigated; `docs/results.md` item 4 outdated.
