#!/usr/bin/env bash
# One-time setup on macOS (Apple Silicon or Intel). Linux works the same with your package manager.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/config.sh

echo "==> Python environment"
python3 -m venv .venv
source .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt

echo "==> llama.cpp (llama-server with Metal) and Tesseract for the OCR baseline"
if command -v brew >/dev/null; then
  brew list llama.cpp >/dev/null 2>&1 || brew install llama.cpp
  brew upgrade llama.cpp 2>/dev/null || true
  brew list tesseract >/dev/null 2>&1 || brew install tesseract
else
  echo "Homebrew not found: install llama.cpp (build b11938 or newer) and tesseract yourself." >&2
fi
llama-server --version 2>&1 | head -2 || true

echo "==> VisionPsy2-${MODEL} GGUF (${QUANT}) + vision projector -> $MODEL_DIR"
hf download "qvac/${MODEL_NAME}-GGUF" "$(basename "$LM")" "$(basename "$MMPROJ")" --local-dir "$MODEL_DIR"
ls -lh "$MODEL_DIR"/*.gguf

echo "==> Test images"
python samples/make_samples.py
echo
echo "Done. Next:  bash scripts/run_eval_mac.sh   (results)   or   bash scripts/demo.sh   (app)"
