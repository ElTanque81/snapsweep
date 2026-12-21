#!/usr/bin/env bash
# Runs the test set with VisionPsy2 and with the Tesseract baseline, then rebuilds RESULTS.md.
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
source scripts/_with_server.sh
python eval/run_eval.py --backend llamacpp $(command -v tesseract >/dev/null && echo --backend tesseract)
python -m snapsweep scan samples/images --html report.html >/dev/null
echo "Open RESULTS.md and report.html"
