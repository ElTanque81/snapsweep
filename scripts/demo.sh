#!/usr/bin/env bash
# Starts VisionPsy2 and the SnapSweep app, then opens it in the browser.
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
source scripts/_with_server.sh
( sleep 1; open "http://127.0.0.1:8765" 2>/dev/null || xdg-open "http://127.0.0.1:8765" 2>/dev/null || true ) &
python -m snapsweep ui --path "${1:-samples/images}"
