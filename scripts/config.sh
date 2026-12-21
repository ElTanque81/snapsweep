# Shared settings (same values as the official qvac-visionpsy2 llama.cpp scripts).
MODEL="${MODEL:-850M}"
MODEL_NAME="VisionPsy2-${MODEL}"
QUANT="${QUANT:-q4_k_m-imat}"
MODEL_DIR="${MODEL_DIR:-models/${MODEL}}"
LM="$MODEL_DIR/${MODEL_NAME}-${QUANT}.gguf"
MMPROJ="$MODEL_DIR/mmproj-${MODEL_NAME}-q8.gguf"
PORT="${PORT:-8080}"
