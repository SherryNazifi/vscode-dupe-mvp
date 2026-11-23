# --- resolve data/ paths relative to repo root ---
import os as _os
_root = _os.path.dirname(_os.path.abspath(__file__))
while not _os.path.isdir(_os.path.join(_root, "data")) and _root != _os.path.dirname(_root):
    _root = _os.path.dirname(_root)
import sys as _sys; _sys.path.insert(0, _os.path.join(_root, "scripts"))
from paths import data_path  # noqa: E402
_os.chdir(_os.path.join(_root, "data"))
import json

# Merge the two duplicate-link sources into one deduped ground_truth.jsonl:
#   - timeline_pairs.jsonl : timeline pairs (from fetch_timeline.py) {issue, canonical}
#   - matched_dupes.json   : comment/body pairs (from find_dupe_refs.py) {issue, original}
# Dedup by UNORDERED pair so reverse-direction overlaps collapse. Timeline is
# authoritative on direction when the two sources disagree (conflict flagged).
#
# Inputs are read-only; the output path is written only. Never merge into an
# input — reading a previous ground_truth.jsonl back in re-labels comment pairs
# as "timeline" and lets them win the direction tiebreak on every re-run.

TIMELINE_FILE = data_path("timeline_pairs.jsonl")
COMMENT_FILE = data_path("matched_dupes.json")
OUT_FILE = data_path("ground_truth.jsonl")


def load_jsonl(path):
    out = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


timeline = load_jsonl(TIMELINE_FILE)                 # {issue, canonical, source:"timeline"}
with open(COMMENT_FILE) as f:
    comments = json.load(f)                          # {issue, original, source:"comment"}

# normalize to {issue(dup), canonical, source}
records = [{"issue": r["issue"], "canonical": r["canonical"], "source": "timeline"}
          for r in timeline]
records += [{"issue": r["issue"], "canonical": r["original"], "source": "comment"}
           for r in comments]

merged = {}   # frozenset({a,b}) -> record
for r in records:
    if r["issue"] == r["canonical"]:   # drop self-references (noise)
        continue
    key = frozenset({r["issue"], r["canonical"]})
    if key not in merged:
        merged[key] = dict(r)
        continue
    existing = merged[key]
    same_direction = (existing["issue"] == r["issue"] and
                      existing["canonical"] == r["canonical"])
    # timeline wins direction
    if existing["source"] == "timeline":
        winner = existing
    elif r["source"] == "timeline":
        winner = dict(r)
    else:
        winner = existing
    merged[key] = winner
    srcs = set()
    for x in (existing, r):
        srcs.update(x.get("source", "").replace("+", ",").split(","))
    srcs.discard("")
    winner["source"] = "+".join(sorted(srcs))
    if not same_direction:
        winner["conflict"] = True

out = sorted(merged.values(), key=lambda r: r["issue"], reverse=True)
with open(OUT_FILE, "w") as f:
    for r in out:
        f.write(json.dumps(r) + "\n")

print(f"Merged ground truth: {len(out)} unique pairs "
      f"({len(timeline)} timeline + {len(comments)} comment, deduped)")
from collections import Counter
for s, n in Counter(r["source"] for r in out).most_common():
    print(f"  {s}: {n}")
