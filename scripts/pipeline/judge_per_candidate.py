# Per-pair judging: one model call per (query, candidate) instead of one call per
# query over the whole candidate list (judge_eval_top5.py). The model never sees
# the other candidates, so it cannot pick a "best of five" — it only scores how
# much evidence there is that this one pair is the same underlying bug.
#
# Input : evaluation-candidates.jsonl, top-5 candidates per query. Defaults to
#         category 3 (known_canonical_query) — the duplicate-labeled issues;
#         pass another category as argv[1], e.g. `judge_per_candidate.py 1`.
# Output: evaluation-top5-cat<N>-pairs.jsonl, one row per (query, candidate) pair.
# Resumable: appends, and skips any (query, candidate) already in the output.
import os as _os
_root = _os.path.dirname(_os.path.abspath(__file__))
while not _os.path.isdir(_os.path.join(_root, "data")) and _root != _os.path.dirname(_root):
    _root = _os.path.dirname(_root)
import sys as _sys; _sys.path.insert(0, _os.path.join(_root, "scripts"))
from paths import data_path  # noqa: E402
_os.chdir(_os.path.join(_root, "data"))

import os, sys, json, time
from openai import OpenAI
from openai import RateLimitError, APIError, APITimeoutError, APIConnectionError
from dotenv import load_dotenv

load_dotenv()
client = OpenAI()

MODEL     = "gpt-5.4-mini"
IN_FILE   = data_path("evaluation-candidates.jsonl")
CATEGORY  = int(sys.argv[1]) if len(sys.argv) > 1 else 3   # 3 = known_canonical_query
OUT_FILE  = data_path(f"evaluation-top5-cat{CATEGORY}-pairs.jsonl")
TOP_K     = 5
PROGRESS_EVERY = 25
QUERY_CHARS = 2500      # truncate long docs to control context/cost
CAND_CHARS  = 1200

PROMPT = (
    "You are a triage assistant for the microsoft/vscode issue tracker. "
    "You are given two issue documents (title + body). Decide whether they describe "
    "the SAME underlying bug (a true duplicate), not merely the same feature area. "
    "Do not assume that there are other candidate issues and only judge this pair "
    "independently. No need to decide on a final decision on if this pair is the "
    "actual canonical issue for the other issue. Assign a same_bug_score showing how "
    "much evidence there is that the pair are genuinely the same underlying bug, "
    "scaled from 0 to 1 with the following definitions. 0 means the pair are "
    "completely opposite bugs and have nothing in common. 0.5 means there is some "
    "common evidence but not strong enough, or it is very mixed. 1 means both issues "
    "show strong evidence of being the same underlying bug. Use the full range of 0 "
    "to 1. Base the score on component, triggering conditions, error messages, "
    "reproduction steps, symptoms and behavior. Just because a pair share the same "
    "component and a few similar words such as a general area or feature does not "
    "mean you should assign a high score. Set insufficient_information to true when "
    "there is not enough information to decide whether the pair are the same "
    "underlying bug. Respond ONLY with a JSON object with exactly these fields: "
    "same_bug_score, a number from 0 to 1; insufficient_information, true or false; "
    "and evidence, a short string citing the concrete overlap or difference."
)

# --- document sources (same as judge_eval_top5.py) ---------------------------
def load_docs(path):
    out = {}
    for line in open(path):
        line = line.strip()
        if line:
            r = json.loads(line)
            out[r["number"]] = r.get("document") or r.get("title") or ""
    return out

p2_docs   = load_docs(data_path("norm-pile2.jsonl"))      # candidates + cat-4 queries
p1_docs   = load_docs(data_path("norm-pile1.jsonl"))      # cat-3 queries
cat1_docs = load_docs(data_path("norm-eval-cat1.jsonl"))  # cat-1 queries

def query_doc(rec):
    cat, num = rec["category"], rec["number"]
    if cat == 1:
        return cat1_docs.get(num, rec.get("title", ""))
    if cat == 3:
        return p1_docs.get(num, rec.get("title", ""))
    if cat == 4:
        return p2_docs.get(num, rec.get("title", ""))
    return rec.get("title", "")

# --- model call with retry ---------------------------------------------------
def judge_pair(query_num, query_text, cand_num, cand_text):
    user = (
        PROMPT + "\n\n"
        f"ISSUE A (#{query_num}):\n{query_text[:QUERY_CHARS]}\n\n"
        f"ISSUE B (#{cand_num}):\n{cand_text[:CAND_CHARS]}"
    )
    delay = 5
    for attempt in range(6):
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": user}],
                response_format={"type": "json_object"},
            )
            return json.loads(resp.choices[0].message.content)
        except RateLimitError as e:
            wait = delay
            ra = getattr(getattr(e, "response", None), "headers", {}) or {}
            if ra.get("retry-after"):
                wait = float(ra["retry-after"]) + 1
            print(f"    rate limited — sleeping {wait}s (attempt {attempt+1})")
            time.sleep(wait); delay = min(delay * 2, 120)
        except (APITimeoutError, APIConnectionError, APIError) as e:
            print(f"    transient error ({type(e).__name__}) — sleeping {delay}s")
            time.sleep(delay); delay = min(delay * 2, 120)
    raise RuntimeError(f"exceeded retry budget for pair {query_num}/{cand_num}")

# --- score coercion ----------------------------------------------------------
# The score drives every downstream threshold, so a string or an out-of-range
# value is clamped to a float here rather than written through as-is.
def to_score(raw):
    try:
        return min(1.0, max(0.0, float(raw)))
    except (TypeError, ValueError):
        return None

# --- resume ------------------------------------------------------------------
def already_done(path):
    done = set()
    if os.path.exists(path):
        for line in open(path):
            line = line.strip()
            if line:
                r = json.loads(line)
                done.add((r["query"], r["candidate"]))
    return done

records = [json.loads(l) for l in open(IN_FILE) if l.strip()]
queries = [r for r in records if r["category"] == CATEGORY and r.get("candidates")]

pairs = []
for rec in queries:
    for c in rec["candidates"][:TOP_K]:
        pairs.append((rec, c))

done = already_done(OUT_FILE)
todo = [(rec, c) for rec, c in pairs if (rec["number"], c["number"]) not in done]
print(f"{len(queries)} category-{CATEGORY} queries -> {len(pairs)} pairs, "
      f"{len(done)} done, {len(todo)} to go")

processed = 0
with open(OUT_FILE, "a") as out:
    for rec, cand in todo:
        qnum, cnum = rec["number"], cand["number"]
        result = judge_pair(qnum, query_doc(rec), cnum, p2_docs.get(cnum, "") or "")

        truth = set(rec.get("true_canonical") or [])
        record = {
            "query": qnum,
            "candidate": cnum,
            "rank": cand["rank"],
            "embedding_score": cand.get("score"),
            "same_bug_score": to_score(result.get("same_bug_score")),
            "insufficient_information": bool(result.get("insufficient_information")),
            "evidence": result.get("evidence"),
            "is_true_canonical": cnum in truth,
        }
        out.write(json.dumps(record, ensure_ascii=False) + "\n")
        out.flush()
        processed += 1
        if processed % PROGRESS_EVERY == 0:
            print(f"  judged {processed}/{len(todo)}  "
                  f"(last: #{qnum} vs #{cnum} -> {record['same_bug_score']})")

print(f"\nDone this run: {processed}. Total in {OUT_FILE}: {len(done) + processed}")
