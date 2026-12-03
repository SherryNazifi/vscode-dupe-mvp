"""Append one L2 executable-test result to data/fix_transfer/l2/l2-results.jsonl.

Usage: python3 scripts/fix_transfer/l2/record_result.py <row.json>

The row must have pair_id, result and before/after outcomes. Group and issue numbers are
filled from the blind key (outside the repo). A pair already in the file is skipped, so
re-runs are idempotent; to re-record a pair, delete its line by hand first.

Counting rule: result "transfers" or "does_not_transfer" only if the issue-B test FAILED
before A's fix. A test that passes before the fix does not reproduce B and is refused here.
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from paths import data_path, rel  # noqa: E402

KEY = os.path.expanduser("~/Documents/vscode-dupe-key/fix-transfer-blind-key.jsonl")
OUT = data_path("fix_transfer/l2/l2-results.jsonl")
RESULTS = {"transfers", "does_not_transfer", "cannot_evaluate"}


def main(row_file):
    row = json.load(open(row_file))
    assert row["result"] in RESULTS, row["result"]
    if row["result"] != "cannot_evaluate":
        assert row["before_fix"]["bug_test"] == "fail", "bug test must fail before the fix to count"
        assert row["before_fix"].get("control", "pass") == "pass", "control must pass before the fix"
        expected = {"transfers": "pass", "does_not_transfer": "fail"}[row["result"]]
        assert row["after_fix"]["bug_test"] == expected, "result disagrees with the after-fix outcome"
    else:
        assert row.get("reason"), "cannot_evaluate needs a reason"

    key = {k["pair_id"]: k for k in map(json.loads, open(KEY))}[row["pair_id"]]
    full = {"pair_id": row["pair_id"], "group": key["group"], "issue_a": key["issue_a"],
            "issue_b": key["issue_b"], "issue_b_filed_after_fix_merged": key["issue_b_filed_after_fix_merged"]}
    full.update(row)
    full["recorded_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    full["evaluator"] = "claude-model"

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    done = {json.loads(l)["pair_id"] for l in open(OUT)} if os.path.exists(OUT) else set()
    if full["pair_id"] in done:
        print(f"{full['pair_id']} already in {rel(OUT)}; skipped")
        return
    with open(OUT, "a") as f:
        f.write(json.dumps(full) + "\n")
    print(f"appended {full['pair_id']} ({full['group']}, {full['result']}) to {rel(OUT)}")


if __name__ == "__main__":
    main(sys.argv[1])
