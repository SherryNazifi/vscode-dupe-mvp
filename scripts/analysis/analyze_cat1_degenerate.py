"""Deterministic input-quality analysis of high-scoring Cat-1 pairs.

Read-only over the existing evaluation outputs: flags pairs where either side
lacks enough actual bug content for a meaningful duplicate comparison, using
fixed textual rules only (no LLM, no randomness).

Inputs  (never modified):
  data/judge_runs/evaluation-top5-cat1-pairs.jsonl   judged Cat-1 pairs
  data/raw/_eval_cat1_raw.jsonl               raw title/body for query issues
  data/raw/pile2.jsonl                        raw title/body for candidate issues

Outputs (new files):
  data/analysis/cat1-high-score-quality.jsonl
  data/analysis/cat1-high-score-quality-summary.json
"""
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pipeline"))
from normalize_core import clean_body  # noqa: E402  (scaffolding stripper, read-only use)

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401
OUT_DIR = os.path.join(DATA, "analysis")

SCORE_THRESHOLD = 0.8

# --- rule thresholds (fixed) ---
MAX_MEANINGFUL_WORDS = 5      # R3: <= 5 meaningful words
MIN_USEFUL_CHARS = 25         # R4: < 25 useful characters
TEMPLATE_RESIDUAL_WORDS = 3   # R5: template whose filled-in text is <= 3 meaningful words
TEMPLATE_RESIDUAL_CHARS = 15  # R5: ...or < 15 useful characters
MAX_NOVEL_WORDS = 2           # R2: body adds <= 2 meaningful words beyond the title
THIN_CONTENT_WORDS = 10       # informational: passes the rules but still sparse

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "than", "that", "this",
    "these", "those", "is", "are", "was", "were", "be", "been", "being", "am",
    "do", "does", "did", "doing", "done", "have", "has", "had", "having",
    "i", "me", "my", "we", "us", "our", "you", "your", "it", "its", "he", "she",
    "they", "them", "their", "there", "here", "what", "which", "who", "when",
    "where", "why", "how", "all", "any", "both", "each", "few", "more", "most",
    "some", "such", "no", "not", "only", "own", "same", "so", "too", "very",
    "can", "will", "just", "should", "would", "could", "may", "might", "must",
    "of", "in", "on", "at", "to", "for", "with", "by", "from", "as", "into",
    "about", "after", "before", "up", "down", "out", "off", "over", "under",
    "again", "also", "still", "yes", "please", "thanks", "hi", "hello",
}

RE_CODE_FENCE = re.compile(r"```(.*?)```", re.DOTALL)
RE_INDENT_CODE = re.compile(r"^(?: {4}|\t).+$", re.MULTILINE)
RE_WORD = re.compile(r"[A-Za-z][A-Za-z0-9_.\-]*")
RE_MD_NOISE = re.compile(r"[#*_>`~\-\[\]()|!:/\\+=,.?\"'{}<>@$%^&;]")

# Markers that identify the standard VS Code issue templates / auto "Report Issue"
# bodies.
TEMPLATE_MARKERS = (
    "do not delete this!",
    "bug_report_template",
    "feature_request_template",
    "rules of conduct",
    "submitting-bugs-and-suggestions",
    "does this issue occur when all extensions are disabled",
    "steps to reproduce",
    "vs code version:",
    "vscode version:",
    "type: <b>bug</b>",
    "type: <b>feature request</b>",
    "type: <b>performance issue</b>",
    "please describe the expected outcome",
    "<summary>system info</summary>",
    "<summary>a/b experiments</summary>",
)

# Boilerplate the templates themselves supply: environment labels (drop the whole
# line) and stock one-word answers (drop on exact match). Anything left is what
# the reporter actually typed.
ENV_LABEL_PREFIXES = (
    "vs code version", "vscode version", "os version", "extension version",
    "remote os version", "modes", "system info", "a b experiments",
    "type bug", "type feature request", "type performance issue",
    "cpus", "gpu status", "load avg", "memory system", "process argv",
    "screen reader", "crash reporter id", "opportunity id",
    "header request id", "choice index", "client completion id", "model id",
    "editor vscode", "diagnostics", "copilot extension",
    "does this issue occur when all extensions are disabled",
    "steps to reproduce", "expected behavior", "expected behaviour",
    "actual behavior", "actual behaviour", "additional context",
    "describe the bug", "describe the feature", "describe the issue",
    "please describe the expected outcome", "copilot completion feedback",
    "completion text", "screenshots", "screenshot", "reproduces without extensions",
    "profiles enabled", "workspace", "logs", "log output",
)
SHORT_ANSWER_LINES = (
    "yes", "no", "n a", "na", "none", "nothing", "same", "same issue",
    "same here", "bump", "any update", "any updates", "unknown", "test",
)


def strip_boilerplate_lines(cleaned):
    """Drop template-supplied lines, keeping only text the reporter wrote."""
    kept = []
    for line in (cleaned or "").splitlines():
        norm = norm_compare(line)
        if not norm:
            continue
        if norm in SHORT_ANSWER_LINES:
            continue
        if any(norm == p or norm.startswith(p + " ") for p in ENV_LABEL_PREFIXES):
            continue
        kept.append(line)
    return "\n".join(kept)


def meaningful_words(text):
    """Content-bearing tokens: alphabetic-initial, >=3 chars, not a stopword."""
    out = []
    for tok in RE_WORD.findall(text or ""):
        low = tok.lower()
        if len(low) < 3 or low in STOPWORDS:
            continue
        out.append(low)
    return out


def useful_chars(text):
    """Non-whitespace characters left after dropping markdown/punctuation noise."""
    return len(RE_MD_NOISE.sub("", text or "").replace(" ", "").replace("\n", "").replace("\t", ""))


def code_chars(body):
    """Characters of fenced or indented code / log content in the raw body.

    Reported as context only: auto-generated "Report Issue" bodies embed A/B
    experiment blocks, so code volume is not evidence of real bug content.
    """
    n = sum(len(m.strip()) for m in RE_CODE_FENCE.findall(body or ""))
    n += sum(len(m.strip()) for m in RE_INDENT_CODE.findall(body or ""))
    return n


def norm_compare(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def looks_like_template(body):
    low = (body or "").lower()
    return any(m in low for m in TEMPLATE_MARKERS)


def assess(issue):
    """Deterministic quality features + fired rules for one issue."""
    title = (issue.get("title") or "").strip()
    raw = issue.get("body") or ""
    raw_stripped = raw.strip()
    cleaned = clean_body(raw)
    reporter_text = strip_boilerplate_lines(cleaned)
    mw = meaningful_words(reporter_text)
    uc = useful_chars(reporter_text)
    cc = code_chars(raw)
    is_template = looks_like_template(raw)
    # Words the body contributes that the title does not already carry.
    novel = sorted(set(mw) - set(meaningful_words(title)))

    rules = []
    if not raw_stripped:
        rules.append("R1_empty_body")
    # Effectively title-only: nothing survives scaffolding stripping, or the
    # reporter's text merely restates the title.
    if raw_stripped and (not reporter_text or len(novel) <= MAX_NOVEL_WORDS):
        rules.append("R2_title_only")
    if len(mw) <= MAX_MEANINGFUL_WORDS:
        rules.append("R3_le5_meaningful_words")
    if uc < MIN_USEFUL_CHARS:
        rules.append("R4_lt25_useful_chars")
    if is_template and (len(mw) <= TEMPLATE_RESIDUAL_WORDS or uc < TEMPLATE_RESIDUAL_CHARS):
        rules.append("R5_unfilled_template")

    return {
        "title": title,
        "body_char_count": len(raw_stripped),
        "cleaned_body_char_count": len(cleaned),
        "reporter_text_char_count": len(reporter_text),
        "body_word_count": len(RE_WORD.findall(raw)),
        "meaningful_word_count": len(mw),
        "useful_char_count": uc,
        "code_char_count": cc,
        "body_empty": not raw_stripped,
        "title_only": "R2_title_only" in rules,
        "le5_meaningful_words": "R3_le5_meaningful_words" in rules,
        "lt25_useful_chars": "R4_lt25_useful_chars" in rules,
        "unfilled_template": "R5_unfilled_template" in rules,
        "is_template_body": is_template,
        "novel_word_count_vs_title": len(novel),
        "reporter_text": reporter_text[:500],
        "rules_fired": rules,
        "insufficient_content": bool(rules),
        "thin_content": not rules and len(mw) <= THIN_CONTENT_WORDS,
    }


def load(path, key="number"):
    out = {}
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                d = json.loads(line)
                out[d[key]] = d
    return out


def pct(n, d):
    return round(100.0 * n / d, 2) if d else 0.0


def stats(values):
    if not values:
        return None
    return {
        "n": len(values),
        "min": round(min(values), 4),
        "max": round(max(values), 4),
        "mean": round(statistics.fmean(values), 4),
        "median": round(statistics.median(values), 4),
        "stdev": round(statistics.stdev(values), 4) if len(values) > 1 else 0.0,
    }


def render_report(s, nondeg):
    def st(d, key):
        v = s["score_stats"][d][key]
        return "n/a" if not v else (
            f"min {v['min']} | median {v['median']} | mean {v['mean']} | max {v['max']} | sd {v['stdev']}")

    L = ["# Cat-1 high-score input-quality analysis", "",
         f"Threshold: same_bug_score >= {s['threshold']}. Classification is purely textual "
         "and deterministic (no LLM).", "",
         "## Headline numbers", "",
         f"1. Total Cat-1 pairs: **{s['total_cat1_pairs']}**",
         f"2. same_bug_score >= {s['threshold']}: **{s['high_score_pairs']}**",
         f"3. Degenerate high-score pairs: **{s['degenerate_high_score']['n']} "
         f"({s['degenerate_high_score']['pct_of_high']}%)**",
         f"4. Non-degenerate high-score pairs: **{s['non_degenerate_high_score']['n']} "
         f"({s['non_degenerate_high_score']['pct_of_high']}%)**",
         "5. Score stats:", "",
         f"   - degenerate same_bug_score: {st('degenerate', 'same_bug_score')}",
         f"   - degenerate embedding_score: {st('degenerate', 'embedding_score')}",
         f"   - non-degenerate same_bug_score: {st('non_degenerate', 'same_bug_score')}",
         f"   - non-degenerate embedding_score: {st('non_degenerate', 'embedding_score')}", "",
         f"6. Raw >= {s['threshold']} rate before filtering: **{s['raw_high_score_rate']['pct']}%** "
         f"({s['raw_high_score_rate']['numerator']}/{s['raw_high_score_rate']['denominator']})",
         f"7. Rate after excluding degenerate inputs: **{s['filtered_high_score_rate']['pct']}%** "
         f"({s['filtered_high_score_rate']['numerator']}/{s['filtered_high_score_rate']['denominator']}); "
         f"{s['filtered_high_score_rate']['degenerate_pairs_excluded_from_all_cat1']} of all "
         f"{s['total_cat1_pairs']} Cat-1 pairs have a degenerate side",
         f"8. Judge insufficient_information among high-score pairs: "
         f"**true {s['insufficient_information_among_high_score']['true']}**, "
         f"**false {s['insufficient_information_among_high_score']['false']}**", "",
         "Crosstab: " + ", ".join(f"{k}={v}" for k, v in
                                  s['insufficient_information_among_high_score']['crosstab'].items()), "",
         "Rule fires (per side, high-score pairs): " + ", ".join(
             f"{k}={v}" for k, v in sorted(s['rule_fire_counts_sides'].items())), "",
         f"Thin-but-passing high-score pairs (a side with <= {THIN_CONTENT_WORDS} meaningful words "
         f"that no rule caught): {s['thin_but_non_degenerate_high_score']}", "",
         "## 10 highest-scoring non-degenerate pairs", "",
         "| same_bug | emb | rank | insuf_info | query | query title | candidate | candidate title |",
         "|---|---|---|---|---|---|---|---|"]
    for r in sorted(nondeg, key=lambda r: (-r["same_bug_score"], -r["embedding_score"]))[:10]:
        L.append("| {} | {:.3f} | {} | {} | {} | {} | {} | {} |".format(
            r["same_bug_score"], r["embedding_score"], r["rank"], r["insufficient_information"],
            r["query"], r["query_title"].replace("|", "\\|"),
            r["candidate"], r["candidate_title"].replace("|", "\\|")))
    L += ["", "## Rules", "",
          "- `R1_empty_body` - body is empty/whitespace only",
          "- `R2_title_only` - after stripping template scaffolding the body is empty, or adds "
          f"<= {MAX_NOVEL_WORDS} meaningful words beyond the title",
          f"- `R3_le5_meaningful_words` - <= {MAX_MEANINGFUL_WORDS} meaningful words of reporter text",
          f"- `R4_lt25_useful_chars` - < {MIN_USEFUL_CHARS} useful characters of reporter text",
          f"- `R5_unfilled_template` - recognised issue template whose filled-in text is "
          f"<= {TEMPLATE_RESIDUAL_WORDS} meaningful words or < {TEMPLATE_RESIDUAL_CHARS} useful chars",
          "",
          "A pair is degenerate when any rule fires on either side. Meaningful words exclude "
          "stopwords, tokens shorter than 3 chars, and template-supplied lines (env labels, "
          "section headings, stock one-word answers).", ""]
    return "\n".join(L)


def main():
    pairs = [json.loads(l) for l in open(data_path("evaluation-top5-cat1-pairs.jsonl")) if l.strip()]
    issues = {}
    issues.update(load(data_path("pile2.jsonl")))
    issues.update(load(data_path("_eval_cat1_raw.jsonl")))

    cache = {}

    def feat(num):
        if num not in cache:
            cache[num] = assess(issues.get(num, {}))
        return cache[num]

    high = [p for p in pairs if p.get("same_bug_score") is not None and p["same_bug_score"] >= SCORE_THRESHOLD]

    rows = []
    for p in high:
        q, c = feat(p["query"]), feat(p["candidate"])
        reasons = []
        if q["insufficient_content"]:
            reasons.append("query: " + ",".join(q["rules_fired"]))
        if c["insufficient_content"]:
            reasons.append("candidate: " + ",".join(c["rules_fired"]))
        degenerate = bool(reasons)
        rows.append({
            "query": p["query"],
            "candidate": p["candidate"],
            "rank": p["rank"],
            "embedding_score": p["embedding_score"],
            "same_bug_score": p["same_bug_score"],
            "insufficient_information": p.get("insufficient_information"),
            "query_title": q["title"],
            "candidate_title": c["title"],
            "query_body_char_count": q["body_char_count"],
            "candidate_body_char_count": c["body_char_count"],
            "query_meaningful_word_count": q["meaningful_word_count"],
            "candidate_meaningful_word_count": c["meaningful_word_count"],
            "query_rules_fired": q["rules_fired"],
            "candidate_rules_fired": c["rules_fired"],
            "degenerate": degenerate,
            "degeneration_reason": "; ".join(reasons) if reasons else "",
            "query_quality": q,
            "candidate_quality": c,
        })

    os.makedirs(OUT_DIR, exist_ok=True)
    detail_path = os.path.join(OUT_DIR, "cat1-high-score-quality.jsonl")
    with open(detail_path, "w") as fh:
        for r in sorted(rows, key=lambda r: (-r["same_bug_score"], r["query"], r["rank"])):
            fh.write(json.dumps(r) + "\n")

    deg = [r for r in rows if r["degenerate"]]
    nondeg = [r for r in rows if not r["degenerate"]]
    # Rate after excluding pairs whose inputs are degenerate (from both numerator
    # and denominator).
    deg_all = [p for p in pairs
               if feat(p["query"])["insufficient_content"] or feat(p["candidate"])["insufficient_content"]]
    clean_total = len(pairs) - len(deg_all)

    rule_counts = {}
    for r in rows:
        for side in ("query", "candidate"):
            for rule in r[side + "_rules_fired"]:
                rule_counts[rule] = rule_counts.get(rule, 0) + 1

    summary = {
        "threshold": SCORE_THRESHOLD,
        "total_cat1_pairs": len(pairs),
        "high_score_pairs": len(high),
        "degenerate_high_score": {"n": len(deg), "pct_of_high": pct(len(deg), len(high))},
        "non_degenerate_high_score": {"n": len(nondeg), "pct_of_high": pct(len(nondeg), len(high))},
        "score_stats": {
            "degenerate": {
                "same_bug_score": stats([r["same_bug_score"] for r in deg]),
                "embedding_score": stats([r["embedding_score"] for r in deg]),
            },
            "non_degenerate": {
                "same_bug_score": stats([r["same_bug_score"] for r in nondeg]),
                "embedding_score": stats([r["embedding_score"] for r in nondeg]),
            },
        },
        "raw_high_score_rate": {
            "numerator": len(high), "denominator": len(pairs), "pct": pct(len(high), len(pairs)),
        },
        "filtered_high_score_rate": {
            "numerator": len(nondeg), "denominator": clean_total, "pct": pct(len(nondeg), clean_total),
            "degenerate_pairs_excluded_from_all_cat1": len(deg_all),
        },
        "insufficient_information_among_high_score": {
            "true": sum(1 for r in rows if r["insufficient_information"] is True),
            "false": sum(1 for r in rows if r["insufficient_information"] is False),
            "missing": sum(1 for r in rows if r["insufficient_information"] is None),
            "crosstab": {
                "insuf_true_degenerate": sum(1 for r in rows if r["insufficient_information"] and r["degenerate"]),
                "insuf_true_non_degenerate": sum(1 for r in rows if r["insufficient_information"] and not r["degenerate"]),
                "insuf_false_degenerate": sum(1 for r in rows if not r["insufficient_information"] and r["degenerate"]),
                "insuf_false_non_degenerate": sum(1 for r in rows if not r["insufficient_information"] and not r["degenerate"]),
            },
        },
        "rule_fire_counts_sides": rule_counts,
        "thin_but_non_degenerate_high_score": sum(
            1 for r in nondeg
            if r["query_quality"]["thin_content"] or r["candidate_quality"]["thin_content"]),
        "top10_non_degenerate": [
            {k: r[k] for k in ("query", "candidate", "rank", "embedding_score", "same_bug_score",
                               "insufficient_information", "query_title", "candidate_title",
                               "query_meaningful_word_count", "candidate_meaningful_word_count")}
            for r in sorted(nondeg, key=lambda r: (-r["same_bug_score"], -r["embedding_score"]))[:10]
        ],
    }
    summary_path = os.path.join(OUT_DIR, "cat1-high-score-quality-summary.json")
    with open(summary_path, "w") as fh:
        json.dump(summary, fh, indent=2)

    report_path = os.path.join(OUT_DIR, "cat1-high-score-quality-report.md")
    with open(report_path, "w") as fh:
        fh.write(render_report(summary, nondeg))

    print(json.dumps(summary, indent=2))
    for path in (detail_path, summary_path, report_path):
        print("wrote", path, file=sys.stderr)


if __name__ == "__main__":
    main()
