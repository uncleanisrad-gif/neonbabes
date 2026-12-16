"""Contact sheets for review_views.py output (+ optional concept on the left).

python tools/characters/views_sheet.py views_dir [--concept concept.png]
Writes views_dir/sheet_body.png (concept | front | three-quarter | profile | back) and
views_dir/sheet_head.png (rows: key light left/right/top; columns: front | three-quarter | profile).
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("views")
ap.add_argument("--concept")
a = ap.parse_args()
d = Path(a.views)


def row(paths, h, label=None):
    ims = [Image.open(p).convert("RGB") for p in paths]
    ims = [i.resize((round(i.width * h / i.height), h)) for i in ims]
    s = Image.new("RGB", (sum(i.width for i in ims), h), "white")
    x = 0
    for i in ims:
        s.paste(i, (x, 0))
        x += i.width
    if label:
        ImageDraw.Draw(s).text((8, 8), label, fill=(255, 255, 255))
    return s


body = [d / f"body_{v}.png" for v in ("front", "three_quarter", "profile", "back")]
row(([a.concept] if a.concept else []) + body, 900).save(d / "sheet_body.png")
rows = [row([d / f"head_{v}_{k}.png" for v in ("front", "three_quarter", "profile")], 520, f"key {k}")
        for k in ("left", "right", "top")]
s = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)), "white")
y = 0
for r in rows:
    s.paste(r, (0, y))
    y += r.height
s.save(d / "sheet_head.png")
print(d / "sheet_body.png", d / "sheet_head.png")
