"""Build a low-poly (PS2-style) character from measured rings (measure.py output), one mesh per part.

blender -b --factory-startup --python-exit-code 1 --python tools/calibration/build_loft.py -- RINGS.json OUT_DIR

Each ring becomes `sides` vertices on a cross-section with separate left/right and front/back radii, so a
ring reproduces the measured front and side extents exactly; rings are bridged and both ends capped.
"shape": exponent of the cross-section (2 = ellipse, higher = boxier). "color": flat RGB for the unlit pass.
Writes OUT_DIR/model.glb, model.blend and build.json (triangles per part).
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
spec, out = json.loads(Path(argv[0]).read_text()), Path(argv[1])
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)


def ring_points(r, sides, shape, phase):
    pts = []
    for k in range(sides):
        th = 2 * math.pi * k / sides + phase
        c, s = math.cos(th), math.sin(th)
        e = 2.0 / shape
        cc = math.copysign(abs(c) ** e, c)
        ss = math.copysign(abs(s) ** e, s)
        if isinstance(r, dict):  # oriented ring: centre c, in-plane width axis u, depth along Y
            cen, u = Vector(r["c"]), Vector(r["u"]).normalized()
            pts.append(cen + u * (r["w"] / 2 * cc) + Vector((0, 1, 0)) * (r["d"] / 2 * ss))
        else:
            x0, x1, y0, y1, z = r
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            pts.append(Vector((cx + (x1 - cx if cc > 0 else cx - x0) * cc,
                               cy + (y1 - cy if ss > 0 else cy - y0) * ss, z)))
    return pts


def lin(c):  # design colours are sRGB, as eyedropped from the turnaround
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


report = {}
for part in spec["parts"]:
    rings = part["measured"]
    if len(rings) < 2:
        report[part["name"]] = "skipped: fewer than 2 rings"
        continue
    sides, shape = part.get("sides", 8), part.get("shape", 2.0)
    phase = math.radians(part.get("phase_deg", 0))
    bm = bmesh.new()
    loops = [[bm.verts.new(p) for p in ring_points(r, sides, shape, phase)] for r in rings]
    # optional opening around the front (-Y), e.g. hair framing a face: skip quads whose middle is in it
    gap = math.radians(part.get("open_front_deg", 0)) / 2
    # "open_front_x": [half_width, z_min, z_max]: remove front-facing quads (y below ring centre) whose middle is
    # within half_width of x = 0 between z_min and z_max: a window exactly as wide as the face it frames
    ox = part.get("open_front_x")
    for a, b in zip(loops, loops[1:]):
        for k in range(sides):
            mid = 2 * math.pi * (k + 0.5) / sides + phase
            if gap and abs(math.atan2(math.sin(mid + math.pi / 2), math.cos(mid + math.pi / 2))) < gap:
                continue
            if ox:
                q = (a[k].co + a[(k + 1) % sides].co + b[k].co + b[(k + 1) % sides].co) / 4
                ring_cy = sum(v.co.y for v in a) / sides
                if abs(q.x) < ox[0] and q.y < ring_cy and ox[1] <= q.z <= ox[2]:
                    continue
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    if gap or ox:
        part["cap"] = False
    for loop, flip in ((loops[0], True), (loops[-1], False)):
        if part.get("cap", True):
            f = bm.faces.new(loop[::-1] if flip else loop)
            bmesh.ops.triangulate(bm, faces=[f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(part["name"])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(part["name"], me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.get(part.get("material", part["name"])) or bpy.data.materials.new(part.get("material", part["name"]))
    col = lin(part.get("color", (0.7, 0.7, 0.7)))
    mat.diffuse_color = (*col, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*col, 1)
    me.materials.append(mat)
    if part.get("smooth", False):
        for p in me.polygons:
            p.use_smooth = True
    report[part["name"]] = sum(len(p.vertices) - 2 for p in me.polygons)

report["total_tris"] = sum(v for v in report.values() if isinstance(v, int))
bpy.ops.wm.save_as_mainfile(filepath=str(out / "model.blend"))
bpy.ops.export_scene.gltf(filepath=str(out / "model.glb"))
(out / "build.json").write_text(json.dumps(report, indent=1))
print("BUILT", json.dumps(report))
