"""Make an original, rigged, animated heroine from a text design, entirely by script, on the Mac.

    python3 tools/characters/make_heroine.py mei            # one heroine
    python3 tools/characters/make_heroine.py all            # all three
    python3 tools/characters/make_heroine.py mei --from-mesh some.glb   # skip the AI stages (testing)
    python3 tools/characters/make_heroine.py mei --dry-run  # print the commands only

Stages per attempt (local only, no screenshots or UI driving):
  1. concept image   MFLUX Z-Image-Turbo  (tools/local_ai/.venvs/images)
  2. 3D shape        Hunyuan3D Mac port   (tools/local_ai/external/hunyuan3d-mlx)
  3. texture         Hunyuan3D paint
  4. rig             Blender: tools/blender/autorig_humanoid.py (skeleton + skin weights)
  5. animate         Blender: tools/blender/animate_humanoid.py (idle/run/jump/fall/spin)
  6. validate        Blender: tools/assets/validate_asset.py (character standard)
  7. engine check    Godot:   tests/asset_check.gd
A failed rig (e.g. arms touching the body) retries with the next seed, up to `attempts`,
inside one total deadline. Output goes to reports/characters/run_<id>/<heroine>/.
Nothing in assets/ is changed unless you pass --promote with --approved-sha256 of the exact heroine.glb
the owner approved, AND every stage and the validator passed.
A technical pass is not art approval: look at it in game before keeping it.

Environment: BLENDER, GODOT (app paths; Mac defaults), BPY_PYTHON (optional bpy interpreter).
"""
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT / "tools/local_ai"
MAC = sys.platform == "darwin"

# Reuse the toolkit's process runner: own process group, log file, hard deadline.
_spec = importlib.util.spec_from_file_location("run_asset", AI / "scripts/run_asset.py")
run_asset = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_asset)


GPU_STAGES = {"image", "shape", "paint"}


class gpu_lock:
    def __enter__(self):
        (AI / "runs").mkdir(exist_ok=True)
        self.f = open(AI / "runs/gpu.lock", "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *a):
        self.f.close()


def blender_cmd(script, *args):
    if os.environ.get("BPY_PYTHON"):
        return [os.environ["BPY_PYTHON"], str(script), *map(str, args)]
    app = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender" if MAC else "blender")
    return [app, "--background", "--factory-startup", "--python-exit-code", "1",
            "--python", str(ROOT / "tools/blender/run_script.py"), "--", str(script), *map(str, args)]


def godot_bin():
    return os.environ.get("GODOT", "/Applications/Godot.app/Contents/MacOS/Godot" if MAC else "godot")


def ai_config():
    config = json.loads((AI / "config.example.json").read_text())
    local = AI / "config.local.json"
    if local.exists():
        config.update(json.loads(local.read_text()))
    return config


def plan(h, d, seed, work, from_mesh, from_image=None):
    """The commands for one attempt, as (name, argv, cwd) triples."""
    cfg = ai_config()
    image, shape, textured = work / "concept.png", work / "shape.glb", work / "textured.glb"
    rigged, animated = work / "rigged.glb", work / "heroine.glb"
    steps = []
    if from_image:  # an approved concept image replaces the image stage
        image = Path(from_image).resolve()
    if not from_mesh:
        hy_py = AI / cfg["hunyuan_python"]
        hy_dir = AI / cfg["hunyuan_dir"]
        steps += [] if from_image else [
            ("image", [AI / cfg["image_executable"], "--model", cfg["image_model"],
                       "--prompt", f'{d["common_prompt"]} {h["prompt"]}', "--seed", seed, "--steps", "9",
                       "--width", d["image_width"], "--height", d["image_height"], "--output", image,
                       *cfg.get("image_extra_args", [])], AI)]
        steps += [
            ("shape", [hy_py, "main.py", "--seed", seed, "shape", "--image", image,
                       "--shape-preset", d["shape_preset"], "--output", shape], hy_dir),
            ("paint", [hy_py, "main.py", "--seed", seed, "paint", "--image", image, "--mesh", shape,
                       "--paint-preset", d["paint_preset"], "--paint-diffusion-backend", "mlx",
                       "--paint-texture-size", d["texture_size"], "--output", textured], hy_dir),
        ]
    source = Path(from_mesh).resolve() if from_mesh else textured
    steps += [
        ("rig", blender_cmd(ROOT / "tools/blender/autorig_humanoid.py", source, rigged, work / "rig.json",
                            d["height_m"], d["triangle_budget"]), ROOT),
        ("animate", blender_cmd(ROOT / "tools/blender/animate_humanoid.py", rigged, animated), ROOT),
        ("validate", blender_cmd(ROOT / "tools/assets/validate_asset.py", animated, "character",
                                 work / "validate.json"), ROOT),
        ("engine", [godot_bin(), "--headless", "--path", ROOT, "-s", "tests/asset_check.gd", "--",
                    work / "engine.json", animated, "character"], ROOT),
    ]
    return steps


def make(h, d, run_dir, args):
    out = run_dir / h["id"]
    out.mkdir(parents=True)
    started = time.monotonic()
    # Owner decision 2026-12-15: no total cap (max_seconds null). The stall guard bounds each stage on its own
    # (Astra review: it used to be one 2-hour total that could kill a heroine that was still progressing).
    guard = d.get("stall_guard_seconds", 7200)
    deadline = started + d["max_seconds"] if d["max_seconds"] else None
    env = os.environ.copy()
    env.update(PYTORCH_ENABLE_MPS_FALLBACK="1", HF_HUB_DISABLE_TELEMETRY="1")
    # Owner: use the whole machine. Let CPU-side libraries (torch, numpy/Accelerate, OpenMP) take all cores.
    cores = str(os.cpu_count() or 8)
    for var in ("OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        env.setdefault(var, cores)
    models = ai_config().get("hy3dgen_models")  # local Hunyuan weights, e.g. fetched from ModelScope
    if models:
        env["HY3DGEN_MODELS"] = str((AI / models).resolve())
    if not args.allow_downloads:
        env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    result = {"id": h["id"], "status": "failed", "attempts": [], "art_quality": "not_evaluated"}
    attempts = 1 if args.from_mesh else d["attempts"]  # with --from-image, retries vary the 3D seed only
    for n in range(attempts):
        seed = h["seed"] + n
        work = out / f"attempt_{n + 1}_seed_{seed}"
        work.mkdir()
        stages, record = [], {"seed": seed, "dir": str(work)}
        result["attempts"].append(record)
        try:
            for name, argv, cwd in plan(h, d, seed, work, args.from_mesh, args.from_image):
                if args.dry_run:
                    print(f"[{h['id']} {name}] (cd {cwd}) " + " ".join(map(str, argv)))
                    continue
                end = time.monotonic() + guard if deadline is None else deadline
                if name in GPU_STAGES:  # serial GPU work: share tools/local_ai/runs/gpu.lock with other tools
                    with gpu_lock():
                        run_asset.run_stage(name, argv, cwd, end, work, stages, env)
                else:
                    run_asset.run_stage(name, argv, cwd, end, work, stages, env)
            if args.dry_run:
                return 0
            record["rig"] = json.loads((work / "rig.json").read_text())
            validation = json.loads((work / "validate.json").read_text())
            engine = json.loads((work / "engine.json").read_text())
            record.update(validation=validation, engine=engine)
            # Rig, animation and engine load are hard requirements. Validator errors are
            # reported; mesh-quality findings don't block a first look in game.
            if not engine.get("ok"):
                raise RuntimeError(f"engine check failed: {engine.get('errors')}")
            result.update(status="technical_pass" if validation.get("ok") else "preview_only_mesh_findings",
                          asset=str(work / "heroine.glb"),
                          sha256=hashlib.sha256((work / "heroine.glb").read_bytes()).hexdigest())
            break
        except Exception as exc:  # next seed, if time remains
            record["error"] = str(exc)
            rig_report = work / "rig.json"
            if rig_report.exists():
                record["rig"] = json.loads(rig_report.read_text())
        finally:
            record["stages"] = stages
        if deadline is not None and time.monotonic() > deadline:
            break
    result["seconds"] = round(time.monotonic() - started, 1)
    if d.get("target_seconds"):  # reported against the old 10-minute goal, not enforced
        result["target_seconds"] = d["target_seconds"]
        result["within_target"] = result["seconds"] <= d["target_seconds"]
    if args.promote and (result["status"] != "technical_pass" or args.approved_sha256 != result.get("sha256")):
        result["promote_refused"] = "needs technical_pass and --approved-sha256 equal to the approved file's hash"
    elif args.promote:
        dest = ROOT / "assets/characters" / f"{h['id']}.glb"
        shutil.copy2(result["asset"], dest)
        result["promoted_to"] = str(dest)
    (out / "result.json").write_text(json.dumps(result, indent=2, default=str))
    print(json.dumps({k: v for k, v in result.items() if k != "attempts"}, default=str))
    return 0 if result["status"] != "failed" else 1


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("heroine", help="mei, aiko, rin or all")
    p.add_argument("--from-mesh", help="use this static GLB instead of the AI stages")
    p.add_argument("--from-image", help="use this approved concept image instead of the image stage")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--promote", action="store_true", help="copy a passing, owner-approved result into assets/characters/")
    p.add_argument("--approved-sha256", default="", help="sha256 of the heroine.glb the owner approved")
    p.add_argument("--allow-downloads", action="store_true", help="first run only: let models download")
    args = p.parse_args()
    data = json.loads((Path(__file__).parent / "heroines.json").read_text())
    d = {**data["defaults"], "common_prompt": data["common_prompt"]}
    if args.allow_downloads:
        d["max_seconds"] = d["max_seconds"] or 7200  # first-time downloads are setup time
    chosen = [h for h in data["heroines"] if args.heroine in ("all", h["id"])]
    if not chosen:
        p.error(f"unknown heroine {args.heroine!r}")
    run_dir = ROOT / "reports/characters" / f"run_{uuid.uuid4().hex[:10]}"
    run_dir.mkdir(parents=True)
    (run_dir / ".gdignore").write_text("")
    codes = [make(h, d, run_dir, args) for h in chosen]
    print("reports:", run_dir)
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
