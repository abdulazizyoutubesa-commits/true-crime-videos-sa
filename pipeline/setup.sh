#!/usr/bin/env bash
# One-time setup for a fresh session. Safe to re-run.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CACHE="$HOME/.cache/cfu"
mkdir -p "$CACHE" "$HOME/.fonts"

pip install --break-system-packages -q kokoro-onnx soundfile cairocffi numpy 2>&1 | grep -v -i warning || true

if [ ! -s "$CACHE/kokoro.onnx" ]; then
  curl -sL -m 300 -o "$CACHE/kokoro.onnx" \
    https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx
fi
if [ ! -s "$CACHE/voices.bin" ]; then
  curl -sL -m 300 -o "$CACHE/voices.bin" \
    https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
fi

cp "$HERE"/assets/fonts/*.ttf "$HOME/.fonts/"
fc-cache -f >/dev/null
FL="$(fc-list)"
grep -qi "Bebas Neue" <<<"$FL" && grep -qi "Special Elite" <<<"$FL" && echo "setup ok"
