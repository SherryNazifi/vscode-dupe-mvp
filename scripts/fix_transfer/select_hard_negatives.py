"""Select 25 hard non-duplicate pairs for the blind fix-transfer study. No API calls.

Duplicate group: data/fix_transfer/fix-transfer-sample.jsonl minus rank 1 (#304056 -> #304057,
one of the two double submissions) = 24 pairs. The sample file itself is not edited.

Non-duplicate sources (side A = the issue whose fix is shown; side B = the other issue):
  1  Cat-1 controls reviewed "not duplicate"            human-verified
  3  Cat-3 rows reviewed `pick_wrong`                     human-verified
  4  fixed canonicals not in the sample (canonical-fixes.jsonl), B = nearest
     corpus neighbor outside A's bucket                   unverified
  5  pile2 bug issues in no bucket, closed as COMPLETED (issue-fixes.jsonl),
     B = nearest corpus neighbor                          unverified

Side A: `bug` label; fix entirely in microsoft/vscode; fix <= 300 changed lines;
        fix not installer-only (every file under build/win32/ or *.iss) and not a
        dependency bump (every file a package.json, lockfile, cgmanifest.json or
        ThirdPartyNotices.txt). In sources 1 and 3, if both issues qualify, A is the older (lower number).
Side B: not labelled with any non-defect label of filter_nondefect_gt.py and title not
        a tracker prefix (same rules as that filter).
Both:   no issue from the original 25-pair sample; no issue used twice.

Similarity: cosine of text-embedding-3-small vectors (embeddings_armA.npz; Cat-1 query
issues use the stored retrieval score, same model).

Matching: 25 target values = quantiles of the 24 duplicate similarities at (i-0.5)/25.
Targets are filled from highest to lowest; each takes the unused candidate with the
closest similarity. Candidates within TIE of the best are a tie; ties go to sources 1
and 3 first, then the smaller difference.

Stops (writes only the report) if fewer than MIN_NEG candidates qualify.
Writes: data/fix_transfer/hard-negative-sample.jsonl, hard-negative-sample.md
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))                       # scripts/
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "analysis"))
from paths import data_path  # noqa: E402
from filter_nondefect_gt import NON_DEFECT_LABELS, TRACKER_TITLE_PREFIXES  # noqa: E402

N_NEG, MIN_NEG, MAX_FIX_LINES, TIE = 25, 20, 300, 0.01
REPO = "microsoft/vscode"
DROP_DUP_RANK = 1
SHARED = (0.55, 0.77)
OUT_JSONL = data_path("hard-negative-sample.jsonl")
OUT_MD = data_path("hard-negative-sample.md")
DEP_FILES = ("package.json", "package-lock.json", "yarn.lock", "npm-shrinkwrap.json",
             "cgmanifest.json", "ThirdPartyNotices.txt", "Cargo.lock", "pnpm-lock.yaml")


def jl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def fix_problem(r):
    """None if the fix record is usable as side A's fix, else the reason."""
    if not r or not r.get("fixes"):
        return "no fix"
    if any(f["repo"] != REPO for f in r["fixes"]):
        return "fix outside microsoft/vscode"
    files = [x for f in r["fixes"] for x in f["files"]]
    if not files:
        return "fix has no files"
    size = sum((x["additions"] or 0) + (x["deletions"] or 0) for x in files)
    if size > MAX_FIX_LINES:
        return f"fix > {MAX_FIX_LINES} lines"
    names = [x["filename"] for x in files]
    if all(n.startswith("build/win32/") or n.endswith(".iss") for n in names):
        return "installer-only fix"
    if all(os.path.basename(n) in DEP_FILES for n in names):
        return "dependency bump"
    return None


def fix_size(r):
    return sum((x["additions"] or 0) + (x["deletions"] or 0) for f in r["fixes"] for x in f["files"])


def stats(v):
    v = np.array(v)
    return [v.min(), *np.percentile(v, [25, 50, 75]), v.max(), v.mean()]


def main():
    raw = {}
    for f in ("pile1.jsonl", "pile2.jsonl", "_eval_cat1_raw.jsonl"):
        for d in jl(data_path(f)):
            raw.setdefault(d["number"], d)
    labels = lambda n: set(raw.get(n, {}).get("labels") or [])
    is_bug = lambda n: "bug" in labels(n)

    def b_problem(n):
        if n not in raw:
            return "B not in snapshot"
        hits = labels(n) & NON_DEFECT_LABELS
        if hits:
            return "B labelled " + ",".join(sorted(hits))
        if (raw[n].get("title") or "").strip().lower().startswith(TRACKER_TITLE_PREFIXES):
            return "B title is a tracker"
        return None

    sample = jl(data_path("fix-transfer-sample.jsonl"))
    sample_ids = {r["issue"] for r in sample} | {r["canonical"] for r in sample}
    dups = [r for r in sample if r["rank"] != DROP_DUP_RANK]
    dup_sims = sorted((r["similarity"] for r in dups), reverse=True)

    cfix = {r["canonical"]: r for r in jl(data_path("canonical-fixes.jsonl"))}
    ifix = {r["issue"]: r for r in jl(data_path("issue-fixes.jsonl"))}
    fixrec = lambda n: ifix.get(n) or cfix.get(n)

    bucket = {}
    for b in jl(data_path("buckets.jsonl")):
        for m in b["members"]:
            bucket[m] = b["bucket_id"]
    E = np.load(data_path("embeddings_armA.npz"), allow_pickle=True)
    nums = [int(n) for n in E["numbers"]]
    idx = {n: i for i, n in enumerate(nums)}
    V = E["embeddings"] / np.linalg.norm(E["embeddings"], axis=1, keepdims=True)

    funnel, cands = {}, []

    def note(src, key):
        funnel.setdefault(src, {}).setdefault(key, 0)
        funnel[src][key] += 1

    def a_ok(n):
        if not is_bug(n):
            return "A not bug-labelled"
        return fix_problem(fixrec(n))

    # sources 1 and 3: fixed pairs from human review
    pairs13 = [(1, r["issue"], r["picked_canonical"], r["picked_score"])
               for r in jl(data_path("review-cat1-evaluation-top5.jsonl")) if r["human_verdict"] == "not duplicate"]
    pairs13 += [(3, r["issue"], r["picked_canonical"], r["picked_score"])
                for r in jl(data_path("review-cat3-evaluation-top20.jsonl")) if r["human_verdict"] == "pick_wrong"]
    for src, x, y, score in pairs13:
        note(src, "pairs")
        if {x, y} & sample_ids:
            note(src, "drop: shares an issue with the sample"); continue
        ok = [n for n in (x, y) if not a_ok(n)]
        if not ok:
            why = sorted({a_ok(x), a_ok(y)} - {"A not bug-labelled"}) or ["A not bug-labelled"]
            note(src, "drop: no usable side A (" + "; ".join(why) + ")"); continue
        a = min(ok)  # issue numbers increase with creation time; Cat-1 records have no created_at
        b = y if a == x else x
        bp = b_problem(b)
        if bp:
            note(src, "drop: " + bp); continue
        note(src, "eligible")
        cands.append({"source": src, "verified": True, "issue_a": a, "issue_b": b,
                      "similarity": round(float(score), 4)})

    # sources 4 and 5: side A from fix records, B = nearest valid neighbor
    def nearest(a):
        s = V @ V[idx[a]]
        for j in np.argsort(-s):
            n = nums[j]
            if n == a or n in sample_ids or (a in bucket and bucket.get(n) == bucket[a]):
                continue
            if b_problem(n):
                continue
            return n, round(float(s[j]), 4)
        return None, None

    a4 = [c for c in cfix if c not in sample_ids]
    a5 = [n for n, r in ifix.items() if 5 in r["sources"]]
    for src, pool in ((4, a4), (5, a5)):
        for a in sorted(pool):
            note(src, "candidates")
            if src == 5 and fixrec(a).get("state_reason") != "COMPLETED":
                note(src, "drop: not closed as completed"); continue
            p = a_ok(a)
            if p:
                note(src, "drop: " + p); continue
            if a not in idx:
                note(src, "drop: no embedding"); continue
            b, sim = nearest(a)
            if b is None:
                note(src, "drop: no valid neighbor"); continue
            note(src, "eligible")
            cands.append({"source": src, "verified": False, "issue_a": a, "issue_b": b, "similarity": sim})

    # one pair per side-A issue (a source-1/3 pair wins over a source-4/5 pair for the same A)
    cands.sort(key=lambda c: (c["source"] not in (1, 3), c["source"]))
    seen, uniq = set(), []
    for c in cands:
        if c["issue_a"] not in seen:
            seen.add(c["issue_a"]); uniq.append(c)
    cands = uniq

    L = ["# Hard non-duplicate sample", "",
         "Generated by `scripts/fix_transfer/select_hard_negatives.py`. No API calls; no OpenAI calls.", ""]
    L += ["## Candidate funnel", "", "| Source | Step | Count |", "|---|---|---:|"]
    for src in sorted(funnel):
        for k, v in funnel[src].items():
            L.append(f"| {src} | {k} | {v} |")
    L += ["", f"Eligible candidates after de-duplicating side A: {len(cands)} "
          f"(source 1: {sum(c['source'] == 1 for c in cands)}, 3: {sum(c['source'] == 3 for c in cands)}, "
          f"4: {sum(c['source'] == 4 for c in cands)}, 5: {sum(c['source'] == 5 for c in cands)}).", ""]

    if len(cands) < MIN_NEG:
        L += [f"**STOPPED: {len(cands)} < {MIN_NEG} eligible non-duplicates.** Nothing selected.", ""]
        open(OUT_MD, "w").write("\n".join(L))
        print("\n".join(L))
        return

    # quantile targets and greedy matching
    asc = sorted(dup_sims)
    targets = sorted((float(np.quantile(asc, (i - 0.5) / N_NEG)) for i in range(1, N_NEG + 1)), reverse=True)
    used, chosen = set(), []
    for t in targets:
        free = [c for c in cands if c["issue_a"] not in used and c["issue_b"] not in used]
        if not free:
            break
        best = min(abs(c["similarity"] - t) for c in free)
        tied = [c for c in free if abs(c["similarity"] - t) <= best + TIE]
        pick = min(tied, key=lambda c: (c["source"] not in (1, 3), abs(c["similarity"] - t), c["issue_a"]))
        used |= {pick["issue_a"], pick["issue_b"]}
        chosen.append({**pick, "target": round(t, 4)})

    for i, c in enumerate(sorted(chosen, key=lambda c: -c["similarity"]), 1):
        c["rank"] = i
        r = fixrec(c["issue_a"])
        c["fix_type"] = r["fix_type"]
        c["fix_lines_changed"] = fix_size(r)
        c["issue_a_title"] = raw[c["issue_a"]]["title"]
        c["issue_b_title"] = raw[c["issue_b"]]["title"]
    chosen.sort(key=lambda c: c["rank"])
    with open(OUT_JSONL + ".tmp", "w") as fh:
        for c in chosen:
            fh.write(json.dumps(c) + "\n")
    os.replace(OUT_JSONL + ".tmp", OUT_JSONL)

    neg_sims = [c["similarity"] for c in chosen]
    sd, sn = stats(dup_sims), stats(neg_sims)
    inr = lambda v: sum(SHARED[0] <= x <= SHARED[1] for x in v)
    L += ["## Similarity distributions", "",
          f"Duplicates: {len(dup_sims)} pairs (25-pair sample minus rank {DROP_DUP_RANK}). "
          f"Non-duplicates: {len(chosen)} pairs.", "",
          "| Statistic | Duplicates | Non-duplicates |", "|---|---:|---:|"]
    for name, a, b in zip(("min", "25th pct", "median", "75th pct", "max", "mean"), sd, sn):
        L.append(f"| {name} | {a:.3f} | {b:.3f} |")
    L += [f"| in shared range {SHARED[0]}–{SHARED[1]} | {inr(dup_sims)}/{len(dup_sims)} | {inr(neg_sims)}/{len(neg_sims)} |",
          f"| above {SHARED[1]} | {sum(x > SHARED[1] for x in dup_sims)} | {sum(x > SHARED[1] for x in neg_sims)} |",
          f"| below {SHARED[0]} | {sum(x < SHARED[0] for x in dup_sims)} | {sum(x < SHARED[0] for x in neg_sims)} |", "",
          "Sorted side by side (duplicates have 24 values, non-duplicates 25):", "",
          "| # | Duplicate | Non-duplicate |", "|---:|---:|---:|"]
    ds, ns = sorted(dup_sims, reverse=True), sorted(neg_sims, reverse=True)
    for i in range(max(len(ds), len(ns))):
        L.append(f"| {i+1} | {ds[i]:.3f} | {ns[i]:.3f} |" if i < len(ds) else f"| {i+1} | | {ns[i]:.3f} |")
    hi = [c for c in chosen if c["similarity"] > 0.85]
    L += ["", f"## Pairs above 0.85 ({len(hi)}; kept, the blind review decides)", ""]
    L += [f"- #{c['issue_a']} / #{c['issue_b']} ({c['similarity']:.3f}, source {c['source']})" for c in hi] or ["- none"]
    L += ["", "## Selected non-duplicates", "",
          "| # | A (has fix) | B | Similarity | Target | Source | Verified | Fix lines | A title | B title |",
          "|---:|---|---|---:|---:|---:|:---:|---:|---|---|"]
    t = lambda s: s.replace("|", "\\|")[:55]
    for c in chosen:
        L.append(f"| {c['rank']} | #{c['issue_a']} | #{c['issue_b']} | {c['similarity']:.3f} | {c['target']:.3f} | "
                 f"{c['source']} | {'yes' if c['verified'] else 'no'} | {c['fix_lines_changed']} | "
                 f"{t(c['issue_a_title'])} | {t(c['issue_b_title'])} |")
    L += ["", "## Caveats", "",
          "- Sources 4 and 5 are unverified: B is only *unlabelled* as a duplicate of A, not reviewed.",
          "- Similarity is embedding cosine, not a human judgment of closeness.",
          f"- Ties: candidates within {TIE} of the closest go to sources 1 and 3 first.",
          "- Labels come from the stored issue snapshots, not live GitHub.", ""]
    open(OUT_MD, "w").write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
