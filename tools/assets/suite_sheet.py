"""Sheet for asset_suite.py: per asset the concept, its cut-out, and 4 turntable views, with timings."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

out = Path(sys.argv[1])
res = json.loads((out / "results.json").read_text())["results"]
T, LABEL = 220, 250
font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 14)
sheet = Image.new("RGB", (LABEL + 5 * T, T * max(len(res), 1)), (24, 24, 30))
draw = ImageDraw.Draw(sheet)


def fit(p, box):
    im = Image.open(p).convert("RGB")
    im.thumbnail((box, box))
    c = Image.new("RGB", (box, box), (40, 40, 48))
    c.paste(im, ((box - im.width) // 2, (box - im.height) // 2))
    return c


for i, r in enumerate(res):
    y, d = i * T, out / r["id"]
    if (d / "concept.png").exists():
        sheet.paste(fit(d / "concept.png", T), (LABEL, y))
    for k in range(4):
        p = d / "tt" / f"frame_{k + 1:04d}.png"
        if p.exists():
            sheet.paste(fit(p, T), (LABEL + (k + 1) * T, y))
    s = r.get("seconds", {})
    lines = [r["id"], r["category"],
             f"total {s.get('total', '-')} s (shape {s.get('shape', '-')})",
             f"tris {r.get('triangles', '-')}  size {r.get('size_m', '-')}",
             "VALID" if r.get("valid") else ("FAILED: " + r["error"] if r.get("error") else
                                            "invalid: " + "; ".join(r.get("validation_errors", []))[:60])]
    for n, t in enumerate(lines):
        draw.text((8, y + 10 + n * 20), t, fill=(255, 200, 90) if n == 0 else (225, 225, 225), font=font)
sheet.save(out / "sheet.png")
print("sheet:", out / "sheet.png")
