#!/bin/bash
# Run from this package. Installation stages are explicit and repeatable.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
  echo "This installer requires native Apple Silicon macOS." >&2
  exit 2
fi
mode="${1:-help}"
case "$mode" in
  base)
    command -v brew >/dev/null || { echo "Homebrew is required; see SETUP.md." >&2; exit 2; }
    brew list --formula uv >/dev/null 2>&1 || brew install uv
    echo "Install/select Blender 4.5 and Godot 4.6 from their official archives; see the project docs."
    echo "This stage deliberately does not upgrade the existing game engine or Blender."
    ;;
  images)
    command -v uv >/dev/null
    if [[ ! -x .venvs/images/bin/python ]]; then
      uv venv --python 3.13 .venvs/images
    fi
    uv pip install --python .venvs/images/bin/python 'mflux @ git+https://github.com/mflux-community/mflux.git@20e81079f9379eaced6d0d8b70b1be45078a0659'
    .venvs/images/bin/mflux-generate-z-image-turbo --help
    mkdir -p runs/setup
    uv pip freeze --python .venvs/images/bin/python > runs/setup/images.freeze.txt
    ;;
  hunyuan)
    command -v uv >/dev/null
    xcode-select -p >/dev/null
    mkdir -p external
    if [[ ! -d external/hunyuan3d-mlx ]]; then
      git clone https://github.com/shivampkumar/hunyuan3d-mlx.git external/hunyuan3d-mlx
      git -C external/hunyuan3d-mlx checkout --detach 27b277eced5770a0c859206728fbbbe9f6f330cb
    fi
    actual="$(git -C external/hunyuan3d-mlx rev-parse HEAD)"
    [[ "$actual" == 27b277eced5770a0c859206728fbbbe9f6f330cb ]] || {
      echo "Existing Hunyuan checkout differs; preserve it and review SETUP.md." >&2; exit 2;
    }
    (cd external/hunyuan3d-mlx && uv sync --frozen && uv run --no-sync python main.py full --help)
    ;;
  *)
    echo "Usage: bash scripts/setup_mac.sh {base|images|hunyuan}"
    exit 2
    ;;
esac
