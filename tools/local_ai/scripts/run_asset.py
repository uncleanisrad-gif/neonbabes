"""Script-only static-prop pipeline. All ML work runs in isolated subprocesses."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def validate_spec(spec):
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", spec.get("id", "")):
        raise ValueError("id must be a short lowercase identifier, not a path")
    if spec.get("route") not in {"procedural", "image3d"}:
        raise ValueError("route must be procedural or image3d")
    for key, low, high in [("size_m", .01, 100), ("triangle_budget", 100, 100000),
                           ("texture_limit", 64, 4096), ("max_seconds", 120, 600)]:
        value = spec.get(key)
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"{key} must be between {low} and {high}")
        if key != "size_m" and not isinstance(value, int):
            raise ValueError(f"{key} must be an integer")
    if not isinstance(spec.get("seed"), int) or isinstance(spec["seed"], bool) or spec["seed"] < 0:
        raise ValueError("seed must be a non-negative integer")
    if spec.get("fallback") not in {"crate", "rock"}:
        raise ValueError("fallback must be crate or rock")
    if spec["route"] == "procedural" and spec.get("primitive") not in {"crate", "rock"}:
        raise ValueError("unsupported procedural asset")
    if spec["route"] == "image3d":
        if spec.get("backend") not in {"hunyuan", "sf3d"}:
            raise ValueError("unsupported image3d backend")
        if not isinstance(spec.get("prompt"), str) or not spec["prompt"].strip():
            raise ValueError("image3d needs a prompt")


def resolve_path(value):
    path = Path(value).expanduser()
    return path.resolve() if path.is_absolute() else (ROOT / path).resolve()


def stop_process(proc):
    if os.name == "posix":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        proc.kill()
    proc.wait()


def run_stage(name, args, cwd, end, directory, stages, env=None):
    remaining = end - time.monotonic()
    if remaining <= 0:
        raise TimeoutError(f"Deadline exhausted before {name}")
    record = {"name": name, "argv": list(map(str, args)), "status": "running"}
    stages.append(record)
    started = time.monotonic()
    try:
        with (directory / f"{len(stages):02d}_{name}.log").open("w", encoding="utf-8") as log:
            proc = subprocess.Popen(list(map(str, args)), cwd=cwd, env=env,
                                    stdout=log, stderr=subprocess.STDOUT,
                                    start_new_session=os.name == "posix")
            try:
                code = proc.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                stop_process(proc)
                raise TimeoutError(f"{name} exceeded its deadline")
            record["returncode"] = code
            if code:
                raise RuntimeError(f"{name} exited {code}; inspect its log")
        record["status"] = "passed"
    except Exception as exc:
        record["status"] = "failed"
        record["error"] = str(exc)
        raise
    finally:
        record["seconds"] = round(time.monotonic() - started, 3)
        write_json(directory / "stages.json", stages)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("spec", type=Path)
    parser.add_argument("--allow-downloads", action="store_true", help="Warm-up only; may exceed production time budget")
    args = parser.parse_args(argv)
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    validate_spec(spec)
    config = json.loads((ROOT / "config.example.json").read_text())
    if (ROOT / "config.local.json").exists():
        config.update(json.loads((ROOT / "config.local.json").read_text()))
    directory = ROOT / "runs" / (spec["id"] + "_" + uuid.uuid4().hex[:10])
    directory.mkdir(parents=True)
    spec_path = directory / "spec.json"
    write_json(spec_path, spec)
    stages = []
    started = time.monotonic()
    deadline = started + spec["max_seconds"]
    # Keep time for Blender and Godot even if a neural stage stalls.
    neural_end = deadline - 90
    result = {"asset_id": spec["id"], "status": "running", "fallback_used": False,
              "warmup_downloads_allowed": args.allow_downloads,
              "art_quality": "not_evaluated", "directory": str(directory)}
    env = os.environ.copy()
    env["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
    env["HF_HUB_DISABLE_TELEMETRY"] = "1"
    if not args.allow_downloads:
        env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    else:
        env.pop("HF_HUB_OFFLINE", None)
        env.pop("TRANSFORMERS_OFFLINE", None)
    raw_mesh = None
    primitive = spec.get("primitive")
    exit_code = 1
    try:
        if spec["route"] == "image3d":
            try:
                reference = directory / "reference.png"
                run_stage("image", [resolve_path(config["image_executable"]), "--model", config["image_model"],
                          "--prompt", spec["prompt"], "--seed", spec["seed"], "--steps", "9",
                          "--width", "512", "--height", "512", "--output", reference],
                          ROOT, neural_end, directory, stages, env)
                if not reference.is_file():
                    raise RuntimeError("Image command produced no reference.png")
                if spec["backend"] == "hunyuan":
                    work = resolve_path(config["hunyuan_dir"])
                    python = resolve_path(config["hunyuan_python"])
                    shape = directory / "shape.glb"
                    raw_mesh = directory / "textured.glb"
                    run_stage("shape", [python, "main.py", "--seed", spec["seed"], "shape",
                              "--image", reference, "--shape-preset", "mini-turbo", "--output", shape],
                              work, neural_end, directory, stages, env)
                    run_stage("paint", [python, "main.py", "--seed", spec["seed"], "paint",
                              "--image", reference, "--mesh", shape, "--paint-preset", "2.0-turbo",
                              "--paint-diffusion-backend", "mlx", "--paint-texture-size", spec["texture_limit"],
                              "--output", raw_mesh], work, neural_end, directory, stages, env)
                else:
                    generated = directory / "sf3d"
                    run_stage("sf3d", [resolve_path(config["sf3d_python"]), "run.py", reference,
                              "--device", "mps", "--pretrained-model", config["sf3d_model"],
                              "--texture-resolution", spec["texture_limit"], "--output-dir", generated],
                              resolve_path(config["sf3d_dir"]), neural_end, directory, stages, env)
                    raw_mesh = generated / "0" / "mesh.glb"
                if not raw_mesh.is_file():
                    raise RuntimeError("Reconstruction produced no expected GLB")
            except Exception as exc:
                result.update(fallback_used=True, generation_error=str(exc))
                raw_mesh, primitive = None, spec["fallback"]

        blender_args = [resolve_path(config["blender"]), "--background", "--factory-startup",
                        "--python-exit-code", "1", "--python", ROOT / "scripts/blender_asset.py",
                        "--", "--spec", spec_path, "--output", directory]
        if raw_mesh:
            blender_args.extend(["--input", raw_mesh])
        else:
            blender_args.extend(["--primitive", primitive])
        run_stage("blender", blender_args, ROOT, deadline - (25 if config["require_godot"] else 0),
                  directory, stages, env)
        metrics = json.loads((directory / "metrics.json").read_text())
        if not metrics["passed"]:
            raise RuntimeError("Blender technical validation failed")
        if config["require_godot"]:
            run_stage("godot", [resolve_path(config["godot"]), "--headless", "--path", ROOT / "godot",
                      "--script", "validate.gd", "--", directory / "asset.glb", directory / "engine.json"],
                      ROOT, deadline, directory, stages, env)
            engine = json.loads((directory / "engine.json").read_text())
            if not engine["passed"]:
                raise RuntimeError("Engine validation failed")
        else:
            result["engine_validation"] = "skipped"
        result["status"] = "fallback" if result["fallback_used"] else "technical_pass"
        result["sha256"] = hashlib.sha256((directory / "asset.glb").read_bytes()).hexdigest()
        exit_code = 2 if result["fallback_used"] else 0
    except Exception as exc:
        result.update(status="failed", error=str(exc))
    finally:
        result["seconds"] = round(time.monotonic() - started, 3)
        result["within_deadline"] = result["seconds"] <= spec["max_seconds"]
        if not result["within_deadline"]:
            result["status"] = "failed"
            result["error"] = "End-to-end deadline exceeded"
            exit_code = 1
        result["stages"] = stages
        write_json(directory / "run.json", result)
        print(json.dumps(result, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
