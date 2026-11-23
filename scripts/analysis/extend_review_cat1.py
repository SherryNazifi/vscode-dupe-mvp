"""Append the unreviewed Category-1 flags to review-cat1-evaluation-top5.jsonl.

The original review covered 24 of the 58 controls the judge flagged, and that
sample skewed low-confidence (the unreviewed picks average higher confidence).
This adds the remaining flags in the same row format with empty `human_verdict`
and `human_notes`, turning the sample into a census once they are filled in.

Existing rows are never touched: the file is rewritten as the original lines
verbatim, followed by the new ones. Re-running adds nothing (rows already
present are skipped), so it is safe to call after partially reviewing.

Field semantics, matched to the original rows:
  issue_doc     norm-eval-cat1.jsonl document, sliced to 2500 chars
  picked_doc    norm-pile2.jsonl document, sliced to 1200 chars
  picked_rank   rank of the picked candidate in the query's top-5
  picked_score  EMBEDDING score of (query, picked), not the judge's score
  judge_*       confidence and evidence from evaluation-top5.jsonl

New rows are shuffled with a fixed seed so the review order does not track
confidence.

Usage:
  extend_review_cat1.py [--dry-run]
"""
import argparse
import json
import os
import sys
import random

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401

REVIEW = data_path("review-cat1-evaluation-top5.jsonl")
URL = "https://github.com/microsoft/vscode/issues/{}"
QUERY_DOC_CAP = 2500
PICKED_DOC_CAP = 1200
SEED = 42


def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def docs_and_titles(path):
    docs, titles = {}, {}
    for r in load_jsonl(path):
        docs[r["number"]] = r.get("document") or ""
        titles[r["number"]] = r.get("title") or ""
    return docs, titles


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    with open(REVIEW) as fh:
        original_lines = [l for l in fh if l.strip()]
    existing = {json.loads(l)["issue"] for l in original_lines}

    judge = [r for r in load_jsonl(data_path("evaluation-top5.jsonl"))
             if r["category"] == 1]
    flagged = [r for r in judge if r.get("picked_canonical") is not None]
    todo = [r for r in flagged if r["issue"] not in existing]

    pairs = {}
    for p in load_jsonl(data_path("evaluation-top5-cat1-pairs.jsonl")):
        pairs[(p["query"], p["candidate"])] = p

    qdocs, qtitles = docs_and_titles(data_path("norm-eval-cat1.jsonl"))
    cdocs, ctitles = docs_and_titles(data_path("norm-pile2.jsonl"))

    rows, missing_pair = [], []
    for r in todo:
        q, picked = r["issue"], r["picked_canonical"]
        pair = pairs.get((q, picked))
        if pair is None:
            missing_pair.append((q, picked))
        rows.append({
            "issue": q,
            "issue_url": URL.format(q),
            "issue_title": qtitles.get(q, ""),
            "issue_doc": qdocs.get(q, "")[:QUERY_DOC_CAP],
            "picked_canonical": picked,
            "picked_url": URL.format(picked),
            "picked_title": ctitles.get(picked, ""),
            "picked_doc": cdocs.get(picked, "")[:PICKED_DOC_CAP],
            "picked_rank": pair["rank"] if pair else None,
            "picked_score": pair["embedding_score"] if pair else None,
            "judge_confidence": r.get("confidence"),
            "judge_evidence": r.get("evidence"),
            "human_verdict": "",
            "human_notes": "",
        })

    random.Random(SEED).shuffle(rows)

    print(f"flagged Category-1 controls : {len(flagged)}")
    print(f"already in review file      : {len(existing)}")
    print(f"to append                   : {len(rows)}")
    if missing_pair:
        print(f"  WARN no pair row for {len(missing_pair)}: {missing_pair[:5]}")
    for row in rows[:5]:
        print(f"    #{row['issue']} -> #{row['picked_canonical']} "
              f"rank {row['picked_rank']} conf {row['judge_confidence']}")
    if len(rows) > 5:
        print(f"    ... and {len(rows) - 5} more")

    if args.dry_run:
        print("\ndry run: nothing written")
        return
    if not rows:
        print("\nnothing to append")
        return

    tmp = REVIEW + ".tmp"
    with open(tmp, "w") as fh:
        fh.writelines(original_lines)
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    os.replace(tmp, REVIEW)
    print(f"\nappended {len(rows)} rows -> {REVIEW} "
          f"({len(original_lines) + len(rows)} total)")
    print('fill in "human_verdict": "duplicate" | "not duplicate" | "insufficient information"')
    print('then re-run: build_label_corrections.py && score_with_corrections.py')


if __name__ == "__main__":
    main()
