#!/usr/bin/env python3
"""Render a batch of 2D character concepts locally (stage 1 only) and a labelled contact sheet.

Usage: python3 tools/characters/make_concepts.py tools/characters/concepts/mei_round1.json [--only 01_courier ...]

Uses the same local image model, settings and A-pose framing as make_heroine.py, so a chosen
concept can go straight into image-to-3D. Runs serially (one GPU job at a time), offline unless
--allow-downloads. Output: reports/characters/concepts_<name>_<id>/ with one PNG per concept,
concepts.json (prompts, seeds, seconds, hashes, failures) and contact_sheet.png.
"""
import argparse
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_heroine as mh  # noqa: E402


def engine(cfg, name):
    """The default engine is make_heroine's image stage; others come from config "image_engines"."""
    if not name:
        return {"executable": cfg["image_executable"], "model": cfg["image_model"], "steps": 9,
                "extra_args": cfg.get("image_extra_args", []), "negative_prompt": False}
    return cfg["image_engines"][name]


def image_argv(eng, d, prompt, seed, out, negative=None):
    argv = [mh.AI / eng["executable"], "--model", eng["model"],
            "--prompt", f'{d["common_prompt"]} {prompt}'.strip(), "--seed", seed, "--steps", eng["steps"],
            "--width", d["image_width"], "--height", d["image_height"], "--output", out,
            *eng.get("extra_args", [])]
    if negative and eng.get("negative_prompt"):
        argv += ["--negative-prompt", negative]
    return argv


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("spec")
    p.add_argument("--only", nargs="*", help="concept ids to render (default: all)")
    p.add_argument("--allow-downloads", action="store_true")
    p.add_argument("--max-seconds-each", type=int, default=600)
    p.add_argument("--engine", help='an entry of config "image_engines" (default: the Turbo image stage)')
    args = p.parse_args()

    spec = json.loads(Path(args.spec).read_text())
    data = json.loads((HERE / "heroines.json").read_text())
    # A round may set its own style line; heroines.json's stays the default.
    d = {**data["defaults"], "common_prompt": spec.get("common_prompt", data["common_prompt"])}
    d.update({k: spec[k] for k in ("image_width", "image_height") if k in spec})  # e.g. landscape backgrounds
    cfg = mh.ai_config()
    eng = engine(cfg, args.engine)
    concepts = [c for c in spec["concepts"] if not args.only or c["id"] in args.only]
    out = mh.ROOT / "reports/characters" / f"concepts_{Path(args.spec).stem}_{args.engine or 'turbo'}_{uuid.uuid4().hex[:8]}"
    out.mkdir(parents=True)
    (out / ".gdignore").write_text("")

    env = dict(os.environ, HF_HUB_DISABLE_TELEMETRY="1")
    if not args.allow_downloads:
        env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    # One GPU job at a time: wait for any other render holding the lock.
    lock_path = mh.AI / "runs/gpu.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = open(lock_path, "w")
    waited = time.monotonic()
    fcntl.flock(lock, fcntl.LOCK_EX)
    print(f"GPU lock acquired after {time.monotonic() - waited:.0f} s", flush=True)
    results, started = [], time.monotonic()
    for c in concepts:
        seed = c.get("seed", spec.get("seed", 101))
        png = out / f"{c['id']}.png"
        # Style studies keep one character and vary only the style: "style" + spec "character".
        style = c.get("style") or spec.get("style_line")  # per-entry style, else one style for the round
        text = " ".join(t for t in (style, spec.get("character"), c.get("prompt")) if t)
        argv = list(map(str, image_argv(eng, d, text, seed, png, spec.get("negative_prompt"))))
        t = time.monotonic()
        try:
            r = subprocess.run(argv, cwd=mh.AI, env=env, capture_output=True, text=True,
                               timeout=args.max_seconds_each)
            ok = r.returncode == 0 and png.exists()
            err = None if ok else (r.stdout + r.stderr)[-800:]
        except subprocess.TimeoutExpired:
            ok, err = False, f"timed out after {args.max_seconds_each} s"
        rec = {**c, "seed": seed, "ok": ok, "seconds": round(time.monotonic() - t, 1)}
        if ok:
            rec["sha256"] = hashlib.sha256(png.read_bytes()).hexdigest()
        else:
            rec["error"] = err
        results.append(rec)
        print(f"{c['id']}: {'ok' if ok else 'FAILED'} {rec['seconds']} s", flush=True)

    report = {"spec": str(Path(args.spec).resolve()), "engine": args.engine or "turbo", "engine_settings": eng,
              "negative_prompt": spec.get("negative_prompt"), "common_prompt": d["common_prompt"],
              "total_seconds": round(time.monotonic() - started, 1),
              "art_quality": "not_evaluated", "concepts": results}
    (out / "concepts.json").write_text(json.dumps(report, indent=2))

    made = [r for r in results if r["ok"]]
    if made:  # Pillow lives in the image environment, not the system Python
        py = mh.AI / ".venvs/images/bin/python"
        subprocess.run([str(py), "-I", str(HERE / "contact_sheet.py"), str(out / "contact_sheet.png"),
                        *[f"{out / (r['id'] + '.png')}|{r['id'][:2]}  {r['title']}" for r in made]], check=True)
    print("report:", out)
    return 0 if len(made) == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
