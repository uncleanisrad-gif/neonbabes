"""Draw head-region wireframes from study_blend.py's head_edges.npz: front and side, coloured by part kind.

python -I tools/characters/study_draw.py STUDY_DIR [LABEL]   -> STUDY_DIR/head_wire.png
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

d = Path(sys.argv[1])
label = sys.argv[2] if len(sys.argv) > 2 else d.name
z = np.load(d / "head_edges.npz")
COL = {"body": (240, 200, 170), "hair": (120, 170, 255), "eye": (120, 255, 160), "mouth": (255, 120, 120),
       "garment/other": (190, 190, 190)}
allp = np.concatenate([z[k].reshape(-1, 3) for k in z.files])
lo, hi = allp.min(0), allp.max(0)
span = float(max(hi[2] - lo[2], hi[0] - lo[0], hi[1] - lo[1])) * 1.05
W = 900
img = Image.new("RGB", (W * 2 + 20, W + 40), (24, 24, 30))
dr = ImageDraw.Draw(img)
for panel, (ax, flip) in enumerate(((0, 1), (1, -1))):  # front: x right; side: -y right (face looks right)
    ox = panel * (W + 20)
    c = (lo + hi) / 2
    for order in ("garment/other", "hair", "body", "mouth", "eye"):
        for k in z.files:
            if k.split("|")[0] != order:
                continue
            col = COL.get(order, (200, 200, 200))
            for s in z[k]:
                a = [ox + W / 2 + flip * (p[ax] - c[ax]) / span * W for p in s]
                b = [40 + W / 2 - (p[2] - c[2]) / span * W for p in s]
                dr.line([(a[0], b[0]), (a[1], b[1])], fill=col, width=1)
dr.text((8, 8), f"{label}  front | side   skin=peach hair=blue eyes=green mouth=red other=grey", fill=(255, 255, 255))
img.save(d / "head_wire.png")
print("DRAWN", d / "head_wire.png", {k.split("|")[0] for k in z.files})
