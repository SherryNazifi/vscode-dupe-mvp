"""Look up fixes for side-A candidates of the hard non-duplicate set.

Same lookup as fetch_canonical_fixes.py (imported, not copied): closing PR or
commit, else a merged PR linked as closing the issue; changed files and lines.

Issues looked up:
  source 1  Cat-1 controls reviewed "not duplicate" (review-cat1-evaluation-top5.jsonl):
            each issue of the pair that carries a `bug` label
  source 3  Cat-3 rows reviewed `pick_wrong` (review-cat3-evaluation-top20.jsonl), not
            sharing an issue with the duplicate sample: each bug-labelled issue
  source 5  pile2 issues: `bug` label, closed, in no duplicate bucket or ground-truth
            edge, not in the duplicate sample
Source 4 (fixed canonicals) is already in canonical-fixes.jsonl and is not re-fetched.

Output (one row per issue, resumable; issues already present are skipped):
  data/fix_transfer/issue-fixes.jsonl   (same schema as canonical-fixes.jsonl, plus
                                         `issue` and `sources`)

GitHub API only; no OpenAI calls. Needs GITHUB_TOKEN in .env.
Usage: python3 scripts/fix_transfer/fetch_issue_fixes.py [--limit N] [--dry-run]
"""
import argparse
import json
import os
import sys

from dotenv import dotenv_values

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.dirname(HERE))  # scripts/
sys.path.insert(0, HERE)
from paths import data_path  # noqa: E402
from fetch_canonical_fixes import GitHub, process  # noqa: E402

OUT = data_path("issue-fixes.jsonl")


def jl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def candidates():
    sample = jl(data_path("fix-transfer-sample.jsonl"))
    sample_ids = {r["issue"] for r in sample} | {r["canonical"] for r in sample}
    raw = {}
    for f in ("pile1.jsonl", "pile2.jsonl", "_eval_cat1_raw.jsonl"):
        for d in jl(data_path(f)):
            raw.setdefault(d["number"], d)
    bug = lambda n: "bug" in (raw.get(n, {}).get("labels") or [])

    src = {}
    for r in jl(data_path("review-cat1-evaluation-top5.jsonl")):
        if r["human_verdict"] == "not duplicate":
            for n in (r["issue"], r["picked_canonical"]):
                if bug(n):
                    src.setdefault(n, set()).add(1)
    for r in jl(data_path("review-cat3-evaluation-top20.jsonl")):
        if r["human_verdict"] == "pick_wrong" and not ({r["issue"], r["picked_canonical"]} & sample_ids):
            for n in (r["issue"], r["picked_canonical"]):
                if bug(n):
                    src.setdefault(n, set()).add(3)
    in_gt = set()
    for b in jl(data_path("buckets.jsonl")):
        in_gt |= set(b["members"])
    for g in jl(data_path("ground_truth.jsonl")):
        in_gt |= {g["issue"], g["canonical"]}
    for d in jl(data_path("pile2.jsonl")):
        n = d["number"]
        if bug(n) and d["state"] == "closed" and n not in in_gt and n not in sample_ids:
            src.setdefault(n, set()).add(5)
    return src


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    src = candidates()
    done = {json.loads(l)["issue"] for l in open(OUT)} if os.path.exists(OUT) else set()
    todo = [n for n in sorted(src) if n not in done][: a.limit]
    by = {s: sum(1 for v in src.values() if s in v) for s in (1, 3, 5)}
    print(f"candidates {len(src)} (source1 {by[1]}, source3 {by[3]}, source5 {by[5]}); "
          f"{len(done)} done, {len(todo)} to fetch", file=sys.stderr)
    if a.dry_run:
        return

    token = dotenv_values(os.path.join(ROOT, ".env")).get("GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN missing from .env")
    gh = GitHub(token)
    with open(OUT, "a") as fh:
        for i, n in enumerate(todo, 1):
            try:
                row = process(gh, n)
            except Exception as e:  # keep going; failed rows are retried next run
                print(f"  #{n} failed: {e}", file=sys.stderr)
                continue
            row = {"issue": row.pop("canonical"), "sources": sorted(src[n]), **row}
            fh.write(json.dumps(row) + "\n"); fh.flush()
            print(f"[{i}/{len(todo)}] #{n} {row.get('state_reason')} {row['fix_type']} "
                  f"files={sum(len(f['files']) for f in row['fixes'])} calls={gh.calls}", file=sys.stderr)
    print(f"done; {gh.calls} API calls", file=sys.stderr)


if __name__ == "__main__":
    main()
