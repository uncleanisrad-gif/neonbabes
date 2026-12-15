"""Comparison sheet for shape_experiments.py: one row per run, 4 clay views + 4 flat views + label."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

out = Path(sys.argv[1])
results = json.loads((out / "results.json").read_text())
TW, TH, LABEL = 180, 240, 300
try:
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 15)
except OSError:
    font = ImageFont.load_default()
sheet = Image.new("RGB", (LABEL + 8 * TW, TH * len(results)), (24, 24, 30))
draw = ImageDraw.Draw(sheet)
for i, r in enumerate(results):
    y = i * TH
    d = out / r["id"]
    for j, kind in enumerate(("clay", "flat")):
        for k in range(4):
            p = d / f"tt_{kind}" / f"frame_{k + 1:04d}.png"
            if p.exists():
                sheet.paste(Image.open(p).convert("RGB").resize((TW, TH)), (LABEL + (j * 4 + k) * TW, y))
    w = r.get("widths", {})
    lines = [r["id"], f"{r['preset']}  steps {r.get('steps', 30)}  octree {r.get('octree', 256)}",
             f"IoU {r.get('iou', '-')}   shape {r.get('shape_s', '-')} s",
             f"head {w.get('head', '-')}  shoulders {w.get('shoulders', '-')}",
             f"waist {w.get('waist', '-')}  hips {w.get('hips', '-')}",
             "FAILED: " + r["error"] if r.get("error") else ("fitted" if r.get("fit_silhouette") else "")]
    for n, t in enumerate(lines):
        draw.text((10, y + 12 + n * 22), t, fill=(230, 230, 230) if n else (255, 200, 90), font=font)
sheet.save(out / "sheet.png")
print("sheet:", out / "sheet.png")
