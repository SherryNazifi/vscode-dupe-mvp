"""L2 minimal-fix test on the BLIND tests, at line or hunk level.

Successor to `minimal_fix.py` (kept unchanged so the Dec 3 hunk-level, non-blind results stay
reproducible). Predictions: data/fix_transfer/l2/preregistration-2026-12-16-line-minimal.md.

Usage: python3 scripts/fix_transfer/l2/minimal_fix_blind.py --pairs P05,P21 [--units line,hunk]
                                                             [--timeout S] [--summary-only]

Per pair (A's blind task checkout reduces, B's blind task checkout checks; both at A's parent):
 1. at the parent: A bug fails, A control passes, B bug fails, B control passes; record the
    type-check errors already present (blind tests installed) as the baseline.
 2. full non-test fix: type-checks, A bug passes, A control passes.
 3. greedy 1-minimal reduction (as in minimal_fix.py, repeated to a fixpoint): drop one unit at a
    time in diff order; keep it dropped if the candidate type-checks and A's bug test passes.
    Units: line = each changed line (an omitted `+` is dropped, an omitted `-` stays as original);
    hunk = each hunk.
 4. minimal set: A control must pass; then apply it in B's checkout and run B bug and control.
Anything failing a validity check -> cannot_evaluate.

Outputs: data/fix_transfer/l2/minimal-fix-blind-results.jsonl (one row per pair x unit; resumable),
         data/fix_transfer/l2/minimal-fix-blind-results.md (rewritten each run),
         per-run logs in ~/Documents/vscode-dupe-key/minimal-logs/ (they name task folders, so they
         stay out of the repo, like the other task-level blind outputs).
"""
import argparse
import datetime
import fcntl
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
from paths import data_path, rel  # noqa: E402

L2 = os.path.expanduser("~/vscode-l2")
TASKS = os.path.join(L2, "blind-tasks")
KEY_DIR = os.path.expanduser("~/Documents/vscode-dupe-key")
KEY = os.path.join(KEY_DIR, "blind-l2-task-key.jsonl")
LOGS = os.path.join(KEY_DIR, "minimal-logs")
OUT = data_path("fix_transfer/l2/minimal-fix-blind-results.jsonl")
OUT_MD = data_path("fix_transfer/l2/minimal-fix-blind-results.md")
OLD = data_path("fix_transfer/l2/minimal-fix-results.jsonl")
L2_RESULTS = data_path("fix_transfer/l2/l2-results.jsonl")
EXCLUDE = re.compile(r"(/test/|\.test\.ts$|\.spec\.tsx?$)")  # same rule as the Dec 3 configs
PREDICTED = {"P05": "B_fails", "P21": "B_passes", "P35": "B_passes", "P18": "B_passes", "P25": "B_passes"}
# Post-hoc readings (written after the run; not part of the preregistered method).
POSTHOC = [
    "P05: the line-level set keeps the B-related markdownRenderer title lines only because each, dropped "
    "alone, breaks type-checking (undefined name / missing return); A's test failed only when the "
    "dialog.ts underline line was dropped. Post-hoc check, that one line alone: type-checks, A bug pass, "
    "A control pass, B bug FAIL, B control pass. So the true minimal set gives the predicted B_fails; "
    "the greedy one-at-a-time search cannot drop a group of interdependent lines.",
    "P21: both blind tests use the Claude agent host agent. The fix adds AgentHostClaude to the provider "
    "enum (shared root cause) and one `case` per switch. A (filter label) needs the case in "
    "getAgentSessionProviderName; B (picker icon) needs the case in getAgentSessionProviderIcon, which "
    "A's minimal set leaves out. Same root cause, separate symptom sites: minimal transfer calls it B_fails.",
    "P18: line level keeps only `.replace(/</g, '&lt;')`. A's blind test needs only '<' escaped; B's blind "
    "test also rejects a raw '>' (stricter than XML requires), so B fails. The hunk-level set keeps the "
    "whole escapeXml function and B passes. The line/hunk difference comes from B's test strictness.",
    "Line-level limit seen in P05, P18, P25: a modified line (- old / + new) or a comment pair (/** ... */) "
    "cannot be dropped one line at a time without breaking compilation, so line-level sets carry such "
    "pairs and can be larger in lines than the hunk-level set (P35: 10 vs 9).",
]
TSERR = re.compile(r"^(\S+?)\(\d+,\d+\): error (TS\d+): (.*)$")


def sh(cmd, cwd, env, log=None, timeout=None):
    try:
        p = subprocess.run(cmd, shell=True, cwd=cwd, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, timeout=timeout)
        code, out = p.returncode, p.stdout
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        code, out = 124, out + "\n[timeout]"
    if log:
        with open(log, "w") as f:
            f.write(f"$ {cmd}\n{out}\n[exit {code}]\n")
    return code, out


def parse_diff(diff):
    """-> files: [{header, hunks: [{head, lines: [(kind, text, id or None)]}]}], n changed lines."""
    files, nid = [], 0
    for line in diff.splitlines(keepends=True):
        if line.startswith("diff --git"):
            files.append({"header": line, "hunks": []})
        elif line.startswith("@@"):
            files[-1]["hunks"].append({"head": line, "lines": []})
        elif not files[-1]["hunks"]:
            files[-1]["header"] += line
        else:
            kind = line[0]
            lid = None
            if kind in "+-":
                lid, nid = nid, nid + 1
            files[-1]["hunks"][-1]["lines"].append((kind, line, lid))
    return files, nid


def patch_for(files, keep):
    """Unified diff containing only the changed lines whose id is in `keep`."""
    out = []
    for f in files:
        fh = []
        for h in f["hunks"]:
            body, any_change, last_dropped = [], False, False
            for kind, text, lid in h["lines"]:
                if kind == "\\":  # "\ No newline at end of file" belongs to the line before it
                    if not last_dropped:
                        body.append(text)
                    continue
                last_dropped = False
                if kind == "+":
                    if lid in keep:
                        body.append(text); any_change = True
                    else:
                        last_dropped = True
                elif kind == "-":
                    if lid in keep:
                        body.append(text); any_change = True
                    else:
                        body.append(" " + text[1:])
                else:
                    body.append(text)
            if any_change:
                fh.append(h["head"] + "".join(body))
        if fh:
            out.append(f["header"] + "".join(fh))
    return "".join(out)


def file_of(files):
    m = {}
    for f in files:
        name = re.search(r" b/(\S+)", f["header"]).group(1)
        for h in f["hunks"]:
            for _, _, lid in h["lines"]:
                if lid is not None:
                    m[lid] = name
    return m


def units_for(files, unit):
    if unit == "line":
        return [[lid] for f in files for h in f["hunks"] for _, _, lid in h["lines"] if lid is not None]
    return [[lid for _, _, lid in h["lines"] if lid is not None] for f in files for h in f["hunks"]]


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


class Pair:
    def __init__(self, pair, key, timeout):
        self.pair, self.timeout = pair, timeout
        self.ka = next(k for k in key if k["pair_id"] == pair and k["side"] == "A")
        self.kb = next(k for k in key if k["pair_id"] == pair and k["side"] == "B")
        self.da, self.db = (os.path.join(TASKS, k["task"]) for k in (self.ka, self.kb))
        self.wa, self.wb = (os.path.join(d, "vscode") for d in (self.da, self.db))
        node = os.path.join(L2, "node", f"node-v{self.ka['node']}-darwin-arm64", "bin")
        self.env = dict(os.environ, PATH=node + ":" + os.environ["PATH"], NO_COLOR="1", VSCODE_SKIP_PRELAUNCH="1")
        self.pre = self.ka["commit"]
        self.fix = sh(f"git rev-parse --verify {self.ka['fix_commit']}^{{commit}}", self.wa, self.env)[1].strip()
        names = sh(f"git diff --name-only {self.pre} {self.fix}", self.wa, self.env)[1].split()
        self.keep_files = [f for f in names if not EXCLUDE.search(f)]
        self.left_out = [f for f in names if EXCLUDE.search(f)]
        diff = sh(f"git diff {self.pre} {self.fix} -- " + " ".join(self.keep_files), self.wa, self.env)[1]
        self.files, self.nlines = parse_diff(diff)
        self.lid_file = file_of(self.files)
        self.projects = sorted({"build/tsconfig.json" if f.startswith("build/") else "src/tsconfig.json"
                                for f in self.keep_files if f.endswith((".ts", ".tsx"))})
        self.trial, self.cache, self.baseline = 0, {}, None
        os.makedirs(LOGS, exist_ok=True)

    def line_text(self, lid):
        for f in self.files:
            for h in f["hunks"]:
                for kind, text, i in h["lines"]:
                    if i == lid:
                        return f"{self.lid_file[lid].split('/')[-1]}: {text.rstrip()}"

    def log(self, tag):
        self.trial += 1
        return os.path.join(LOGS, f"{self.pair}-{self.trial:03d}-{tag}.log")

    def apply(self, wt, keep):
        sh("git checkout -q -- .", wt, self.env)
        if not keep:
            return None
        pf = os.path.join(LOGS, f"{self.pair}-current.patch")
        open(pf, "w").write(patch_for(self.files, keep))
        code, out = sh(f"git apply --recount {pf}", wt, self.env)
        return None if code == 0 else "apply_failed: " + out.strip()[:200]

    def type_errors(self, tag):
        errs = set()
        for proj in self.projects:
            extra = " --skipLibCheck" if proj.startswith("src/") else ""
            _, out = sh(f"node_modules/.bin/tsgo --project {proj} --noEmit --pretty false{extra}", self.wa, self.env,
                        log=self.log(f"tsc-{tag}"), timeout=self.timeout)
            for line in out.splitlines():
                m = TSERR.match(line.strip())
                if m:
                    errs.add(m.groups())  # (file, code, message): no line numbers, they shift
        return errs

    def run(self, d, which, tag):
        code, _ = sh(f"bash run.sh {which}", d, self.env, log=self.log(f"{tag}-{which}"), timeout=self.timeout)
        return "pass" if code == 0 else ("timeout" if code == 124 else "fail")

    def a_keeps(self, keep, tag):
        """Keep-condition: applies, type-checks (no new error), A's bug test passes."""
        k = frozenset(keep)
        if k in self.cache:
            return self.cache[k]
        err = self.apply(self.wa, keep)
        if err:
            r = err
        else:
            new = self.type_errors(tag) - self.baseline
            r = f"type_error: {sorted(new)[0]}" if new else self.run(self.da, "bug", tag)
        self.cache[k] = r
        return r


def reduce_pair(p, unit, row):
    units = units_for(p.files, unit)
    flat = lambda us: [lid for i in us for lid in units[i]]  # noqa: E731
    cur, changed, passes, tried = list(range(len(units))), True, 0, 0
    while changed and len(cur) > 1:
        changed, passes = False, passes + 1
        for i in list(cur):
            cand = [j for j in cur if j != i]
            r = p.a_keeps(flat(cand), f"{unit}-p{passes}-drop{i}")
            tried += 1
            print(f"  {p.pair} {unit} pass {passes}: drop unit {i}: {r}", flush=True)
            if r == "pass":
                cur, changed = cand, True
    row.update(units_total=len(units), reduction_passes=passes, candidates_tried=tried,
               minimal_units=cur, minimal_lines=len(flat(cur)),
               minimal_line_text=[p.line_text(lid) for lid in flat(cur)])
    keep = flat(cur)
    p.apply(p.wa, keep)
    row["a_control_minimal"] = p.run(p.da, "control", f"{unit}-min-A")
    err = p.apply(p.wb, keep)
    if err:
        row.update(result="cannot_evaluate", reason="B " + err)
        return
    row["b_bug_minimal"] = p.run(p.db, "bug", f"{unit}-min-B")
    row["b_control_minimal"] = p.run(p.db, "control", f"{unit}-min-B")
    if row["a_control_minimal"] != "pass" or row["b_control_minimal"] != "pass":
        row.update(result="cannot_evaluate", reason=f"control fails on the minimal set (A {row['a_control_minimal']}, B {row['b_control_minimal']})")
    else:
        row["result"] = {"pass": "B_passes", "fail": "B_fails"}.get(row["b_bug_minimal"], "cannot_evaluate")


def do_pair(pair, units, key, args, done):
    p = Pair(pair, key, args.timeout)
    todo = [u for u in units if (pair, u) not in done]
    if not todo:
        print(f"{pair}: already recorded; skipped")
        return
    print(f"{pair}: {p.nlines} changed non-test lines in {len(p.keep_files)} files; left out {p.left_out}", flush=True)
    for wt in (p.wa, p.wb):
        if sh("git status --porcelain --untracked-files=no", wt, p.env)[1].strip():
            raise SystemExit(f"{pair}: tracked files modified in a task checkout; stop")
    base = {"pair_id": pair, "pre_fix_commit": p.pre, "fix_commit": p.fix, "tests": "blind",
            "changed_lines_total": p.nlines, "files": p.keep_files, "left_out_test_files": p.left_out,
            "typecheck_projects": p.projects, "predicted": PREDICTED.get(pair)}
    rows = []
    try:
        for wt in (p.wa, p.wb):
            sh(f"git checkout -q --detach {p.pre} && git checkout -q -- .", wt, p.env)
        pre = {"a_bug": p.run(p.da, "bug", "pre-A"), "a_control": p.run(p.da, "control", "pre-A"),
               "b_bug": p.run(p.db, "bug", "pre-B"), "b_control": p.run(p.db, "control", "pre-B")}
        p.baseline = p.type_errors("pre")  # blind tests are installed by the runs above
        full_keep = list(range(p.nlines))
        full = {"a_bug": p.a_keeps(full_keep, "full")}
        p.apply(p.wa, full_keep)
        full["a_control"] = p.run(p.da, "control", "full-A")
        base.update(before=pre, full_fix=full, baseline_type_errors=len(p.baseline))
        ok = pre == {"a_bug": "fail", "a_control": "pass", "b_bug": "fail", "b_control": "pass"} \
            and full == {"a_bug": "pass", "a_control": "pass"}
        for unit in todo:
            row = dict(base, unit=unit)
            if not ok:
                row.update(result="cannot_evaluate", reason=f"validity: before={pre}, full fix={full}")
            else:
                reduce_pair(p, unit, row)
            rows.append(row)
    finally:
        for wt in (p.wa, p.wb):
            sh(f"git checkout -q -- . && git checkout -q --detach {p.pre}", wt, p.env)
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(OUT, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        for row in rows:
            row.update(recorded_at=now, evaluator="claude-model")
            f.write(json.dumps(row) + "\n")
            print(f"{pair} {row['unit']}: {row['result']} | minimal {row.get('minimal_lines')} of "
                  f"{p.nlines} lines | {row.get('reason', '')}", flush=True)


def summarize():
    rows = {(r["pair_id"], r["unit"]): r for r in map(json.loads, open(OUT))} if os.path.exists(OUT) else {}
    old = {r["pair_id"]: r for r in map(json.loads, open(OLD))}
    grp = {r["pair_id"]: r["group"] for r in map(json.loads, open(L2_RESULTS))}

    def cell(r):
        if not r:
            return "pending"
        if r["result"] == "cannot_evaluate":
            return "cannot_evaluate"
        n = f"{len(r['minimal_units'])}/{r['units_total']} {'lines' if r['unit'] == 'line' else 'hunks'}"
        if r["unit"] == "hunk":
            n += f" ({r['minimal_lines']} lines)"
        return f"{r['result']} ({n})"

    md = ["# Minimal fix: hunk level vs line level (blind tests)", "",
          f"Generated {datetime.datetime.now():%Y-%m-%d %H:%M} by `{rel(os.path.abspath(__file__))}`. "
          "Predictions: `preregistration-2026-12-16-line-minimal.md`.",
          "Cell = whether B's blind bug test passes with only the 1-minimal part of A's fix that makes "
          "A's blind bug test pass and type-checks (units kept / units in the non-test fix).",
          "Dec 3 column: hunk level with the earlier non-blind tests (different tests: not paired).", "",
          "| Pair | Group | Predicted | Dec 3 hunk, non-blind | Hunk, blind | Line, blind | Line = prediction |",
          "|---|---|---|---|---|---|---|"]
    match_n = match_k = 0
    for pair in PREDICTED:
        h, ln, o = rows.get((pair, "hunk")), rows.get((pair, "line")), old.get(pair, {})
        m = ""
        if ln and ln["result"] != "cannot_evaluate":
            match_n += 1; match_k += ln["result"] == PREDICTED[pair]
            m = "yes" if ln["result"] == PREDICTED[pair] else "NO"
        o_cell = f"{o['result']} ({len(o['minimal_hunks'])}/{len(o['hunks'])} hunks)" if o.get("minimal_hunks") else o.get("result", "")
        md.append(f"| {pair} | {grp.get(pair, '')} | {PREDICTED[pair]} | {o_cell} | {cell(h)} | {cell(ln)} | {m} |")
    lo, hi = wilson(match_k, match_n)
    md += ["", f"- Line level matches prediction: {match_k}/{match_n}" +
           (f" ({lo:.0%}–{hi:.0%}, Wilson 95%)" if match_n else ""),
           "- n = 5 pairs: read the rows, not a rate.", "", "## Minimal lines (line level)", ""]
    for pair in PREDICTED:
        r = rows.get((pair, "line"))
        if r and r.get("minimal_line_text"):
            md.append(f"- {pair}: " + "; ".join(f"`{t}`" for t in r["minimal_line_text"]))
    md += ["", "## Post-hoc readings (after the run; not preregistered)", ""] + [f"- {t}" for t in POSTHOC]
    open(OUT_MD, "w").write("\n".join(md) + "\n")
    print("\n".join(md))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default=",".join(PREDICTED))
    ap.add_argument("--units", default="line,hunk")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--summary-only", action="store_true")
    args = ap.parse_args()
    if not args.summary_only:
        key = [json.loads(l) for l in open(KEY)]
        done = {(r["pair_id"], r["unit"]) for r in map(json.loads, open(OUT))} if os.path.exists(OUT) else set()
        for pair in args.pairs.split(","):
            if pair == "P41":
                print("P41 skipped: A's own fix does not fix A's blind test")
                continue
            do_pair(pair, args.units.split(","), key, args, done)
    summarize()


if __name__ == "__main__":
    main()
