"""Add skinned costume parts (belts, collars, trims, buckles, holsters) to a rigged character .blend.

blender -b --factory-startup --python tools/blender/add_parts.py -- in.blend out_dir parts.json

parts.json: {"mesh": "Body", "parts": [ ... ]}, each part one of
  {"type": "band", "name", "source_material", "z": [z0, z1], "offset", "thickness", "color",
   "flare": 0, "gap_deg": 0, "side": 0, "x_max": null, "bone": null}
     A ring from z0 to z1 fitted to the source material's cross-section: for each of 64 directions around the
     centre, the outermost source vertex inside "sample_z" (default [z0, z1]) sets the radius, plus `offset`; the top ring adds `flare`.
     `gap_deg` leaves the front open (collars); `side` 1/-1 keeps only +X/-X vertices (one boot).
  {"type": "box", "name", "center": [x, y, z], "size": [x, y, z], "color", "bevel": 0.003, "bone": null}
Weights: with "bone", the part follows that bone only (rigid); otherwise every vertex copies the weights of the
nearest vertex of the body mesh. Each part gets a flat-colour copy of the body's first garment material, so it
renders like the rest of the export (VRoid materials are unlit). Saves character.blend, character.glb and
parts_report.json in out_dir.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = Path(argv[0]).resolve(), Path(argv[1]).resolve()
spec = json.loads(Path(argv[2]).read_text())
out.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.open_mainfile(filepath=str(src))
body = bpy.data.objects[spec.get("mesh", "Body")]
arm = body.parent
N = 64

mats = [s.material for s in body.material_slots]
vmat = {}
for p in body.data.polygons:
    for vi in p.vertices:
        vmat[vi] = mats[p.material_index].name
co = np.array([v.co[:] for v in body.data.vertices])
kd = KDTree(len(co))
for i, c in enumerate(co):
    kd.insert(c, i)
kd.balance()
template = next(m for m in mats if m and "CLOTH" in m.name)


def rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def flat_material(name, color):
    m = template.copy()
    m.name = name
    img = bpy.data.images.new(name + "_tex", 8, 8, alpha=True)
    img.pixels[:] = [*rgb(color), 1.0] * 64
    img.pack()
    tex = [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE"]
    tex[0].image = img
    return m


def band(p):
    idx = [i for i, m in vmat.items() if p["source_material"] in m]
    pts = co[idx]
    z0, z1 = p["z"]
    s0, s1 = p.get("sample_z", p["z"])
    pts = pts[(pts[:, 2] >= s0) & (pts[:, 2] <= s1)]
    if p.get("side"):
        pts = pts[np.sign(pts[:, 0]) == p["side"]]
    if p.get("x_max") is not None:
        pts = pts[np.abs(pts[:, 0]) <= p["x_max"]]
    if len(pts) < 8:
        raise SystemExit(f"{p['name']}: only {len(pts)} source vertices in z {p['z']}")
    cx, cy = (pts[:, 0].min() + pts[:, 0].max()) / 2, (pts[:, 1].min() + pts[:, 1].max()) / 2
    ang = np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx)
    rad = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)
    bins = ((ang + math.pi) / (2 * math.pi) * N).astype(int) % N
    r = np.full(N, np.nan)
    for b in range(N):
        if (bins == b).any():
            r[b] = rad[bins == b].max()
    good = ~np.isnan(r)
    x = np.arange(N)
    r = np.interp(x, x[good], r[good], period=N)
    r = (np.roll(r, 1) + r + np.roll(r, -1)) / 3
    bm = bmesh.new()
    rings = []
    for z, extra in ((z0, 0.0), (z1, p.get("flare", 0.0))):
        ring = []
        for b in range(N):
            a = -math.pi + (b + 0.5) * 2 * math.pi / N
            rr = r[b] + p["offset"] + extra
            ring.append(bm.verts.new((cx + rr * math.cos(a), cy + rr * math.sin(a), z)))
        rings.append(ring)
    gap = math.radians(p.get("gap_deg", 0)) / 2
    for b in range(N):
        a = -math.pi + (b + 1.0) * 2 * math.pi / N
        mid = -math.pi + (b + 0.5) * 2 * math.pi / N
        if gap and abs(math.atan2(math.sin(mid + math.pi / 2), math.cos(mid + math.pi / 2))) < gap:
            continue  # front is -Y, i.e. angle -90 degrees
        c = (b + 1) % N
        bm.faces.new((rings[0][b], rings[0][c], rings[1][c], rings[1][b]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:  # make normals point away from the body axis
        cen = f.calc_center_median()
        if f.normal.dot(Vector((cen.x - cx, cen.y - cy, 0))) < 0:
            f.normal_flip()
    return bm


def box(p):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = p["size"]
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + p["center"][0], v.co.y * sy + p["center"][1], v.co.z * sz + p["center"][2]))
    if p.get("bevel", 0.003):
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=p.get("bevel", 0.003), segments=2, affect="EDGES")
    return bm


report = []
for p in spec["parts"]:
    bm = band(p) if p["type"] == "band" else box(p)
    me = bpy.data.meshes.new(p["name"])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(p["name"], me)
    body.users_collection[0].objects.link(ob)
    ob.parent = arm
    me.materials.append(flat_material(p["name"] + "_mat", p["color"]))
    if p["type"] == "band" and p.get("thickness"):
        mod = ob.modifiers.new("solid", "SOLIDIFY")
        mod.thickness = p["thickness"]
        mod.offset = -1.0
        with bpy.context.temp_override(object=ob, active_object=ob):
            bpy.ops.object.modifier_apply(modifier=mod.name)
    if p.get("bone"):
        g = ob.vertex_groups.new(name=p["bone"])
        g.add(range(len(me.vertices)), 1.0, "REPLACE")
    else:
        names = {g.index: g.name for g in body.vertex_groups}
        for v in me.vertices:
            _, near, _ = kd.find(v.co)
            for ge in body.data.vertices[near].groups:
                if ge.weight > 0.001:
                    grp = ob.vertex_groups.get(names[ge.group]) or ob.vertex_groups.new(name=names[ge.group])
                    grp.add([v.index], ge.weight, "REPLACE")
    ob.modifiers.new("Armature", "ARMATURE").object = arm
    report.append({"name": p["name"], "verts": len(me.vertices), "faces": len(me.polygons),
                   "weights": p.get("bone") or "nearest body vertex"})

bpy.ops.wm.save_as_mainfile(filepath=str(out / "character.blend"))
bpy.ops.export_scene.gltf(filepath=str(out / "character.glb"), export_image_format="AUTO")
(out / "parts_report.json").write_text(json.dumps({"input": str(src), "parts": report, "spec": spec}, indent=1))
print("PARTS", json.dumps(report))
