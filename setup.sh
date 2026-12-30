#!/usr/bin/env bash
# One-time setup: Python env, prebuilt llama.cpp b11938 (CPU), VisionPsy2-850M GGUF weights.
set -euo pipefail
cd "$(dirname "$0")"
LLAMA_TAG=b11938
mkdir -p tools models

if [ ! -x "tools/llama-$LLAMA_TAG/llama-server" ]; then
  echo "Downloading llama.cpp $LLAMA_TAG prebuilt CPU binaries..."
  case "$(uname -s)-$(uname -m)" in
    Linux-x86_64)  ASSET="llama-$LLAMA_TAG-bin-ubuntu-x64.tar.gz" ;;
    Linux-aarch64) ASSET="llama-$LLAMA_TAG-bin-ubuntu-arm64.tar.gz" ;;
    Darwin-arm64)  ASSET="llama-$LLAMA_TAG-bin-macos-arm64.tar.gz" ;;
    *) echo "No prebuilt binary chosen for $(uname -s)-$(uname -m); build llama.cpp $LLAMA_TAG and set LLAMA_SERVER." ; exit 1 ;;
  esac
  curl -fL -o tools/llama.tgz "https://github.com/ggml-org/llama.cpp/releases/download/$LLAMA_TAG/$ASSET"
  tar xzf tools/llama.tgz -C tools
  rm tools/llama.tgz
fi

for f in VisionPsy2-850M-q8_0.gguf mmproj-VisionPsy2-850M-q8.gguf; do
  if [ ! -f "models/$f" ]; then
    echo "Downloading $f ..."
    curl -fL -o "models/$f" "https://huggingface.co/qvac/VisionPsy2-850M-GGUF/resolve/main/$f"
  fi
done

if [ ! -x .venv/bin/python ]; then
  if command -v uv >/dev/null; then uv venv -q .venv; else python3 -m venv .venv; fi
fi
if command -v uv >/dev/null; then uv pip install -q --python .venv/bin/python -r requirements.txt; else .venv/bin/pip install -q -r requirements.txt; fi
echo "Setup done. Try: ./run.sh eval/images/r01_clean.png"
