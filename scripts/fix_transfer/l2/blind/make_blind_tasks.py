"""Set up blind L2 test-writing tasks: one folder per issue, shuffled, named T01..T16.

Usage: python3 scripts/fix_transfer/l2/blind/make_blind_tasks.py [--no-checkout]

For each pair in PAIRS, issue A and issue B each get a folder under ~/vscode-l2/blind-tasks/:

    Txx/ISSUE.md                    title + body from GitHub (no number, labels, comments)
    Txx/attachments/                images from the body, downloaded (links rewritten)
    Txx/task.json                   commit to test at (parent of A's fix) + Node version
    Txx/node -> ~/vscode-l2/node/node-v<version>-darwin-arm64
    Txx/vscode/                     depth-1 checkout of that commit: no history, no later commits
    Txx/BLIND-TEST-INSTRUCTIONS.md

No pair id, group, partner issue, fix diff or key goes in a folder. References to the partner
issue, A's fix PR and A's fix commit are redacted from the body (recorded in the key).
The shuffle uses OS randomness with no seed, so this script cannot regenerate the mapping:
it exists only in KEY_DIR (outside the repo). Refuses to run if the key or tasks already exist.
"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from paths import data_path  # noqa: E402

PAIRS = ["P41", "P25", "P35", "P18", "P05", "P21", "P40", "P29"]
L2 = os.path.expanduser("~/vscode-l2")
SRC_REPO = os.path.join(L2, "vscode")
TASKS = os.path.join(L2, "blind-tasks")
KEY_DIR = os.path.expanduser("~/Documents/vscode-dupe-key")
KEY = os.path.join(KEY_DIR, "blind-l2-task-key.jsonl")
INSTRUCTIONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "BLIND-TEST-INSTRUCTIONS.md")
API = "https://api.github.com/repos/microsoft/vscode/issues/{}"
IMG = re.compile(r'https://(?:github\.com/user-attachments/assets/|user-images\.githubusercontent\.com/|'
                 r'private-user-images\.githubusercontent\.com/)[^\s)"\'\]>]+')


def get(url, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "issue-fetch"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(), r.headers.get("Content-Type", "")


def redact(text, numbers, sha):
    """Remove references to the given issue/PR numbers and commit; return (text, removed)."""
    removed = []
    for n in numbers:
        pat = re.compile(rf'https?://github\.com/microsoft/vscode/(?:issues|pull)/{n}\b[^\s)\]]*'
                         rf'|(?:microsoft/vscode)?#{n}\b|\b{n}\b')
        removed += pat.findall(text)
        text = pat.sub("[reference removed]", text)
    pat = re.compile(rf'\b{sha[:7]}[0-9a-f]*\b')
    removed += pat.findall(text)
    return pat.sub("[reference removed]", text), removed


def fetch_images(body, dest):
    """Download each image in the body into dest/; rewrite links. Unavailable ones are removed."""
    log = []
    for i, url in enumerate(dict.fromkeys(IMG.findall(body)), 1):
        try:
            data, ctype = get(url, accept="*/*")
            ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif",
                   "image/webp": ".webp", "video/mp4": ".mp4", "video/quicktime": ".mov",
                   "application/octet-stream": ".mp4"}.get(ctype.split(";")[0], ".bin")
            name = f"attachments/image-{i}{ext}"
            os.makedirs(os.path.join(dest, "attachments"), exist_ok=True)
            open(os.path.join(dest, name), "wb").write(data)
            body = body.replace(url, name)
            log.append({"url": url, "saved_as": name})
        except Exception as e:  # noqa: BLE001
            body = body.replace(url, "[attachment not available]")
            log.append({"url": url, "error": str(e)[:200]})
    return body, log


def shallow_checkout(sha, dest):
    """Depth-1 checkout of sha: the task sees the tree at that commit and nothing after it."""
    run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True)  # noqa: E731
    run("git", "init", "-q", dest)
    run("git", "-C", dest, "fetch", "-q", "--depth", "1", "--upload-pack",
        "git -c uploadpack.allowAnySHA1InWant=true upload-pack", "file://" + SRC_REPO, sha)
    run("git", "-C", dest, "checkout", "-q", "--detach", "FETCH_HEAD")
    assert run("git", "-C", dest, "rev-parse", "HEAD").stdout.strip() == sha


def main(checkout=True):
    if os.path.exists(KEY) or os.path.exists(TASKS):
        sys.exit(f"{KEY} or {TASKS} already exists; refusing to overwrite a blind set")
    rows = {r["pair_id"]: r for r in map(json.loads, open(data_path("fix_transfer/l2/l2-results.jsonl")))}

    items = []
    for p in PAIRS:
        r = rows[p]
        for side, issue, partner in (("A", r["issue_a"], r["issue_b"]), ("B", r["issue_b"], r["issue_a"])):
            items.append({"pair_id": p, "side": side, "issue": issue, "partner_issue": partner,
                          "commit": r["pre_fix_commit"], "fix_commit": r["fix_commit"],
                          "fix_pr": r["fix_pr"], "node": r["node"]})
    random.SystemRandom().shuffle(items)

    os.makedirs(TASKS)
    os.makedirs(KEY_DIR, exist_ok=True)
    shutil.copy(INSTRUCTIONS, TASKS)
    key = []
    for i, it in enumerate(items, 1):
        tid = f"T{i:02d}"
        d = os.path.join(TASKS, tid)
        os.makedirs(d)
        issue = json.loads(get(API.format(it["issue"]))[0])
        assert "pull_request" not in issue, it["issue"]
        body, removed = redact(issue.get("body") or "", [it["partner_issue"], it["fix_pr"]], it["fix_commit"])
        title, removed_t = redact(issue["title"], [it["partner_issue"], it["fix_pr"]], it["fix_commit"])
        body, images = fetch_images(body, d)
        open(os.path.join(d, "ISSUE.md"), "w").write(f"# {title}\n\n{body.strip()}\n")
        json.dump({"task": tid, "commit": it["commit"], "node_version": it["node"],
                   "worktree": "vscode/", "node": "node/bin/node"},
                  open(os.path.join(d, "task.json"), "w"), indent=2)
        os.symlink(os.path.join(L2, "node", f"node-v{it['node']}-darwin-arm64"), os.path.join(d, "node"))
        shutil.copy(INSTRUCTIONS, d)
        if checkout:
            shallow_checkout(it["commit"], os.path.join(d, "vscode"))
        key.append({"task": tid, **it, "redacted": removed + removed_t, "images": images})
        print(f"{tid} ready ({len(images)} attachments, {len(removed + removed_t)} redactions)")

    with open(KEY, "w") as f:
        for k in key:
            f.write(json.dumps(k) + "\n")
    print(f"{len(key)} tasks in {TASKS}; key in {KEY}")


if __name__ == "__main__":
    main(checkout="--no-checkout" not in sys.argv)
