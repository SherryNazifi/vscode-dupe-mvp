"""Threshold sweep over same_bug_score under three input-quality gating variants.

  V1 none        - no gating; every judged pair counts
  V2 both_sides  - drop a pair if EITHER side is degenerate (the `degenerate` field)
  V3 query_only  - drop a pair only if the QUERY is degenerate; keep thin candidates

Degeneracy comes from the deterministic rules in analyze_cat1_degenerate.py.

Cat-1 contains no true canonical duplicates, so every flagged pair there is a
false positive. Cat-3 carries the true canonicals, so it supplies precision and
recall. Each variant is scored on its own surviving population — gating changes
the denominator, which is the point of the comparison.

Read-only; writes data/analysis/threshold-sweep-gating.{json,md,csv}.
"""
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_cat1_degenerate import DATA, OUT_DIR, assess, load, pct  # noqa: E402

THRESHOLDS = [0.50, 0.60, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
VARIANTS = ["none", "both_sides", "query_only"]
ISSUE_SOURCES = ["pile1.jsonl", "pile2.jsonl", "_eval_cat1_raw.jsonl"]


def keep(row, variant):
    if variant == "none":
        return True
    if variant == "query_only":
        return not row["_q_deg"]
    return not (row["_q_deg"] or row["_c_deg"])


def cat1_row(rows, t, totals=None):
    """False-positive view: every Cat-1 pair is a non-duplicate."""
    flagged = [r for r in rows if r["same_bug_score"] >= t]
    byq = defaultdict(list)
    for r in rows:
        byq[r["query"]].append(r)
    q_flagged = sum(1 for v in byq.values() if any(r["same_bug_score"] >= t for r in v))
    out = {
        "pairs": len(rows),
        "fp_pairs": len(flagged),
        "fp_pair_rate": pct(len(flagged), len(rows)),
        "queries": len(byq),
        "queries_with_fp": q_flagged,
        "query_fp_rate": pct(q_flagged, len(byq)),
    }
    if totals:
        # Absolute view: share of the FULL ungated Cat-1 set that still produces a
        # false positive. Pairs the gate removed are never served, so they cannot.
        out["fp_pair_rate_absolute"] = pct(len(flagged), totals["pairs"])
        out["query_fp_rate_absolute"] = pct(q_flagged, totals["queries"])
    return out


def cat3_row(rows, t, truth_q_all=None):
    """Precision / recall view against is_true_canonical."""
    byq = defaultdict(list)
    for r in rows:
        byq[r["query"]].append(r)
    truth_q = {q for q, v in byq.items() if any(r["is_true_canonical"] for r in v)}
    flagged = [r for r in rows if r["same_bug_score"] >= t]
    tp = [r for r in flagged if r["is_true_canonical"]]
    fp = len(flagged) - len(tp)
    hit_q = {q for q, v in byq.items()
             if any(r["is_true_canonical"] and r["same_bug_score"] >= t for r in v)}
    # Absolute recall: denominator is every truth query in the UNGATED set, so a
    # query removed by the gate counts as a miss. Comparable across variants.
    abs_rec = (len(hit_q) / len(truth_q_all)) if truth_q_all else None
    prec = len(tp) / len(flagged) if flagged else None
    rec = len(hit_q) / len(truth_q) if truth_q else None
    f1 = (2 * prec * rec / (prec + rec)) if prec and rec else 0.0
    return {
        "pairs": len(rows),
        "queries": len(byq),
        "queries_with_truth": len(truth_q),
        "true_pairs_available": sum(1 for r in rows if r["is_true_canonical"]),
        "flagged_pairs": len(flagged),
        "tp": len(tp),
        "fp": fp,
        "precision": round(prec, 4) if prec is not None else None,
        "recall_at5": round(rec, 4) if rec is not None else None,
        "recall_absolute": round(abs_rec, 4) if abs_rec is not None else None,
        "f1": round(f1, 4),
    }


def main():
    issues = {}
    for src in ISSUE_SOURCES:
        issues.update(load(os.path.join(DATA, src)))
    cache = {}

    def deg(num):
        if num not in cache:
            cache[num] = assess(issues.get(num, {}))["insufficient_content"]
        return cache[num]

    data = {}
    for cat, name in (("cat1", "evaluation-top5-cat1-pairs.jsonl"),
                      ("cat3", "evaluation-top5-cat3-pairs.jsonl")):
        rows = [json.loads(l) for l in open(os.path.join(DATA, name)) if l.strip()]
        for r in rows:
            r["_q_deg"] = deg(r["query"])
            r["_c_deg"] = deg(r["candidate"])
        data[cat] = rows

    cat1_totals = {"pairs": len(data["cat1"]),
                   "queries": len({r["query"] for r in data["cat1"]})}
    truth_q_all = {r["query"] for r in data["cat3"] if r["is_true_canonical"]}
    out = {"thresholds": THRESHOLDS, "truth_queries_total": len(truth_q_all), "variants": {}}
    for v in VARIANTS:
        c1 = [r for r in data["cat1"] if keep(r, v)]
        c3 = [r for r in data["cat3"] if keep(r, v)]
        out["variants"][v] = {
            "population": {
                "cat1_pairs": len(c1), "cat1_queries": len({r["query"] for r in c1}),
                "cat3_pairs": len(c3), "cat3_queries": len({r["query"] for r in c3}),
                "cat3_true_pairs": sum(1 for r in c3 if r["is_true_canonical"]),
                "cat1_pairs_dropped": len(data["cat1"]) - len(c1),
                "cat3_pairs_dropped": len(data["cat3"]) - len(c3),
                "cat3_true_pairs_dropped": sum(1 for r in data["cat3"] if r["is_true_canonical"])
                                           - sum(1 for r in c3 if r["is_true_canonical"]),
            },
            "cat1": {f"{t:.2f}": cat1_row(c1, t, cat1_totals) for t in THRESHOLDS},
            "cat3": {f"{t:.2f}": cat3_row(c3, t, truth_q_all) for t in THRESHOLDS},
        }

    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "threshold-sweep-gating.json"), "w") as fh:
        json.dump(out, fh, indent=2)

    csv_lines = ["variant,threshold,cat1_pairs,cat1_fp_pairs,cat1_fp_pair_rate,cat1_queries,"
                 "cat1_queries_with_fp,cat1_query_fp_rate,cat1_query_fp_rate_absolute,cat3_pairs,cat3_flagged,cat3_tp,cat3_fp,"
                 "cat3_precision,cat3_recall_at5,cat3_recall_absolute,cat3_f1"]
    lines = []
    for v in VARIANTS:
        p = out["variants"][v]["population"]
        lines.append(f"\n=== V{VARIANTS.index(v) + 1}  {v}")
        lines.append(f"  population: cat1 {p['cat1_pairs']} pairs / {p['cat1_queries']} queries "
                     f"(dropped {p['cat1_pairs_dropped']}) | cat3 {p['cat3_pairs']} pairs / "
                     f"{p['cat3_queries']} queries, {p['cat3_true_pairs']} true canonicals "
                     f"(dropped {p['cat3_pairs_dropped']} pairs incl. {p['cat3_true_pairs_dropped']} true)")
        lines.append("   thr | CAT1 fp_pairs   rate | queries w/ fp   rate | CAT3 flag  tp  fp |"
                     "  prec  recall    f1  absRec")
        for t in THRESHOLDS:
            k = f"{t:.2f}"
            a, b = out["variants"][v]["cat1"][k], out["variants"][v]["cat3"][k]
            lines.append(f"  {t:.2f} | {a['fp_pairs']:>8}/{a['pairs']:<5} {a['fp_pair_rate']:>5}% |"
                         f" {a['queries_with_fp']:>7}/{a['queries']:<4} {a['query_fp_rate']:>5}% |"
                         f" {b['flagged_pairs']:>7} {b['tp']:>3} {b['fp']:>3} |"
                         f" {b['precision'] if b['precision'] is not None else 0:>5.3f}"
                         f" {b['recall_at5']:>6.3f} {b['f1']:>6.3f} {b['recall_absolute']:>6.3f}")
            csv_lines.append(",".join(map(str, [
                v, k, a["pairs"], a["fp_pairs"], a["fp_pair_rate"], a["queries"],
                a["queries_with_fp"], a["query_fp_rate"], a["query_fp_rate_absolute"], b["pairs"], b["flagged_pairs"],
                b["tp"], b["fp"], b["precision"], b["recall_at5"], b["recall_absolute"],
                b["f1"]])))

    # Iso-recall: for each absolute-recall level, the cheapest threshold per variant.
    lines.append("\n=== ISO-RECALL COMPARISON (absolute recall vs Cat-1 false positives,")
    lines.append("    both measured against the full ungated sets: 67 truth queries / 200 Cat-1 queries)")
    lines.append("  absRec | variant     | thr  | cat1 FP queries /200 | cat1 FP pairs /1000 | cat3 precision")
    for target in (0.85, 0.80, 0.75, 0.70, 0.65, 0.60):
        for v in VARIANTS:
            best = None
            for t in THRESHOLDS:
                k = f"{t:.2f}"
                b = out["variants"][v]["cat3"][k]
                if b["recall_absolute"] is not None and b["recall_absolute"] >= target:
                    best = (t, k, b)          # keep the highest threshold still meeting it
            if not best:
                lines.append(f"   {target:.2f} | {v:<11} | ---- | recall unreachable")
                continue
            t, k, b = best
            a = out["variants"][v]["cat1"][k]
            lines.append(f"   {target:.2f} | {v:<11} | {t:.2f} | {a['queries_with_fp']:>6} "
                         f"({a['query_fp_rate_absolute']:>5}%)      | {a['fp_pairs']:>5} "
                         f"({a['fp_pair_rate_absolute']:>5}%)     | {b['precision']:.3f}"
                         f"  [absRec {b['recall_absolute']:.3f}]")
        lines.append("")

    with open(os.path.join(OUT_DIR, "threshold-sweep-gating.csv"), "w") as fh:
        fh.write("\n".join(csv_lines) + "\n")
    report = "\n".join(lines)
    with open(os.path.join(OUT_DIR, "threshold-sweep-gating.md"), "w") as fh:
        fh.write("# Threshold sweep x gating variant\n\n```\n" + report + "\n```\n")
    print(report)


if __name__ == "__main__":
    main()
