#!/usr/bin/env bash
# One-time setup: a private venv with Playwright + Chromium inside the skill folder.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$(command -v python3 || true)"
[ -n "$PY" ] || { echo "visual-proof: python3 not found. Install Python 3.9+." >&2; exit 1; }
"$PY" -m venv "$DIR/.venv"
"$DIR/.venv/bin/python" -m pip install -q --upgrade pip
"$DIR/.venv/bin/python" -m pip install -q playwright
"$DIR/.venv/bin/python" -m playwright install chromium
command -v ffmpeg >/dev/null || echo "visual-proof: ffmpeg missing (needed for recordings). macOS: brew install ffmpeg | Linux: sudo apt install ffmpeg" >&2
echo "visual-proof: ready"
