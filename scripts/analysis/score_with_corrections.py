"""Score the judge with the label-correction overlay applied.

Reads data/ground_truth/label_corrections.jsonl (see build_label_corrections.py for the
schema) and reports every metric three ways, side by side:

  raw          the evaluation labels exactly as recorded
  corrected    Taxonomy 4 applied: a row whose LABEL was wrong no longer counts
               against the judge
  corrected_x  corrected, and Taxonomy 1 unjudgeable rows also dropped from the
               denominator

Nothing is modified: ground_truth*.jsonl, the review files and the judge outputs
are all read-only, and scripts/pipeline/score_bucket_metrics.py is untouched.
Wilson 95% intervals are printed because the denominators here are small enough
(n = 17..82) that most differences are inside the noise.

Correction effects and how each is scored
-----------------------------------------
  accept_additional     judge_picked joins the accepted set -> the row can pass
  gt_defective          label unusable: counted correct under `corrected`
                        (the convention docs/results.md used), dropped entirely
                        under `--gt-defective drop`
  unjudgeable           kept under `corrected`, dropped under `corrected_x`
  control_is_duplicate  a Category-1 control that is really a duplicate: the
                        judge's flag stops counting as a false positive
  none                  genuine judge error; scored as-is everywhere

Usage:
  score_with_corrections.py
  score_with_corrections.py --gt-defective drop
  score_with_corrections.py --corrections data/ground_truth/label_corrections.jsonl
"""
import argparse
import json
import math
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401


def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def wilson(k, n, z=1.96):
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, 100 * (c - h)), min(100.0, 100 * (c + h))


def fmt(k, n):
    if not n:
        return f"{'n/a':>18}"
    lo, hi = wilson(k, n)
    return f"{k:>3}/{n:<3} {100 * k / n:5.1f}% [{lo:4.1f},{hi:4.1f}]"


def score_cat3(k, corr, gt_defective_mode):
    """Judge accuracy among rows where the true canonical was actually retrieved."""
    cands = {r["number"]: r for r in load_jsonl(data_path("evaluation-candidates.jsonl"))
             if r["category"] == 3}
    judge = {r["issue"]: r for r in load_jsonl(data_path(f"evaluation-top{k}.jsonl"))
             if r["category"] == 3}

    raw = [0, 0]
    corrected = [0, 0]
    corrected_x = [0, 0]
    moved = {"accept_additional": 0, "gt_defective": 0, "unjudgeable_dropped": 0}

    for q, rec in cands.items():
        truths = set(rec.get("true_canonical") or [])
        if not truths:
            continue
        topk = {c["number"] if isinstance(c, dict) else c for c in rec["candidates"][:k]}
        if not (truths & topk):          # retrieval miss: not a judge decision
            continue
        jr = judge.get(q)
        if jr is None:
            continue
        picked = jr.get("picked_canonical")
        c = corr.get(("cat3_top20", q))

        hit = picked is not None and picked in truths
        raw[0] += hit
        raw[1] += 1

        # --- corrected ---
        effect = c["effect"] if c else "none"
        if effect == "accept_additional":
            accepted = truths | set(c["accepted_canonicals"])
            chit = picked is not None and picked in accepted
            moved["accept_additional"] += (chit and not hit)
        elif effect == "gt_defective":
            if gt_defective_mode == "drop":
                chit = None
            else:
                chit = True
                moved["gt_defective"] += (not hit)
        else:
            chit = hit

        if chit is not None:
            corrected[0] += chit
            corrected[1] += 1
            if effect == "unjudgeable":
                moved["unjudgeable_dropped"] += 1
            else:
                corrected_x[0] += chit
                corrected_x[1] += 1

    return raw, corrected, corrected_x, moved


def score_cat1(corr):
    """Precision among the Category-1 controls the judge flagged (reviewed subset)."""
    judge = [r for r in load_jsonl(data_path("evaluation-top5.jsonl"))
             if r["category"] == 1]
    flagged = [r for r in judge if r.get("picked_canonical") is not None]
    reviewed = [r for r in flagged if ("cat1_top5", r["issue"]) in corr]

    tp = sum(1 for r in reviewed
             if corr[("cat1_top5", r["issue"])]["effect"] == "control_is_duplicate")
    unjudgeable = sum(1 for r in reviewed
                      if corr[("cat1_top5", r["issue"])]["effect"] == "unjudgeable")
    return {
        "controls_total": len(judge),
        "flagged_total": len(flagged),
        "reviewed": len(reviewed),
        "confirmed_duplicate": tp,
        "confirmed_not_duplicate": len(reviewed) - tp - unjudgeable,
        "unjudgeable": unjudgeable,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corrections", default=data_path("label_corrections.jsonl"))
    ap.add_argument("--gt-defective", choices=["credit", "drop"], default="credit",
                    help="credit (docs/results.md convention) or drop the row entirely")
    args = ap.parse_args()

    rows = load_jsonl(args.corrections)
    corr = {(r["eval_set"], r["issue"]): r for r in rows}

    runs = sorted({r["derived_from_run"] for r in rows})
    print(f"Label-correction overlay — {args.corrections}")
    print(f"  {len(rows)} corrections, derived from: {', '.join(runs)}")
    print(f"  gt_defective handling: {args.gt_defective}")
    print("  NOTE corrections come from reviewing these runs' own failures. Freeze")
    print("       this set before changing the judge; growing it by re-reviewing each")
    print("       new run's failures inflates the corrected number every iteration.")

    print("\nCategory 3 — judge accuracy among retrieved cases")
    print(f"  {'metric':<16}{'raw':>20}{'corrected':>20}{'corrected_x':>20}")
    print("  " + "-" * 76)
    for k in (5, 20):
        raw, cor, corx, moved = score_cat3(k, corr, args.gt_defective)
        print(f"  {'k=' + str(k):<16}{fmt(*raw):>20}{fmt(*cor):>20}{fmt(*corx):>20}")
        if k == 20:
            m = moved
            print(f"    moved by correction: accept_additional +{m['accept_additional']}, "
                  f"gt_defective +{m['gt_defective']}, "
                  f"unjudgeable dropped from corrected_x: {m['unjudgeable_dropped']}")

    c1 = score_cat1(corr)
    scope = "census" if c1["reviewed"] >= c1["flagged_total"] else "reviewed subset only"
    print(f"\nCategory 1 — precision among flagged controls ({scope})")
    print(f"  flagged by judge: {c1['flagged_total']}, reviewed: {c1['reviewed']} "
          f"({c1['confirmed_duplicate']} duplicate, {c1['confirmed_not_duplicate']} not, "
          f"{c1['unjudgeable']} unjudgeable)")
    n = c1["reviewed"]
    print(f"  {'metric':<16}{'raw':>20}{'corrected':>20}{'corrected_x':>20}")
    print("  " + "-" * 76)
    print(f"  {'precision':<16}{fmt(0, n):>20}{fmt(c1['confirmed_duplicate'], n):>20}"
          f"{fmt(c1['confirmed_duplicate'], n - c1['unjudgeable']):>20}")
    print(f"    raw is 0 by construction: every Category-1 pair is labelled a non-duplicate,")
    print(f"    so the control labels alone can never credit a correct flag.")
    if c1["reviewed"] < c1["flagged_total"]:
        print(f"    WARNING only {c1['reviewed']}/{c1['flagged_total']} flags reviewed, and not at")
        print(f"    random - treat the corrected figure as a sample, not the control-set rate.")
    else:
        print(f"    CENSUS all {c1['flagged_total']} flags reviewed: no sampling bias in this figure.")

    # False-positive rate over the whole control set, which is what the control
    # set exists to measure. Raw counts every flag as a false positive; corrected
    # counts only the flags a human confirmed are not duplicates.
    tot = c1["controls_total"]
    print(f"\nCategory 1 — false-positive rate over all {tot} controls")
    print(f"  {'metric':<16}{'raw':>20}{'corrected':>20}{'corrected_x':>20}")
    print("  " + "-" * 76)
    print(f"  {'flag rate':<16}{fmt(c1['flagged_total'], tot):>20}"
          f"{fmt(c1['confirmed_not_duplicate'], tot):>20}"
          f"{fmt(c1['confirmed_not_duplicate'], tot - c1['unjudgeable']):>20}")
    print(f"    raw counts every flag as a false positive; corrected counts only the")
    print(f"    {c1['confirmed_not_duplicate']} flags a human confirmed are not duplicates "
          f"({c1['confirmed_duplicate']} are real")
    print(f"    duplicates mislabelled as controls, {c1['unjudgeable']} are unjudgeable).")


if __name__ == "__main__":
    main()
