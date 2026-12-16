"""Recolour garment textures of an exported VRM/GLB by script, keeping each texture's own shading and detail.

blender -b --factory-startup --python tools/blender/vroid_recolor.py -- in.glb out.glb recolor.json report.json

recolor.json: {"<material name substring>": {"dark": "#141a33", "light": "#4a5b9c", "min_lum": 0.0,
                                               "max_lum": 1.0}, ...}
Each pixel of the material's base-colour texture whose luminance is within [min_lum, max_lum] is replaced by
a gradient from `dark` to `light` driven by its luminance (a duotone), so folds, seams and stitching survive.
Pixels outside the range are untouched (e.g. keep a black inner top while tinting white shorts on the same
texture). Geometry, UVs, weights, shape keys and other materials are not touched. VRM extensions are not
re-exported by Blender's glTF exporter, so the output is a plain skinned GLB for the game pipeline; the .vrm and
the .vroid project stay the editable sources.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
src, dst, spec_path, rep_path = (Path(p).resolve() for p in argv[:4])
spec = json.loads(spec_path.read_text())


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
report = {"input": str(src), "materials": {}}
done = set()
for mat in bpy.data.materials:
    rule = next((v for k, v in spec.items() if k in mat.name), None)
    if not rule or not mat.use_nodes:
        continue
    # Lit materials feed Base Color; VRoid's unlit (KHR_materials_unlit) ones feed an Emission node instead.
    tex = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    img = tex[0].image if len(tex) == 1 else None
    if img is None or img.name in done:
        report["materials"][mat.name] = "no base-colour texture (or already recoloured)"
        continue
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    lum = px[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lo, hi = rule.get("min_lum", 0.0), rule.get("max_lum", 1.0)
    sel = (lum >= lo) & (lum <= hi) & (px[..., 3] > 0.01)
    t = np.clip((lum - lo) / max(hi - lo, 1e-6), 0, 1)[..., None]
    new = rgb(rule["dark"]) * (1 - t) + rgb(rule["light"]) * t
    px[..., :3] = np.where(sel[..., None], new, px[..., :3])
    img.pixels[:] = px.ravel()
    img.pack()
    done.add(img.name)
    report["materials"][mat.name] = {"image": img.name, "size": [w, h], "pixels_changed": int(sel.sum()), **rule}

for o in [o for o in bpy.data.objects if o.type == "MESH" and not any(o.data.materials)]:
    bpy.data.objects.remove(o, do_unlink=True)  # bone-display helper sphere
bpy.ops.export_scene.gltf(filepath=str(dst), export_image_format="AUTO")
rep_path.write_text(json.dumps(report, indent=1))
print("RECOLOR", json.dumps({k: (v if isinstance(v, str) else v["pixels_changed"]) for k, v in report["materials"].items()}))
