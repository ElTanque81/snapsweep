#!/usr/bin/env bash
# Benchmark SnapSweep on one of your own folders. Runs locally, moves nothing,
# prints only counts and timings (no file names), so the output is safe to share.
#   bash scripts/bench_album.sh ~/Pictures/Screenshots
set -euo pipefail
cd "$(dirname "$0")/.."
DIR="${1:?usage: bash scripts/bench_album.sh <folder>}"
source .venv/bin/activate
pip install -q -r requirements.txt
source scripts/_with_server.sh
echo "== first scan (2 workers, fresh cache for this benchmark)"
export HOME_CACHE="$(mktemp -d)"
HOME="$HOME_CACHE" python -m snapsweep scan "$DIR" --quiet --workers 2 | tail -2
echo "== same folder again (everything from cache)"
HOME="$HOME_CACHE" python -m snapsweep scan "$DIR" --quiet --workers 2 | tail -2
rm -rf "$HOME_CACHE"
