#!/bin/zsh
# Double-click to start Neon Studio (local image / 3D / motion generator). Close this window to stop it.
cd "$(dirname "$0")" && exec python3 tools/studio/studio.py
