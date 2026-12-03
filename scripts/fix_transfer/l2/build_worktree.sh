#!/usr/bin/env bash
# Full VS Code build in an L2 worktree: npm ci, compile, fetch Electron.
# Usage: build_worktree.sh <worktree dir> <node version>   (Node from ~/vscode-l2/node/)
set -euo pipefail
WT="$1"; NODEV="$2"
export PATH="$HOME/vscode-l2/node/node-v$NODEV-darwin-arm64/bin:$PATH"
cd "$WT"
echo "[$(date +%T)] node $(node --version) in $WT @ $(git rev-parse --short HEAD)"
echo "[$(date +%T)] npm ci";       npm ci
echo "[$(date +%T)] compile";      npm run compile
echo "[$(date +%T)] electron";     npm run electron
echo "[$(date +%T)] BUILD OK"
