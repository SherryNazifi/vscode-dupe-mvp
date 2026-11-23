"""Compare the baseline judge prompt against the taxonomy-rubric prompt.

before : data/judge_runs/evaluation-top5.jsonl          (production prompt)
after  : data/judge_runs/evaluation-top5-rubric.jsonl   (prompts/rubric-judge-top5.txt)

Same candidates, same model, same top-5, same output schema — the prompt is the
only difference, so the comparison is paired: every issue is judged by both
prompts, and the informative rows are the ones where they DISAGREE. Two accuracy
percentages with overlapping intervals cannot separate anything at n=67, so the
headline test is exact McNemar on the discordant rows.

Category 3  accuracy among rows whose true canonical was retrieved in the top-5,
            scored raw and corrected through data/ground_truth/label_corrections.jsonl
Category 1  flags on non-duplicate controls, raw and corrected — a flag on a
            control the human census confirmed IS a duplicate is not an error
Category 4  near-empty issues: abstention behaviour, the clearest test of the
            rubric's Step 1

Read-only.

Usage:
  compare_prompt_ab.py [--after data/judge_runs/evaluation-top5-rubric.jsonl] [--gt-defective credit|drop]
"""
import argparse
import json
import math
import os
import sys
from collections import Counter
from math import comb

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, 100 * (c - h)), min(100.0, 100 * (c + h))


def fmt(k, n):
    if not n:
        return f"{'n/a':>21}"
    lo, hi = wilson(k, n)
    return f"{k:>3}/{n:<3} {100 * k / n:5.1f}% [{lo:4.1f},{hi:4.1f}]"


def mcnemar_exact(b, c):
    m = b + c
    if m == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(m, i) for i in range(0, min(b, c) + 1)) / 2 ** m)


def verdict_of(r):
    return str(r.get("verdict", "")).strip().lower()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--before", default=data_path("evaluation-top5.jsonl"))
    ap.add_argument("--after", default=data_path("evaluation-top5-rubric.jsonl"))
    ap.add_argument("--gt-defective", choices=["credit", "drop"], default="credit")
    args = ap.parse_args()

    corr = {(r["eval_set"], r["issue"]): r
            for r in load_jsonl(data_path("label_corrections.jsonl"))}
    cands = {r["number"]: r for r in load_jsonl(data_path("evaluation-candidates.jsonl"))}

    A = {(r["category"], r["issue"]): r for r in load_jsonl(args.before)}
    B = {(r["category"], r["issue"]): r for r in load_jsonl(args.after)}
    if not B:
        print(f"no rubric results at {args.after}")
        return
    shared = sorted(set(A) & set(B))

    print("Prompt A/B — baseline vs taxonomy rubric")
    print(f"  before : {os.path.relpath(args.before, ROOT)}  ({len(A)} rows)")
    print(f"  after  : {os.path.relpath(args.after, ROOT)}  ({len(B)} rows)")
    print(f"  paired : {len(shared)} issues judged by both "
          f"{dict(Counter(c for c, _ in shared))}")
    missing = sorted(set(A) - set(B))
    if missing:
        print(f"  NOTE {len(missing)} issue(s) not yet in the rubric run — excluded "
              f"{dict(Counter(c for c, _ in missing))}")

    # ---------------- Category 3: accuracy ----------------
    c3 = [i for cat, i in shared if cat == 3]
    c3 = [i for i in c3
          if set(cands[i]["true_canonical"] or []) &
             {c["number"] for c in cands[i]["candidates"][:5]}]

    def correct(i, r, use_corr):
        truths = set(cands[i]["true_canonical"] or [])
        picked = r.get("picked_canonical")
        hit = picked is not None and picked in truths
        if not use_corr:
            return hit
        c = corr.get(("cat3_top20", i))
        effect = c["effect"] if c else "none"
        if effect == "accept_additional":
            return picked is not None and picked in (truths | set(c["accepted_canonicals"]))
        if effect == "gt_defective":
            return None if args.gt_defective == "drop" else True
        return hit

    print(f"\nCATEGORY 3 — accuracy among the {len(c3)} rows whose canonical is in top-5")
    print(f"  {'scoring':<12}{'before':>22}{'after':>22}   fixed/broken   McNemar p")
    print("  " + "-" * 84)
    for label, use in (("raw", False), ("corrected", True)):
        ka = kb = n = fixed = broken = 0
        for i in c3:
            ra, rb = correct(i, A[(3, i)], use), correct(i, B[(3, i)], use)
            if ra is None or rb is None:
                continue
            n += 1; ka += ra; kb += rb
            fixed += (rb and not ra); broken += (ra and not rb)
        p = mcnemar_exact(fixed, broken)
        print(f"  {label:<12}{fmt(ka, n):>22}{fmt(kb, n):>22}   +{fixed:<2}/ -{broken:<3}"
              f"   p={p:.4f}{'  *' if p < 0.05 else ''}")

    # ---------------- Category 1: false positives ----------------
    c1 = [i for cat, i in shared if cat == 1]

    def flag_kind(i, r):
        if r.get("picked_canonical") is None:
            return None
        c = corr.get(("cat1_top5", i))
        if c is None:
            return "unreviewed"
        return {"control_is_duplicate": "real_dup", "unjudgeable": "unjudgeable"}.get(
            c["effect"], "fp")

    print(f"\nCATEGORY 1 — flags on the {len(c1)} non-duplicate controls (lower is better)")
    print(f"  {'scoring':<12}{'before':>22}{'after':>22}   dropped/added  McNemar p")
    print("  " + "-" * 84)
    for label, counted in (("raw", {"fp", "real_dup", "unjudgeable", "unreviewed"}),
                           ("corrected", {"fp", "unreviewed"})):
        ka = kb = dropped = added = 0
        for i in c1:
            fa = flag_kind(i, A[(1, i)]) in counted
            fb = flag_kind(i, B[(1, i)]) in counted
            ka += fa; kb += fb
            dropped += (fa and not fb); added += (fb and not fa)
        p = mcnemar_exact(dropped, added)
        print(f"  {label:<12}{fmt(ka, len(c1)):>22}{fmt(kb, len(c1)):>22}   -{dropped:<2}/ +{added:<3}"
              f"   p={p:.4f}{'  *' if p < 0.05 else ''}")
    print("    raw counts every flag; corrected drops the flags the human census confirmed")
    print("    are real duplicates or unjudgeable inputs")

    # how each arm treats the controls the census called unjudgeable / duplicate
    for kind, name in (("unjudgeable", "unjudgeable"), ("real_dup", "real duplicates")):
        ids = [i for i in c1 if (corr.get(("cat1_top5", i)) or {}).get("effect") ==
               ("unjudgeable" if kind == "unjudgeable" else "control_is_duplicate")]
        if not ids:
            continue
        print(f"\n  of the {len(ids)} controls the census called {name}:")
        for lbl, R in (("before", A), ("after", B)):
            mix = Counter(verdict_of(R[(1, i)]) for i in ids)
            print(f"    {lbl:<8}" + ", ".join(f"{k or '(blank)'}={v}" for k, v in sorted(mix.items())))

    # ---------------- Category 4: abstention ----------------
    c4 = [i for cat, i in shared if cat == 4]
    if c4:
        print(f"\nCATEGORY 4 — near-empty issues ({len(c4)}): the Step 1 abstain test")
        print(f"  {'':<12}{'abstained':>22}{'flagged a duplicate':>24}")
        for lbl, R in (("before", A), ("after", B)):
            ab = sum(1 for i in c4 if "insufficient" in verdict_of(R[(4, i)]))
            fl = sum(1 for i in c4 if R[(4, i)].get("picked_canonical") is not None)
            print(f"  {lbl:<12}{fmt(ab, len(c4)):>22}{fmt(fl, len(c4)):>24}")
        ab_a = {i for i in c4 if "insufficient" in verdict_of(A[(4, i)])}
        ab_b = {i for i in c4 if "insufficient" in verdict_of(B[(4, i)])}
        print(f"    paired: +{len(ab_b - ab_a)} newly abstained / -{len(ab_a - ab_b)} stopped "
              f"abstaining, McNemar p={mcnemar_exact(len(ab_b - ab_a), len(ab_a - ab_b)):.4f}")

    # ---------------- verdict + confidence shifts ----------------
    print("\nVERDICT MIX")
    for cat in sorted({c for c, _ in shared}):
        ids = [i for c, i in shared if c == cat]
        print(f"  category {cat} (n={len(ids)})")
        for lbl, R in (("before", A), ("after", B)):
            mix = Counter(verdict_of(R[(cat, i)]) for i in ids)
            print(f"    {lbl:<8}" + ", ".join(f"{k or '(blank)'}={v}" for k, v in sorted(mix.items())))
    print("\nCONFIDENCE (mean over paired rows)")
    for cat in sorted({c for c, _ in shared}):
        ids = [i for c, i in shared if c == cat]
        ms = []
        for R in (A, B):
            vals = [R[(cat, i)].get("confidence") for i in ids]
            vals = [v for v in vals if isinstance(v, (int, float))]
            ms.append(sum(vals) / len(vals) if vals else float("nan"))
        print(f"  category {cat}: before {ms[0]:.3f} -> after {ms[1]:.3f}")


if __name__ == "__main__":
    main()
