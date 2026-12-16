"""Silhouette disagreement overlay: red = reference only (missing in candidate), cyan = candidate only (extra).
python -I tools/calibration/xor_view.py REF_VIEWS CAND_VIEWS OUT.png view [view ...]"""
import sys
import numpy as np
from PIL import Image
ref, cand, outp, names = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
tiles = []
for v in names:
    r = np.asarray(Image.open(f"{ref}/albedo_{v}.png"))[..., 3] > 127
    c = np.asarray(Image.open(f"{cand}/albedo_{v}.png"))[..., 3] > 127
    im = np.full(r.shape + (3,), 40, np.uint8)
    im[r & c] = (150, 150, 150)
    im[r & ~c] = (255, 40, 40)
    im[c & ~r] = (40, 230, 255)
    tiles.append(Image.fromarray(im))
W = sum(t.width for t in tiles)
S = Image.new("RGB", (W, tiles[0].height))
x = 0
for t in tiles:
    S.paste(t, (x, 0)); x += t.width
S.save(outp)
