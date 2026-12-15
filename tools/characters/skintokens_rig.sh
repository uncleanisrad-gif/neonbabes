#!/bin/zsh
# SkinTokens (VAST-AI, research) learned rigging on Apple Silicon (MPS), via our patched checkout.
# usage: skintokens_rig.sh in.glb out.glb   (holds the GPU lock; ~ first run loads 1.6 GB of checkpoints)
set -u
IN=${1:A} OUT=${2:A}
ST=${0:A:h}/../local_ai/external/skintokens
cd $ST
SKINTOKENS_DEVICE=${SKINTOKENS_DEVICE:-mps} PYTHONPATH=$ST/mac_shims:$ST PYTORCH_ENABLE_MPS_FALLBACK=1 HF_HUB_OFFLINE=1 \
  .venv/bin/python -c "
import fcntl, runpy, sys
l = open('$ST/../../runs/gpu.lock', 'w'); fcntl.flock(l, fcntl.LOCK_EX)
sys.argv = ['demo.py', '--input', '$IN', '--output', '$OUT', '--use_postprocess'] + (['--use_transfer'] if __import__('os').environ.get('ST_TRANSFER') == '1' else [])
runpy.run_path('demo.py', run_name='__main__')
"
