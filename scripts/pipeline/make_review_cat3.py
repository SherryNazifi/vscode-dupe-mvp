# --- resolve data/ paths relative to repo root ---
import os as _os
_root = _os.path.dirname(_os.path.abspath(__file__))
while not _os.path.isdir(_os.path.join(_root, "data")) and _root != _os.path.dirname(_root):
    _root = _os.path.dirname(_root)
import sys as _sys; _sys.path.insert(0, _os.path.join(_root, "scripts"))
from paths import data_path  # noqa: E402
_os.chdir(_os.path.join(_root, "data"))
import json

# Build the category-3 (known_canonical_query) review set: the cases where
# retrieval DID surface the true canonical in the top 20, but the judge still
# failed it. Two failure modes:
#   picked_distractor - judge chose some other candidate
#   picked_none       - judge abstained despite the canonical being present
# These isolate judge error from retrieval error, since retrieval is known-good
# for every row here. Layout mirrors review-cat1-evaluation-top5.jsonl so the
# same review workflow applies.

CANDIDATES = data_path("evaluation-candidates.jsonl")
JUDGED = data_path("evaluation-top20.jsonl")
QUERY_DOCS = data_path("norm-pile1.jsonl")     # the queried issues
CAND_DOCS = data_path("norm-pile2.jsonl")      # the retrieval corpus
OUT_FILE = data_path("review-cat3-evaluation-top20.jsonl")

URL = "https://github.com/microsoft/vscode/issues/{}"


def load_jsonl(path):
    out = []
    for line in open(path):
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def load_docs(path):
    return {r["number"]: r for r in load_jsonl(path)}


docs = load_docs(QUERY_DOCS)
docs.update(load_docs(CAND_DOCS))

cands = {r["number"]: r for r in load_jsonl(CANDIDATES) if r["category"] == 3}
judged = {r["issue"]: r for r in load_jsonl(JUDGED) if r["category"] == 3}

# Hand-entered review labels are the one thing here that cannot be regenerated,
# so carry them over from an existing output instead of blanking them. Keyed by
# issue number, which is stable across regenerations.
REVIEW_FIELDS = ("human_verdict", "human_notes")
prior = {}
if _os.path.exists(OUT_FILE):
    for r in load_jsonl(OUT_FILE):
        kept = {k: r.get(k, "") for k in REVIEW_FIELDS if str(r.get(k, "")).strip()}
        if kept:
            prior[r["issue"]] = kept


def title_of(num):
    return (docs.get(num) or {}).get("title", "")


def doc_of(num):
    return (docs.get(num) or {}).get("document", "")


def rank_score(cand_row, num):
    for c in cand_row["candidates"]:
        if c["number"] == num:
            return c["rank"], c["score"]
    return None, None


rows = []
for num, cr in cands.items():
    if not cr["true_canonical_in_top20"]:
        continue                      # retrieval miss, not a judge failure
    jr = judged.get(num)
    if jr is None:
        continue
    truth = cr["true_canonical"]
    picked = jr["picked_canonical"]
    if picked in truth:
        continue                      # judge got it right
    mode = "picked_none" if picked is None else "picked_distractor"

    picked_rank, picked_score = rank_score(cr, picked) if picked else (None, None)
    # the best-ranked true canonical, i.e. what the judge should have picked
    tc = min(truth, key=lambda t: rank_score(cr, t)[0] or 999)
    tc_rank, tc_score = rank_score(cr, tc)

    rows.append({
        "issue": num,
        "issue_url": URL.format(num),
        "issue_title": cr["title"],
        "issue_doc": doc_of(num),
        "failure_mode": mode,
        # what the judge did
        "picked_canonical": picked,
        "picked_url": URL.format(picked) if picked else None,
        "picked_title": title_of(picked) if picked else None,
        "picked_doc": doc_of(picked) if picked else "",
        "picked_rank": picked_rank,
        "picked_score": picked_score,
        # what it should have done
        "true_canonical": tc,
        "true_canonical_all": truth,
        "true_canonical_url": URL.format(tc),
        "true_canonical_title": title_of(tc),
        "true_canonical_doc": doc_of(tc),
        "true_canonical_rank": tc_rank,
        "true_canonical_score": tc_score,
        "judge_confidence": jr.get("confidence"),
        "judge_evidence": jr.get("evidence"),
        # <-- you fill these in; preserved across re-runs
        "human_verdict": "",
        "human_notes": "",
    })
    rows[-1].update(prior.get(num, {}))

# Group by failure mode so the review is one kind of judgment at a time:
# picked_distractor first (there is a wrong pick to compare against the truth),
# picked_none last (nothing was picked, so only the abstention is in question).
# Within each group, most confident first.
MODE_ORDER = {"picked_distractor": 0, "picked_none": 1}
rows.sort(key=lambda r: (MODE_ORDER[r["failure_mode"]],
                         -(r["judge_confidence"] or 0)))

with open(OUT_FILE, "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")

from collections import Counter
modes = Counter(r["failure_mode"] for r in rows)
print(f"Category 3 judge failures (true canonical was retrieved): {len(rows)}")
for m, n in modes.most_common():
    print(f"  {m}: {n}")

if prior:
    carried = sum(1 for r in rows if r["issue"] in prior)
    print(f"Carried over {carried} existing review label(s).")
    # A row that dropped out of the set takes its label with it — say so loudly
    # rather than losing hand-entered work silently.
    orphaned = sorted(set(prior) - {r["issue"] for r in rows})
    if orphaned:
        print(f"WARNING: {len(orphaned)} labelled issue(s) no longer in the set, "
              f"labels dropped: {orphaned}")
print(f"-> {OUT_FILE}  (fill \"human_verdict\" and \"human_notes\" on each line)")
