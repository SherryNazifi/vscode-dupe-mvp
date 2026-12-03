"""Score the judge arms on the 49 blind pairs. No API calls.

Arm A: judge_blind_pairs_text_only.py  -> judge-text-only-blind-pairs.jsonl (issue texts only)
Arm B: judge_blind_pairs_with_fix.py   -> judge-with-fix-blind-pairs.jsonl  (+ fix diff, 150 lines)
The arms differ only in the fix diff: same model, prompt, truncation, question, schema.

Main comparison: Arm A vs Arm B, paired, exact McNemar on correctness.
Secondary: each arm vs the blind fix-transfer review (Claude session). Model,
instructions and the question asked differ there, so it is not a one-variable test.

Inputs:
  --arm-a, --arm-b  (defaults above, in data/fix_transfer/)
  --verdicts  ~/Downloads/blind-review/fix-transfer-blind-verdicts.jsonl
  --key       ~/Documents/vscode-dupe-key/fix-transfer-blind-key.jsonl
Output: data/fix_transfer/judge-baseline-results.md

Decision rules (fixed before the run):
  judge says "same bug"     same_bug_score >= 0.90 and not insufficient_information
                            (0.90 = the project's gate, calibration_baseline.py GATE_T)
  judge cannot evaluate     insufficient_information is true, or no score
  blind review "transfers"  verdict == transfers; cannot evaluate = verdict unclear
  Sensitivity: judge threshold 0.50.
A call is correct when it matches the key (positive for a duplicate, negative for a
non-duplicate). McNemar sets: (a) pairs both methods could evaluate; (b) all 49 with
"cannot evaluate" counted as wrong.
Threshold-free: AUC of same_bug_score, duplicate vs non-duplicate (Mann-Whitney).
"""
import argparse
import json
import math
import os
import sys

from scipy.stats import binomtest, fisher_exact, mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from paths import data_path  # noqa: E402

GATE, LOOSE = 0.90, 0.50


def jl(path):
    return [json.loads(l) for l in open(os.path.expanduser(path)) if l.strip()]


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def fmt(k, n):
    if n == 0:
        return "0/0"
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {100*k/n:.0f}% ({100*lo:.0f}–{100*hi:.0f}%)"


def pfmt(p):
    return "n/a" if p != p else ("< 0.0001" if p < 1e-4 else f"{p:.4f}" if p < 0.01 else f"{p:.3f}")


def fisher(k1, n1, k2, n2):
    return fisher_exact([[k1, n1 - k1], [k2, n2 - k2]])[1] if n1 and n2 else float("nan")


def mcnemar(b, c):
    return binomtest(b, b + c, 0.5).pvalue if b + c else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm-a", default=data_path("judge-text-only-blind-pairs.jsonl"))
    ap.add_argument("--arm-b", default=data_path("judge-with-fix-blind-pairs.jsonl"))
    ap.add_argument("--verdicts", default="~/Downloads/blind-review/fix-transfer-blind-verdicts.jsonl")
    ap.add_argument("--key", default="~/Documents/vscode-dupe-key/fix-transfer-blind-key.jsonl")
    ap.add_argument("--out", default=data_path("judge-baseline-results.md"))
    a = ap.parse_args()

    K = {r["pair_id"]: r for r in jl(a.key)}
    V = {r["pair_id"]: r for r in jl(a.verdicts)}
    arms = {"A": {r["pair_id"]: r for r in jl(a.arm_a)}, "B": {r["pair_id"]: r for r in jl(a.arm_b)}}
    for name, J in arms.items():
        miss = sorted(set(K) - set(J))
        if miss:
            sys.exit(f"Arm {name} is missing {len(miss)} pairs: {miss[:5]}")

    rows = []
    for p in sorted(K):
        r = {"pair_id": p, "dup": K[p]["is_duplicate"], "sim": K[p]["similarity"],
             "B_review_na": V[p]["verdict"] == "unclear", "B_review_pos": V[p]["verdict"] == "transfers",
             "review_verdict": V[p]["verdict"]}
        for name, J in arms.items():
            s = J[p]["same_bug_score"]
            na = J[p]["insufficient_information"] or s is None
            r[f"{name}_score"] = s
            r[f"{name}_na"] = na
            r[f"{name}_pos"] = (not na) and s >= GATE
            r[f"{name}_pos_loose"] = (not na) and s >= LOOSE
        rows.append(r)

    def group_table(pos, na, label):
        L = [f"| Group | n | cannot evaluate | {label} / evaluable | {label} / all pairs |",
             "|---|---:|---:|---|---|"]
        st = {}
        for g, name in ((True, "duplicate"), (False, "non_duplicate")):
            G = [r for r in rows if r["dup"] == g]
            u = sum(r[na] for r in G)
            k = sum(r[pos] for r in G)
            st[g] = (k, len(G) - u, len(G))
            L.append(f"| {name} | {len(G)} | {u} | {fmt(k, len(G) - u)} | {fmt(k, len(G))} |")
        (k1, e1, n1), (k2, e2, n2) = st[True], st[False]
        L += ["", f"Fisher's exact p = {pfmt(fisher(k1, e1, k2, e2))} (evaluable); "
              f"{pfmt(fisher(k1, n1, k2, n2))} (all pairs).", ""]
        return L

    def correct(r, pos, na):
        return (not r[na]) and (r[pos] == r["dup"])

    def paired(x, y, xname, yname, loose=False):
        """McNemar rows for method x vs method y."""
        xp = f"{x}_pos_loose" if loose and x in arms else f"{x}_pos"
        yp = f"{y}_pos_loose" if loose and y in arms else f"{y}_pos"
        both = [r for r in rows if not r[f"{x}_na"] and not r[f"{y}_na"]]
        out = []
        for label, S, na_wrong in (("both evaluable", both, False), ("all 49, cannot-evaluate = wrong", rows, True)):
            xc = [correct(r, xp, f"{x}_na") for r in S]
            yc = [correct(r, yp, f"{y}_na") for r in S]
            b = sum(p and not q for p, q in zip(xc, yc))
            c = sum(q and not p for p, q in zip(xc, yc))
            out.append(f"| {label}{' (judge >= 0.50)' if loose else ''} | {len(S)} | {fmt(sum(xc), len(S))} | "
                       f"{fmt(sum(yc), len(S))} | {b} | {c} | {pfmt(mcnemar(b, c))} |")
        return [f"| Set | n | {xname} correct | {yname} correct | {xname}-only | {yname}-only | McNemar p |",
                "|---|---:|---|---|---:|---:|---|"] + out

    L = ["# Judge baseline: text only (Arm A) vs text + fix diff (Arm B)", "",
         "Generated by `scripts/fix_transfer/score_judge_baseline.py`. Judge = `gpt-5.4-mini` with the "
         "pipeline per-pair prompt and truncation. Arm B adds only the fix diff for the fixed issue "
         "(150 lines, diff only; the blind sheet showed full diffs plus PR title and description).", "",
         "## What each outcome would mean (stated before the run)", "",
         "Main comparison, Arm A vs Arm B (one variable: the fix diff):",
         "- **B clearly more accurate** (McNemar p < 0.05, discordant pairs mostly favour B): for this "
         "judge, seeing the fix adds information the issue texts do not.",
         "- **No significant difference**: the fix adds little for this judge, or the effect is too "
         "small for 49 pairs. With few discordant pairs that is \"not shown\", not \"equal\".",
         "- **A clearly more accurate**: the diff distracts the judge, or pulls it toward \"one fix "
         "touches both\" (a co-fix) instead of \"same bug\".",
         "Secondary, each arm vs the blind Claude review: model, instructions and question all differ, "
         "so a gap there cannot be pinned on the fix.", ""]

    L += [f"## 1. Same bug (score >= {GATE}) by group", "", "### Arm A (text only)", ""]
    L += group_table("A_pos", "A_na", "same bug")
    L += ["### Arm B (text + fix diff)", ""] + group_table("B_pos", "B_na", "same bug")
    L += [f"### Sensitivity, threshold {LOOSE}", "", "Arm A:", ""] + group_table("A_pos_loose", "A_na", "same bug")
    L += ["Arm B:", ""] + group_table("B_pos_loose", "B_na", "same bug")
    L += ["### Blind fix-transfer review (reference)", ""] + group_table("B_review_pos", "B_review_na", "transfers")

    L += ["## 2. Scores, threshold-free", "", "| Arm | AUC | Mann-Whitney p | median dup | median non-dup |",
          "|---|---:|---|---:|---:|"]
    for name in arms:
        d = sorted(r[f"{name}_score"] for r in rows if r["dup"] and r[f"{name}_score"] is not None)
        n = sorted(r[f"{name}_score"] for r in rows if not r["dup"] and r[f"{name}_score"] is not None)
        u = mannwhitneyu(d, n, alternative="two-sided")
        L.append(f"| {name} | {u.statistic / (len(d) * len(n)):.2f} | {pfmt(u.pvalue)} | "
                 f"{d[len(d)//2]:.2f} | {n[len(n)//2]:.2f} |")
    L.append("")

    L += ["## 3. Main comparison: Arm A vs Arm B (paired, exact McNemar)", "",
          "Correct = the call matches the key. McNemar uses only pairs where exactly one arm is correct.", ""]
    L += paired("A", "B", "Arm A", "Arm B") + paired("A", "B", "Arm A", "Arm B", loose=True)[2:] + [""]
    L += ["Pairs where the arms differ in correctness (threshold 0.90):", ""]
    for r in rows:
        ca, cb = correct(r, "A_pos", "A_na"), correct(r, "B_pos", "B_na")
        if ca != cb:
            sa = "n/a" if r["A_score"] is None else f"{r['A_score']:.2f}"
            sb = "n/a" if r["B_score"] is None else f"{r['B_score']:.2f}"
            L.append(f"- {r['pair_id']} ({'duplicate' if r['dup'] else 'non-duplicate'}, sim {r['sim']:.3f}): "
                     f"A {sa}{' (insufficient)' if r['A_na'] else ''} {'right' if ca else 'wrong'}; "
                     f"B {sb}{' (insufficient)' if r['B_na'] else ''} {'right' if cb else 'wrong'}")
    L.append("")

    L += ["## 4. Secondary: each arm vs the blind fix-transfer review", "",
          "Not a one-variable comparison: the review used a different model, different instructions, "
          "the full fix with PR text, and asked \"does the fix transfer?\" rather than \"same bug?\".", ""]
    for name, label in (("A", "Arm A"), ("B", "Arm B")):
        L += [f"### {label} vs review", ""] + paired(name, "B_review", label, "Review") + [""]

    L += ["## Caveats", "",
          "- Neither arm nor the review is a human label.",
          "- 22 of 25 non-duplicates are unverified; a \"same bug\" there may be right.",
          "- n = 24 and 25: intervals are wide; most differences will be inside the noise.", ""]
    open(a.out, "w").write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
