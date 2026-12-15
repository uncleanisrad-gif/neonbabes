#!/usr/bin/env python3
"""Run heroine shape experiments serially and build a comparison sheet.

python3 tools/characters/shape_experiments.py experiments.json

experiments.json: {"name": "...", "concept_rgba": "path.png", "runs": [
    {"id": "mini_turbo_s101", "preset": "mini-turbo", "steps": 30, "octree": 256, "seed": 101,
     "images": ["front.png"]  # optional; 3 images (front, left, back) with an "mv" preset
     "fit_silhouette": false}, ...]}
Each run: Hunyuan shape (GPU lock held) -> score_shape.py -> flat_texture.py -> 4-view turntable.
Output: reports/characters/shape_exp_<name>_<uuid8>/ with per-run folders, results.json and sheet.png
(clay row + flat row per run, labelled with IoU and timing). Failures stay in the sheet as failures.
"""
import fcntl
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT / "tools/local_ai"
HY = AI / "external/hunyuan3d-mlx"
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
IMG_PY = AI / ".venvs/images/bin/python"


def blender(script, *args, log):
    cmd = [BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
           str(ROOT / "tools/blender/run_script.py"), "--", str(script), *map(str, args)]
    with open(log, "w") as f:
        return subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    out = ROOT / f"reports/characters/shape_exp_{spec['name']}_{uuid.uuid4().hex[:8]}"
    out.mkdir(parents=True)
    concept = Path(spec["concept_rgba"]).resolve()
    env = dict(os.environ, HY3DGEN_MODELS=str(AI / "models/hy3dgen"), HF_HUB_OFFLINE="1",
               PYTORCH_ENABLE_MPS_FALLBACK="1", OMP_NUM_THREADS=str(os.cpu_count()))
    results = []
    for r in spec["runs"]:
        d = out / r["id"]
        d.mkdir()
        res = {**r, "ok": False}
        images = [Path(p).resolve() for p in r.get("images", [spec["concept_image"]])]
        argv = [str(HY / ".venv/bin/python"), "main.py", "--seed", str(r.get("seed", 101)), "shape",
                *[a for p in images for a in ("--image", str(p))], "--shape-preset", r["preset"],
                "--shape-steps", str(r.get("steps", 30)), "--shape-octree-resolution", str(r.get("octree", 256)),
                "--output", str(d / "shape.glb")]
        if len(images) == 3:
            argv.insert(argv.index("shape") + 1, "mv")
        lock = open(AI / "runs/gpu.lock", "w")
        t_wait = time.monotonic()
        fcntl.flock(lock, fcntl.LOCK_EX)
        res["gpu_wait_s"] = round(time.monotonic() - t_wait, 1)
        t0 = time.monotonic()
        with open(d / "shape.log", "w") as f:
            rc = subprocess.run(argv, cwd=HY, env=env, stdout=f, stderr=subprocess.STDOUT).returncode
        res["shape_s"] = round(time.monotonic() - t0, 1)
        lock.close()
        print(f"[{r['id']}] shape rc={rc} {res['shape_s']} s", flush=True)
        if rc or not (d / "shape.glb").exists():
            res["error"] = f"shape failed rc={rc}"
            results.append(res)
            continue
        shape = d / "shape.glb"
        if r.get("fit_silhouette"):
            blender(ROOT / "tools/characters/fit_silhouette.py", shape, concept, d / "fitted.glb", d / "fit.json",
                    log=d / "fit.log")
            if (d / "fitted.glb").exists():
                shape = d / "fitted.glb"
        blender(ROOT / "tools/characters/score_shape.py", shape, concept, d / "score.json", log=d / "score.log")
        if (d / "score.json").exists():
            sc = json.loads((d / "score.json").read_text())
            res.update(iou=sc["iou"], widths=sc["widths"], mesh_size_m=sc["mesh_size_m"])
        blender(ROOT / "tools/blender/flat_texture.py", shape, concept, d / "flat.glb", d / "flat.json",
                "--tris", r.get("tris", 50000), "--colors", r.get("colors", 6), "--face-texture", log=d / "flat.log")
        for kind, glb, mode in (("clay", shape, "clay"), ("flat", d / "flat.glb", "texture")):
            if glb.exists():
                blender(ROOT / "tools/blender/turntable.py", glb, d / f"tt_{kind}", 4, mode, log=d / f"tt_{kind}.log")
        res["ok"] = (d / "flat.glb").exists()
        results.append(res)
        (out / "results.json").write_text(json.dumps(results, indent=1))
    (out / "results.json").write_text(json.dumps(results, indent=1))
    subprocess.run([str(IMG_PY), "-I", str(ROOT / "tools/characters/exp_sheet.py"), str(out)], check=False)
    print("report:", out)


if __name__ == "__main__":
    main()
