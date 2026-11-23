"""Review sheet for the 25-pair fix-transfer feasibility sample.

Question per pair: would the canonical's fix, applied as-is, make the duplicate's
reported problem go away?

Each row is laid out in reading order: DUPLICATE first, then the FIX (description +
diff), then the CANONICAL, so the canonical's wording does not shape how the
duplicate is read. Embedding similarity is deliberately left out; it chose the
sample and should not influence the verdict. No model notes are included.

All check_* fields, `human_verdict` and `human_notes` are left blank.

  check_same_bug                  yes | no | unclear   duplicate is the same bug as the canonical
  check_fix_addresses_canonical   yes | no | unclear   fix plausibly explains the canonical's bug
  check_fix_addresses_duplicate   yes | partial | no | unclear   duplicate's symptom traces to the changed lines
  check_testable                  yes | hard | no      unit-testable code, small reproducible input
  check_timing                    ok | warning         warning: duplicate reports a version that already has the fix
  human_verdict                   keep | keep_hard_to_test | partial | swap | unclear
  human_notes                     one-line reason

Inputs: data/fix_transfer/fix-transfer-sample.jsonl, data/fix_transfer/canonical-fixes.jsonl,
        data/processed/norm-pile{1,2}.jsonl, data/raw/pile{1,2}.jsonl.
GitHub API (free, needs GITHUB_TOKEN in .env): one call per PR, for its description.
Outputs: data/fix_transfer/review-fix-transfer.jsonl   (fill this in)
         data/fix_transfer/review-fix-transfer.md      (read-only rendering)
Refuses to overwrite a sheet that already has any check/verdict filled in.
"""
import json
import os
import sys

import requests
from dotenv import dotenv_values

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401
OUT_JSONL = data_path("review-fix-transfer.jsonl")
OUT_MD = data_path("review-fix-transfer.md")
URL = "https://github.com/microsoft/vscode/issues/{}"
BLANK = ["check_same_bug", "check_fix_addresses_canonical", "check_fix_addresses_duplicate",
         "check_testable", "check_timing", "human_verdict", "human_notes"]


def jl(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def main():
    if os.path.exists(OUT_JSONL) and any(any(r.get(k) for k in BLANK) for r in jl(OUT_JSONL)):
        sys.exit(f"{OUT_JSONL} already has review entries; not overwriting.")

    raw, norm = {}, {}
    for f in ("pile1.jsonl", "pile2.jsonl"):
        for d in jl(data_path(f)):
            raw[d["number"]] = d
    for f in ("norm-pile1.jsonl", "norm-pile2.jsonl"):
        for d in jl(data_path(f)):
            norm[d["number"]] = d
    fixes = {r["canonical"]: r for r in jl(data_path("canonical-fixes.jsonl"))}
    sample = jl(data_path("fix-transfer-sample.jsonl"))

    token = dotenv_values(os.path.join(ROOT, ".env")).get("GITHUB_TOKEN")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})

    def doc(n):
        return (norm.get(n) or {}).get("document") or f"{raw[n]['title']}\n\n{raw[n].get('body') or ''}"

    rows = []
    for smp in sample:
        q, c = smp["issue"], smp["canonical"]
        fr = fixes[c]
        fix_out = []
        for f in fr["fixes"]:
            if f["kind"] == "pr":
                r = s.get(f"https://api.github.com/repos/{f['repo']}/pulls/{f['number']}", timeout=60)
                r.raise_for_status()
                desc = r.json().get("body") or ""
                ref, merged = f"PR #{f['number']}", f.get("merged_at")
            else:
                desc = f.get("message") or ""
                ref, merged = f"commit {f['sha'][:10]}", f.get("date")
            fix_out.append({
                "ref": ref, "url": f.get("url"), "title": f.get("title") or desc.split("\n")[0],
                "merged_at": merged, "description": desc,
                "files": [{"filename": x["filename"], "status": x["status"],
                           "additions": x["additions"], "deletions": x["deletions"],
                           "patch": x["patch"]} for x in f["files"]],
            })
        first_merge = min((f["merged_at"] or "") for f in fix_out) or None
        row = {
            "rank": smp["rank"],
            "issue": q, "issue_url": URL.format(q), "issue_title": raw[q]["title"],
            "issue_created": raw[q]["created_at"], "issue_doc": doc(q),
            "fix_type": fr["fix_type"], "fixes": fix_out,
            "fix_touches_tests": smp["fix_touches_tests"],
            "canonical": c, "canonical_url": URL.format(c), "canonical_title": raw[c]["title"],
            "canonical_created": raw[c]["created_at"], "canonical_labels": raw[c]["labels"],
            "canonical_state_reason": fr.get("state_reason"), "canonical_doc": doc(c),
            "issue_filed_after_fix_merged": bool(first_merge and raw[q]["created_at"] > first_merge),
        }
        row.update({k: "" for k in BLANK})
        rows.append(row)

    tmp = OUT_JSONL + ".tmp"
    with open(tmp, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    os.replace(tmp, OUT_JSONL)

    L = ["# Fix-transfer review sheet", "",
         "Fill in `data/fix_transfer/review-fix-transfer.jsonl`; this file is a read-only rendering. "
         "Generated by `scripts/fix_transfer/make_review_fix_transfer.py`.", "",
         "**Question:** would the canonical's fix, applied as-is, make the duplicate's problem go away?", "",
         "Read in order: duplicate → fix → canonical.", "",
         "| Field | Values |", "|---|---|",
         "| `check_same_bug` | yes / no / unclear |",
         "| `check_fix_addresses_canonical` | yes / no / unclear |",
         "| `check_fix_addresses_duplicate` | yes / partial / no / unclear |",
         "| `check_testable` | yes / hard / no |",
         "| `check_timing` | ok / warning |",
         "| `human_verdict` | keep / keep_hard_to_test / partial / swap / unclear |",
         "| `human_notes` | one-line reason |", ""]
    for r in rows:
        L += ["---", "", f"## {r['rank']}. #{r['issue']} → #{r['canonical']}", "",
              f"### Duplicate [#{r['issue']}]({r['issue_url']}), filed {r['issue_created'][:10]}", "",
              "```text", r["issue_doc"].strip()[:4000], "```", ""]
        for f in r["fixes"]:
            L += [f"### Fix: [{f['ref']}]({f['url']}), merged {(f['merged_at'] or '')[:10]}", "",
                  f"**{f['title']}**", ""]
            if f["description"].strip():
                L += ["```text", f["description"].strip()[:3000], "```", ""]
            for x in f["files"]:
                L += [f"`{x['filename']}` ({x['status']}, +{x['additions']}/-{x['deletions']})", "",
                      "```diff", (x["patch"] or "(no patch)").strip(), "```", ""]
        L += [f"### Canonical [#{r['canonical']}]({r['canonical_url']}), filed {r['canonical_created'][:10]}, "
              f"closed {r['canonical_state_reason']}", "",
              "```text", r["canonical_doc"].strip()[:4000], "```", ""]
        if r["issue_filed_after_fix_merged"]:
            L += ["Note: the duplicate was filed after the fix merged. Check which version it reports.", ""]
        L += ["**Checks:** same bug ☐ · fix addresses canonical ☐ · fix addresses duplicate ☐ · "
              "testable ☐ · timing ☐ · verdict ☐", ""]
    open(OUT_MD, "w").write("\n".join(L))
    print(f"wrote {len(rows)} rows to {OUT_JSONL} and {OUT_MD}")


if __name__ == "__main__":
    main()
