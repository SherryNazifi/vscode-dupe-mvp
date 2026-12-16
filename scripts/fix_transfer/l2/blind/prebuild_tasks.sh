#!/usr/bin/env bash
# Pre-build the blind task checkouts: npm ci, Electron download, transpile-client.
# Usage: prebuild_tasks.sh [parallel jobs, default 2] [task ids...]   (default: all, in T order)
# Each task builds in its own checkout with the Node version from its task.json; nothing is shared
# between tasks. Logs: ~/vscode-l2/logs/blind-build-Txx.log. One line per finished task is
# appended to ~/vscode-l2/logs/blind-build-status.txt ("Txx READY" or "Txx FAILED at <step>").
# A task that is already READY in the status file is skipped. Writes BUILT.txt in the task folder.
set -uo pipefail
TASKS="$HOME/vscode-l2/blind-tasks"; LOGS="$HOME/vscode-l2/logs"; STATUS="$LOGS/blind-build-status.txt"
mkdir -p "$LOGS"; touch "$STATUS"
JOBS="${1:-2}"; shift || true
IDS=("$@"); [ ${#IDS[@]} -eq 0 ] && IDS=($(cd "$TASKS" && ls -d T?? | sort))

build_one() {
  local t="$1" d="$TASKS/$1" log="$LOGS/blind-build-$1.log" step
  grep -q "^$t READY" "$STATUS" && return 0
  local nodev; nodev=$(python3 -c "import json;print(json.load(open('$d/task.json'))['node_version'])")
  export PATH="$HOME/vscode-l2/node/node-v$nodev-darwin-arm64/bin:$PATH"
  cd "$d/vscode" || return 1
  echo "[$(date +%T)] $t node $(node --version) @ $(git rev-parse --short HEAD)" > "$log"
  for step in "npm ci" "npm run electron" "npm run transpile-client"; do
    echo "[$(date +%T)] $step" >> "$log"
    if ! $step >> "$log" 2>&1; then
      echo "$t FAILED at '$step' $(date +%T) (log $log)" >> "$STATUS"; return 1
    fi
  done
  cat > "$d/BUILT.txt" <<EOF
Already done in vscode/ (Node from ./node): npm ci, npm run electron, npm run transpile-client.
Not done: npm run compile (full build). Run any other build step your test needs.
EOF
  echo "$t READY $(date +%T)" >> "$STATUS"
}
export -f build_one; export TASKS LOGS STATUS
printf '%s\n' "${IDS[@]}" | xargs -P "$JOBS" -I{} bash -c 'build_one {}'
echo "ALL DONE $(date +%T)" >> "$STATUS"
