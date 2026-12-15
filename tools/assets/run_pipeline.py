#!/usr/bin/env python3
"""Local-only jobs: generate/copy -> Blender validation -> headless Godot.
BLENDER: application binary. BPY_PYTHON: optional legacy bpy interpreter.
GODOT: Godot 4.6 binary. No downloads or UI automation; one deadline per job.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
GENERATORS = {"vending_machine", "facade_module"}
CATEGORIES = {"prop", "environment", "character"}


def within_root(value):
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("Asset/source path must stay inside the project")
    return path


def validate_request(req):
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", req.get("name", "")):
        raise ValueError("Invalid asset name")
    if req.get("category") not in CATEGORIES:
        raise ValueError("Unknown category")
    seconds = req.get("max_seconds", 600)
    if type(seconds) is not int or not 30 <= seconds <= 600:
        raise ValueError("max_seconds must be an integer from 30 to 600")
    for source in [req.get("source", ""), req.get("fallback")]:
        if source is None:
            continue
        kind, sep, arg = source.partition(":")
        if not sep or kind not in {"procedural", "local"}:
            raise ValueError("Use procedural:<generator> or local:<project-relative.glb>; pre-cache external assets separately")
        if kind == "procedural" and arg not in GENERATORS:
            raise ValueError("Generator is not in the supported static-prop set")
        if kind == "local" and within_root(arg).suffix.lower() != ".glb":
            raise ValueError("Local source must be a GLB")


def blender_command(script, *args):
    if os.environ.get("BPY_PYTHON"):
        return [os.environ["BPY_PYTHON"], str(script), *map(str, args)]
    default = "/Applications/Blender.app/Contents/MacOS/Blender" if sys.platform == "darwin" else "blender"
    return [os.environ.get("BLENDER", default), "--background", "--factory-startup", "--python-exit-code", "1",
            "--python", str(ROOT / "tools/blender/run_script.py"), "--", str(script), *map(str, args)]


def run(cmd, deadline, log):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("End-to-end deadline exhausted")
    with log.open("w", encoding="utf-8") as output:
        p = subprocess.Popen(list(map(str, cmd)), cwd=ROOT, stdout=output, stderr=subprocess.STDOUT,
                             start_new_session=os.name == "posix")
        try:
            code = p.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            if os.name == "posix":
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
                if p.poll() is None:
                    p.kill()
            p.wait()
            raise TimeoutError("Stage exceeded the remaining end-to-end deadline")
    if code:
        raise RuntimeError(f"Command exited {code}; see {log.name}")


def produce(req, source, parent, deadline, attempts):
    kind, arg = source.split(":", 1)
    for seed in range(2 if kind == "procedural" else 1):
        candidate = parent / f"attempt_{len(attempts) + 1}"
        candidate.mkdir()
        out = candidate / "asset.glb"
        entry = {"source": source, "seed": seed, "ok": False}
        attempts.append(entry)
        started = time.monotonic()
        try:
            if deadline - started <= 0:
                raise TimeoutError("Generation budget exhausted")
            if kind == "procedural":
                run(blender_command(ROOT / "tools/blender/generators" / f"{arg}.py", out, seed),
                    deadline, candidate / "generation.log")
            else:
                src = within_root(arg)
                shutil.copy2(src, out)
                entry["source_sha256"] = hashlib.sha256(src.read_bytes()).hexdigest()
            entry["generate_s"] = round(time.monotonic() - started, 3)
            if not out.is_file():
                raise RuntimeError("Generation produced no GLB")
            validation = candidate / "validate.json"
            run(blender_command(ROOT / "tools/assets/validate_asset.py", out, req["category"], validation),
                deadline, candidate / "validation.log")
            result = json.loads(validation.read_text())
            if not result.get("ok"):
                raise RuntimeError("Blender rejected asset")
            entry.update(ok=True, validation=result)
            return out
        except Exception as exc:
            entry["error"] = str(exc)
            # Keep the rejection reasons even when the validator exits nonzero.
            validation = candidate / "validate.json"
            if validation.is_file():
                try:
                    entry["validation"] = json.loads(validation.read_text())
                except (ValueError, OSError):
                    pass
        finally:
            entry["total_s"] = round(time.monotonic() - started, 3)
        if deadline <= time.monotonic():
            break
    return None


def process_job(req, session):
    parent = session / req["name"]
    parent.mkdir()
    started = time.monotonic()
    deadline = started + req.get("max_seconds", 600)
    entry = {"name": req["name"], "category": req["category"], "ok": False,
             "status": "failed", "fallback_used": False, "art_quality": "not_evaluated", "attempts": []}
    (parent / "request.json").write_text(json.dumps(req, indent=2))
    try:
        # Reserve a bounded fraction even for short jobs.
        reserve = min(60 if req.get("fallback") else 30, req.get("max_seconds", 600) / 3)
        out = produce(req, req["source"], parent, deadline - reserve, entry["attempts"])
        entry["source_used"] = req["source"]
        if out is None and req.get("fallback"):
            entry.update(fallback_used=True, source_used=req["fallback"])
            out = produce(req, req["fallback"], parent, deadline - min(20, reserve / 2), entry["attempts"])
        if out is None:
            raise RuntimeError("No candidate passed Blender validation")
        engine_path = parent / "engine.json"
        godot = os.environ.get("GODOT", "/Applications/Godot.app/Contents/MacOS/Godot" if sys.platform == "darwin" else "godot")
        run([godot, "--headless", "--path", ROOT, "-s", "res://tests/asset_check.gd", "--",
             engine_path, out, req["category"]], deadline, parent / "engine.log")
        entry["engine"] = json.loads(engine_path.read_text())
        if not entry["engine"].get("ok"):
            raise RuntimeError("Engine rejected asset")
        entry.update(ok=True, status="fallback" if entry["fallback_used"] else "technical_pass",
                     output=str(out), sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    except Exception as exc:
        entry["error"] = str(exc)
    entry["total_s"] = round(time.monotonic() - started, 3)
    entry["within_deadline"] = entry["total_s"] <= req.get("max_seconds", 600)
    if not entry["within_deadline"]:
        entry.update(ok=False, status="failed", error="End-to-end deadline exceeded")
    (parent / "result.json").write_text(json.dumps(entry, indent=2))
    return entry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("requests", type=Path)
    parser.add_argument("report_dir", type=Path)
    args = parser.parse_args(argv)
    requests = json.loads(args.requests.read_text())
    if not isinstance(requests, list) or not requests:
        raise ValueError("Expected a nonempty array of jobs")
    for req in requests:
        validate_request(req)
    if len({r["name"] for r in requests}) != len(requests):
        raise ValueError("Duplicate job names")
    session = args.report_dir.resolve() / ("run_" + uuid.uuid4().hex[:12])
    session.mkdir(parents=True)
    (session / ".gdignore").touch()
    results = []
    for req in requests:
        results.append(process_job(req, session))
        (session / "pipeline_report.json").write_text(json.dumps(results, indent=2))
        print(json.dumps({k: results[-1][k] for k in ("name", "status", "total_s")}), flush=True)
    print(f"Report: {session / 'pipeline_report.json'}")
    if any(not r["ok"] for r in results):
        return 1
    return 2 if any(r["fallback_used"] for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
