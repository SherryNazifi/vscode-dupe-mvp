"""Seed data/ground_truth/label_corrections.jsonl from the completed human reviews.

A label correction records that an EVALUATION LABEL was wrong, not that the
judge was wrong. It is an overlay: ground_truth*.jsonl and the review files are
never modified, so the raw metric stays computable forever and the corrected
metric is reproducible from data rather than tallied by hand.

Schema (one JSON object per line)
--------------------------------
  eval_set            "cat3_top20" | "cat1_top5"   which evaluation the row scores
  issue               int          the query issue
  gt_canonical        int|null     canonical the label named (null for controls)
  gt_canonical_all    [int]        every canonical the label named
  judge_picked        int|null     what the judge chose in the reviewed run
  judge_score         float|null   its confidence in that run
  label               str          human verdict, verbatim from the review file
  taxonomy            1|3|4|null   which taxonomy in docs/taxonomy.md the label belongs to
  effect              str          how the scorer must treat the row (see below)
  accepted_canonicals [int]        canonicals that count as correct AFTER the correction
  evidence            str          reviewer's note, verbatim
  reviewer            str          who reviewed
  reviewed_date       str          ISO date the review landed in git
  source              str          review file the row came from
  derived_from_run    str          the run whose failures produced this label

effect values
-------------
  accept_additional   the judge named a valid duplicate the label omitted; add
                      `judge_picked` to the accepted set (Taxonomy 4:
                      bucket_sibling, pick_better_than_gt)
  gt_defective        the labelled canonical is wrong or unsupportable, so the
                      row cannot fairly score the judge (Taxonomy 4: gt_wrong,
                      gt_questionable)
  unjudgeable         one or both sides lack the content to decide (Taxonomy 1:
                      insufficient_information)
  control_is_duplicate  a Category-1 control is actually a duplicate, so the
                      judge's flag was right and the control label is wrong
  none                the judge was genuinely wrong; nothing to correct
                      (Taxonomy 3: judge_error, pick_wrong, "not duplicate")

`derived_from_run` exists so corrections can be FROZEN. These labels came from
reviewing one run's failures; re-reviewing only the next run's new failures and
adding those would inflate the corrected metric every iteration. Freeze this set
before changing the judge, and grow it by reviewing a fresh sample rather than
by reviewing the next set of failures.

Existing rows are preserved: a row already in the file (keyed by eval_set+issue)
is kept as-is unless --overwrite is passed, so hand edits survive re-runs.

Usage:
  build_label_corrections.py [--overwrite] [--out data/ground_truth/label_corrections.jsonl]
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401

CAT3_REVIEW = "review-cat3-evaluation-top20.jsonl"
CAT1_REVIEW = "review-cat1-evaluation-top5.jsonl"

# human verdict -> (taxonomy, effect)
CAT3_MAP = {
    "bucket_sibling":           (4, "accept_additional"),
    "pick_better_than_gt":      (4, "accept_additional"),
    "gt_wrong":                 (4, "gt_defective"),
    "gt_questionable":          (4, "gt_defective"),
    "insufficient_information": (1, "unjudgeable"),
    "judge_error":              (3, "none"),
    "pick_wrong":               (3, "none"),
}
CAT1_MAP = {
    "duplicate":                (4, "control_is_duplicate"),
    "not_duplicate":            (3, "none"),
    "insufficient_information": (1, "unjudgeable"),
}


def git_date(path):
    try:
        out = subprocess.run(["git", "log", "-1", "--follow", "--diff-filter=AM", "--format=%cs", "--", path],
                             cwd=ROOT, capture_output=True, text=True, check=True)
        return out.stdout.strip() or None
    except Exception:
        return None


def git_user():
    try:
        out = subprocess.run(["git", "config", "user.name"],
                             cwd=ROOT, capture_output=True, text=True, check=True)
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def norm(v):
    return (v or "").strip().lower().replace(" ", "_")


def build_cat3(reviewer, date):
    rows = []
    for r in load_jsonl(data_path(CAT3_REVIEW)):
        label = norm(r["human_verdict"])
        if label not in CAT3_MAP:
            print(f"  WARN unmapped cat3 verdict {r['human_verdict']!r} on #{r['issue']}",
                  file=sys.stderr)
            continue
        tax, effect = CAT3_MAP[label]
        accepted = list(r.get("true_canonical_all") or
                        ([r["true_canonical"]] if r.get("true_canonical") else []))
        if effect == "accept_additional" and r.get("picked_canonical"):
            if r["picked_canonical"] not in accepted:
                accepted.append(r["picked_canonical"])
        rows.append({
            "eval_set": "cat3_top20",
            "issue": r["issue"],
            "gt_canonical": r.get("true_canonical"),
            "gt_canonical_all": list(r.get("true_canonical_all") or []),
            "judge_picked": r.get("picked_canonical"),
            "judge_score": r.get("picked_score"),
            "label": label,
            "taxonomy": tax,
            "effect": effect,
            "accepted_canonicals": accepted,
            "evidence": (r.get("human_notes") or "").strip(),
            "reviewer": reviewer,
            "reviewed_date": date,
            "source": CAT3_REVIEW,
            "derived_from_run": "evaluation-top20.jsonl",
        })
    return rows


def build_cat1(reviewer, date):
    rows = []
    for r in load_jsonl(data_path(CAT1_REVIEW)):
        label = norm(r["human_verdict"])
        if label not in CAT1_MAP:
            print(f"  WARN unmapped cat1 verdict {r['human_verdict']!r} on #{r['issue']}",
                  file=sys.stderr)
            continue
        tax, effect = CAT1_MAP[label]
        accepted = []
        if effect == "control_is_duplicate" and r.get("picked_canonical"):
            accepted = [r["picked_canonical"]]
        rows.append({
            "eval_set": "cat1_top5",
            "issue": r["issue"],
            "gt_canonical": None,
            "gt_canonical_all": [],
            "judge_picked": r.get("picked_canonical"),
            "judge_score": r.get("picked_score"),
            "label": label,
            "taxonomy": tax,
            "effect": effect,
            "accepted_canonicals": accepted,
            "evidence": (r.get("human_notes") or "").strip(),
            "reviewer": reviewer,
            "reviewed_date": date,
            "source": CAT1_REVIEW,
            "derived_from_run": "evaluation-top5.jsonl",
        })
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=data_path("label_corrections.jsonl"))
    ap.add_argument("--overwrite", action="store_true",
                    help="replace rows that already exist instead of keeping them")
    args = ap.parse_args()

    reviewer = git_user()
    seeded = (build_cat3(reviewer, git_date(rel(data_path(CAT3_REVIEW)))) +
              build_cat1(reviewer, git_date(rel(data_path(CAT1_REVIEW)))))

    existing = {}
    if os.path.exists(args.out):
        for r in load_jsonl(args.out):
            existing[(r["eval_set"], r["issue"])] = r

    kept = added = replaced = 0
    out = dict(existing)
    for r in seeded:
        key = (r["eval_set"], r["issue"])
        if key in out and not args.overwrite:
            kept += 1
            continue
        if key in out:
            replaced += 1
        else:
            added += 1
        out[key] = r

    with open(args.out, "w") as fh:
        for key in sorted(out, key=lambda k: (k[0], k[1])):
            fh.write(json.dumps(out[key]) + "\n")

    from collections import Counter
    print(f"wrote {args.out}: {len(out)} rows ({added} added, {replaced} replaced, "
          f"{kept} kept as-is)")
    for es in sorted({r['eval_set'] for r in out.values()}):
        rows = [r for r in out.values() if r["eval_set"] == es]
        print(f"  {es:<12} {len(rows):>3} rows | effects: " +
              ", ".join(f"{k}={v}" for k, v in sorted(Counter(r["effect"] for r in rows).items())))


if __name__ == "__main__":
    main()
