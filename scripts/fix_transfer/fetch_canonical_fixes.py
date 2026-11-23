"""Feasibility test: for each canonical in the ground-truth pairs, find how it was fixed.

For every unique canonical in data/ground_truth/ground_truth_clean.jsonl:
  1. Is it closed? (state, stateReason, closedAt)
  2. What closed it? GraphQL ClosedEvent.closer is a PullRequest or a Commit, or empty.
     Fallback: merged PRs in closedByPullRequestsReferences (PRs linked as "closes #N").
  3. If a fix is found, fetch the changed files and changed line numbers:
     PR     -> REST /repos/{repo}/pulls/{n}/files   (paginated)
     commit -> REST /repos/{repo}/commits/{sha}
  Weaker evidence (cross-referencing PRs, referencing commits) is recorded as
  `candidates` but never counted as a fix.

Fix classes (`fix_type`):
  closed_by_pr       ClosedEvent.closer is a merged PR
  closed_by_commit   ClosedEvent.closer is a commit
  linked_pr          no closer, but a merged PR is linked as closing the issue
  none               closed with no PR/commit found, or still open

Output (one row per canonical, resumable; existing canonicals are skipped):
  data/fix_transfer/canonical-fixes.jsonl
  data/fix_transfer/canonical-fixes-summary.md   (rebuilt from the jsonl every run)

Read-only on the GitHub side; no OpenAI calls. Needs GITHUB_TOKEN in .env.

Usage:
  python3 scripts/fix_transfer/fetch_canonical_fixes.py              # all canonicals
  python3 scripts/fix_transfer/fetch_canonical_fixes.py --limit 5    # smoke test
  python3 scripts/fix_transfer/fetch_canonical_fixes.py --summary-only
"""
import argparse
import json
import math
import os
import re
import sys
import time
from collections import Counter

import requests
from dotenv import dotenv_values

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401
PAIRS = data_path("ground_truth_clean.jsonl")
NONDEFECT = data_path("gt_nondefect_filter.jsonl")
OUT = data_path("canonical-fixes.jsonl")
SUMMARY = data_path("canonical-fixes-summary.md")
OWNER, REPO = "microsoft", "vscode"
MAX_PR_FILE_PAGES = 30  # GitHub caps PR files at 3000 (30 x 100)

ISSUE_Q = """
query($owner: String!, $repo: String!, $number: Int!, $cursor: String) {
  repository(owner: $owner, name: $repo) {
    issue(number: $number) {
      number title url state stateReason closedAt
      closedByPullRequestsReferences(first: 20, includeClosedPrs: true) {
        nodes { number url title state merged mergedAt
                mergeCommit { oid } repository { nameWithOwner } }
      }
      timelineItems(first: 100, after: $cursor,
                    itemTypes: [CLOSED_EVENT, CROSS_REFERENCED_EVENT, REFERENCED_EVENT]) {
        pageInfo { hasNextPage endCursor }
        nodes {
          __typename
          ... on ClosedEvent {
            createdAt stateReason
            closer {
              __typename
              ... on PullRequest { number url title merged mergedAt
                                   mergeCommit { oid } repository { nameWithOwner } }
              ... on Commit { oid url messageHeadline committedDate
                              repository { nameWithOwner } }
            }
          }
          ... on CrossReferencedEvent {
            createdAt willCloseTarget
            source { __typename
              ... on PullRequest { number url title merged repository { nameWithOwner } } }
          }
          ... on ReferencedEvent {
            createdAt
            commit { oid url messageHeadline }
            commitRepository { nameWithOwner }
          }
        }
      }
    }
  }
}
"""


class GitHub:
    def __init__(self, token):
        self.s = requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}",
                               "Accept": "application/vnd.github+json",
                               "X-GitHub-Api-Version": "2022-11-28"})
        self.calls = 0

    def _req(self, method, url, **kw):
        for attempt in range(6):
            r = self.s.request(method, url, timeout=60, **kw)
            self.calls += 1
            if r.status_code in (403, 429) and (r.headers.get("X-RateLimit-Remaining") == "0"
                                                or "rate limit" in r.text.lower()):
                reset = int(r.headers.get("X-RateLimit-Reset", time.time() + 60))
                wait = max(5, reset - time.time() + 2)
                print(f"  rate limited, sleeping {wait:.0f}s", file=sys.stderr)
                time.sleep(wait)
                continue
            if r.status_code >= 500:
                time.sleep(2 ** attempt)
                continue
            return r
        r.raise_for_status()
        return r

    def graphql(self, query, variables):
        r = self._req("POST", "https://api.github.com/graphql",
                      json={"query": query, "variables": variables})
        r.raise_for_status()
        d = r.json()
        if d.get("errors"):
            raise RuntimeError(d["errors"])
        return d["data"]

    def rest(self, path, params=None):
        r = self._req("GET", f"https://api.github.com{path}", params=params)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()


# ---------- diff parsing ----------
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def to_ranges(nums):
    """[3,4,5,9] -> [[3,5],[9,9]]"""
    out = []
    for n in sorted(nums):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def parse_patch(patch):
    """Return (removed old-line numbers, added new-line numbers, hunk headers)."""
    removed, added, hunks = [], [], []
    old = new = 0
    for line in (patch or "").splitlines():
        m = HUNK.match(line)
        if m:
            old, new = int(m.group(1)), int(m.group(3))
            hunks.append(line.split(" @@")[0] + " @@")
            continue
        if line.startswith("\\"):
            continue
        if line.startswith("-"):
            removed.append(old); old += 1
        elif line.startswith("+"):
            added.append(new); new += 1
        else:
            old += 1; new += 1
    return removed, added, hunks


def file_record(f):
    patch = f.get("patch")
    removed, added, hunks = parse_patch(patch)
    return {
        "filename": f["filename"],
        "previous_filename": f.get("previous_filename"),
        "status": f.get("status"),
        "additions": f.get("additions"),
        "deletions": f.get("deletions"),
        "patch_available": patch is not None,  # absent for binary or very large diffs
        "hunks": hunks,
        "removed_lines_old": to_ranges(removed),
        "added_lines_new": to_ranges(added),
        "patch": patch,
    }


# ---------- per-canonical ----------
def issue_info(gh, number):
    nodes, cursor, issue = [], None, None
    while True:
        d = gh.graphql(ISSUE_Q, {"owner": OWNER, "repo": REPO, "number": number, "cursor": cursor})
        issue = d["repository"]["issue"]
        if issue is None:
            return None, []
        tl = issue["timelineItems"]
        nodes += tl["nodes"]
        if not tl["pageInfo"]["hasNextPage"]:
            return issue, nodes
        cursor = tl["pageInfo"]["endCursor"]


def pr_fix(gh, repo, number):
    pr = gh.rest(f"/repos/{repo}/pulls/{number}")
    files, page = [], 1
    while page <= MAX_PR_FILE_PAGES:
        batch = gh.rest(f"/repos/{repo}/pulls/{number}/files", {"per_page": 100, "page": page})
        if not batch:
            break
        files += batch
        if len(batch) < 100:
            break
        page += 1
    return {
        "kind": "pr", "repo": repo, "number": number,
        "url": pr and pr["html_url"], "title": pr and pr["title"],
        "merged": pr and pr["merged"], "merged_at": pr and pr["merged_at"],
        "merge_commit_sha": pr and pr["merge_commit_sha"],
        "base_ref": pr and pr["base"]["ref"],
        "changed_files": pr and pr["changed_files"],
        "files_truncated": bool(pr and pr["changed_files"] > len(files)),
        "files": [file_record(f) for f in files],
    }


def commit_fix(gh, repo, sha):
    c = gh.rest(f"/repos/{repo}/commits/{sha}")
    if c is None:
        return {"kind": "commit", "repo": repo, "sha": sha, "error": "not found", "files": []}
    return {
        "kind": "commit", "repo": repo, "sha": c["sha"], "url": c["html_url"],
        "message": c["commit"]["message"],
        "author": c["commit"]["author"]["name"], "date": c["commit"]["author"]["date"],
        "parents": [p["sha"] for p in c["parents"]],
        "files_truncated": len(c.get("files", [])) >= 300,  # commit API caps at 300 files
        "files": [file_record(f) for f in c.get("files", [])],
    }


def process(gh, number):
    issue, tl = issue_info(gh, number)
    if issue is None:
        return {"canonical": number, "error": "issue not found", "fix_type": "none", "fixes": []}
    closed = [n for n in tl if n["__typename"] == "ClosedEvent"]
    last_close = closed[-1] if closed else None
    closer = last_close and last_close.get("closer")

    fixes, fix_type = [], "none"
    if issue["state"] == "CLOSED" and closer:
        if closer["__typename"] == "PullRequest" and closer.get("merged"):
            fix_type = "closed_by_pr"
            fixes.append(pr_fix(gh, closer["repository"]["nameWithOwner"], closer["number"]))
        elif closer["__typename"] == "Commit":
            fix_type = "closed_by_commit"
            fixes.append(commit_fix(gh, closer["repository"]["nameWithOwner"], closer["oid"]))
    if fix_type == "none" and issue["state"] == "CLOSED":
        linked = [p for p in issue["closedByPullRequestsReferences"]["nodes"] if p["merged"]]
        if linked:
            fix_type = "linked_pr"
            for p in linked:
                fixes.append(pr_fix(gh, p["repository"]["nameWithOwner"], p["number"]))

    candidates = []
    for n in tl:
        if n["__typename"] == "CrossReferencedEvent" and (n.get("source") or {}).get("__typename") == "PullRequest":
            s = n["source"]
            candidates.append({"kind": "cross_referenced_pr", "repo": s["repository"]["nameWithOwner"],
                               "number": s["number"], "url": s["url"], "merged": s["merged"],
                               "will_close_target": n["willCloseTarget"], "at": n["createdAt"]})
        elif n["__typename"] == "ReferencedEvent" and n.get("commit"):
            candidates.append({"kind": "referenced_commit",
                               "repo": (n.get("commitRepository") or {}).get("nameWithOwner"),
                               "sha": n["commit"]["oid"], "url": n["commit"]["url"],
                               "headline": n["commit"]["messageHeadline"], "at": n["createdAt"]})

    return {
        "canonical": number, "title": issue["title"], "url": issue["url"],
        "state": issue["state"], "state_reason": issue["stateReason"], "closed_at": issue["closedAt"],
        "close_events": len(closed),
        "closer_type": closer and closer["__typename"],
        "closer_ref": closer and (closer.get("number") or closer.get("oid")),
        "closer_pr_merged": closer and closer.get("merged"),
        "fix_type": fix_type,
        "fixes": fixes,
        "candidates": candidates,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


# ---------- summary ----------
def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def fmt(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} ({100*k/n:.1f}%, {100*lo:.1f}–{100*hi:.1f})" if n else f"{k}/0"


def summarize(pairs, excluded):
    rows = {r["canonical"]: r for r in map(json.loads, open(OUT)) if r}
    n = len(rows)
    fixed = {c for c, r in rows.items() if r["fix_type"] != "none"}
    closed = {c for c, r in rows.items() if r.get("state") == "CLOSED"}
    ft = Counter(r["fix_type"] for r in rows.values())
    sr = Counter((r.get("state"), r.get("state_reason")) for r in rows.values())
    no_patch = sum(1 for c in fixed for f in rows[c]["fixes"] for x in f["files"] if not x["patch_available"])
    trunc = sum(1 for c in fixed if any(f.get("files_truncated") for f in rows[c]["fixes"]))
    nofiles = sum(1 for c in fixed if not any(f["files"] for f in rows[c]["fixes"]))
    cand_only = sum(1 for c, r in rows.items() if r["fix_type"] == "none" and r.get("candidates"))
    p_done = [p for p in pairs if p["canonical"] in rows]
    p_fixed = [p for p in p_done if p["canonical"] in fixed]
    p_done_f = [p for p in p_done if (p["issue"], p["canonical"]) not in excluded]
    p_fixed_f = [p for p in p_done_f if p["canonical"] in fixed]
    other_repo = sum(1 for c in fixed if any(f["repo"] != f"{OWNER}/{REPO}" for f in rows[c]["fixes"]))

    L = ["# Canonical fixes (feasibility test)", "",
         "Generated by `scripts/fix_transfer/fetch_canonical_fixes.py` from `data/ground_truth/ground_truth_clean.jsonl`. "
         "GitHub API only; no OpenAI calls. Rows: `data/fix_transfer/canonical-fixes.jsonl`.", "",
         "## Canonicals", "",
         f"- Fetched: {n} unique canonicals",
         f"- Closed: {fmt(len(closed), n)}",
         f"- **With a fix found: {fmt(len(fixed), n)}**", "",
         "| fix_type | Canonicals |", "|---|---:|"]
    for k in ("closed_by_pr", "closed_by_commit", "linked_pr", "none"):
        L.append(f"| {k} | {ft.get(k, 0)} |")
    L += ["", "| state | state_reason | Canonicals |", "|---|---|---:|"]
    for (s, r), v in sorted(sr.items(), key=lambda x: -x[1]):
        L.append(f"| {s} | {r} | {v} |")
    L += ["", "## Pairs", "",
          f"- All clean pairs: canonical has a fix in {fmt(len(p_fixed), len(p_done))}",
          f"- Excluding the {len(excluded)} non-defect-canonical pairs (`gt_nondefect_filter.jsonl`): "
          f"{fmt(len(p_fixed_f), len(p_done_f))}", "",
          "## Data quality", "",
          f"- Fixed canonicals whose fix lives outside `{OWNER}/{REPO}`: {other_repo}",
          f"- Fixed canonicals where no changed files came back: {nofiles}",
          f"- Fixed canonicals with a truncated file list: {trunc}",
          f"- Changed files with no patch (binary or very large diff; no line numbers): {no_patch}",
          f"- Unfixed canonicals with only weak evidence (cross-referencing PR or referencing commit): {cand_only}", "",
          "## Caveats", "",
          "- A closer PR or commit means GitHub recorded it as closing the issue. It does not prove the change fixed the bug.",
          "- `closed_by_commit` usually means a commit message said `fixes #N`; it may be one commit of a larger change.",
          "- Line numbers are from the diff: removed lines use the old file's numbering, added lines the new file's.", ""]
    open(SUMMARY, "w").write("\n".join(L))
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--summary-only", action="store_true")
    a = ap.parse_args()

    pairs = [json.loads(l) for l in open(PAIRS) if l.strip()]
    excluded = {(r["issue"], r["canonical"]) for r in map(json.loads, open(NONDEFECT)) if r.get("excluded")} \
        if os.path.exists(NONDEFECT) else set()
    canonicals = sorted({p["canonical"] for p in pairs})
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    done = {json.loads(l)["canonical"] for l in open(OUT)} if os.path.exists(OUT) else set()

    if not a.summary_only:
        token = dotenv_values(os.path.join(ROOT, ".env")).get("GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            sys.exit("GITHUB_TOKEN missing from .env")
        gh = GitHub(token)
        todo = [c for c in canonicals if c not in done][: a.limit]
        print(f"{len(canonicals)} canonicals, {len(done)} already done, {len(todo)} to fetch", file=sys.stderr)
        with open(OUT, "a") as fh:
            for i, c in enumerate(todo, 1):
                try:
                    row = process(gh, c)
                except Exception as e:  # keep going; failed rows are retried next run
                    print(f"  #{c} failed: {e}", file=sys.stderr)
                    continue
                fh.write(json.dumps(row) + "\n"); fh.flush()
                print(f"[{i}/{len(todo)}] #{c} {row.get('state')} {row['fix_type']} "
                      f"files={sum(len(f['files']) for f in row['fixes'])} calls={gh.calls}", file=sys.stderr)
    if os.path.exists(OUT):
        summarize(pairs, excluded)


if __name__ == "__main__":
    main()
