"""Review sheet for the deep-canonical oracle misses.

The 10 of 15 queries where the judge still failed with the true canonical placed
at position 1-3 of a 5-candidate window (see oracle_deep_canonical.py). Each row
carries the query, the TRUE canonical and what the judge picked instead, with full
documents so the pair can be checked by hand.

`prior_review_label` is the label this issue already carries in
data/ground_truth/label_corrections.jsonl — included so the earlier adjudication can be
verified, not to pre-judge. `human_verdict` / `human_notes` are left blank.

Output: data/analysis/deep-canonical-failures.jsonl
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401
URL = "https://github.com/microsoft/vscode/issues/{}"


def load(path, key="number"):
    with open(path) as fh:
        return {json.loads(l)[key]: json.loads(l) for l in fh if l.strip()}


def main():
    oracle = [json.loads(l) for l in
              open(data_path("oracle-deep-canonical.jsonl")) if l.strip()]
    p1 = load(data_path("norm-pile1.jsonl"))
    p2 = load(data_path("norm-pile2.jsonl"))
    corr = {r["issue"]: r for r in
            (json.loads(l) for l in open(data_path("label_corrections.jsonl")))
            if r["eval_set"] == "cat3_top20"}

    def doc(n):
        r = p2.get(n) or p1.get(n) or {}
        return r.get("document") or r.get("title") or ""

    def title(n):
        r = p2.get(n) or p1.get(n) or {}
        return r.get("title") or ""

    out_path = data_path("deep-canonical-failures.jsonl")
    rows = [r for r in oracle if not r["picked_is_correct"]]
    with open(out_path, "w") as fh:
        for r in sorted(rows, key=lambda r: r["issue"]):
            q, tc, pk = r["issue"], r["oracle_canonical"], r["picked_canonical"]
            fh.write(json.dumps({
                "issue": q,
                "issue_url": URL.format(q),
                "issue_title": title(q),
                "issue_doc": doc(q),

                "true_canonical": tc,
                "true_canonical_all": r.get("true_canonical"),
                "true_canonical_url": URL.format(tc),
                "true_canonical_title": title(tc),
                "true_canonical_doc": doc(tc),
                "true_canonical_original_rank": r["original_retrieval_rank"],
                "true_canonical_position_shown": r["oracle_position_shown"],

                "picked_canonical": pk,
                "picked_url": URL.format(pk) if pk else None,
                "picked_title": title(pk) if pk else None,
                "picked_doc": doc(pk) if pk else None,
                "picked_position_shown": r["picked_position_shown"],

                "judge_verdict": r["verdict"],
                "judge_confidence": r["confidence"],
                "judge_evidence": r["evidence"],
                "window_shown": r["window_shown"],

                "prior_review_label": (corr.get(q) or {}).get("label"),
                "prior_review_notes": (corr.get(q) or {}).get("evidence"),

                "human_verdict": "",
                "human_notes": "",
            }, ensure_ascii=False) + "\n")

    print(f"wrote {out_path}: {len(rows)} rows")
    for r in sorted(rows, key=lambda r: r["issue"]):
        print(f"  #{r['issue']} -> true #{r['oracle_canonical']} "
              f"(orig rank {r['original_retrieval_rank']}, shown pos {r['oracle_position_shown']}) | "
              f"judge {r['verdict']}"
              + (f" picked #{r['picked_canonical']}" if r['picked_canonical'] else "")
              + f" | prior: {(corr.get(r['issue']) or {}).get('label')}")


if __name__ == "__main__":
    main()
