"""L2 minimal-fix test on the BLIND tests, v2: ddmin search over changed lines.

Copy of `minimal_fix_blind.py` (v1, kept unchanged with its results). One change: the reduction
search is standard delta debugging (ddmin, Zeller and Hildebrandt 2002) instead of greedy
one-line-at-a-time removal. Line units only. Tests, type-check rule, validity checks, pairs and
the result rule are the same as v1.
Predictions: data/fix_transfer/l2/preregistration-2026-12-16-ddmin.md.

Usage: python3 scripts/fix_transfer/l2/minimal_fix_blind_v2.py [--pairs P05,P21] [--timeout S] [--summary-only]

Outputs: data/fix_transfer/l2/minimal-fix-blind-v2-results.jsonl (one row per pair; resumable),
         data/fix_transfer/l2/minimal-fix-blind-v2-results.md (v1 vs v2, rewritten each run),
         per-run logs in ~/Documents/vscode-dupe-key/minimal-logs-v2/.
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
LOGS = os.path.join(KEY_DIR, "minimal-logs-v2")
OUT = data_path("fix_transfer/l2/minimal-fix-blind-v2-results.jsonl")
OUT_MD = data_path("fix_transfer/l2/minimal-fix-blind-v2-results.md")
V1 = data_path("fix_transfer/l2/minimal-fix-blind-results.jsonl")
L2_RESULTS = data_path("fix_transfer/l2/l2-results.jsonl")
EXCLUDE = re.compile(r"(/test/|\.test\.ts$|\.spec\.tsx?$)")  # same rule as the Dec 3 configs
PREDICTED = {"P05": "B_fails", "P21": "B_fails", "P35": "B_passes", "P18": "B_fails", "P25": "B_passes"}
# Post-hoc readings of v2 (written after the run; not part of the preregistered method).
POSTHOC = []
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


def split(cur, n):
    """Split cur into n contiguous parts of near-equal size (Zeller's split)."""
    parts, start = [], 0
    for i in range(n):
        stop = start + (len(cur) - start) // (n - i)
        parts.append(cur[start:stop]); start = stop
    return parts


def reduce_pair(p, unit, row):
    units = units_for(p.files, unit)
    flat = lambda us: [lid for i in us for lid in units[i]]  # noqa: E731
    cur, n, passes, tried = list(range(len(units))), 2, 0, 0

    def keeps(cand, tag):
        nonlocal tried
        before = len(p.cache)
        r = p.a_keeps(flat(cand), tag)
        tried += len(p.cache) - before  # count only new (uncached) candidates
        print(f"  {p.pair} {unit} round {passes} n={n}: {tag}: {r}", flush=True)
        return r == "pass"

    while len(cur) >= 2:  # ddmin (Zeller and Hildebrandt 2002)
        passes += 1
        n = min(n, len(cur))
        parts, reduced = split(cur, n), False
        for i, part in enumerate(parts):  # reduce to a subset
            if keeps(part, f"{unit}-r{passes}-n{n}-sub{i}"):
                cur, n, reduced = part, 2, True
                break
        if not reduced:
            for i, part in enumerate(parts):  # reduce to a complement
                comp = [u for u in cur if u not in part]
                if keeps(comp, f"{unit}-r{passes}-n{n}-comp{i}"):
                    cur, n, reduced = comp, max(n - 1, 2), True
                    break
        if not reduced:
            if n >= len(cur):
                break  # every single-unit removal failed: 1-minimal
            n = min(2 * n, len(cur))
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
            row = dict(base, unit=unit, search="ddmin")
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
    rows = {r["pair_id"]: r for r in map(json.loads, open(OUT)) if r["unit"] == "line"} if os.path.exists(OUT) else {}
    v1 = {r["pair_id"]: r for r in map(json.loads, open(V1)) if r["unit"] == "line"}
    grp = {r["pair_id"]: r["group"] for r in map(json.loads, open(L2_RESULTS))}

    def cell(r):
        if not r:
            return "pending"
        if r["result"] == "cannot_evaluate":
            return "cannot_evaluate"
        return f"{r['result']} ({len(r['minimal_units'])}/{r['units_total']} lines, {r['candidates_tried']} trials)"

    md = ["# Minimal fix, line level on blind tests: v1 greedy vs v2 ddmin", "",
          f"Generated {datetime.datetime.now():%Y-%m-%d %H:%M} by `{rel(os.path.abspath(__file__))}`. "
          "Predictions: `preregistration-2026-12-16-ddmin.md`. v1: `minimal-fix-blind-results.md`.",
          "Cell = whether B's blind bug test passes with only the 1-minimal set of A's changed lines that "
          "type-checks and makes A's blind bug test pass (lines kept / changed non-test lines, "
          "type-check + test trials). Only the search differs between v1 and v2.", "",
          "| Pair | Group | v1 greedy | v2 ddmin | v2 predicted | v2 = prediction | v1 = v2 |",
          "|---|---|---|---|---|---|---|"]
    mk = mn = ak = an = 0
    for pair in PREDICTED:
        r, o = rows.get(pair), v1.get(pair)
        m = same = ""
        if r and r["result"] != "cannot_evaluate":
            mn += 1; mk += r["result"] == PREDICTED[pair]
            m = "yes" if r["result"] == PREDICTED[pair] else "NO"
            if o and o["result"] != "cannot_evaluate":
                an += 1; ak += r["result"] == o["result"]
                same = "same" if r["result"] == o["result"] else "DIFFERENT"
                if r["result"] == o["result"] and sorted(r["minimal_units"]) != sorted(o["minimal_units"]):
                    same += " (other lines)"
        md.append(f"| {pair} | {grp.get(pair, '')} | {cell(o)} | {cell(r)} | {PREDICTED[pair]} | {m} | {same} |")
    lo, hi = wilson(mk, mn)
    lo2, hi2 = wilson(ak, an)
    md += ["", f"- v2 matches prediction: {mk}/{mn}" + (f" ({lo:.0%}–{hi:.0%}, Wilson 95%)" if mn else ""),
           f"- v2 B result equals v1: {ak}/{an}" + (f" ({lo2:.0%}–{hi2:.0%}, Wilson 95%)" if an else ""),
           "- n = 5 pairs: read the rows, not a rate.", "", "## Minimal lines (v2 ddmin)", ""]
    for pair in PREDICTED:
        r = rows.get(pair)
        if r and r.get("minimal_line_text"):
            md.append(f"- {pair}: " + "; ".join(f"`{t}`" for t in r["minimal_line_text"]))
    if POSTHOC:
        md += ["", "## Post-hoc readings (after the run; not preregistered)", ""] + [f"- {t}" for t in POSTHOC]
    open(OUT_MD, "w").write("\n".join(md) + "\n")
    print("\n".join(md))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", default=",".join(PREDICTED))
    ap.add_argument("--units", default="line")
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
