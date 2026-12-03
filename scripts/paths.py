"""Single source of truth for where data files live.

Scripts ask for a file by name and get its full path:

    from paths import data_path
    open(data_path("pile1.jsonl"))          # -> <repo>/data/raw/pile1.jsonl

A name is resolved by the explicit FILES table first, then by PATTERNS (so new
outputs of an existing family, e.g. `evaluation-top5-v2.jsonl`, land in the right
folder). An unknown name raises KeyError instead of silently writing to the wrong
place: add it to FILES or PATTERNS. A name that already contains a folder
(`raw/pile1.jsonl`) or is absolute is used as given, relative to data/.

To move a file: `git mv` it and change its folder here. No script edits needed.
"""
import fnmatch
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

RAW = os.path.join(DATA, "raw")                  # fetched from GitHub, unmodified
PROCESSED = os.path.join(DATA, "processed")      # normalized / tokenized text, buckets
GROUND_TRUTH = os.path.join(DATA, "ground_truth")  # duplicate labels + overlays
RETRIEVAL = os.path.join(DATA, "retrieval")      # embeddings, BM25, candidate lists
JUDGE_RUNS = os.path.join(DATA, "judge_runs")    # LLM judge outputs
REVIEWS = os.path.join(DATA, "reviews")          # human review sheets (never edit)
ANALYSIS = os.path.join(DATA, "analysis")        # derived analysis outputs
FIX_TRANSFER = os.path.join(DATA, "fix_transfer")  # canonical-fix feasibility work
ARCHIVE = os.path.join(DATA, "archive")          # unused, kept for history

FILES = {
    RAW: ["pile1.jsonl", "pile2.jsonl", "_eval_cat1_raw.jsonl", "timeline_pairs.jsonl",
          "matched_dupes.json", "skipped_issues.json", "timeline_304865.json"],
    PROCESSED: ["norm-pile1.jsonl", "norm-pile2.jsonl", "norm-eval-cat1.jsonl",
                "tokenized-pile1.jsonl", "tokenized-pile2.jsonl",
                "canonical-pile1.jsonl", "canonical-pile2.jsonl",
                "buckets.jsonl", "buckets_clean.jsonl",
                "reverse_map.jsonl", "reverse_map_clean.jsonl"],
    GROUND_TRUTH: ["ground_truth.jsonl", "ground_truth_clean.jsonl", "ground_truth_dropped.jsonl",
                   "gt_nondefect_filter.jsonl", "gt_nondefect_filtered.jsonl",
                   "label_corrections.jsonl"],
    RETRIEVAL: ["embeddings_armA.npz", "embeddings_armB.npz", "_eval_cat1_emb.npz",
                "bm25-candidates.jsonl", "rrf-result.jsonl",
                "candidates_armA.jsonl", "candidates_armB.jsonl", "candidates_filtered_armA.jsonl",
                "retrieval_misses_armA.jsonl", "all_retrieval_misses_armA.jsonl"],
    JUDGE_RUNS: ["evaluation-candidates.jsonl", "evaluation-top5.jsonl", "evaluation-top20.jsonl",
                 "evaluation-top5-cat1-pairs.jsonl", "evaluation-top5-cat3-pairs.jsonl",
                 "evaluation-top5-rubric.jsonl", "judged_armA.jsonl"],
    REVIEWS: ["review-cat1-evaluation-top5.jsonl", "review-cat3-evaluation-top20.jsonl",
              "review_armA.jsonl"],
    ANALYSIS: ["oracle-deep-canonical.jsonl", "deep-canonical-failures.jsonl",
               "never-retrieved-audit-blind.jsonl", "never-retrieved-triage-model.jsonl"],
    FIX_TRANSFER: ["canonical-fixes.jsonl", "canonical-fixes-summary.md",
                   "fix-transfer-sample.jsonl", "fix-transfer-sample.md",
                   "review-fix-transfer.jsonl", "review-fix-transfer.md",
                   "issue-fixes.jsonl", "hard-negative-sample.jsonl", "hard-negative-sample.md",
                   "review-fix-transfer-blind.jsonl", "review-fix-transfer-blind.md",
                   "BLIND-REVIEW-INSTRUCTIONS.md",
                   "fix-transfer-blind-verdicts.jsonl", "blind-review-results.md",
                   "judge-text-only-blind-pairs.jsonl", "judge-with-fix-blind-pairs.jsonl",
                   "judge-baseline-results.md"],
    ARCHIVE: ["review.jsonl", "candidates_armA_top20.jsonl"],
}

# Families of generated names, for outputs not listed above. First match wins.
PATTERNS = [
    ("evaluation-*", JUDGE_RUNS), ("judged_*", JUDGE_RUNS),
    ("review-*", REVIEWS), ("review_*", REVIEWS),
    ("candidates_*", RETRIEVAL), ("embeddings_*", RETRIEVAL),
    ("norm-*", PROCESSED), ("tokenized-*", PROCESSED), ("canonical-pile*", PROCESSED),
    ("buckets*", PROCESSED), ("reverse_map*", PROCESSED),
    ("ground_truth*", GROUND_TRUTH), ("timeline_*", RAW),
]

_INDEX = {name: folder for folder, names in FILES.items() for name in names}


def data_path(name):
    """Full path for a data file, looked up by its file name."""
    if os.path.isabs(name):
        return name
    if os.sep in name or "/" in name:
        return os.path.join(DATA, name)
    if name in _INDEX:
        return os.path.join(_INDEX[name], name)
    for pat, folder in PATTERNS:
        if fnmatch.fnmatch(name, pat):
            return os.path.join(folder, name)
    raise KeyError(f"{name!r} has no folder in scripts/paths.py; add it to FILES or PATTERNS")


def rel(path):
    """Repo-relative form of a path, for messages and git commands."""
    return os.path.relpath(path, ROOT)
