"""Proportion score: a shape's front silhouette against its concept's (headless Blender).

blender --background --factory-startup --python tools/characters/score_shape.py -- shape.glb concept_rgba.png report.json

Renders the mesh orthographically from the front (-Y) as a white silhouette, crops both silhouettes to
their bounding boxes, resizes the render to the concept's box and reports:
  iou            overlap of the two silhouettes (1.0 = identical outline)
  widths         silhouette width at fixed fractions of height, mesh / concept (1.0 = same)
  aspect         (width / height) mesh / concept
Answers "are the proportions off?" with numbers. It does not judge surface detail, faces or texture.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]  # direct or via run_script.py
src, concept, out = Path(argv[0]), Path(argv[1]), Path(argv[2])

bpy.ops.wm.read_factory_settings(use_empty=True)
img = bpy.data.images.load(str(concept))
W, H = img.size
ca = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1, :, 3] > 0.5

bpy.ops.import_scene.gltf(filepath=str(src))
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
dg = bpy.context.evaluated_depsgraph_get()
pts = []
for o in meshes:
    ev = o.evaluated_get(dg)
    m = ev.to_mesh()
    pts += [o.matrix_world @ v.co for v in m.vertices]
    ev.to_mesh_clear()
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
size = hi - lo

scn = bpy.context.scene
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scn.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = max(size.x, size.z) * 1.1
cam.location = ((lo.x + hi.x) / 2, lo.y - 5.0, (lo.z + hi.z) / 2)
cam.rotation_euler = (math.radians(90), 0, 0)
scn.camera = cam
R = 1024
scn.render.resolution_x = scn.render.resolution_y = R
scn.render.engine = "BLENDER_WORKBENCH"
scn.display.shading.light = "FLAT"
scn.display.shading.color_type = "SINGLE"
scn.display.shading.single_color = (1, 1, 1)
scn.display.shading.background_type = "VIEWPORT"
scn.display.shading.background_color = (0, 0, 0)
scn.view_settings.view_transform = "Standard"
scn.render.film_transparent = True
tmp = out.with_suffix(".silhouette.png")
scn.render.filepath = str(tmp)
bpy.ops.render.render(write_still=True)
r = bpy.data.images.load(str(tmp))
ma = np.array(r.pixels[:], dtype=np.float32).reshape(R, R, 4)[::-1, :, 3] > 0.5


def crop(m):
    ys, xs = np.nonzero(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


c, m = crop(ca), crop(ma)
ch, cw = c.shape
# nearest-neighbour resize of the mesh silhouette to the concept's box
yi = (np.arange(ch) * m.shape[0] / ch).astype(int)
xi = (np.arange(cw) * m.shape[1] / cw).astype(int)
m2 = m[yi][:, xi]
iou = float((m2 & c).sum() / max((m2 | c).sum(), 1))
fracs = {"head": 0.07, "neck": 0.15, "shoulders": 0.20, "chest": 0.27, "waist": 0.38, "hips": 0.48,
         "thigh": 0.60, "knee": 0.72, "calf": 0.82, "ankle": 0.94}


def width(mask, f):
    row = mask[min(int(f * mask.shape[0]), mask.shape[0] - 1)]
    xs = np.nonzero(row)[0]
    return int(xs.max() - xs.min() + 1) if len(xs) else 0


widths = {k: round(width(m2, f) / max(width(c, f), 1), 3) for k, f in fracs.items()}
aspect = (m.shape[1] / m.shape[0]) / (c.shape[1] / c.shape[0])
rep = {"shape": str(src), "concept": str(concept), "iou": round(iou, 4), "aspect": round(float(aspect), 3),
       "widths": widths, "mesh_size_m": [round(v, 3) for v in size]}
out.write_text(json.dumps(rep, indent=1))
print("score_shape:", json.dumps(rep))
