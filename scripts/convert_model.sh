#!/usr/bin/env bash
# Converts the Bangla Whisper models to Core ML for WhisperKit. Needs macOS and Xcode.
#
#   ./scripts/convert_model.sh                 # both models
#   ./scripts/convert_model.sh mozilla-ai/whisper-large-v3-turbo-bn
#
# Output: $BANGLISH_MODELS_DIR/<org>_<model>/  (default ~/BanglishModels; pass that folder to banglish-cli)
# Needs: Python 3.11, ~15 GB free disk per model, 30-60 min per model.
set -euo pipefail

MODELS=("$@")
if [ ${#MODELS[@]} -eq 0 ]; then
  MODELS=("mozilla-ai/whisper-large-v3-turbo-bn" "shhossain/whisper-large-v3-turbo-bn")
fi
OUT="${BANGLISH_MODELS_DIR:-$HOME/BanglishModels}"
TOOLS="${BANGLISH_TOOLS:-$OUT/.whisperkittools}"

PY=$(command -v python3.11 || true)
if [ -z "$PY" ]; then
  echo "Python 3.11 not found. Install it with: brew install python@3.11" >&2
  exit 1
fi

mkdir -p "$OUT"
if [ ! -d "$TOOLS" ]; then
  git clone --depth 1 https://github.com/argmaxinc/whisperkittools.git "$TOOLS"
fi
if [ ! -d "$TOOLS/.venv" ]; then
  "$PY" -m venv "$TOOLS/.venv"
  "$TOOLS/.venv/bin/pip" install --upgrade pip
  "$TOOLS/.venv/bin/pip" install -e "$TOOLS"
fi

for M in "${MODELS[@]}"; do
  echo "=== Converting $M ==="
  "$TOOLS/.venv/bin/whisperkit-generate-model" \
    --model-version "$M" \
    --output-dir "$OUT"
done

echo
echo "Done. Model folders:"
find "$OUT" -maxdepth 2 -name "AudioEncoder.mlmodelc" -exec dirname {} \;
