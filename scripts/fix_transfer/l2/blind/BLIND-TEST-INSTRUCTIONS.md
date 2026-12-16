# Blind test-writing task

This folder holds one bug report against VS Code (`ISSUE.md`) and a VS Code source
checkout (`vscode/`) at a fixed commit (`task.json`). Your job: **write an automated test
that reproduces the failure the report describes, at this commit.**

## Rules

- **Use only this folder.** You may read and run anything in `ISSUE.md`, `attachments/`,
  `task.json`, `node/` and `vscode/`. Do not open, list or search any other folder on this
  machine.
- **Do not search GitHub or the web** for this issue, related issues, pull requests or
  commits. The only network use allowed is the package and Electron downloads that the
  build commands below make themselves.
- **Do not change product code** in `vscode/`. Add new test files only. Do not fix the bug.
- Do not commit, fetch or otherwise change git state in `vscode/`. It has no history on purpose.
- The report is the specification. If it is ambiguous, choose the most plausible reading
  and write it down under `assumptions` in `RESULT.json`.

## What a valid test looks like

Put two tests in **one test file**:

1. **Bug test.** It reproduces the report's failure. At this commit it must **fail**, and
   fail for the reason the report gives: assert on the wrong behaviour the user reported,
   not on a missing function, a type error or a crash in your own setup.
   Drive the behaviour through code that already exists at this commit and that a fix
   would be unlikely to rename (public entry points, commands, services, rendered output).
   Do not call a helper that you imagine a fix would add.
2. **Control test.** Same setup and same code path, but a nearby case that works correctly
   at this commit. It must **pass**. It shows that the bug test fails because of the bug,
   not because the setup is broken.

Keeping both in one file means a compile or setup error fails both, which the evaluation
will detect.

## What to leave in this folder

1. `tests/`: your test file(s).
2. `run.sh`: usage `./run.sh bug` or `./run.sh control`.
   - It copies the file(s) from `tests/` into `vscode/` at the right place, does any
     incremental compile the test needs, runs **only** the named test, and exits **0 if
     that test passed** and non-zero otherwise.
   - It must work unchanged later, when `vscode/` is checked out at a different VS Code
     commit with dependencies already installed. So no hard-coded commit, no interactive
     steps, and no one-time setup inside it beyond incremental compiles.
   - Use paths relative to the script's own location, and Node from `./node/bin`
     (`export PATH="$(cd "$(dirname "$0")" && pwd)/node/bin:$PATH"`).
3. `RESULT.json`:

```json
{
  "status": "reproduced",
  "test_files": ["tests/<file>"],
  "installed_at": ["vscode/<path where run.sh copies it>"],
  "bug_test": "<exact test name>",
  "control_test": "<exact test name>",
  "what_the_bug_test_checks": "<one or two sentences>",
  "what_the_control_checks": "<one or two sentences>",
  "assumptions": "<readings of the report you chose, and what the test does not cover>",
  "observed_at_commit": {"bug": "fail", "control": "pass"}
}
```

If you cannot write a valid test within about 90 minutes of work (for example, the
behaviour needs a live service, a real UI, or a platform you do not have, or the bug does
not occur at this commit), stop and write `RESULT.json` with `"status": "could_not_reproduce"`
and a `"reason"` that says what you tried and what blocked you. That is a useful result.
Do not weaken the test until it fails for some other reason.

## Building

`vscode/` is a plain source checkout. Install and build only what your test needs:

```sh
export PATH="$PWD/node/bin:$PATH"   # from this folder
cd vscode
npm ci                              # root dependencies (also needed for most other steps)
```

Common test locations in VS Code (check the checkout; these are hints, not rules):

| Code under test | Test files | How they run |
|---|---|---|
| `src/vs/**` | `src/vs/**/test/{common,browser,node,electron-browser}/*.test.ts` | `npm run transpile-client`, `npm run electron` once, then `VSCODE_SKIP_PRELAUNCH=1 ./scripts/test.sh --run <file> --grep "<name>"` |
| `extensions/<name>/**` | the extension's own test folders | `npm ci` inside that extension, then its own runner (e.g. `npx vitest --run <file> -t "<name>"`) |
| `build/**` | `build/lib/test/*.test.ts` | `cd build && npm ci && node --test --test-name-pattern "<name>" <file>` |

## Before you finish

Run `./run.sh bug` (must exit non-zero) and `./run.sh control` (must exit 0), twice each,
from a clean shell. Record what you saw in `observed_at_commit`. Leave `vscode/` in place.
