# Arm B of the judge baseline: identical to judge_blind_pairs_text_only.py (Arm A) except that
# the fix diff for the sheet's issue A (the judge's ISSUE B) is added after the two issues,
# truncated to FIX_LINES lines (file name line + patch lines). Diff only: no PR title or
# description. Same model, prompt, truncation, question and output schema.
#
# Arm A header, kept for reference: Text-only baseline for the blind fix-transfer study. A copy of
# scripts/pipeline/judge_per_candidate.py (same model, prompt and truncation) run on the
# 49 blind pairs, with no fix shown. Differences from the pipeline script:
#   - pairs and documents come from the blind sheet (review-fix-transfer-blind.jsonl),
#     so the judge reads exactly the redacted issue texts the blind reviewer read;
#   - issue B (no fix; the duplicate side) is the query (2500 chars), issue A (has the
#     fix; the canonical side) is the candidate (1200 chars), as in the pipeline;
#   - issue numbers are not shown in the "ISSUE A/B" headers (the blind sheet has none,
#     and numbers alone predicted the group for 43/49 pairs);
#   - output keyed by pair_id. The answer key is never read here.
# Output: data/fix_transfer/judge-text-only-blind-pairs.jsonl. Resumable by pair_id.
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
IN_FILE   = data_path("review-fix-transfer-blind.jsonl")
OUT_FILE  = data_path("judge-with-fix-blind-pairs.jsonl")
PROGRESS_EVERY = 10
QUERY_CHARS = 2500      # truncate long docs to control context/cost
CAND_CHARS  = 1200
FIX_LINES   = 150       # fix diff shown to the judge, in lines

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


# --- model call with retry ---------------------------------------------------
def fix_diff(fixes):
    lines = []
    for f in fixes:
        for x in f["files"]:
            lines.append(f"--- {x['filename']}")
            lines += (x["patch"] or "(no patch)").splitlines()
    return "\n".join(lines[:FIX_LINES]) + ("\n[diff truncated]" if len(lines) > FIX_LINES else "")


def judge_pair(query_text, cand_text, fix_text):
    user = (
        PROMPT + "\n\n"
        f"ISSUE A:\n{query_text[:QUERY_CHARS]}\n\n"
        f"ISSUE B:\n{cand_text[:CAND_CHARS]}\n\n"
        f"CODE CHANGE THAT FIXED ISSUE B (diff, extra context):\n{fix_text}"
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
    raise RuntimeError("exceeded retry budget")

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
    if not os.path.exists(path):
        return set()
    return {json.loads(l)["pair_id"] for l in open(path) if l.strip()}

rows = [json.loads(l) for l in open(IN_FILE) if l.strip()]
done = already_done(OUT_FILE)
todo = [r for r in rows if r["pair_id"] not in done]
print(f"{len(rows)} blind pairs, {len(done)} done, {len(todo)} to go ({len(todo)} model calls)")
if "--dry-run" in sys.argv:
    sys.exit(0)

processed = 0
with open(OUT_FILE, "a") as out:
    for r in todo:
        # issue B (no fix) is the query, issue A (has the fix) the candidate, as in the pipeline
        result = judge_pair(r["issue_b_doc"], r["issue_a_doc"], fix_diff(r["fixes"]))
        record = {
            "pair_id": r["pair_id"],
            "same_bug_score": to_score(result.get("same_bug_score")),
            "insufficient_information": bool(result.get("insufficient_information")),
            "evidence": result.get("evidence"),
            "model": MODEL,
        }
        out.write(json.dumps(record, ensure_ascii=False) + "\n")
        out.flush()
        processed += 1
        if processed % PROGRESS_EVERY == 0:
            print(f"  judged {processed}/{len(todo)}  (last: {r['pair_id']} -> {record['same_bug_score']})")

print(f"\nDone this run: {processed}. Total in {OUT_FILE}: {len(done) + processed}")
