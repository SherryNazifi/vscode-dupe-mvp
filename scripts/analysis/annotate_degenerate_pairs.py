"""Annotate every Cat-1 and Cat-3 evaluation pair with a `degenerate` flag.

Reuses the deterministic input-quality rules from analyze_cat1_degenerate.py
(R1 empty body, R2 title-only, R3 <=5 meaningful words, R4 <25 useful chars,
R5 unfilled template). A pair is degenerate when either side trips any rule.

Annotation is written back into the evaluation files in place (atomically, via a
temp file + replace): each row keeps its original fields and gains `degenerate`.
Re-running is idempotent.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_cat1_degenerate import DATA, data_path, rel, OUT_DIR, assess, load, pct  # noqa: E402

FILES = [
    ("cat1", "evaluation-top5-cat1-pairs.jsonl"),
    ("cat3", "evaluation-top5-cat3-pairs.jsonl"),
]
ISSUE_SOURCES = ["pile1.jsonl", "pile2.jsonl", "_eval_cat1_raw.jsonl"]


def main():
    issues = {}
    for src in ISSUE_SOURCES:
        issues.update(load(data_path(src)))

    cache = {}

    def feat(num):
        if num not in cache:
            cache[num] = assess(issues.get(num, {}))
        return cache[num]

    os.makedirs(OUT_DIR, exist_ok=True)
    results = {}

    for cat, name in FILES:
        rows = [json.loads(l) for l in open(data_path(name)) if l.strip()]
        src_path = data_path(name)
        tmp_path = src_path + ".tmp"
        deg = 0
        rule_counts = {}
        side_counts = {"query_only": 0, "candidate_only": 0, "both": 0}
        with open(tmp_path, "w") as fh:
            for p in rows:
                q, c = feat(p["query"]), feat(p["candidate"])
                reasons = []
                if q["insufficient_content"]:
                    reasons.append("query: " + ",".join(q["rules_fired"]))
                if c["insufficient_content"]:
                    reasons.append("candidate: " + ",".join(c["rules_fired"]))
                row = dict(p)
                row["degenerate"] = bool(reasons)
                fh.write(json.dumps(row) + "\n")
                if row["degenerate"]:
                    deg += 1
                    if q["insufficient_content"] and c["insufficient_content"]:
                        side_counts["both"] += 1
                    elif q["insufficient_content"]:
                        side_counts["query_only"] += 1
                    else:
                        side_counts["candidate_only"] += 1
                    for side in (q, c):
                        for rule in side["rules_fired"]:
                            rule_counts[rule] = rule_counts.get(rule, 0) + 1
        deg_issues = sum(1 for n, f in cache.items() if f["insufficient_content"]
                         and n in {p["query"] for p in rows} | {p["candidate"] for p in rows})
        os.replace(tmp_path, src_path)
        results[cat] = {
            "file": name,
            "total_pairs": len(rows),
            "degenerate": deg,
            "degenerate_pct": pct(deg, len(rows)),
            "non_degenerate": len(rows) - deg,
            "non_degenerate_pct": pct(len(rows) - deg, len(rows)),
            "degenerate_side": side_counts,
            "distinct_issues": len({p["query"] for p in rows} | {p["candidate"] for p in rows}),
            "distinct_degenerate_issues": deg_issues,
            "rule_fire_counts_sides": dict(sorted(rule_counts.items())),
        }

    summary_path = os.path.join(OUT_DIR, "degenerate-pairs-summary.json")
    with open(summary_path, "w") as fh:
        json.dump(results, fh, indent=2)

    for cat, r in results.items():
        print(f"=== {cat.upper()}  ({rel(data_path(r['file']))})")
        print(f"  total pairs        : {r['total_pairs']}")
        print(f"  degenerate         : {r['degenerate']} ({r['degenerate_pct']}%)")
        print(f"  non-degenerate     : {r['non_degenerate']} ({r['non_degenerate_pct']}%)")
        print(f"  degenerate side    : query-only {r['degenerate_side']['query_only']}, "
              f"candidate-only {r['degenerate_side']['candidate_only']}, "
              f"both {r['degenerate_side']['both']}")
        print(f"  distinct issues    : {r['distinct_degenerate_issues']}/{r['distinct_issues']} degenerate")
        print(f"  rule fires (sides) : " + ", ".join(f"{k}={v}" for k, v in r["rule_fire_counts_sides"].items()))
        print(f"  annotated in place : {rel(data_path(r['file']))}")
    tot = sum(r["total_pairs"] for r in results.values())
    dg = sum(r["degenerate"] for r in results.values())
    print(f"=== COMBINED: {dg}/{tot} degenerate ({pct(dg, tot)}%)")
    print("wrote", summary_path)


if __name__ == "__main__":
    main()
