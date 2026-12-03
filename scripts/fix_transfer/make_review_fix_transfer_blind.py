"""Blind review sheet: 24 duplicate + 25 hard non-duplicate pairs, shuffled.

Question per pair: would issue A's fix, applied as-is, make issue B's reported
problem go away?

Inputs:  fix-transfer-sample.jsonl (minus rank 1), hard-negative-sample.jsonl,
         canonical-fixes.jsonl, issue-fixes.jsonl, norm-pile{1,2}.jsonl, norm-eval-cat1.jsonl,
         review-fix-transfer.jsonl (only to reuse already-fetched PR descriptions).
GitHub API (free): one call per PR whose description is not already stored. No OpenAI calls.

Blinding:
  - neutral sides: `issue_a` (has the fix) and `issue_b`; no "canonical"/"duplicate" wording
  - not shown: any issue labels, B's close reason, similarity, sample rank, source, issue URLs
    (A's labels went too: `verified` alone predicted the group for 32/49 pairs)
  - every issue/PR reference (#N, owner/repo#N, .../issues/N) in issue texts, fix texts and
    diffs is replaced by `#[ref]`, A's own number included
  - no dates: no issue creation dates, no fix merge dates, no "filed after fix" flag
    (dates and the timing flag go to the key only)
  - no issue or PR numbers and no commit SHAs: numbers rise over time, so they act as
    dates (A < #310000 alone predicted the group for 43/49 pairs). The key maps pair_id
    back to the issues.
  - order shuffled with a fixed seed

Outputs: data/fix_transfer/review-fix-transfer-blind.jsonl   (blank; every check and human_verdict empty)
         data/fix_transfer/review-fix-transfer-blind.md      (read-only rendering)
         ~/Documents/vscode-dupe-key/fix-transfer-blind-key.jsonl  (answers + timing; outside the repo, never shown)
         data/fix_transfer/BLIND-REVIEW-INSTRUCTIONS.md      (for the fresh reviewing session)
         ~/Downloads/blind-review/                           (copies of sheet .jsonl/.md + instructions only;
                                                              the reviewer writes its verdicts there)
Refuses to overwrite a sheet that has any check or verdict filled in.
"""
import json
import os
import random
import re
import shutil
import sys

from dotenv import dotenv_values

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from paths import data_path, rel  # noqa: E402
from fetch_canonical_fixes import GitHub  # noqa: E402

SEED = 20261203
DROP_DUP_RANK = 1
OUT_JSONL = data_path("review-fix-transfer-blind.jsonl")
OUT_MD = data_path("review-fix-transfer-blind.md")
KEY = os.path.expanduser("~/Documents/vscode-dupe-key/fix-transfer-blind-key.jsonl")  # outside the repo and the review folder on purpose
INSTR = data_path("BLIND-REVIEW-INSTRUCTIONS.md")
REVIEW_DIR = os.path.expanduser("~/Downloads/blind-review")  # what the reviewing session sees
VERDICTS = data_path("fix-transfer-blind-verdicts.jsonl")
BLANK = ["check_same_bug", "check_fix_addresses_a", "check_fix_addresses_b",
         "check_testable", "check_timing", "human_verdict", "human_notes"]
REF = re.compile(r"(?:https?://github\.com/[\w.-]+/[\w.-]+/(?:issues|pull)/(\d+))"
                 r"|(?:[\w.-]+/[\w.-]+#(\d+))|(?<![\w/&])#(\d{3,7})\b")


def jl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


# In code (diffs), a bare #N can be a CSS/JSON colour (#252526); there it counts as an issue
# reference only after "(" or a referencing word.
CODE_REF_CONTEXT = re.compile(r"(?:\(|\b(?:see|issue|issues|fix|fixes|fixed|close|closes|closed|"
                              r"resolve|resolves|ref|refs|regression)\s+)$", re.I)


def redact(text, keep=None, code=False):
    text = text or ""

    def sub(m):
        n = int(m.group(1) or m.group(2) or m.group(3))
        if m.group(3) and code and not CODE_REF_CONTEXT.search(text[max(0, m.start() - 20):m.start()]):
            return m.group(0)
        return m.group(0) if n == keep else "#[ref]"
    return REF.sub(sub, text)


def main():
    if os.path.exists(OUT_JSONL) and any(any(r.get(k) for k in BLANK) for r in jl(OUT_JSONL)):
        sys.exit(f"{rel(OUT_JSONL)} already has review entries; not overwriting.")

    raw, norm = {}, {}
    for f in ("pile1.jsonl", "pile2.jsonl", "_eval_cat1_raw.jsonl"):
        for d in jl(data_path(f)):
            raw.setdefault(d["number"], d)
    for f in ("norm-pile1.jsonl", "norm-pile2.jsonl", "norm-eval-cat1.jsonl"):
        for d in jl(data_path(f)):
            norm.setdefault(d["number"], d)
    doc = lambda n: (norm.get(n) or {}).get("document") or f"{raw[n]['title']}\n\n{raw[n].get('body') or ''}"
    cfix = {r["canonical"]: r for r in jl(data_path("canonical-fixes.jsonl"))}
    ifix = {r["issue"]: r for r in jl(data_path("issue-fixes.jsonl"))}
    fixrec = lambda n: ifix.get(n) or cfix[n]

    known_desc = {}
    for r in jl(data_path("review-fix-transfer.jsonl")):
        for f in r["fixes"]:
            known_desc[f["url"]] = f["description"]

    pairs = []
    for r in jl(data_path("fix-transfer-sample.jsonl")):
        if r["rank"] != DROP_DUP_RANK:
            pairs.append({"is_duplicate": True, "group": "duplicate", "source": "fix-transfer-sample",
                          "verified": "ground_truth", "original_rank": r["rank"],
                          "issue_a": r["canonical"], "issue_b": r["issue"], "similarity": r["similarity"]})
    for r in jl(data_path("hard-negative-sample.jsonl")):
        pairs.append({"is_duplicate": False, "group": "non_duplicate", "source": f"source_{r['source']}",
                      "verified": "human_reviewed" if r["verified"] else "unverified",
                      "original_rank": r["rank"], "issue_a": r["issue_a"], "issue_b": r["issue_b"],
                      "similarity": r["similarity"]})
    ids = [n for p in pairs for n in (p["issue_a"], p["issue_b"])]
    assert len(ids) == len(set(ids)), "an issue appears in two pairs"
    random.Random(SEED).shuffle(pairs)

    gh, calls = None, 0

    def api():
        nonlocal gh
        if gh is None:
            gh = GitHub(dotenv_values(os.path.join(ROOT, ".env")).get("GITHUB_TOKEN"))
        return gh

    for n in ids:  # Cat-1 snapshot records have no created_at
        if not raw[n].get("created_at"):
            raw[n]["created_at"] = api().rest(f"/repos/microsoft/vscode/issues/{n}")["created_at"]
            calls += 1

    rows = []
    for i, p in enumerate(pairs, 1):
        p["pair_id"] = f"P{i:02d}"
        a, b = p["issue_a"], p["issue_b"]
        fr = fixrec(a)
        fixes, merges = [], []
        for f in fr["fixes"]:
            if f["kind"] == "pr":
                desc = known_desc.get(f["url"])
                if desc is None:
                    desc = (api().rest(f"/repos/{f['repo']}/pulls/{f['number']}") or {}).get("body") or ""
                    calls += 1
                ref, merged, title = "pull request", f.get("merged_at"), f.get("title") or ""
            else:
                desc = f.get("message") or ""
                ref, merged, title = "commit", f.get("date"), desc.split("\n")[0]
            merges.append(merged)
            fixes.append({"kind": ref, "title": redact(title),
                          "description": redact(desc),
                          "files": [{"filename": x["filename"], "status": x["status"],
                                     "additions": x["additions"], "deletions": x["deletions"],
                                     "patch": redact(x["patch"], code=True) if x["patch"] else None} for x in f["files"]]})
        files = [x for f in fixes for x in f["files"]]
        first_merge = min((m or "") for m in merges) or None
        p.update({"issue_a_created": raw[a]["created_at"], "issue_b_created": raw[b]["created_at"],
                  "fix_first_merged_at": first_merge,
                  "issue_b_filed_after_fix_merged": bool(first_merge and raw[b]["created_at"] > first_merge)})
        row = {"pair_id": p["pair_id"],
               "issue_a_title": raw[a]["title"],
               "issue_a_doc": redact(doc(a)),
               "fixes": fixes, "fix_touches_tests": any("test" in x["filename"].lower() for x in files),
               "issue_b_title": raw[b]["title"],
               "issue_b_doc": redact(doc(b))}
        row.update({k: "" for k in BLANK})
        rows.append(row)

    for path, data in ((OUT_JSONL, rows), (KEY, [{k: p[k] for k in (
            "pair_id", "is_duplicate", "group", "source", "verified", "issue_a", "issue_b",
            "similarity", "original_rank", "issue_a_created", "issue_b_created", "fix_first_merged_at",
            "issue_b_filed_after_fix_merged")} | {"shuffle_seed": SEED} for p in pairs])):
        with open(path + ".tmp", "w") as fh:
            for r in data:
                fh.write(json.dumps(r) + "\n")
        os.replace(path + ".tmp", path)

    L = ["# Fix-transfer blind review sheet", "",
         f"Read-only rendering of `{os.path.basename(OUT_JSONL)}`.", "",
         "**Question:** would issue A's fix, applied as-is, make issue B's reported problem go away?", "",
         "Read in order: issue B → fix → issue A. Issue and PR references are shown as `#[ref]`.", ""]
    for r in rows:
        L += ["---", "", f"## {r['pair_id']}", "",
              "### Issue B", "",
              "```text", r["issue_b_doc"].strip()[:4000], "```", ""]
        for f in r["fixes"]:
            L += [f"### Fix ({f['kind']})", "", f"**{f['title']}**", ""]
            if f["description"].strip():
                L += ["```text", f["description"].strip()[:3000], "```", ""]
            for x in f["files"]:
                L += [f"`{x['filename']}` ({x['status']}, +{x['additions']}/-{x['deletions']})", "",
                      "```diff", (x["patch"] or "(no patch)").strip(), "```", ""]
        L += ["### Issue A", "",
              "```text", r["issue_a_doc"].strip()[:4000], "```", ""]
    open(OUT_MD, "w").write("\n".join(L))

    sheet, sheet_md, verdicts = (os.path.basename(x) for x in (OUT_JSONL, OUT_MD, VERDICTS))
    open(INSTR, "w").write(f"""# Blind fix-transfer review: instructions

You are reviewing {len(rows)} issue pairs from microsoft/vscode. For each pair, issue A has a
merged fix. Decide whether that fix, applied as-is, would make issue B's reported problem go
away. Some pairs are true duplicates and some are not; you are not told which, or how many.

## Work only in this folder
This folder holds everything you need:
- `{sheet}` (the sheet; one row per pair)
- `{sheet_md}` (the same content, easier to read)
- this file

## Do not
- read, list, or search any file outside this folder
- look for an answer key (it exists elsewhere; do not search for it)
- open GitHub or any web page, or search for these issue titles (issue pages show
  duplicate links)
- edit the sheet

If you see answer information by accident, stop and say so in your report.

## What to record
Write one row per pair to `{verdicts}` in this folder (create it), in the sheet's
order, with exactly these fields:

| Field | Values |
|---|---|
| `pair_id` | P01 ... |
| `check_same_bug` | yes / no / unclear: A and B describe the same defect |
| `check_fix_addresses_a` | yes / no / unclear: the fix plausibly explains A's bug |
| `check_fix_addresses_b` | yes / partial / no / unclear: B's symptom traces to the changed lines |
| `check_testable` | yes / hard / no: unit-testable code, small reproducible input |
| `check_timing` | ok / warning / unclear: warning only if B's text reports a version that the texts show already has the fix (no dates are given) |
| `verdict` | transfers / partial / does_not_transfer / unclear |
| `notes` | one-line reason |
| `reviewer` | `claude-model-blind` |

Judge each pair on its own text and diff. Use `unclear` when the text is too thin; do not guess
to balance the counts. When done, report the verdict counts only.
""")

    # Isolated review folder: only the sheet and the instructions, nothing that leads back here.
    os.makedirs(REVIEW_DIR, exist_ok=True)
    existing = set(os.listdir(REVIEW_DIR)) - {sheet, sheet_md, os.path.basename(INSTR)}
    if existing:
        sys.exit(f"{REVIEW_DIR} holds other files {sorted(existing)}; not touching it.")
    for src in (OUT_JSONL, OUT_MD, INSTR):
        shutil.copyfile(src, os.path.join(REVIEW_DIR, os.path.basename(src)))
    print(f"wrote {len(rows)} rows; key, md, instructions, review folder; {calls} GitHub calls for PR descriptions")


if __name__ == "__main__":
    main()
