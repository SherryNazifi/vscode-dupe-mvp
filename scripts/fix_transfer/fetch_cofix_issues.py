"""Fetch every microsoft/vscode issue closed in the pile window, with the PRs that fixed it.

Window: 2025-12-30 .. 2026-07-13 (first pile1 issue created .. last pile2 issue created).
One GraphQL search per day slice (split further if a slice exceeds GitHub's 1000-result
search cap), 100 issues per page. For each issue it records the merged microsoft/vscode
PRs linked to it by any of:
  closer_pr       the issue's last ClosedEvent.closer is a merged PR
  closer_commit   ClosedEvent.closer is a commit; the PR is the merged PR whose merge
                  commit is that commit (else the only merged associated PR, else none)
  linked_pr       merged PR in closedByPullRequestsReferences (closing keyword or manual link)
plus labels, author, state reason and GitHub's own "marked as duplicate" events.

Output (resumable by slice; slices already in cofix-slices.jsonl are skipped):
  data/fix_transfer/cofix/cofix-issues.jsonl   one row per issue
  data/fix_transfer/cofix/cofix-slices.jsonl   one row per finished slice

GitHub API only; no OpenAI calls. Needs GITHUB_TOKEN in .env.
Usage: python3 scripts/fix_transfer/fetch_cofix_issues.py [--max-slices N] [--dry-run]
"""
import argparse
import datetime as dt
import json
import os
import sys

from dotenv import dotenv_values

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from paths import data_path  # noqa: E402
from fetch_canonical_fixes import GitHub  # noqa: E402

START, END = dt.date(2025, 12, 30), dt.date(2026, 7, 13)
REPO = "microsoft/vscode"
OUTDIR = data_path("fix_transfer/cofix")
ISSUES = os.path.join(OUTDIR, "cofix-issues.jsonl")
SLICES = os.path.join(OUTDIR, "cofix-slices.jsonl")
CAP = 1000

Q = """
query($q: String!, $cursor: String) {
  rateLimit { remaining cost resetAt }
  search(query: $q, type: ISSUE, first: 100, after: $cursor) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on Issue {
        number title url createdAt closedAt state stateReason
        author { login }
        labels(first: 30) { nodes { name } }
        closedByPullRequestsReferences(first: 15, includeClosedPrs: true) {
          nodes { number title merged mergedAt repository { nameWithOwner } }
        }
        timelineItems(last: 10, itemTypes: [CLOSED_EVENT, MARKED_AS_DUPLICATE_EVENT]) {
          nodes {
            __typename
            ... on ClosedEvent {
              createdAt
              closer {
                __typename
                ... on PullRequest { number title merged mergedAt repository { nameWithOwner } }
                ... on Commit {
                  oid
                  associatedPullRequests(first: 5) {
                    nodes { number title merged mergedAt mergeCommit { oid }
                            repository { nameWithOwner } }
                  }
                }
              }
            }
            ... on MarkedAsDuplicateEvent {
              createdAt
              canonical { __typename ... on Issue { number } ... on PullRequest { number } }
              duplicate { __typename ... on Issue { number } ... on PullRequest { number } }
            }
          }
        }
      }
    }
  }
}
"""


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def query(lo, hi):
    return f"repo:{REPO} is:issue closed:{iso(lo)}..{iso(hi)}"


def pr_ref(p, via):
    return {"pr": p["number"], "pr_title": p["title"], "merged_at": p["mergedAt"], "via": via}


def parse(n):
    fixes, dup_events, notes = [], [], []
    for p in n["closedByPullRequestsReferences"]["nodes"]:
        if p["merged"] and p["repository"]["nameWithOwner"] == REPO:
            fixes.append(pr_ref(p, "linked_pr"))
    closed = [e for e in n["timelineItems"]["nodes"] if e["__typename"] == "ClosedEvent"]
    closer = closed[-1]["closer"] if closed and n["state"] == "CLOSED" else None
    if closer and closer["__typename"] == "PullRequest":
        if closer["merged"] and closer["repository"]["nameWithOwner"] == REPO:
            fixes.append(pr_ref(closer, "closer_pr"))
    elif closer and closer["__typename"] == "Commit":
        prs = [p for p in closer["associatedPullRequests"]["nodes"]
               if p["merged"] and p["repository"]["nameWithOwner"] == REPO]
        exact = [p for p in prs if (p.get("mergeCommit") or {}).get("oid") == closer["oid"]]
        pick = exact or (prs if len(prs) == 1 else [])
        if pick:
            fixes.append(pr_ref(pick[0], "closer_commit"))
        else:
            notes.append(f"commit closer {closer['oid'][:10]} with {len(prs)} merged PRs, none matched")
    for e in n["timelineItems"]["nodes"]:
        if e["__typename"] == "MarkedAsDuplicateEvent":
            dup_events.append({"canonical": (e.get("canonical") or {}).get("number"),
                               "duplicate": (e.get("duplicate") or {}).get("number"), "at": e["createdAt"]})
    merged = {}
    for f in fixes:
        m = merged.setdefault(f["pr"], {**f, "via": []})
        m["via"].append(f["via"])
    return {
        "number": n["number"], "title": n["title"], "url": n["url"],
        "author": (n.get("author") or {}).get("login"),
        "created_at": n["createdAt"], "closed_at": n["closedAt"],
        "state": n["state"], "state_reason": n["stateReason"],
        "labels": [l["name"] for l in n["labels"]["nodes"]],
        "closer_type": closer and closer["__typename"],
        "fix_prs": sorted(merged.values(), key=lambda x: x["pr"]),
        "marked_duplicate_events": dup_events, "notes": notes,
    }


def fetch_slice(gh, lo, hi, out):
    """Fetch one closed-at range; returns list of finished (lo, hi, n) sub-slices."""
    rows, cursor, total = [], None, None
    while True:
        d = gh.graphql(Q, {"q": query(lo, hi), "cursor": cursor})
        s = d["search"]
        if total is None:
            total = s["issueCount"]
            if total > CAP and hi - lo > dt.timedelta(minutes=10):
                mid = lo + (hi - lo) / 2
                print(f"  {iso(lo)}..{iso(hi)} has {total} > {CAP}; splitting", file=sys.stderr)
                return fetch_slice(gh, lo, mid, out) + fetch_slice(gh, mid + dt.timedelta(seconds=1), hi, out)
        rows += [parse(n) for n in s["nodes"] if n]
        if not s["pageInfo"]["hasNextPage"]:
            break
        cursor = s["pageInfo"]["endCursor"]
    for r in rows:
        r["slice"] = iso(lo)
        out.write(json.dumps(r) + "\n")
    out.flush()
    return [(iso(lo), iso(hi), total, len(rows), d["rateLimit"]["remaining"])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-slices", type=int)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    os.makedirs(OUTDIR, exist_ok=True)
    done = {json.loads(l)["day"] for l in open(SLICES)} if os.path.exists(SLICES) else set()
    days = [START + dt.timedelta(days=i) for i in range((END - START).days + 1)]
    todo = [d for d in days if d.isoformat() not in done][: a.max_slices]
    print(f"{len(days)} day slices, {len(done)} done, {len(todo)} to fetch", file=sys.stderr)
    if a.dry_run:
        return
    token = dotenv_values(os.path.join(ROOT, ".env")).get("GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN missing from .env")
    gh = GitHub(token)
    # A day's issue rows are written before its slice row; a crash mid-day leaves rows without
    # a slice row, and the rerun appends them again. analyze_cofix.py de-duplicates by number.
    with open(ISSUES, "a") as out, open(SLICES, "a") as sl:
        for i, day in enumerate(todo, 1):
            lo = dt.datetime.combine(day, dt.time(0, 0, 0))
            hi = dt.datetime.combine(day, dt.time(23, 59, 59))
            try:
                parts = fetch_slice(gh, lo, hi, out)
            except Exception as e:  # retried next run
                print(f"  {day} failed: {e}", file=sys.stderr)
                continue
            total, got = sum(p[2] for p in parts), sum(p[3] for p in parts)
            sl.write(json.dumps({"day": day.isoformat(), "parts": len(parts), "issue_count": total,
                                 "fetched": got}) + "\n"); sl.flush()
            print(f"[{i}/{len(todo)}] {day} issues={got}/{total} calls={gh.calls} "
                  f"remaining={parts[-1][4]}", file=sys.stderr)
    print(f"done; {gh.calls} API calls", file=sys.stderr)


if __name__ == "__main__":
    main()
