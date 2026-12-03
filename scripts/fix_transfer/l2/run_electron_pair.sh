#!/usr/bin/env bash
# Run one L2 pair's issue-B test before and after A's fix in a built VS Code worktree
# (unit tests under Electron). Saves logs to data/fix_transfer/l2/logs/<PAIR>-{before,after}.log.
# Usage: run_electron_pair.sh <PAIR> <worktree> <node version> <pre-fix sha> <fix sha> <install path in src>
# The worktree must already be built at <pre-fix sha> (build_worktree.sh). Between before and after
# only `npm run transpile-client` is re-run; if package-lock.json differs, it stops instead.
set -uo pipefail
PAIR="$1"; WT="$2"; NODEV="$3"; PRE="$4"; FIX="$5"; DEST="$6"
REPO="$(cd "$(dirname "$0")/../../.." && pwd)"
SRC="$REPO/scripts/fix_transfer/l2/$PAIR/l2_${PAIR}_issueB.test.ts"
LOGS="$REPO/data/fix_transfer/l2/logs"; mkdir -p "$LOGS"
export PATH="$HOME/vscode-l2/node/node-v$NODEV-darwin-arm64/bin:$PATH"
cd "$WT" || exit 2
if ! git diff --quiet "$PRE" "$FIX" -- package-lock.json; then echo "package-lock differs between pre and fix: rebuild needed"; exit 3; fi
mkdir -p "$(dirname "$DEST")" && cp "$SRC" "$DEST" || exit 6
for phase in before after; do
  sha=$PRE; [ $phase = after ] && sha=$FIX
  git checkout -q --detach "$sha" || exit 4
  npm run transpile-client > "$LOGS/$PAIR-$phase-transpile.log" 2>&1 || { echo "transpile failed ($phase)"; exit 5; }
  rm -f "$LOGS/$PAIR-$phase-transpile.log"
  { echo "commit $(git rev-parse HEAD)"; VSCODE_SKIP_PRELAUNCH=1 NO_COLOR=1 ./scripts/test.sh --run "$DEST"; } > "$LOGS/$PAIR-$phase.log" 2>&1
  echo "$phase: $(grep -E 'passing|failing' "$LOGS/$PAIR-$phase.log" | tr -s ' ' | tr '\n' ' ')"
  grep -E '✔|[0-9]+\) ' "$LOGS/$PAIR-$phase.log" | grep -v assertCleanState | head -8
done
rm -f "$DEST"
git checkout -q --detach "$PRE"
