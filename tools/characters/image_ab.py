#!/usr/bin/env python3
"""A/B test image-generation settings: one prompt and seed, one factor changed per variant.

python3 tools/characters/image_ab.py tools/characters/experiments/<name>.json

Spec: {"name", "prompt", "negative_prompt", "seed", "variants": [{"id", "engine": "zimage-base"|"turbo"|
"qwen-image", "width", "height", "steps", "guidance", "quantize", "negative": true|false,
"prompt": optional override, "loras": [[path, scale], ...]}]}
Holds the GPU lock per image. Writes reports/characters/image_ab_<name>_<uuid8>/ with every image,
results.json (settings, seconds, sha256) and sheet.png (all variants at the same display height).
"""
import fcntl
import hashlib
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT / "tools/local_ai"
ENGINES = {
    "turbo": (".venvs/images/bin/mflux-generate-z-image-turbo", "models/modelscope/Z-Image-Turbo", "z-image-turbo"),
    "zimage-base": (".venvs/images/bin/mflux-generate-z-image", "models/modelscope/Z-Image", "z-image"),
    "qwen-image": (".venvs/images/bin/mflux-generate-qwen", "models/modelscope/Qwen-Image-2512", "qwen-image"),
}


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    out = ROOT / f"reports/characters/image_ab_{spec['name']}_{uuid.uuid4().hex[:8]}"
    out.mkdir(parents=True)
    env = {"HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "PATH": "/usr/bin:/bin:/opt/homebrew/bin"}
    results = []
    for v in spec["variants"]:
        exe, model, base = ENGINES[v["engine"]]
        png = out / f"{v['id']}.png"
        argv = [str(AI / exe), "--model", str(AI / model), "--base-model", base,
                "--prompt", v.get("prompt", spec["prompt"]), "--seed", str(v.get("seed", spec["seed"])),
                "--width", str(v["width"]), "--height", str(v["height"]), "--steps", str(v["steps"]),
                "--output", str(png)]
        if v.get("quantize") not in (None, "none"):
            argv += ["--quantize", str(v["quantize"])]
        if v["engine"] != "turbo":
            argv += ["--guidance", str(v.get("guidance", 4.0))]
            if v.get("negative", True) and spec.get("negative_prompt"):
                argv += ["--negative-prompt", spec["negative_prompt"]]
        for path, scale in v.get("loras", []):
            argv += ["--lora", str(AI / path), str(scale)]
        lock = open(AI / "runs/gpu.lock", "w")
        fcntl.flock(lock, fcntl.LOCK_EX)
        t0 = time.monotonic()
        r = subprocess.run(argv, cwd=AI, env=env, capture_output=True, text=True, timeout=1800)
        secs = round(time.monotonic() - t0, 1)
        lock.close()
        ok = r.returncode == 0 and png.exists()
        results.append({**v, "ok": ok, "seconds": secs,
                        "sha256": hashlib.sha256(png.read_bytes()).hexdigest() if ok else None,
                        "error": None if ok else (r.stderr or r.stdout)[-800:]})
        print(f"[{v['id']}] ok={ok} {secs} s", flush=True)
        (out / "results.json").write_text(json.dumps({"spec": spec, "results": results}, indent=1))
    subprocess.run([str(AI / ".venvs/images/bin/python"), "-I", "-c", SHEET, str(out)], check=False)
    print("report:", out)


SHEET = r'''
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
out = Path(sys.argv[1]); res = json.loads((out / "results.json").read_text())["results"]
H = 900; tiles = []
font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 18)
for r in res:
    p = out / f"{r['id']}.png"
    im = Image.open(p).convert("RGB") if r["ok"] else Image.new("RGB", (600, 900), (60, 0, 0))
    im = im.resize((round(im.width * H / im.height), H), Image.LANCZOS)
    canvas = Image.new("RGB", (im.width, H + 80), (20, 20, 24)); canvas.paste(im, (0, 0))
    d = ImageDraw.Draw(canvas)
    d.text((8, H + 6), r["id"], fill=(255, 200, 90), font=font)
    d.text((8, H + 32), f"{r['engine']} {r['width']}x{r['height']} st{r['steps']} g{r.get('guidance','-')} q{r.get('quantize','-')} {r['seconds']}s", fill=(220, 220, 220), font=font)
    tiles.append(canvas)
sheet = Image.new("RGB", (sum(t.width for t in tiles), H + 80), (20, 20, 24)); x = 0
for t in tiles: sheet.paste(t, (x, 0)); x += t.width
sheet.save(out / "sheet.png"); print("sheet", out / "sheet.png")
'''

if __name__ == "__main__":
    main()
