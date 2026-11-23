"""Flag ground-truth edges whose canonical is not a comparable defect report.

A duplicate-detection label asserts "issue X is a duplicate of canonical C". That
claim is unsupportable when C is not a defect report at all — a feature request,
an API proposal, a planning or tracking artifact. Several audited `gt_wrong`
cases are exactly this (#248775 api-proposal, #323049 feature-request,
#314952 feature-request, #278398 feature-request).

REVERSIBLE BY DESIGN. Nothing in data/ground_truth/ground_truth*.jsonl is modified. This
writes an exclusion OVERLAY plus a filtered view built from it:

  data/ground_truth/gt_nondefect_filter.jsonl        one row per flagged edge, `excluded` flag
  data/ground_truth/gt_nondefect_filtered.jsonl      ground_truth_clean minus excluded rows

To undo everything: delete both files (or just stop reading the filtered view).
To undo one edge: set its `excluded` to false in the overlay and re-run with
--rebuild, which regenerates the filtered view and leaves every other decision
alone. Hand edits to `excluded` and `note` always survive a re-run.

Only the CANONICAL side is judged. Query-side labels are unreliable here: an
issue closed as a duplicate the same day it was filed never gets triaged, so it
carries only `*duplicate`. Query-side hits are recorded in `issue_labels` for
information, never acted on.

Usage:
  filter_nondefect_gt.py --dry-run     # report, write nothing
  filter_nondefect_gt.py               # create/update overlay + filtered view
  filter_nondefect_gt.py --rebuild     # regenerate the view from the overlay as edited
"""
import argparse
import json
import os
import sys
from collections import Counter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
DATA = os.path.join(ROOT, "data")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/
from paths import data_path, rel  # noqa: E402,F401

SOURCE = "ground_truth_clean.jsonl"
OVERLAY = "gt_nondefect_filter.jsonl"
VIEW = "gt_nondefect_filtered.jsonl"

# Labels that mean "not a defect report". Deliberately narrow: `debt`,
# `under-discussion` and `upstream` are left OUT — they still describe real
# malfunctions and excluding them would be a judgement call, not a mechanical one.
NON_DEFECT_LABELS = {
    "feature-request",
    "api-proposal",
    "plan-item",
    "testplan-item",
    "meta",
}
TRACKER_TITLE_PREFIXES = ("meta:", "[meta]", "tracking", "revisit")


def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--rebuild", action="store_true",
                    help="rebuild the filtered view from the overlay exactly as it stands")
    args = ap.parse_args()

    raw = {}
    for f in ("pile1.jsonl", "pile2.jsonl"):
        for r in load_jsonl(data_path(f)):
            raw[r["number"]] = r

    gt = load_jsonl(data_path(SOURCE))
    overlay_path = data_path(OVERLAY)
    view_path = data_path(VIEW)

    existing = {}
    if os.path.exists(overlay_path):
        for r in load_jsonl(overlay_path):
            existing[(r["issue"], r["canonical"])] = r

    rows = []
    for g in gt:
        c = g["canonical"]
        labels = set(raw.get(c, {}).get("labels") or [])
        title = (raw.get(c, {}).get("title") or "").strip()
        hits = sorted(labels & NON_DEFECT_LABELS)
        tracker = title.lower().startswith(TRACKER_TITLE_PREFIXES)
        if not hits and not tracker:
            continue
        key = (g["issue"], c)
        reason = []
        if hits:
            reason.append("canonical labelled " + ",".join(hits))
        if tracker:
            reason.append("canonical title is a tracker")
        row = {
            "issue": g["issue"],
            "canonical": c,
            "source": g.get("source"),
            "excluded": True,                     # flip to false to re-admit this edge
            "reason": "; ".join(reason),
            "canonical_title": title,
            "canonical_labels": sorted(labels),
            "issue_labels": sorted(raw.get(g["issue"], {}).get("labels") or []),
            "note": "",                           # free text, preserved across re-runs
        }
        prior = existing.get(key)
        if prior:                                  # never clobber a human decision
            row["excluded"] = prior.get("excluded", True)
            row["note"] = prior.get("note", "")
        rows.append(row)

    excluded = {(r["issue"], r["canonical"]) for r in rows if r["excluded"]}
    view = [g for g in gt if (g["issue"], g["canonical"]) not in excluded]

    print(f"source      : {rel(data_path(SOURCE))} ({len(gt)} edges)")
    print(f"flagged     : {len(rows)} edges, {len(excluded)} marked excluded")
    print(f"filtered    : {len(view)} edges remain ({100 * len(view) / len(gt):.1f}%)")
    print("reasons     :")
    for k, v in Counter(r["reason"] for r in rows).most_common():
        print(f"   {v:>3}  {k}")
    readmitted = [r for r in rows if not r["excluded"]]
    if readmitted:
        print(f"re-admitted by hand: {[(r['issue'], r['canonical']) for r in readmitted]}")

    if args.dry_run:
        print("\ndry run: nothing written")
        return

    if not args.rebuild or not os.path.exists(overlay_path):
        with open(overlay_path, "w") as fh:
            for r in sorted(rows, key=lambda r: (r["issue"], r["canonical"])):
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(view_path, "w") as fh:
        for g in view:
            fh.write(json.dumps(g, ensure_ascii=False) + "\n")

    print(f"\nwrote {rel(data_path(OVERLAY))}  (edit `excluded` to undo per edge, then --rebuild)")
    print(f"wrote {rel(data_path(VIEW))}")
    print(f"{rel(data_path(SOURCE))} untouched; delete both new files to undo completely")


if __name__ == "__main__":
    main()
