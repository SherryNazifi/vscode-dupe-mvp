"""Evaluate finished blind L2 tasks: apply A's fix, record transfer, compare with l2-results.jsonl.

Usage: python3 scripts/fix_transfer/l2/blind/evaluate_blind_tasks.py [--tasks T01,T07] [--reinstall]
                                                                     [--timeout SECONDS] [--summary-only]

Run it only after every test-writing session is finished: it reads the key.

Per task (its own checkout ~/vscode-l2/blind-tasks/Txx/vscode, its own ./run.sh):
  1. at the task commit (parent of A's fix): run `run.sh bug` and `run.sh control` (re-checked
     here; the writer's own report is not trusted);
  2. fetch A's fix commit (depth 1) and check it out; if any package-lock.json differs, stop
     (cannot_evaluate) unless --reinstall, which runs `npm ci` in each changed folder;
  3. run bug and control again; check the task commit out again.
Task outcome:
  cannot_evaluate  writer gave up, tracked product files were changed, the bug test does not
                   fail or the control does not pass at the task commit, checkout failed, or
                   the control fails after the fix (the test no longer measures the bug);
  fixed            bug test passes after A's fix (control passes before and after);
  not_fixed        bug test still fails after A's fix (control passes before and after).
Pair outcome = issue B's task outcome: fixed -> transfers, not_fixed -> does_not_transfer.
Issue A's task outcome is reported beside it as a validity check (does A's own fix fix
A's blind test?); it does not change the pair outcome.

Outputs:
  KEY_DIR/blind-l2-task-results.jsonl   one row per task, with task ids (resumable: done tasks skipped)
  KEY_DIR/blind-logs/Txx-<phase>-<test>.log
  data/fix_transfer/l2/blind-l2-results.jsonl, .md   pair level, no task ids (rewritten each run)
"""
import argparse
import datetime
import json
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from paths import data_path, rel  # noqa: E402

L2 = os.path.expanduser("~/vscode-l2")
SRC_REPO = os.path.join(L2, "vscode")
TASKS = os.path.join(L2, "blind-tasks")
KEY_DIR = os.path.expanduser("~/Documents/vscode-dupe-key")
KEY = os.path.join(KEY_DIR, "blind-l2-task-key.jsonl")
TASK_OUT = os.path.join(KEY_DIR, "blind-l2-task-results.jsonl")
LOGS = os.path.join(KEY_DIR, "blind-logs")
ORIGINAL = data_path("fix_transfer/l2/l2-results.jsonl")
PAIR_OUT = data_path("fix_transfer/l2/blind-l2-results.jsonl")
PAIR_MD = data_path("fix_transfer/l2/blind-l2-results.md")
PAIR_RESULT = {"fixed": "transfers", "not_fixed": "does_not_transfer", "cannot_evaluate": "cannot_evaluate"}


def git(wt, *args, check=True):
    r = subprocess.run(["git", "-C", wt, *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[:300]}")
    return r


def run_test(task_dir, which, log, timeout, node):
    env = dict(os.environ, PATH=f"{node}/bin:" + os.environ["PATH"], NO_COLOR="1")
    with open(log, "w") as f:
        try:
            r = subprocess.run(["bash", "run.sh", which], cwd=task_dir, stdout=f, stderr=subprocess.STDOUT,
                               env=env, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "timeout"
    return "pass" if r.returncode == 0 else "fail"


def evaluate_task(k, args):
    tid, d = k["task"], os.path.join(TASKS, k["task"])
    wt, node = os.path.join(d, "vscode"), os.path.join(L2, "node", f"node-v{k['node']}-darwin-arm64")
    out = {"task": tid, "pair_id": k["pair_id"], "side": k["side"]}
    res_file = os.path.join(d, "RESULT.json")
    if not os.path.exists(res_file):
        return None  # not finished yet
    writer = json.load(open(res_file))
    out["writer_result"] = writer

    def give_up(reason):
        out.update(outcome="cannot_evaluate", reason=reason)
        return out

    if writer.get("status") != "reproduced":
        return give_up(f"writer: {writer.get('status')}: {writer.get('reason', '')}")
    if not os.path.exists(os.path.join(d, "run.sh")):
        return give_up("no run.sh")
    if git(wt, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        return give_up("tracked product files modified in the checkout")

    os.makedirs(LOGS, exist_ok=True)
    phases = {}
    try:
        git(wt, "checkout", "-q", "--detach", k["commit"])
        phases["before_fix"] = {t: run_test(d, t, os.path.join(LOGS, f"{tid}-before-{t}.log"), args.timeout, node)
                                for t in ("bug", "control")}
        out["before_fix"] = phases["before_fix"]
        if phases["before_fix"] != {"bug": "fail", "control": "pass"}:
            return give_up("does not reproduce in the evaluation run (bug must fail, control must pass)")

        # fetch-by-SHA needs the full id; some key rows hold an abbreviated one
        fix = git(SRC_REPO, "rev-parse", "--verify", k["fix_commit"] + "^{commit}").stdout.strip()
        k = dict(k, fix_commit=fix)
        git(wt, "fetch", "-q", "--depth", "1", "--upload-pack",
            "git -c uploadpack.allowAnySHA1InWant=true upload-pack", "file://" + SRC_REPO, fix)
        locks = [p for p in git(wt, "diff", "--name-only", k["commit"], k["fix_commit"]).stdout.split()
                 if p.endswith("package-lock.json")]
        out["changed_lockfiles"] = locks
        if locks and not args.reinstall:
            return give_up(f"dependencies change between commit and fix ({', '.join(locks)}); rerun with --reinstall")
        co = git(wt, "checkout", "-q", "--detach", k["fix_commit"], check=False)
        if co.returncode:
            return give_up(f"checkout of the fix failed: {co.stderr.strip()[:200]}")
        for lock in locks:
            subprocess.run(["npm", "ci"], cwd=os.path.join(wt, os.path.dirname(lock)), check=True,
                           env=dict(os.environ, PATH=f"{node}/bin:" + os.environ["PATH"]),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        phases["after_fix"] = {t: run_test(d, t, os.path.join(LOGS, f"{tid}-after-{t}.log"), args.timeout, node)
                               for t in ("bug", "control")}
        out["after_fix"] = phases["after_fix"]
    finally:
        git(wt, "checkout", "-q", "--detach", k["commit"], check=False)

    if phases["after_fix"]["control"] != "pass":
        return give_up("control fails after the fix: the test no longer measures the bug")
    out["outcome"] = "fixed" if phases["after_fix"]["bug"] == "pass" else "not_fixed"
    return out


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def exact_mcnemar(b, c):
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def summarize(key, tasks):
    orig = {r["pair_id"]: r for r in map(json.loads, open(ORIGINAL))}
    by_pair = {}
    for k in key:
        by_pair.setdefault(k["pair_id"], {})[k["side"]] = tasks.get(k["task"])
    rows = []
    for p in sorted(by_pair):
        a, b = by_pair[p].get("A"), by_pair[p].get("B")
        o = orig[p]
        rows.append({
            "pair_id": p, "group": o["group"], "issue_a": o["issue_a"], "issue_b": o["issue_b"],
            "pre_fix_commit": o["pre_fix_commit"], "fix_commit": o["fix_commit"],
            "blind_result": PAIR_RESULT[b["outcome"]] if b else "pending",
            "blind_b_reason": (b or {}).get("reason"),
            "blind_b_checks": ((b or {}).get("writer_result") or {}).get("what_the_bug_test_checks"),
            "blind_b_before_fix": (b or {}).get("before_fix"), "blind_b_after_fix": (b or {}).get("after_fix"),
            "a_own_fix_check": a["outcome"] if a else "pending",
            "a_reason": (a or {}).get("reason"),
            "original_l2_result": o["result"],
            # agreement only where both runs reached a transfer verdict
            "agree": (PAIR_RESULT[b["outcome"]] == o["result"])
            if b and b["outcome"] != "cannot_evaluate" and o["result"] != "cannot_evaluate" else None,
            "evaluator": "claude-model (blind test writer)",
        })
    with open(PAIR_OUT + ".tmp", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    os.replace(PAIR_OUT + ".tmp", PAIR_OUT)

    ev = [r for r in rows if r["blind_result"] in ("transfers", "does_not_transfer")
          and r["original_l2_result"] in ("transfers", "does_not_transfer")]
    agree = sum(r["blind_result"] == r["original_l2_result"] for r in ev)
    b = sum(r["original_l2_result"] == "transfers" and r["blind_result"] == "does_not_transfer" for r in ev)
    c = sum(r["original_l2_result"] == "does_not_transfer" and r["blind_result"] == "transfers" for r in ev)
    fmt = lambda k, n: f"{k}/{n}" + (" ({:.0%}–{:.0%})".format(*wilson(k, n)) if n else "")  # noqa: E731

    md = ["# Blind L2 results (test writer blind to pair, partner and group)", "",
          f"Generated {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} by "
          f"`{rel(os.path.abspath(__file__))}`. Tests written by fresh Claude sessions, one issue each.",
          "Pair result = whether issue B's blind test passes after A's fix (control passing before and after).",
          "A check = whether issue A's blind test passes after A's own fix.", "",
          "| Pair | Group | Blind result | A check | Original L2 | Agree |", "|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['pair_id']} | {r['group']} | {r['blind_result']} | {r['a_own_fix_check']} | "
                  f"{r['original_l2_result']} | {'' if r['agree'] is None else ('yes' if r['agree'] else 'NO')} |")
    md += ["", "## Summary (Wilson 95% intervals; n is tiny, so read counts, not rates)", ""]
    for g in ("duplicate", "non_duplicate"):
        gr = [r for r in rows if r["group"] == g and r["blind_result"] in ("transfers", "does_not_transfer")]
        md.append(f"- {g}: blind transfers {fmt(sum(r['blind_result'] == 'transfers' for r in gr), len(gr))}; "
                  f"cannot_evaluate {sum(r['blind_result'] == 'cannot_evaluate' for r in rows if r['group'] == g)}; "
                  f"pending {sum(r['blind_result'] == 'pending' for r in rows if r['group'] == g)}")
    a_ev = [r for r in rows if r["a_own_fix_check"] in ("fixed", "not_fixed")]
    md.append(f"- A check: A's own fix fixes A's blind test {fmt(sum(r['a_own_fix_check'] == 'fixed' for r in a_ev), len(a_ev))}")
    md.append(f"- Agreement with original (non-blind) L2, both evaluable: {fmt(agree, len(ev))}; "
              f"discordant original-transfers/blind-not {b}, original-not/blind-transfers {c}, "
              f"exact McNemar p = {exact_mcnemar(b, c):.2f}")
    dis = [r["pair_id"] for r in ev if not r["agree"]]
    md.append(f"- Discordant pairs: {', '.join(dis) if dis else 'none'}")
    reasons = [f"  - {r['pair_id']}: B {r['blind_b_reason']}" for r in rows if r["blind_result"] == "cannot_evaluate"]
    if reasons:
        md += ["- Cannot evaluate:", *reasons]
    open(PAIR_MD, "w").write("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"\nwrote {rel(PAIR_OUT)} and {rel(PAIR_MD)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", help="comma-separated task ids (default: all finished)")
    ap.add_argument("--reinstall", action="store_true", help="npm ci where package-lock changes at the fix")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds per run.sh call")
    ap.add_argument("--summary-only", action="store_true")
    args = ap.parse_args()

    key = [json.loads(l) for l in open(KEY)]
    done = {r["task"]: r for r in map(json.loads, open(TASK_OUT))} if os.path.exists(TASK_OUT) else {}
    want = set(args.tasks.split(",")) if args.tasks else {k["task"] for k in key}
    if not args.summary_only:
        for k in key:
            if k["task"] not in want or k["task"] in done:
                continue
            print(f"[{datetime.datetime.now():%H:%M:%S}] {k['task']} ...", flush=True)
            r = evaluate_task(k, args)
            if r is None:
                print(f"  {k['task']}: no RESULT.json yet; skipped")
                continue
            r["evaluated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            with open(TASK_OUT, "a") as f:
                f.write(json.dumps(r) + "\n")
            done[k["task"]] = r
            print(f"  {k['task']}: {r['outcome']} {r.get('reason') or ''}")
    summarize(key, done)


if __name__ == "__main__":
    main()
