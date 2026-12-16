#!/usr/bin/env python3
"""Prompt -> 2D concept -> 3D asset -> validated GLB, for many asset types, timed per stage.

python3 tools/assets/asset_suite.py tools/assets/suites/<suite>.json [--only id1,id2] [--concepts-only]

Suite: {"name", "image": {"engine": "zimage-base", "steps": 30, "guidance": 4.0, "quantize": 8,
         "negative_prompt": "...", "loras": [[path, scale]]},
        "shape": {"preset": "mini-turbo", "steps": 30, "octree": 256},
        "style": "<style sentence prepended to every prompt>",
        "assets": [{"id", "category": "character"|"prop"|"environment", "prompt", "seed",
                    "height": m | "longest": m, "tris": n, "colors": k, "fit": bool, "image": optional path}]}
Per asset (GPU stages hold tools/local_ai/runs/gpu.lock): concept (mflux) -> cut-out (u2net) -> shape
(Hunyuan3D, fp32 on MPS) -> [silhouette fit] -> cel texture + budget + real-world scale (flat_texture)
-> validate_asset (category standard) -> turntable. Output: reports/assets/suite_<name>_<uuid8>/ with
results.json (per-stage seconds, validation, sizes), sheet.png and one folder per asset. Characters are
not rigged here yet (rigging is a separate stage while SkinTokens/UniRig are being ported).
"""
import fcntl
import hashlib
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
ENGINES = {
    "turbo": (".venvs/images/bin/mflux-generate-z-image-turbo", "models/modelscope/Z-Image-Turbo", "z-image-turbo"),
    "zimage-base": (".venvs/images/bin/mflux-generate-z-image", "models/modelscope/Z-Image", "z-image"),
    "qwen-image": (".venvs/images/bin/mflux-generate-qwen", "models/modelscope/Qwen-Image-2512", "qwen-image"),
}
SIZES = {"character": (832, 1248), "prop": (1024, 1024), "environment": (1248, 832)}


class GPU:
    def __enter__(self):
        self.f = open(AI / "runs/gpu.lock", "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *a):
        self.f.close()


def run(argv, log, cwd=ROOT, env=None, timeout=7200):
    t0 = time.monotonic()
    with open(log, "w") as f:
        rc = subprocess.run(list(map(str, argv)), cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT,
                            timeout=timeout).returncode
    return rc, round(time.monotonic() - t0, 1)


def blender(script, *args, log):
    return run([BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
                ROOT / "tools/blender/run_script.py", "--", script, *args], log)


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    only = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
    concepts_only = "--concepts-only" in sys.argv  # concept images only (e.g. to feed an online 3D service)
    out = ROOT / f"reports/assets/suite_{spec['name']}{'_concepts' if concepts_only else ''}_{uuid.uuid4().hex[:8]}"
    out.mkdir(parents=True)
    img, shp = spec["image"], spec.get("shape", {})
    hy_env = dict(os.environ, HY3DGEN_MODELS=str(AI / "models/hy3dgen"), HF_HUB_OFFLINE="1",
                  PYTORCH_ENABLE_MPS_FALLBACK="1", OMP_NUM_THREADS=str(os.cpu_count()))
    img_env = {"HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "PATH": "/usr/bin:/bin:/opt/homebrew/bin"}
    results = []
    for a in spec["assets"]:
        if only and a["id"] not in only:
            continue
        d = out / a["id"]
        d.mkdir()
        r = {"id": a["id"], "category": a["category"], "seconds": {}, "ok": False}
        t_all = time.monotonic()
        # 1. concept
        concept = d / "concept.png"
        if a.get("image"):
            concept.write_bytes((ROOT / a["image"]).read_bytes())
        else:
            exe, model, base = ENGINES[img["engine"]]
            w, h = a.get("size", SIZES[a["category"]])
            prompt = f"{spec.get('style', '')} {a['prompt']}".strip()
            argv = [AI / exe, "--model", AI / model, "--base-model", base, "--prompt", prompt,
                    "--seed", a.get("seed", 101), "--width", w, "--height", h, "--steps", img["steps"],
                    "--output", concept]
            if img.get("quantize") not in (None, "none"):
                argv += ["--quantize", img["quantize"]]
            if img["engine"] != "turbo":
                argv += ["--guidance", img.get("guidance", 4.0)]
                if img.get("negative_prompt"):
                    argv += ["--negative-prompt", img["negative_prompt"]]
            for path, scale in img.get("loras", []):
                argv += ["--lora", AI / path, scale]
            r["prompt"] = prompt
            with GPU():
                rc, r["seconds"]["concept"] = run(argv, d / "concept.log", cwd=AI, env=img_env)
            if rc or not concept.exists():
                r["error"] = "concept failed"
                results.append(r)
                continue
        if concepts_only:
            r["ok"] = True
            results.append(r)
            (out / "results.json").write_text(json.dumps({"spec": spec, "results": results}, indent=1))
            print(f"[{a['id']}] concept {r['seconds'].get('concept')} s", flush=True)
            continue
        # 2. cut-out
        rgba = d / "concept_rgba.png"
        rc, r["seconds"]["cutout"] = run([HY / ".venv/bin/python", ROOT / "tools/characters/rembg_cut.py", concept, rgba],
                                         d / "cutout.log", cwd=HY, env=hy_env)
        if rc or not rgba.is_file():
            r["error"] = "cutout failed"
            results.append(r)
            (out / "results.json").write_text(json.dumps({"spec": spec, "results": results}, indent=1))
            continue
        # 3. shape, from the cutout (the adapter keeps a supplied alpha; it only strips RGB backgrounds)
        argv = [HY / ".venv/bin/python", "main.py", "--seed", a.get("seed", 101), "shape", "--image", rgba,
                "--shape-preset", shp.get("preset", "mini-turbo"), "--shape-steps", shp.get("steps", 30),
                "--shape-octree-resolution", shp.get("octree", 256), "--output", d / "shape.glb"]
        with GPU():
            rc, r["seconds"]["shape"] = run(argv, d / "shape.log", cwd=HY, env=hy_env)
        if rc or not (d / "shape.glb").exists():
            r["error"] = f"shape failed rc={rc}"
            results.append(r)
            continue
        shape = d / "shape.glb"
        # 4. proportions (characters)
        # Silhouette fit is OFF by default (2026-12-16): its output breaks flat_texture (black speckle) and
        # fragments the mesh so rigging fails (punk biker: proxy kept 276 vertices). Opt in with "fit": true.
        if a.get("fit", False):
            _, r["seconds"]["fit"] = blender(ROOT / "tools/characters/fit_silhouette.py", shape, rgba,
                                             d / "fitted.glb", d / "fit.json", log=d / "fit.log")
            if (d / "fitted.glb").exists():
                shape = d / "fitted.glb"
        # 5. cel texture, triangle budget, real-world size
        tris = a.get("tris", {"character": 20000, "prop": 6000, "environment": 12000}[a["category"]])
        args = [shape, rgba, d / "asset.glb", d / "flat.json", "--tris", tris, "--colors", a.get("colors", 6)]
        args += ["--face-texture"] if a["category"] == "character" else []
        args += ["--mirror-back"] if a.get("mirror_back", False) else []  # opt-in only (Astra review)
        args += ["--height", a["height"]] if "height" in a else ["--longest", a.get("longest", 1.0)]
        _, r["seconds"]["texture"] = blender(ROOT / "tools/blender/flat_texture.py", *args, log=d / "flat.log")
        if not (d / "asset.glb").exists():
            r["error"] = "texture failed"
            results.append(r)
            continue
        flat = json.loads((d / "flat.json").read_text())
        r.update(triangles=flat["triangles"], size_m=flat.get("size_m"), palette=len(flat["palette"]))
        # 6. validate (characters are not rigged yet: the rig error is expected and reported)
        blender(ROOT / "tools/assets/validate_asset.py", d / "asset.glb", a["category"], d / "validate.json",
                log=d / "validate.log")
        if (d / "validate.json").exists():
            v = json.loads((d / "validate.json").read_text())
            r["validation_errors"] = v.get("errors", [])
            r["valid"] = v.get("ok", False)
        # 7. review turntable
        blender(ROOT / "tools/blender/turntable.py", d / "asset.glb", d / "tt", 4, "texture", log=d / "tt.log")
        r["seconds"]["total"] = round(time.monotonic() - t_all, 1)
        r["sha256"] = hashlib.sha256((d / "asset.glb").read_bytes()).hexdigest()
        r["ok"] = r.get("valid", False)
        r["status"] = "technical_pass" if r["ok"] else "technical_failure"
        r["art_quality"] = "not_evaluated"
        results.append(r)
        (out / "results.json").write_text(json.dumps({"spec": spec, "results": results}, indent=1))
        print(f"[{a['id']}] {r['seconds']} valid={r.get('valid')} {r.get('validation_errors')}", flush=True)
    (out / "results.json").write_text(json.dumps({"spec": spec, "results": results}, indent=1))
    subprocess.run([AI / ".venvs/images/bin/python", "-I", ROOT / "tools/assets/suite_sheet.py", out], check=False)
    print("report:", out)
    return int(any(not r.get("ok") for r in results))


if __name__ == "__main__":
    sys.exit(main())
