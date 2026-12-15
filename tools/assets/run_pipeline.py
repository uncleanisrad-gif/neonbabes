#!/usr/bin/env python3
"""Unattended asset pipeline with timing: request -> generate -> validate
(retry up to 3 times, then fallback) -> Godot import -> engine check.

python3 tools/assets/run_pipeline.py tools/assets/requests.json <report_dir>

Environment variables: BPY_PYTHON (Python with the bpy package), GODOT (Godot 4.6
binary). Writes <report_dir>/pipeline_report.json and per-asset thumbnails.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BPY = os.environ.get("BPY_PYTHON", "python3")
GODOT = os.environ.get("GODOT", "godot")
MAX_ATTEMPTS = 3
GEN_DIR = ROOT / "assets" / "generated"


UA = {"User-Agent": "asset-pipeline/1.0"}


def fetch(url, dest=None):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    if dest is None:
        return data
    Path(dest).write_bytes(data)


def run(cmd, timeout=600):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout[-4000:] + p.stderr[-4000:]


def source_procedural(gen, out, seed):
    return run([BPY, str(ROOT / "tools/blender/generators" / f"{gen}.py"), str(out), str(seed)])


def source_vrm(spec, out, seed):
    script, base = spec.split("@", 1)
    return run([BPY, str(ROOT / "tools/blender" / f"{script}.py"), str(ROOT / base if not base.startswith("/") else base), str(out)])


def source_polyhaven(asset_id, out, seed):
    files = json.loads(fetch(f"https://api.polyhaven.com/files/{asset_id}"))
    g = files["gltf"]["1k"]["gltf"]
    tmp = Path(tempfile.mkdtemp())
    gltf_path = tmp / Path(g["url"]).name
    fetch(g["url"], gltf_path)
    for rel, info in g.get("include", {}).items():
        dest = tmp / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        fetch(info["url"], dest)
    budget = {"prop": 3000, "environment": 8000, "character": 30000}[CURRENT["category"]]
    return run([BPY, str(ROOT / "tools/blender/normalize_library_asset.py"), str(gltf_path), str(out), str(budget)])


SOURCES = {"procedural": source_procedural, "vrm": source_vrm, "polyhaven": source_polyhaven}


CURRENT = {}


def produce(req, source, out):
    CURRENT["category"] = req["category"]
    kind, arg = source.split(":", 1)
    attempts = []
    for attempt in range(MAX_ATTEMPTS):
        t0 = time.time()
        try:
            code, log = SOURCES[kind](arg, out, attempt)
        except Exception as e:  # network or download failure counts as a failed attempt
            code, log = 1, repr(e)
        t_gen = time.time() - t0
        if code != 0 or not out.exists():
            attempts.append({"source": source, "seed": attempt, "generate_s": round(t_gen, 2), "ok": False, "error": log[-500:]})
            continue
        t0 = time.time()
        vjson = out.with_suffix(".validate.json")
        run([BPY, str(ROOT / "tools/assets/validate_asset.py"), str(out), req["category"], str(vjson)])
        t_val = time.time() - t0
        v = json.loads(vjson.read_text()) if vjson.exists() else {"ok": False, "errors": ["validator crashed"]}
        attempts.append({"source": source, "seed": attempt, "generate_s": round(t_gen, 2), "validate_s": round(t_val, 2),
                         "ok": v["ok"], "errors": v.get("errors", []), "warnings": v.get("warnings", []),
                         "triangles": v.get("triangles"), "dimensions_m": v.get("dimensions_m")})
        if v["ok"]:
            return True, attempts
        if kind in ("polyhaven", "vrm"):  # deterministic sources: retrying will not help
            break
    return False, attempts


def main():
    requests = json.loads(Path(sys.argv[1]).read_text())
    report_dir = Path(sys.argv[2]).resolve()
    report_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for req in requests:
        t_start = time.time()
        folder = GEN_DIR / req["name"]
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
        out = folder / f"{req['name']}.glb"
        ok, attempts = produce(req, req["source"], out)
        used = req["source"]
        if not ok and req.get("fallback"):
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True)
            ok, more = produce(req, req["fallback"], out)
            attempts += more
            used = req["fallback"]
        entry = {"name": req["name"], "category": req["category"], "source_used": used, "attempts": attempts}
        if ok:
            t0 = time.time()
            code, log = run([GODOT, "--headless", "--path", str(ROOT), "--import"], timeout=900)
            entry["godot_import_s"] = round(time.time() - t0, 2)
            t0 = time.time()
            res = f"res://assets/generated/{req['name']}/{req['name']}.glb:{req['category']}"
            run(["xvfb-run", "-a", "-s", "-screen 0 1280x720x24", GODOT, "--rendering-driver", "opengl3",
                 "--path", str(ROOT), "-s", "res://tests/asset_check.gd", "--", str(report_dir), res], timeout=300)
            entry["engine_check_s"] = round(time.time() - t0, 2)
            gr = report_dir / "godot_report.json"
            engine = json.loads(gr.read_text())[0] if gr.exists() else {"ok": False, "errors": ["engine check crashed"]}
            gr.unlink(missing_ok=True)
            entry["engine"] = engine
            ok = engine.get("ok", False)
        entry["ok"] = ok
        entry["total_s"] = round(time.time() - t_start, 2)
        results.append(entry)
        print(json.dumps({k: entry[k] for k in ("name", "ok", "source_used", "total_s")}), flush=True)
    (report_dir / "pipeline_report.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
