#!/usr/bin/env python3
"""TRELLIS.2 (local, trellis-mac on MPS) image -> 3D shape, with our own cutout.

python3 tools/characters/trellis2_shape.py out_dir image.png [image2.png ...] [--pipeline 1024_cascade] [--texture]

Lessons (2026-12-16):
- TRELLIS's own RMBG step returned an all-opaque mask on an opaque white image, so the model rebuilt the whole
  picture as a flat 0.65 x 1.0 x 0.047 card. Always pass an RGBA cutout: this script cuts with
  tools/characters/rembg_cut.py (Hunyuan venv) and hardens alpha at 0.5 so thin limbs are not half-transparent.
- --texture makes trellis-mac UV-unwrap the dense mesh with xatlas on CPU (hung >23 min holding the GPU lock),
  so shape-only is the default; colour comes later from flat-colour projection.
Holds the GPU lock per image. Writes out_dir/<stem>/{rgba.png, shape.glb, run.log, result.json}.
"""
import argparse
import fcntl
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT / "tools/local_ai"
TM = AI / "external/trellis-mac"
HY = AI / "external/hunyuan3d-mlx"
IMG_PY = AI / ".venvs/images/bin/python"

HARDEN = r'''
import sys
import numpy as np
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGBA"); a = np.array(im)
a[:, :, 3] = np.where(a[:, :, 3] >= 128, 255, 0).astype(np.uint8)
Image.fromarray(a).save(sys.argv[1]); print(round((a[:, :, 3] > 0).mean() * 100, 1))
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("images", nargs="+")
    ap.add_argument("--pipeline", default="1024_cascade", choices=["512", "1024", "1024_cascade"])
    ap.add_argument("--texture", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    for img in (Path(p).resolve() for p in a.images):  # subprocesses run with other cwds
        stem = img.parent.name if img.stem in ("apose", "front", "concept") else img.stem
        d = Path(a.out).resolve() / stem
        d.mkdir(parents=True, exist_ok=False)  # fresh folder per run: a zero exit must not pass an old shape.glb
        rgba = d / "rgba.png"
        res = {"input": str(img), "pipeline": a.pipeline, "seed": a.seed, "texture": a.texture}
        subprocess.run([str(HY / ".venv/bin/python"), str(ROOT / "tools/characters/rembg_cut.py"), str(img), str(rgba)],
                       cwd=HY, check=True, capture_output=True)
        res["opaque_pct"] = float(subprocess.run([str(IMG_PY), "-I", "-c", HARDEN, str(rgba)],
                                                 capture_output=True, text=True, check=True).stdout)
        argv = [str(TM / ".venv/bin/python"), "generate.py", str(rgba), "--output", str(d / "shape"),
                "--pipeline-type", a.pipeline, "--seed", str(a.seed)]
        argv += ["--texture-size", "2048"] if a.texture else ["--no-texture"]
        env = dict(os.environ, TRELLIS2_PIPELINE=str(AI / "models/trellis2_local"), HF_HUB_OFFLINE="1",
                   PYTORCH_ENABLE_MPS_FALLBACK="1")
        with open(AI / "runs/gpu.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            t0 = time.monotonic()
            with open(d / "run.log", "w") as log:
                r = subprocess.run(argv, cwd=TM, env=env, stdout=log, stderr=subprocess.STDOUT)
            res["seconds"] = round(time.monotonic() - t0, 1)
        res["ok"] = r.returncode == 0 and (d / "shape.glb").exists()
        (d / "result.json").write_text(json.dumps(res, indent=1))
        print(stem, res, flush=True)


if __name__ == "__main__":
    main()
