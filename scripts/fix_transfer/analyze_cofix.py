"""How often does one PR fix two or more issues that are NOT labelled duplicates? No API calls.

Input:  data/fix_transfer/cofix/cofix-issues.jsonl  (fetch_cofix_issues.py)
Labels: data/ground_truth/ground_truth.jsonl (edges, either direction) and
        data/processed/buckets.jsonl (same bucket) = "labelled duplicate in ground truth".
        Secondary: GitHub MarkedAsDuplicateEvent between the two issues.
Outputs (data/fix_transfer/cofix/):
  cofix-prs.jsonl            merged PRs linked as fixing 2+ issues closed in the window
  cofix-pairs.jsonl          one row per issue pair sharing such a PR
  cofix-results.md           report
  cofix-review-sample.jsonl  15 random not-labelled bug-vs-bug pairs; verdict/notes/reviewer
                             (filled by Claude at the user's request, reviewer = claude-model:
                             model judgments, not human labels). Re-runs keep existing verdicts.
  cofix-review-sample.md     same, readable

A pair sharing more than one PR is one pair row (all shared PRs listed).
Sample: pairs shuffled with SEED, first 15 taken with at most one pair per PR, so one
large PR cannot fill the sheet. Re-running gives the same sample.
"""
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from itertools import combinations

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from paths import data_path  # noqa: E402

D = data_path("fix_transfer/cofix")
SEED, N_SAMPLE = 20261216, 15
WINDOW = "2025-12-30 .. 2026-07-13"


def jl(p):
    return [json.loads(l) for l in open(p) if l.strip()]


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def fmt(k, n):
    if n == 0:
        return "0/0"
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {100*k/n:.1f}% ({100*lo:.1f}–{100*hi:.1f}%)"


def write_jsonl(path, rows):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    os.replace(tmp, path)


def main():
    issues = {}
    for r in jl(os.path.join(D, "cofix-issues.jsonl")):
        issues[r["number"]] = r  # de-duplicate re-fetched rows
    slices = jl(os.path.join(D, "cofix-slices.jsonl"))

    gt = set()
    for g in jl(data_path("ground_truth.jsonl")):
        gt.add(frozenset((g["issue"], g["canonical"])))
    bucket = {}
    for b in jl(data_path("buckets.jsonl")):
        for m in b["members"]:
            bucket[m] = b["bucket_id"]
    pile1 = {r["number"] for r in jl(data_path("pile1.jsonl"))}
    pile2 = {r["number"] for r in jl(data_path("pile2.jsonl"))}

    prs = defaultdict(lambda: {"issues": set(), "via": Counter()})
    for n, r in issues.items():
        for f in r["fix_prs"]:
            p = prs[f["pr"]]
            p["issues"].add(n); p["title"] = f["pr_title"]; p["merged_at"] = f["merged_at"]
            p["via"].update(f["via"])
    shared = {k: v for k, v in prs.items() if len(v["issues"]) >= 2}
    pr_rows = [{"pr": k, "pr_title": v["title"], "pr_url": f"https://github.com/microsoft/vscode/pull/{k}",
                "merged_at": v["merged_at"], "n_issues": len(v["issues"]),
                "issues": sorted(v["issues"]), "via_counts": dict(v["via"])}
               for k, v in sorted(shared.items())]

    pair_prs = defaultdict(list)
    for k, v in sorted(shared.items()):
        for a, b in combinations(sorted(v["issues"]), 2):
            pair_prs[(a, b)].append(k)

    pairs = []
    for (a, b), plist in sorted(pair_prs.items()):
        A, B = issues[a], issues[b]
        in_gt = frozenset((a, b)) in gt
        same_bucket = a in bucket and bucket.get(a) == bucket.get(b)
        gh_marked = any({e["canonical"], e["duplicate"]} == {a, b}
                        for e in A["marked_duplicate_events"] + B["marked_duplicate_events"])
        bug_a, bug_b = "bug" in A["labels"], "bug" in B["labels"]
        pairs.append({
            "issue_a": a, "issue_b": b, "prs": plist,
            "max_pr_size": max(len(shared[p]["issues"]) for p in plist),
            "gt_edge": in_gt, "same_bucket": same_bucket,
            "labelled_duplicate": in_gt or same_bucket,
            "github_marked_duplicate": gh_marked,
            "bug_a": bug_a, "bug_b": bug_b,
            "bug_kind": "bug-bug" if bug_a and bug_b else "bug-other" if bug_a or bug_b else "neither-bug",
            "same_author": A["author"] is not None and A["author"] == B["author"],
            "author_a": A["author"], "author_b": B["author"],
            "in_pile1": [a in pile1, b in pile1], "in_pile2": [a in pile2, b in pile2],
            "title_a": A["title"], "title_b": B["title"],
        })

    write_jsonl(os.path.join(D, "cofix-prs.jsonl"), pr_rows)
    write_jsonl(os.path.join(D, "cofix-pairs.jsonl"), pairs)

    # ---------- report ----------
    fixed = [r for r in issues.values() if r["fix_prs"]]
    in_shared = {n for v in shared.values() for n in v["issues"]}
    via = Counter(v for r in fixed for f in r["fix_prs"] for v in f["via"])
    unmatched = sum(1 for r in issues.values() if r["notes"])
    total_search = sum(s["issue_count"] for s in slices)
    L = ["# Co-fixes: one PR fixing two or more issues", "",
         "Generated by `scripts/fix_transfer/analyze_cofix.py` from "
         "`data/fix_transfer/cofix/cofix-issues.jsonl` (`fetch_cofix_issues.py`). GitHub API only; "
         "no OpenAI calls.", "",
         "**\"Not labelled duplicate\" is an upper bound on co-fixes of different bugs.** Some of these "
         "pairs may be duplicates nobody labelled, as P18 turned out to be in the blind review. The "
         "hand-review sample below estimates how many.", "",
         "## Definitions", "",
         f"- Window: issues closed {WINDOW} (first pile1 issue created .. last pile2 issue created). "
         f"Days fetched: {len(slices)}; issues fetched {len(issues)} (search reported {total_search}).",
         "- A merged microsoft/vscode PR fixes an issue if it is the issue's ClosedEvent closer, "
         "contains the closing commit, or is linked as closing it (`closedByPullRequestsReferences`).",
         "- Shared-fix PR: linked as fixing 2 or more of these issues. Pair: two issues sharing one.",
         "- Labelled duplicate (ground truth): an edge in `ground_truth.jsonl`, either direction, or "
         "the same bucket in `buckets.jsonl`. Also shown: GitHub \"marked as duplicate\" event between them.",
         "- Bug: issue carries the `bug` label. Intervals: Wilson 95%.", "",
         "## 1. Fixes found", "",
         f"- Issues with at least one fixing PR: {fmt(len(fixed), len(issues))}",
         f"- Links by mechanism (an issue-PR link can have several): " +
         ", ".join(f"{k} {v}" for k, v in via.most_common()),
         f"- Commit closers with no matching merged PR (not counted): {unmatched}",
         f"- Distinct fixing PRs: {len(prs)}; **shared-fix PRs (2+ issues): {len(shared)}** "
         f"({fmt(len(shared), len(prs))} of fixing PRs)",
         f"- Fixed issues that share their PR with another issue: {fmt(len(in_shared), len(fixed))}", "",
         "Shared-fix PRs by number of issues fixed:", "",
         "| Issues per PR | PRs | Pairs they produce |", "|---|---:|---:|"]
    size_bins = (("2", 2, 2), ("3", 3, 3), ("4–5", 4, 5), ("6–9", 6, 9), ("10+", 10, 10**9))
    for name, lo, hi in size_bins:
        ks = [len(v["issues"]) for v in shared.values() if lo <= len(v["issues"]) <= hi]
        L.append(f"| {name} | {len(ks)} | {sum(k*(k-1)//2 for k in ks)} |")
    big = sorted(shared.items(), key=lambda kv: -len(kv[1]["issues"]))[:5]
    L += ["", "Largest: " + "; ".join(f"#{k} ({len(v['issues'])} issues, \"{v['title'][:60]}\")"
                                       for k, v in big), ""]

    n = len(pairs)
    lab = sum(p["labelled_duplicate"] for p in pairs)
    ghm = sum(p["github_marked_duplicate"] for p in pairs)
    either = sum(p["labelled_duplicate"] or p["github_marked_duplicate"] for p in pairs)
    L += ["## 2. Issue pairs sharing a fix", "",
          f"Pairs: **{n}** (from {len(shared)} PRs).", "",
          "| Group | n | labelled duplicate (GT) | not labelled (GT) | GitHub marked duplicate | same author |",
          "|---|---:|---|---|---|---|"]

    def row(name, S):
        k = sum(p["labelled_duplicate"] for p in S)
        g = sum(p["github_marked_duplicate"] for p in S)
        s = sum(p["same_author"] for p in S)
        return f"| {name} | {len(S)} | {fmt(k, len(S))} | {fmt(len(S) - k, len(S))} | {fmt(g, len(S))} | {fmt(s, len(S))} |"

    L.append(row("all pairs", pairs))
    for kind in ("bug-bug", "bug-other", "neither-bug"):
        L.append(row(kind, [p for p in pairs if p["bug_kind"] == kind]))
    L.append(row("pairs from PRs with 2–3 issues", [p for p in pairs if p["max_pr_size"] <= 3]))
    L.append(row("bug-bug, PRs with 2–3 issues", [p for p in pairs if p["max_pr_size"] <= 3 and p["bug_kind"] == "bug-bug"]))
    L.append("")
    L += [f"Labelled in ground truth or marked on GitHub: {fmt(either, n)}. "
          f"GT edge {sum(p['gt_edge'] for p in pairs)}, same bucket {sum(p['same_bucket'] for p in pairs)}, "
          f"GitHub marked {ghm}.", ""]

    pr_any = sum(any(pp["labelled_duplicate"] for pp in pairs if k in pp["prs"]) for k in shared)
    pr_gh = sum(any(pp["github_marked_duplicate"] for pp in pairs if k in pp["prs"]) for k in shared)
    L += ["PR level (one unit per PR, removes the weight of large PRs): shared-fix PRs with at least one "
          f"labelled-duplicate pair: {fmt(pr_any, len(shared))} (GT); "
          f"with a GitHub-marked duplicate pair: {fmt(pr_gh, len(shared))}.", ""]

    one = sum(any(p["in_pile1"]) for p in pairs)
    both = sum(all(a or b for a, b in zip(p["in_pile1"], p["in_pile2"])) for p in pairs)
    L += ["### How much the ground truth can see", "",
          f"- Pairs with at least one issue in pile1 (the labelled-duplicate pile): {fmt(one, n)}",
          f"- Pairs with both issues in pile1 or pile2: {fmt(both, n)}",
          "- Ground-truth edges run pile1 → pile2. A pair with neither issue in pile1 cannot be "
          "labelled a duplicate in ground truth whatever its true status. So the GT share above is "
          "mostly a statement about coverage, and \"not labelled\" mostly means \"never had the chance "
          "to be labelled\". The GitHub column checks the pair directly, without the pile restriction.", ""]

    # ---------- sample ----------
    pool = [p for p in pairs if p["bug_kind"] == "bug-bug"
            and not p["labelled_duplicate"] and not p["github_marked_duplicate"]]
    rng = random.Random(SEED)
    order = pool[:]
    rng.shuffle(order)
    used, sample = set(), []
    for p in order:
        if used & set(p["prs"]):
            continue
        used |= set(p["prs"])
        sample.append(p)
        if len(sample) == N_SAMPLE:
            break
    sheet = []
    for i, p in enumerate(sample, 1):
        A, B = issues[p["issue_a"]], issues[p["issue_b"]]
        pr = p["prs"][0]
        sheet.append({
            "sample_id": f"C{i:02d}", "pr": pr, "pr_title": shared[pr]["title"],
            "pr_url": f"https://github.com/microsoft/vscode/pull/{pr}",
            "pr_issue_count": len(shared[pr]["issues"]), "other_shared_prs": p["prs"][1:],
            "issue_a": A["number"], "issue_a_title": A["title"], "issue_a_url": A["url"],
            "issue_a_author": A["author"], "issue_a_created": A["created_at"], "issue_a_labels": A["labels"],
            "issue_b": B["number"], "issue_b_title": B["title"], "issue_b_url": B["url"],
            "issue_b_author": B["author"], "issue_b_created": B["created_at"], "issue_b_labels": B["labels"],
            "same_author": p["same_author"],
            "verdict": "", "notes": "", "reviewer": "",
        })
    sheet_path = os.path.join(D, "cofix-review-sample.jsonl")
    if os.path.exists(sheet_path):  # keep verdicts already given for the same pair
        old = {(r["sample_id"], r["issue_a"], r["issue_b"]): r for r in jl(sheet_path)}
        for r in sheet:
            o = old.get((r["sample_id"], r["issue_a"], r["issue_b"]))
            if o:
                for f in ("verdict", "notes", "reviewer"):
                    r[f] = o.get(f, "")
    write_jsonl(sheet_path, sheet)
    by_model = any(r["reviewer"] == "claude-model" for r in sheet)
    M = ["# Co-fix review sample", ""]
    if by_model:
        M += ["**Verdicts below are Claude's model judgments (`reviewer: claude-model`), filled at the "
              "user's request. They are not human labels.** Claude read both issue bodies, the PR "
              "description and the changed files.", ""]
    M += [f"{len(sheet)} pairs drawn at random (seed {SEED}, at most one pair per PR) from the "
          f"{len(pool)} bug-vs-bug pairs that share a fixing PR and are neither labelled duplicate in "
          "ground truth nor marked duplicate on GitHub. Generated by `analyze_cofix.py`.", "",
          "Verdict values: `duplicate` (same defect; an unlabelled duplicate), `different_bug` "
          "(distinct defects fixed by one PR), `unclear`.", ""]
    for s_ in sheet:
        M += [f"## {s_['sample_id']}: PR #{s_['pr']} ({s_['pr_issue_count']} issues) — {s_['pr_title']}",
              f"- PR: {s_['pr_url']}",
              f"- A #{s_['issue_a']} ({s_['issue_a_author']}, {s_['issue_a_created'][:10]}): {s_['issue_a_title']} — {s_['issue_a_url']}",
              f"- B #{s_['issue_b']} ({s_['issue_b_author']}, {s_['issue_b_created'][:10]}): {s_['issue_b_title']} — {s_['issue_b_url']}",
              f"- Same author: {'yes' if s_['same_author'] else 'no'}",
              f"- verdict: {s_['verdict']}" + (f" ({s_['reviewer']})" if s_['reviewer'] else ""),
              f"- notes: {s_['notes']}", ""]
    open(os.path.join(D, "cofix-review-sample.md"), "w").write("\n".join(M))

    L += ["## 3. Hand-review sample", "",
          f"`cofix-review-sample.jsonl` / `.md`: {len(sheet)} of the {len(pool)} not-labelled "
          "bug-vs-bug pairs (also not GitHub-marked), random with seed "
          f"{SEED}, at most one per PR. Drawn per pair, so large PRs are more likely to appear "
          f"(PR sizes in the sample: {sorted(s['pr_issue_count'] for s in sheet)}). ", ""]
    vc = Counter(r["verdict"] for r in sheet if r["verdict"])
    if vc:
        k = vc.get("duplicate", 0)
        L += [f"Verdicts ({', '.join(sorted({r['reviewer'] for r in sheet if r['verdict']}))}; "
              f"{'model judgments, not human labels' if by_model else 'human'}): "
              + ", ".join(f"{v} {c}" for v, c in vc.most_common()) + ".", "",
              f"- Judged duplicate: {fmt(k, sum(vc.values()))}. Among evaluable (excluding unclear): "
              f"{fmt(k, sum(vc.values()) - vc.get('unclear', 0))}.",
              "- Read as: of not-labelled bug-vs-bug pairs sharing a fix, roughly this share are "
              "unlabelled duplicates rather than co-fixes of different bugs. n = 15; the interval is wide.", ""]
    else:
        L += ["Verdicts blank; the review turns the upper bound above into an estimate.", ""]
    L += [
          "## Caveats", "",
          "- Pairs from one PR are not independent; the pair-level intervals are too narrow when a "
          "few large PRs dominate. The PR-level line and the 2–3-issue rows are the check.",
          "- A link says GitHub recorded the PR as closing the issue, not that the change fixed it. "
          "Large PRs (merges, refactors, bulk fixes) can close unrelated issues.",
          "- Only issues closed inside the window are seen; a PR whose other issue closed outside it "
          "counts as fixing one issue.",
          "- `bug` label coverage is incomplete; unlabelled bugs fall in bug-other or neither-bug.", ""]
    open(os.path.join(D, "cofix-results.md"), "w").write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
