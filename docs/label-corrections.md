# Label corrections

`data/ground_truth/label_corrections.jsonl` records cases where the **evaluation label** was wrong,
not where the judge was wrong. It is an overlay: `ground_truth*.jsonl`, the review files
and the judge outputs are never edited, so the raw metric stays computable forever and
the corrected metric is reproducible from data instead of tallied by hand.

Built by `scripts/analysis/build_label_corrections.py`, applied by
`scripts/analysis/score_with_corrections.py`. Neither touches the pipeline.

## Row schema

| Field | Meaning |
|---|---|
| `eval_set` | `cat3_top20` or `cat1_top5` — which evaluation the row scores |
| `issue` | the query issue |
| `gt_canonical` / `gt_canonical_all` | canonical(s) the label named (null/empty for controls) |
| `judge_picked` / `judge_score` | what the judge chose in the reviewed run |
| `label` | human verdict, verbatim from the review file |
| `taxonomy` | which taxonomy in [`taxonomy.md`](taxonomy.md) the label belongs to |
| `effect` | how the scorer must treat the row (below) |
| `accepted_canonicals` | canonicals that count as correct after the correction |
| `evidence` | reviewer's note, verbatim |
| `reviewer`, `reviewed_date`, `source` | provenance |
| `derived_from_run` | the run whose failures produced this label |

## Effects

| `effect` | Applies to | Scoring |
|---|---|---|
| `accept_additional` | T4 `bucket_sibling`, `pick_better_than_gt` | `judge_picked` joins the accepted set, so the row can pass |
| `gt_defective` | T4 `gt_wrong`, `gt_questionable` | counted correct (`--gt-defective credit`, the `results.md` convention) or dropped (`--gt-defective drop`) |
| `unjudgeable` | T1 `insufficient_information` | kept in `corrected`, dropped in `corrected_x` |
| `control_is_duplicate` | Cat-1 control the reviewer judged a real duplicate | the judge's flag stops counting as a false positive |
| `none` | T3 `judge_error`, `pick_wrong`, `not_duplicate` | genuine judge error; scored as-is |

## Reporting rules

1. **Always print raw beside corrected.** A corrected-only number cannot be audited.
2. **Always print n and the interval.** Denominators here are 17–82; most differences
   between runs are inside the noise.
3. **Freeze the set before changing the judge.** Every correction was produced by
   reviewing one run's failures (`derived_from_run`). Growing the file by re-reviewing
   each new run's failures raises the corrected number every iteration regardless of
   quality. Grow it by reviewing a fresh sample instead, ideally with the reviewer blind
   to which system made the pick.
4. **Cat-1 corrected precision is a sample**, not the control-set rate: 23 of 58 flags
   were reviewed, and the unreviewed ones skew higher-confidence.

## Current contents

91 rows, from `review-cat3-evaluation-top20.jsonl` (32) and
`review-cat1-evaluation-top5.jsonl` (59).

| eval_set | effects |
|---|---|
| `cat3_top20` | `accept_additional` 11, `none` 14, `gt_defective` 4, `unjudgeable` 3 |
| `cat1_top5` | `control_is_duplicate` 21, `none` 20, `unjudgeable` 18 |

Cat-3 reproduces the hand-tallied figures in [`results.md`](results.md): k=20 raw 50/82
(61.0%) → corrected 65/82 (79.3%) → excluding unjudgeable 65/79 (82.3%).

Cat-1 is now a **census**: all 58 flagged controls are reviewed, so its corrected figures
carry no sampling bias. Precision among flags 0/58 → 21/58 (36.2%) → 21/41 (51.2%);
false-positive rate over all 200 controls 58/200 (29.0%) → 20/200 (10.0%). `results.md`'s
6/23 (26.1%) came from the earlier 23-flag sample and is superseded.
