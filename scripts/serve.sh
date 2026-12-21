#!/usr/bin/env bash
# Start VisionPsy2 behind llama-server on 127.0.0.1 only (non-thinking mode, greedy from the client).
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/config.sh
[[ -f "$LM" && -f "$MMPROJ" ]] || { echo "Model files missing - run scripts/setup_mac.sh" >&2; exit 1; }
exec llama-server -m "$LM" --mmproj "$MMPROJ" --alias "$MODEL_NAME" \
  -c 16384 -ngl 99 --image-min-tokens 64 --image-max-tokens 16384 \
  --jinja --chat-template-kwargs '{"enable_thinking":false}' \
  --host 127.0.0.1 --port "$PORT"
