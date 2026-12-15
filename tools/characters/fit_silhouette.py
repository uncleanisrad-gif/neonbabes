"""Fit a shape's front proportions to its concept (headless Blender).

blender --background --factory-startup --python tools/characters/fit_silhouette.py -- \
    shape.glb concept_rgba.png fitted.glb report.json [--max 1.35] [--depth 0.5]

Single-image 3D tends to shrink the head and widen shoulders and hips (measured on heroine 06:
head 0.80-0.85x, shoulders 1.23x, hips 1.31x the concept's width). For each height band this scales
vertices horizontally about the band's centre so the outer width matches the concept's at that
height, smoothed over neighbouring bands and clamped to [1/max, max]. Depth gets `depth` of the same
correction (0.5 = half), so cross-sections keep their character. Untextured shapes only (no UVs yet);
run it before texturing. It changes proportions, never topology.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
src, concept, out, report = map(Path, argv[:4])
opt = {"--max": 1.35, "--depth": 0.5}
for i, a in enumerate(argv):
    if a in opt:
        opt[a] = float(argv[i + 1])

bpy.ops.wm.read_factory_settings(use_empty=True)
img = bpy.data.images.load(str(concept))
W, H = img.size
alpha = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1, :, 3] > 0.5
ys, xs = np.nonzero(alpha)
crop = alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
ch, cw = crop.shape

bpy.ops.import_scene.gltf(filepath=str(src))
obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
me = obj.data
co = np.array([obj.matrix_world @ v.co for v in me.vertices])
z0, z1 = co[:, 2].min(), co[:, 2].max()
x0, x1 = co[:, 0].min(), co[:, 0].max()
height = z1 - z0
mesh_aspect = (x1 - x0) / height
concept_aspect = cw / ch

N = 80  # bands, top to bottom
t = (z1 - co[:, 2]) / height
band = np.clip((t * N).astype(int), 0, N - 1)
ratio = np.ones(N)
centre = np.zeros(N)
for b in range(N):
    sel = band == b
    if sel.sum() < 10:
        ratio[b] = np.nan
        continue
    mw = (co[sel, 0].max() - co[sel, 0].min()) / height  # width as a fraction of height
    centre[b] = (co[sel, 0].max() + co[sel, 0].min()) / 2
    rows = crop[int(b / N * ch):max(int((b + 1) / N * ch), int(b / N * ch) + 1)]
    cols = np.nonzero(rows.any(0))[0]
    cwid = (cols.max() - cols.min() + 1) / ch if len(cols) else np.nan
    ratio[b] = cwid / mw if mw > 0 else np.nan
ok = ~np.isnan(ratio)
ratio = np.interp(np.arange(N), np.nonzero(ok)[0], ratio[ok])
k = np.exp(-0.5 * (np.arange(-4, 5) / 1.0) ** 2)
k /= k.sum()
ratio = np.convolve(np.pad(ratio, 4, mode="edge"), k, mode="valid")
ratio = np.clip(ratio, 1 / opt["--max"], opt["--max"])
# limit the change between neighbouring bands (a jump where the hands end left a visible seam)
G = 0.04
for _ in range(3):
    for i in range(1, N):
        ratio[i] = np.clip(ratio[i], ratio[i - 1] - G, ratio[i - 1] + G)
    for i in range(N - 2, -1, -1):
        ratio[i] = np.clip(ratio[i], ratio[i + 1] - G, ratio[i + 1] + G)

# per-vertex factor, interpolated between band centres
tc = (np.arange(N) + 0.5) / N
s = np.interp(t, tc, ratio)
cx = np.interp(t, tc, centre)
cy = co[:, 1].mean()
sd = 1 + (s - 1) * opt["--depth"]
new = co.copy()
new[:, 0] = cx + (co[:, 0] - cx) * s
new[:, 1] = cy + (co[:, 1] - cy) * sd
inv = np.array(obj.matrix_world.inverted())
for v, p in zip(me.vertices, new):
    v.co = (inv @ np.append(p, 1.0))[:3]
me.update()
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB")
rep = {"input": str(src), "output": str(out), "bands": N, "max": opt["--max"], "depth": opt["--depth"],
       "aspect_before": round(float(mesh_aspect / concept_aspect), 3),
       "scale_by_band": [round(float(r), 3) for r in ratio]}
report.write_text(json.dumps(rep, indent=1))
print("fit_silhouette: scale min/max", round(float(ratio.min()), 3), round(float(ratio.max()), 3))
