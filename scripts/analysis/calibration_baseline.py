"""Calibration / gating baseline from existing run outputs. No API calls; read-only on data/.

Unit: one row per Cat-1 / Cat-3 query (300). Cat-4 excluded.
Methods (all decide "flag this query, with this candidate"):
  gate        FIXED deterministic: query not degenerate AND max same_bug_score >= 0.90 (candidate = top-scoring).
              No fitting, no CV. Its threshold came from the full-data sweep (see limitations).
  score_thr   flag if top same_bug_score >= t        (t chosen on TRAIN folds only)
  judge_conf  flag if verdict=='duplicate' and confidence >= t, candidate = judge pick (t on TRAIN folds only)
  logreg      L2 logistic regression, leave-one-out outer CV; its threshold is chosen on inner 10-fold
              out-of-fold probabilities of the TRAIN fold only.
Threshold rule: among candidate thresholds, keep those with train precision >= P* (gate's precision on the
same label view) and >= MIN_FLAGS flags; take the one with the most true positives. None -> flag nothing.
Label views: raw (ground truth only) and corrected (frozen label_corrections.jsonl, Cat-1 only).
"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_cat1_degenerate import DATA, OUT_DIR, assess, load  # noqa: E402

GATE_T = 0.90
MIN_FLAGS = 5
FEATS = ["rank", "score", "margin", "emb_score", "judge_conf", "judge_is_dup", "q_deg", "c_deg"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 2
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def fmt(k, n):
    if n == 0:
        return f"{k}/{n} (n/a)"
    lo, hi = wilson(k, n)
    return f"{k}/{n} ({100*k/n:.1f}%, {100*lo:.1f}-{100*hi:.1f})"


def jl(name):
    return [json.loads(l) for l in open(os.path.join(DATA, name)) if l.strip()]


def build():
    issues = {}
    for s in ["pile1.jsonl", "pile2.jsonl", "_eval_cat1_raw.jsonl"]:
        issues.update(load(os.path.join(DATA, s)))
    cache = {}
    def deg(n):
        if n not in cache:
            cache[n] = assess(issues.get(n, {}))["insufficient_content"]
        return int(cache[n])
    judge = {r["issue"]: r for r in jl("evaluation-top5.jsonl")}
    pairs = defaultdict(list)
    cat = {}
    for c, f in ((1, "evaluation-top5-cat1-pairs.jsonl"), (3, "evaluation-top5-cat3-pairs.jsonl")):
        for r in jl(f):
            pairs[r["query"]].append(r); cat[r["query"]] = c
    corr = [r for r in jl("label_corrections.jsonl") if r["eval_set"] == "cat1_top5"]
    dup_acc = {r["issue"]: set(r["accepted_canonicals"]) for r in corr if r["effect"] == "control_is_duplicate"}
    unj = {r["issue"] for r in corr if r["effect"] == "unjudgeable"}
    Q = []
    for q, ps in pairs.items():
        ps = sorted(ps, key=lambda r: (-r["same_bug_score"], r["rank"]))
        top = ps[0]; j = judge[q]
        top_cands = {p["candidate"] for p in ps}
        raw_A = {p["candidate"] for p in ps if p["is_true_canonical"]} if cat[q] == 3 else set()
        corr_A = set(raw_A) | (dup_acc.get(q, set()) & top_cands)
        Q.append(dict(q=q, cat=cat[q], top=top["candidate"], picked=j["picked_canonical"],
                      verdict=j["verdict"], conf=float(j["confidence"]),
                      score=top["same_bug_score"], q_deg=deg(q), c_deg=deg(top["candidate"]),
                      x=[top["rank"], top["same_bug_score"],
                         top["same_bug_score"] - (ps[1]["same_bug_score"] if len(ps) > 1 else 0.0),
                         top["embedding_score"], float(j["confidence"]),
                         int(j["verdict"] == "duplicate"), deg(q), deg(top["candidate"])],
                      A={"raw": raw_A, "corr": corr_A}, unj=q in unj))
    return Q


def correct_flag(row, view, cand):
    return cand in row["A"][view]


def best_threshold(vals, y, pstar):
    """vals: score per train row (flag if >= t); y: 1 if flagging this row would be a TP."""
    vals, y = np.asarray(vals, float), np.asarray(y, int)
    best, best_tp = math.inf, -1
    for t in np.unique(vals):
        m = vals >= t; n = m.sum()
        if n < MIN_FLAGS:
            continue
        tp = y[m].sum()
        if tp / n >= pstar and tp > best_tp:
            best, best_tp = t, tp
    return best


def run_view(Q, view):
    rows = [r for r in Q if not (view == "corr" and r["unj"])]
    n = len(rows)
    X = np.array([r["x"] for r in rows], float)
    # label: would flagging be a TP?  (top candidate for score/logreg; judge pick for judge_conf)
    y_top = np.array([int(correct_flag(r, view, r["top"])) for r in rows])
    y_jud = np.array([int(r["verdict"] == "duplicate" and correct_flag(r, view, r["picked"])) for r in rows])
    gate_flag = np.array([int((not r["q_deg"]) and r["score"] >= GATE_T) for r in rows])
    gate_tp = int((gate_flag * y_top).sum())
    pstar = gate_tp / max(1, gate_flag.sum())
    score = X[:, 1]; conf = np.where(X[:, 5] == 1, X[:, 4], -1.0)

    def loo(fit_thr):
        flags = np.zeros(n, int); probs = np.zeros(n)
        for i in range(n):
            tr = np.arange(n) != i
            flags[i], probs[i] = fit_thr(tr, i)
        return flags, probs

    def simple(vals, y):
        def f(tr, i):
            t = best_threshold(vals[tr], y[tr], pstar)
            return int(vals[i] >= t), vals[i]
        return f

    def logreg(tr, i):
        Xtr, ytr = X[tr], y_top[tr]
        oof = np.zeros(len(ytr))
        skf = StratifiedKFold(10, shuffle=True, random_state=0)
        for a, b in skf.split(Xtr, ytr):
            m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000)).fit(Xtr[a], ytr[a])
            oof[b] = m.predict_proba(Xtr[b])[:, 1]
        t = best_threshold(oof, ytr, pstar)
        m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000)).fit(Xtr, ytr)
        p = m.predict_proba(X[i:i+1])[0, 1]
        return int(p >= t), p

    res = {"gate": dict(flag=gate_flag, y=y_top, p=score * (1 - X[:, 6]))}
    f, p = loo(simple(score, y_top)); res["score_thr"] = dict(flag=f, y=y_top, p=p)
    f, p = loo(simple(conf, y_jud));  res["judge_conf"] = dict(flag=f, y=y_jud, p=p)
    f, p = loo(logreg);               res["logreg"] = dict(flag=f, y=y_top, p=p)

    cat = np.array([r["cat"] for r in rows])
    has_A = np.array([int(len(r["A"][view]) > 0) for r in rows])
    out = {"n": n, "n_cat1": int((cat == 1).sum()), "n_cat3": int((cat == 3).sum()),
           "reachable": int(has_A.sum()), "pstar": pstar, "methods": {}}
    for name, d in res.items():
        fl, y = d["flag"], d["y"]
        tp = int((fl * y).sum()); nf = int(fl.sum())
        ok = np.where(fl == 1, y == 1, has_A == 0).astype(int)  # action correct
        auc = None
        if name != "gate":
            rng = np.random.default_rng(0); s = d["p"]; aucs = []
            auc0 = roc_auc_score(y, s)
            for _ in range(1000):
                ix = rng.integers(0, n, n)
                if 0 < y[ix].sum() < n:
                    aucs.append(roc_auc_score(y[ix], s[ix]))
            auc = (auc0, *np.percentile(aucs, [2.5, 97.5]))
        out["methods"][name] = dict(flags=nf, tp=tp, fp=nf - tp, ok=ok, auc=auc,
                                    cat1_flagged=int(((fl == 1) & (cat == 1)).sum()))
    g = out["methods"]["gate"]["ok"]
    for name, m in out["methods"].items():
        if name == "gate":
            continue
        b = int(((m["ok"] == 1) & (g == 0)).sum()); c = int(((m["ok"] == 0) & (g == 1)).sum())
        m["mcnemar"] = (b, c, 1.0 if b + c == 0 else binomtest(min(b, c), b + c, 0.5).pvalue)
    # descriptive full-data coefficients
    mdl = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000)).fit(X, y_top)
    out["coef"] = dict(zip(FEATS, mdl[-1].coef_[0].round(3)))
    return out


def section(title, o):
    L = [f"### {title}", "",
         f"Population: {o['n']} queries ({o['n_cat3']} Cat-3, {o['n_cat1']} Cat-1); "
         f"{o['reachable']} have an acceptable candidate in the top 5. "
         f"Target precision P* = gate precision = {o['pstar']:.3f}.", "",
         "| Method | Flagged | True pos. | Precision | Recall (of reachable) | Cat-1 queries flagged | Action-correct | AUC (boot. 95%) |",
         "|---|---:|---:|---|---|---:|---|---|"]
    for name, m in o["methods"].items():
        a = m["auc"]
        L.append(f"| {name}{' (fixed)' if name=='gate' else ''} | {m['flags']} | {m['tp']} | {fmt(m['tp'], m['flags'])} | "
                 f"{fmt(m['tp'], o['reachable'])} | {m['cat1_flagged']}/{o['n_cat1']} | "
                 f"{fmt(int(m['ok'].sum()), o['n'])} | {'%.3f (%.3f-%.3f)' % a if a else '-'} |")
    L += ["", "Paired exact McNemar vs gate, on action-correct, same queries:", "",
          "| Method | Right where gate wrong | Wrong where gate right | p (two-sided) |", "|---|---:|---:|---:|"]
    for name, m in o["methods"].items():
        if name != "gate":
            b, c, p = m["mcnemar"]; L.append(f"| {name} | {b} | {c} | {p:.3f} |")
    L += ["", "Logistic regression coefficients, fit once on all data (standardized features, descriptive only; "
          "features are collinear): " + ", ".join(f"{k} {v:+.2f}" for k, v in o["coef"].items()), ""]
    return L


def main():
    Q = build()
    raw, corr = run_view(Q, "raw"), run_view(Q, "corr")
    L = ["# Calibration / gating baseline", "",
         "Generated by `scripts/analysis/calibration_baseline.py`. No API calls; no original data touched.", ""]
    L += section("Raw labels", raw) + section("Corrected labels (Cat-1 corrections only)", corr)
    L += ["## Definitions", "",
          "- Unit is the query; the flagged candidate is the top-`same_bug_score` candidate (judge pick for `judge_conf`).",
          "- True positive: the flagged candidate is an acceptable canonical. Raw: Cat-3 `is_true_canonical`; Cat-1 has none.",
          "- Corrected: Cat-1 flagged candidate in `accepted_canonicals` of a `control_is_duplicate` row also counts; the "
          "`unjudgeable` Cat-1 queries are dropped. **Cat-3 stays raw**, see limitations.",
          "- Action-correct: flagged and the candidate is acceptable, or not flagged and no acceptable candidate exists in the top 5.",
          "- Matching is approximate: each CV method targets the gate's precision on its train folds, so achieved precision differs. "
          "Compare recall only alongside the precision column.", "",
          "## Limitations", "",
          "1. **Cat-3 has no top-5 corrections.** `label_corrections.jsonl` Cat-3 rows are `cat3_top20`, derived from the k=20 run; "
          "applying them to a top-5 run would mix configurations. The corrected view is therefore Cat-1-corrected, Cat-3-raw.",
          "2. **Corrections are not independent of the judge.** Cat-1 corrections come from a review of this run's flagged pairs, so they "
          "reflect this judge's errors. Only flagged controls were reviewed; unflagged controls are assumed negative.",
          "3. **The gate's 0.90 was tuned on these same queries** (best F1 in the sweep over this data). The gate therefore has an in-sample "
          "advantage the CV methods do not. A tie or loss for the model is stronger evidence than a win.",
          "4. **Degeneracy rules were built by looking at Cat-1 failures**, then used as a feature and as the gate: another in-sample step.",
          "5. **Small n.** Roughly 47-67 reachable positives. Most differences are inside the noise; do not rank methods from point estimates.",
          "6. **BM25 agreement was not used:** `bm25-candidates.jsonl` covers only 100 of the 330 eval issues.",
          "7. Flag definition: this script treats `verdict == duplicate` as a flag (59 Cat-1), while `results.md` counts "
          "`picked_canonical != null` (58). The 59 matches the 59 `cat1_top5` correction rows. This is a definition difference, not an error.",
          "8. Unreachable Cat-3 queries (true canonical not in top 5) cap recall for every method.", ""]
    open(os.path.join(OUT_DIR, "calibration-baseline.md"), "w").write("\n".join(L))
    print("\n".join(L))


main()
