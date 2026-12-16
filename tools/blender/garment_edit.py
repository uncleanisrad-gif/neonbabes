"""Scripted garment edits on a skinned character GLB (e.g. a VRoid export), saving an editable .blend and a GLB.

blender -b --factory-startup --python tools/blender/garment_edit.py -- in.glb out_dir edits.json

edits.json:
{
 "mesh": "Body",
 "open_front": [{"material": "Tops", "half_width_top": 0.04, "half_width_bottom": 0.10,
                 "z_top": 1.44, "z_bottom": 1.14, "front_y_max": -0.02}],
 "split": [{"material": "SKIN", "new": "InnerTop", "z_min": 1.12, "z_max": 1.34, "x_max": 0.18}],
 "recolor": {"Tops": {"dark": "#10142a", "light": "#5a6cb0"},
             "InnerTop": {"dark": "#c9ccd6", "light": "#ffffff"},
             "Onepiece": {"dark": "#1b2450", "light": "#33427f", "min_lum": 0.55}}
}
open_front deletes the garment's faces in front of the body (centre y < front_y_max; front is -Y) inside a
wedge |x| < half width, interpolated from z_top to z_bottom, so a closed jacket hangs open. With "fill":
{"name","color","inset"} the wedge is kept, recoloured flat and pushed inward instead (VRoid removes the body
under clothes, so a cut would show a hole). Weights, UVs and the
rest of the mesh are untouched. split moves faces of one material inside z_min..z_max and |x| <= x_max to a copy of that material with a
copy of its texture, so a shared atlas (VRoid puts the inner top and the shorts on one texture) can be coloured
per garment (VRoid also paints inner tops into the body-skin texture). recolor is the luminance duotone of vroid_recolor.py, applied to each material's own texture.
"""
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = Path(argv[0]).resolve(), Path(argv[1]).resolve()
spec = json.loads(Path(argv[2]).read_text())
out.mkdir(parents=True, exist_ok=False)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
for o in [o for o in bpy.data.objects if o.type == "MESH" and not any(o.data.materials)]:
    bpy.data.objects.remove(o, do_unlink=True)  # bone-display helper sphere
ob = bpy.data.objects[spec.get("mesh", "Body")]
report = {"input": str(src), "open_front": [], "split": [], "recolor": {}}


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


def slot_index(name):
    for i, s in enumerate(ob.material_slots):
        if s.material and name in s.material.name:
            return i
    raise SystemExit(f"no material containing {name!r} on {ob.name}")


def texture_of(mat):
    tex = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    if len(tex) != 1:
        raise SystemExit(f"{mat.name}: expected one texture node, found {len(tex)}")
    return tex[0]


bm = bmesh.new()
bm.from_mesh(ob.data)
for rule in spec.get("open_front", []):
    mi = slot_index(rule["material"])
    zt, zb = rule["z_top"], rule["z_bottom"]
    if rule.get("bisect", True):
        # Cut the garment along both lapel lines first, so the opening has straight edges instead of
        # following the mesh's face boundaries (which gives a stair-step outline).
        for sx in (1, -1):
            p0 = Vector((sx * rule["half_width_top"], 0, zt))
            p1 = Vector((sx * rule["half_width_bottom"], 0, zb))
            normal = (p1 - p0).cross(Vector((0, 1, 0))).normalized()
            front = [f for f in bm.faces if f.material_index == mi and f.calc_center_median().y < rule["front_y_max"] + 0.02]
            geom = list({e for f in front for e in f.edges}) + front + list({v for f in front for v in f.verts})
            bmesh.ops.bisect_plane(bm, geom=geom, plane_co=p0, plane_no=normal)
        bm.faces.ensure_lookup_table()
    doomed = []
    for f in bm.faces:
        if f.material_index != mi:
            continue
        c = f.calc_center_median()
        if c.y >= rule["front_y_max"] or not (zb - 0.03 <= c.z <= zt + 0.03):
            continue
        t = min(max((zt - c.z) / (zt - zb), 0.0), 1.0)
        if abs(c.x) < rule["half_width_top"] * (1 - t) + rule["half_width_bottom"] * t:
            doomed.append(f)
    if "fill" in rule:
        # VRoid deletes body polygons hidden by clothes, so a plain cut leaves a hole. Instead the panel
        # becomes the garment underneath: its own flat-colour material, pushed inward behind the lapels.
        base = ob.material_slots[mi].material
        fill = base.copy()
        fill.name = rule["fill"]["name"]
        img = bpy.data.images.new(rule["fill"]["name"] + "_tex", 8, 8, alpha=True)
        img.pixels[:] = [*rgb(rule["fill"]["color"]), 1.0] * 64
        img.pack()
        texture_of(fill).image = img
        ob.data.materials.append(fill)
        fi = len(ob.data.materials) - 1
        inset = rule["fill"].get("inset", 0.006)
        verts = {v for f in doomed for v in f.verts}
        for f in doomed:
            f.material_index = fi
        for v in verts:
            v.co -= v.normal * inset
    else:
        bmesh.ops.delete(bm, geom=doomed, context="FACES")
    report["open_front"].append({**rule, "faces_removed": len(doomed)})
    if not doomed:
        raise SystemExit(f"open_front removed nothing for {rule['material']}")

for rule in spec.get("split", []):
    mi = slot_index(rule["material"])
    old = ob.material_slots[mi].material
    new = old.copy()
    new.name = rule["new"]
    node = texture_of(new)
    node.image = node.image.copy()
    node.image.name = rule["new"] + "_tex"
    ob.data.materials.append(new)
    ni = len(ob.data.materials) - 1
    moved = 0
    for f in bm.faces:
        c = f.calc_center_median()
        if (f.material_index == mi and rule["z_min"] <= c.z <= rule.get("z_max", 1e9)
                and abs(c.x) <= rule.get("x_max", 1e9)):
            f.material_index = ni
            moved += 1
    report["split"].append({**rule, "faces_moved": moved})
bm.to_mesh(ob.data)
bm.free()



for key, rule in spec.get("recolor", {}).items():
    mat = ob.material_slots[slot_index(key)].material
    img = texture_of(mat).image
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    lum = px[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    lo, hi = rule.get("min_lum", 0.0), rule.get("max_lum", 1.0)
    sel = (lum >= lo) & (lum <= hi) & (px[..., 3] > 0.01)
    t = np.clip((lum - lo) / max(hi - lo, 1e-6), 0, 1)[..., None]
    px[..., :3] = np.where(sel[..., None], rgb(rule["dark"]) * (1 - t) + rgb(rule["light"]) * t, px[..., :3])
    img.pixels[:] = px.ravel()
    img.pack()
    report["recolor"][mat.name] = {"image": img.name, "pixels_changed": int(sel.sum()), **rule}

bpy.ops.wm.save_as_mainfile(filepath=str(out / "character.blend"))
bpy.ops.export_scene.gltf(filepath=str(out / "character.glb"), export_image_format="AUTO")
(out / "garment_report.json").write_text(json.dumps(report, indent=1))
print("GARMENTS", json.dumps({"open_front": [r["faces_removed"] for r in report["open_front"]],
                              "split": [r["faces_moved"] for r in report["split"]]}))
