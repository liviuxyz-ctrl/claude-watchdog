#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${HOME}/.local/bin"
TARGET_BIN="${TARGET_DIR}/claude-watchdog"

mkdir -p "$TARGET_DIR"
ln -sf "${SCRIPT_DIR}/bin/claude-watchdog" "$TARGET_BIN"

echo "✓ Successfully installed claude-watchdog -> ${TARGET_BIN}"
if [[ ":$PATH:" != *":$TARGET_DIR:"* ]]; then
    echo "NOTE: Ensure ${TARGET_DIR} is in your PATH."
fi
"$TARGET_BIN" --version
