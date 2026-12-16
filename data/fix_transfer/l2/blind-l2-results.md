# Blind L2 results (test writer blind to pair, partner and group)

Generated 2026-12-16 18:11 by `scripts/fix_transfer/l2/blind/evaluate_blind_tasks.py`. Tests written by fresh Claude sessions, one issue each.
Pair result = whether issue B's blind test passes after A's fix (control passing before and after).
A check = whether issue A's blind test passes after A's own fix.

| Pair | Group | Blind result | A check | Original L2 | Agree |
|---|---|---|---|---|---|
| P05 | non_duplicate | transfers | fixed | transfers | yes |
| P18 | non_duplicate | transfers | fixed | transfers | yes |
| P21 | non_duplicate | transfers | fixed | transfers | yes |
| P25 | duplicate | transfers | fixed | transfers | yes |
| P29 | non_duplicate | does_not_transfer | fixed | does_not_transfer | yes |
| P35 | duplicate | transfers | fixed | transfers | yes |
| P40 | non_duplicate | does_not_transfer | fixed | does_not_transfer | yes |
| P41 | duplicate | transfers | not_fixed | transfers | yes |

## Summary (Wilson 95% intervals; n is tiny, so read counts, not rates)

- duplicate: blind transfers 3/3 (44%–100%); cannot_evaluate 0; pending 0
- non_duplicate: blind transfers 3/5 (23%–88%); cannot_evaluate 0; pending 0
- A check: A's own fix fixes A's blind test 7/8 (53%–98%)
- Agreement with original (non-blind) L2, both evaluable: 8/8 (68%–100%); discordant original-transfers/blind-not 0, original-not/blind-transfers 0, exact McNemar p = 1.00
- Discordant pairs: none
