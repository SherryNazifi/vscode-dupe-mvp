"""Oracle test: do deep canonicals convert once they are inside the judge's window?

The 15 category-3 queries whose true canonical sits at retrieval rank 6-20 convert
at only 3/15 when the judge is shown 20 candidates. That could be difficulty (the
canonical shares little text with the query) or position (it is simply too far
down the list). This separates them: build a 5-candidate window that CONTAINS the
canonical at position 1, 2 or 3, and judge it with the production prompt.

Held identical to judge_eval_top5.py: the prompt is read out of that file with ast
so it is provably the same string, and the model, truncation, response format and
pick resolution all match. The only change is which 5 candidates are shown and in
what order.

Window construction: the canonical, inserted at its assigned position, plus the
four highest-ranked original candidates. Shown ranks are renumbered 1..5, so the
judge cannot tell the window was reordered. Positions cycle 1,2,3 across the 15
queries in issue order, so position-within-window can be read off the results too.

Output: data/analysis/oracle-deep-canonical.jsonl
"""
import ast
import json
import os
import sys
import re
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401
OUT = data_path("oracle-deep-canonical.jsonl")
PROD = os.path.join(ROOT, "scripts", "pipeline", "judge_eval_top5.py")

MODEL = "gpt-5.4-mini"
QUERY_CHARS = 2500
CAND_CHARS = 1200
WINDOW = 5
POSITIONS = (1, 2, 3)


def production_prompt():
    """Lift the PROMPT literal out of judge_eval_top5.py — same string, no copy."""
    tree = ast.parse(open(PROD).read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "PROMPT":
            return ast.literal_eval(node.value)
    raise RuntimeError("PROMPT not found in judge_eval_top5.py")


def load_docs(path):
    out = {}
    for line in open(path):
        line = line.strip()
        if line:
            r = json.loads(line)
            out[r["number"]] = r.get("document") or r.get("title") or ""
    return out


def resolve_picked(raw, evidence, candidates):
    numbers = {c["number"] for c in candidates}
    by_rank = {c["rank"]: c["number"] for c in candidates}
    try:
        picked = int(raw) if raw not in (None, "", "None", "null") else None
    except (ValueError, TypeError):
        return None, "unparseable"
    if picked is None:
        return None, None
    if picked in numbers:
        return picked, None
    for m in re.findall(r"#(\d+)", evidence or ""):
        if int(m) in numbers:
            return int(m), "recovered_from_evidence"
    if picked in by_rank:
        return by_rank[picked], "recovered_from_rank"
    return None, "off_list_dropped"


def main():
    PROMPT = production_prompt()
    p1 = load_docs(data_path("norm-pile1.jsonl"))
    p2 = load_docs(data_path("norm-pile2.jsonl"))
    cands = {r["number"]: r for r in
             (json.loads(l) for l in open(data_path("evaluation-candidates.jsonl")))
             if r["category"] == 3}

    def canon_rank(rec):
        truths = set(rec["true_canonical"] or [])
        return next((c["rank"] for c in rec["candidates"] if c["number"] in truths), None)

    deep = sorted(q for q, rec in cands.items() if (canon_rank(rec) or 99) in range(6, 21))
    print(f"prompt: production ({len(PROMPT)} chars, lifted from judge_eval_top5.py)")
    print(f"queries: {len(deep)} with canonical at original rank 6-20\n")

    from openai import OpenAI, RateLimitError, APIError, APITimeoutError, APIConnectionError
    from dotenv import load_dotenv
    load_dotenv()
    client = OpenAI()

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    done = set()
    if os.path.exists(OUT):
        done = {json.loads(l)["issue"] for l in open(OUT) if l.strip()}

    with open(OUT, "a") as out:
        for i, q in enumerate(deep):
            if q in done:
                continue
            rec = cands[q]
            truths = set(rec["true_canonical"] or [])
            orig_rank = canon_rank(rec)
            canonical = next(c["number"] for c in rec["candidates"] if c["number"] in truths)
            pos = POSITIONS[i % len(POSITIONS)]

            others = [c["number"] for c in rec["candidates"] if c["number"] != canonical][:WINDOW - 1]
            order = others[:pos - 1] + [canonical] + others[pos - 1:]
            shown = [{"number": n, "rank": r} for r, n in enumerate(order, 1)]

            lines = [f"ISSUE #{q}:", p1.get(q, rec.get("title", ""))[:QUERY_CHARS], "", "CANDIDATES:"]
            for c in shown:
                lines.append(f"--- candidate #{c['number']} (rank {c['rank']}):")
                lines.append((p2.get(c["number"], "") or "")[:CAND_CHARS])
            user = (PROMPT + "\n\n" + "\n".join(lines) +
                    "\n\nReturn a single JSON object with fields: issue, verdict, "
                    "picked_canonical, confidence, evidence. picked_canonical must be one of "
                    "the candidate numbers above or null.")

            delay = 5
            result = None
            for attempt in range(6):
                try:
                    resp = client.chat.completions.create(
                        model=MODEL, messages=[{"role": "user", "content": user}],
                        response_format={"type": "json_object"})
                    result = json.loads(resp.choices[0].message.content)
                    break
                except RateLimitError:
                    time.sleep(delay); delay = min(delay * 2, 120)
                except (APITimeoutError, APIConnectionError, APIError):
                    time.sleep(delay); delay = min(delay * 2, 120)
            if result is None:
                raise RuntimeError(f"retry budget exhausted on #{q}")

            evidence = result.get("evidence")
            picked, repair = resolve_picked(result.get("picked_canonical"), evidence, shown)
            rowdict = {
                "issue": q,
                "category": 3,
                "category_name": rec.get("category_name"),
                "verdict": str(result.get("verdict", "")).strip(),
                "picked_canonical": picked,
                "confidence": result.get("confidence"),
                "evidence": evidence,
                "true_canonical": rec.get("true_canonical"),
                "picked_is_correct": picked in truths if picked is not None else False,
                # oracle metadata
                "oracle_canonical": canonical,
                "oracle_position_shown": pos,
                "original_retrieval_rank": orig_rank,
                "window_shown": [c["number"] for c in shown],
                "picked_position_shown": next((c["rank"] for c in shown if c["number"] == picked), None),
            }
            if repair:
                rowdict["pick_repair"] = repair
            out.write(json.dumps(rowdict, ensure_ascii=False) + "\n")
            out.flush()
            print(f"  #{q}: canonical #{canonical} at shown pos {pos} "
                  f"(orig rank {orig_rank}) -> {rowdict['verdict']}, "
                  f"{'HIT' if rowdict['picked_is_correct'] else 'miss'}")

    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
