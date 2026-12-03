"""L2 minimal-fix test: does the smallest part of A's fix that fixes A also fix B?

Usage: python3 scripts/fix_transfer/l2/minimal_fix.py scripts/fix_transfer/l2/minimal/<PAIR>.json

Config keys: pair, wt (worktree), node, pre, fix, exclude (regex of fix files to leave out, i.e.
test files), install ([[repo-relative test file, path in worktree], ...]), prep (shell command run
after every change, e.g. transpile; "" for none), a_test / b_test (shell commands run in wt; exit 0 =
pass), a_test_source (what A's test is).

Steps (all in the worktree, which is left at `pre` and clean afterwards):
 1. pre: A's test must FAIL and B's test must FAIL (else cannot_evaluate).
 2. all non-test hunks: A's test must PASS (else cannot_evaluate).
 3. greedy 1-minimal reduction in diff order: drop a hunk if A still passes without it.
 4. apply only the minimal set and run B's test.
Writes data/fix_transfer/l2/minimal-fix-results.jsonl (one row per pair; skips a pair already there)
and logs to data/fix_transfer/l2/logs/minimal/<PAIR>-*.log.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from paths import data_path, rel  # noqa: E402

OUT = data_path("fix_transfer/l2/minimal-fix-results.jsonl")
LOGS = data_path("fix_transfer/l2/logs/minimal")


def sh(cmd, cwd, env, log=None):
    p = subprocess.run(cmd, shell=True, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if log:
        with open(log, "w") as f:
            f.write(f"$ {cmd}\n{p.stdout}\n[exit {p.returncode}]\n")
    return p.returncode, p.stdout


def split_hunks(diff):
    """[(file_header, hunk_text)] from a unified diff."""
    out, header, cur = [], None, None
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git"):
            if cur:
                out.append((header, cur))
            header, cur = line, None
        elif cur is None and not line.startswith("@@"):
            header += line
        elif line.startswith("@@"):
            if cur:
                out.append((header, cur))
            cur = line
        else:
            cur += line
    if cur:
        out.append((header, cur))
    return out


def patch_for(hunks, idx):
    by_file = {}
    for i in sorted(idx):
        h, body = hunks[i]
        by_file.setdefault(h, []).append(body)
    return "".join(h + "".join(b) for h, b in by_file.items())


def main(cfg_file):
    c = json.load(open(cfg_file))
    pair, wt = c["pair"], os.path.expanduser(c["wt"])
    if os.path.exists(OUT) and pair in {json.loads(l)["pair_id"] for l in open(OUT)}:
        print(f"{pair} already recorded; skipped")
        return
    os.makedirs(LOGS, exist_ok=True)
    env = dict(os.environ, PATH=os.path.expanduser(f"~/vscode-l2/node/node-v{c['node']}-darwin-arm64/bin") + ":" + os.environ["PATH"],
               VSCODE_SKIP_PRELAUNCH="1", NO_COLOR="1")
    excl = re.compile(c["exclude"])
    files = sh(f"git diff --name-only {c['pre']} {c['fix']}", wt, env)[1].split()
    keep = [f for f in files if not excl.search(f)]
    diff = sh(f"git diff {c['pre']} {c['fix']} -- " + " ".join(keep), wt, env)[1]
    hunks = split_hunks(diff)
    fname = re.compile(r" b/(\S+)")
    names = [fname.search(h).group(1).split("/")[-1] + " " + b.splitlines()[0].split("@@")[1].strip() for h, b in hunks]
    print(f"{pair}: {len(hunks)} non-test hunks in {len(keep)} files (left out: {[f for f in files if f not in keep]})")

    def reset():
        sh(f"git checkout -q --detach {c['pre']} && git checkout -q -- .", wt, env)
        for src, dst in c["install"]:
            os.makedirs(os.path.dirname(os.path.join(wt, dst)), exist_ok=True)
            shutil.copy(os.path.join(REPO, src), os.path.join(wt, dst))

    trial = [0]

    def run(idx, which):
        reset()
        if idx:
            pf = os.path.join(LOGS, f"{pair}-patch.diff")
            open(pf, "w").write(patch_for(hunks, idx))
            code, out = sh(f"git apply --recount {pf}", wt, env)
            if code:
                return "apply_failed: " + out.strip()[:200]
        if c["prep"]:
            code, out = sh(c["prep"], wt, env)
            if code:
                return "prep_failed"
        trial[0] += 1
        tag = f"{trial[0]:02d}-{which}-{'+'.join(map(str, sorted(idx))) or 'none'}"
        code, _ = sh(c[f"{which}_test"], wt, env, log=os.path.join(LOGS, f"{pair}-{tag}.log"))
        return "pass" if code == 0 else "fail"

    row = {"pair_id": pair, "a_test_source": c["a_test_source"], "hunks": names, "pre_fix_commit": c["pre"], "fix_commit": c["fix"]}
    try:
        a0, b0 = run([], "a"), run([], "b")
        full = list(range(len(hunks)))
        a1 = run(full, "a")
        row.update(a_before=a0, b_before=b0, a_full_fix=a1)
        if a0 != "fail" or b0 != "fail" or a1 != "pass":
            row.update(result="cannot_evaluate", reason=f"A before={a0}, B before={b0}, A with full fix={a1}")
        else:
            # Repeat passes until no single hunk can be dropped (1-minimal); a hunk that looked
            # needed only because a later hunk depended on it is dropped on the next pass.
            cur, changed, passes = full[:], True, 0
            while changed and len(cur) > 1:
                changed, passes = False, passes + 1
                for i in list(cur):
                    cand = [j for j in cur if j != i]
                    r = run(cand, "a")
                    print(f"  pass {passes}: drop hunk {i} ({names[i]}): A {r}")
                    if r == "pass":
                        cur, changed = cand, True
            row["reduction_passes"] = passes
            b = run(cur, "b")
            row.update(minimal_hunks=cur, minimal_hunk_names=[names[i] for i in cur],
                       b_with_minimal=b, result={"pass": "B_passes", "fail": "B_fails"}.get(b, "cannot_evaluate"))
            if b not in ("pass", "fail"):
                row["reason"] = b
    finally:
        reset()
        for _, dst in c["install"]:
            os.remove(os.path.join(wt, dst))
        sh(f"git checkout -q -- . && git checkout -q --detach {c['pre']}", wt, env)
    row["recorded_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    row["evaluator"] = "claude-model"
    with open(OUT, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(f"{pair}: {row['result']} | minimal = {row.get('minimal_hunk_names')} | {row.get('reason', '')}")
    print(f"appended to {rel(OUT)}")


if __name__ == "__main__":
    main(sys.argv[1])
