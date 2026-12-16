#!/usr/bin/env python3
"""OVA concept -> 3D-friendly turnaround (A-pose, front/side/back, flat neutral light, no ink lines).

python3 tools/characters/turnaround.py out_dir concept.png [concept2.png ...] [--views front,side,back]

Bridge step between 2D OVA concepts and image-to-3D (2026-12-16): generators trained on renders misread ink
lines and painted shading as geometry, so each starred concept is re-drawn by Qwen-Image-Edit-2511 as a
neutral character-model reference. Writes out_dir/<concept stem>/<view>.png and results.json; GPU lock per image.
"""
import argparse
import fcntl
import hashlib
import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT / "tools/local_ai"
EXE = AI / ".venvs/images/bin/mflux-generate-qwen-edit"
MODEL = AI / "models/modelscope/Qwen-Image-Edit-2511"
COMMON = ("Redraw this exact same woman as a 3D game character model reference sheet image: same face, hair, "
          "outfit, colours and proportions. Standing in a relaxed A-pose, arms angled down away from the body, "
          "legs straight and slightly apart, full body head to feet. Clean 3D character render with soft even "
          "studio lighting, no cast shadows, no black ink outlines, no hatching, plain light grey background.")
VIEWS = {
    "front": "Front view, facing the camera.",
    "side": "Exact side profile view, facing left, orthographic.",
    "back": "Back view, seen from directly behind, showing the back of the hair and outfit.",
}
NEG = "ink lines, outlines, sketch, crossed legs, arms behind back, extra limbs, cropped, text, watermark"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("concepts", nargs="+")
    ap.add_argument("--views", default="front,side,back")
    ap.add_argument("--steps", type=int, default=30)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=False)  # fresh folder per run: never reuse views made with other settings
    results = []
    env = {"HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "PATH": "/usr/bin:/bin:/opt/homebrew/bin"}
    for c in (Path(p).resolve() for p in a.concepts):  # tools run with cwd=tools/local_ai
        d = out / c.stem
        d.mkdir(parents=True, exist_ok=True)
        (d / "concept.png").write_bytes(c.read_bytes())
        for v in a.views.split(","):
            png = d / f"{v}.png"
            argv = [str(EXE), "--model", str(MODEL), "--base-model", "qwen-image-edit", "--quantize", "8",
                    "--image-paths", str(c), "--prompt", f"{COMMON} {VIEWS[v]}", "--negative-prompt", NEG,
                    "--width", "832", "--height", "1248", "--steps", str(a.steps), "--guidance", "4.0",
                    "--seed", str(a.seed), "--output", str(png)]
            with open(AI / "runs/gpu.lock", "w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                t0 = time.monotonic()
                r = subprocess.run(argv, cwd=AI, env=env, capture_output=True, text=True, timeout=3600)
                secs = round(time.monotonic() - t0, 1)
            ok = r.returncode == 0 and png.exists()
            results.append({"concept": str(c), "view": v, "ok": ok, "seconds": secs, "seed": a.seed,
                            "sha256": hashlib.sha256(png.read_bytes()).hexdigest() if ok else None,
                            "error": None if ok else (r.stderr or r.stdout)[-800:]})
            print(f"[{c.stem}/{v}] ok={ok} {secs}s", flush=True)
            if not ok:
                print(results[-1]["error"], flush=True)
            (out / "results.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
