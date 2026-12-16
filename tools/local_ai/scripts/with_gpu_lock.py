"""Run one command while holding tools/local_ai/runs/gpu.lock (serial GPU work across all tools).

python3 tools/local_ai/scripts/with_gpu_lock.py -- <command> [args...]
Prints how long it waited for the lock (queue time) separately from the run time.
"""
import fcntl
import subprocess
import sys
import time
from pathlib import Path

cmd = sys.argv[sys.argv.index("--") + 1:]
lock = Path(__file__).resolve().parents[1] / "runs/gpu.lock"
lock.parent.mkdir(exist_ok=True)
t0 = time.monotonic()
with open(lock, "w") as f:
    fcntl.flock(f, fcntl.LOCK_EX)
    t1 = time.monotonic()
    code = subprocess.run(cmd).returncode
print(f"gpu_lock queue={t1 - t0:.1f}s run={time.monotonic() - t1:.1f}s exit={code}", file=sys.stderr)
sys.exit(code)
