"""Make a game-ready static asset from an external (e.g. online image-to-3D) GLB.

blender -b --python tools/blender/run_script.py -- tools/blender/prep_static.py in.glb out.glb report.json \
    --tris N (--longest M | --height M) [--tex 1024]

Joins meshes, collapse-decimates to the triangle budget (keeps UVs, so no texture rebake), scales to the
real-world size, puts the origin at the base centre (floor at z=0), downsizes textures to --tex pixels and
exports a GLB. Writes a JSON report (input/output triangles, size, textures, seconds).
"""
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
src, out, rep_path = Path(argv[0]), Path(argv[1]), Path(argv[2])
opt = {"--tris": 6000, "--longest": 0.0, "--height": 0.0, "--tex": 1024}
for i, a in enumerate(argv):
    if a in opt:
        opt[a] = type(opt[a])(argv[i + 1])
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for o in bpy.data.objects:
    o.select_set(o in meshes)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
tris0 = sum(len(p.vertices) - 2 for p in obj.data.polygons)
# Online image-to-3D meshes split vertices along every UV seam; collapse cannot cross those splits and
# stalls ~30% over budget. Weld coincident vertices first (UVs are per face-corner, so they are kept).
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.remove_doubles(threshold=1e-6)
bpy.ops.object.mode_set(mode="OBJECT")
tri = obj.modifiers.new("tri", "TRIANGULATE")  # count what the exporter will write
bpy.ops.object.modifier_apply(modifier="tri")
if "--planar" in argv:  # hard-surface (cars, buildings): merge near-coplanar faces first, keeps panels flat
    m = obj.modifiers.new("plan", "DECIMATE")
    m.decimate_type, m.angle_limit, m.delimit = "DISSOLVE", math.radians(float(argv[argv.index("--planar") + 1])), {"UV"}
    bpy.ops.object.modifier_apply(modifier="plan")
    t = obj.modifiers.new("tri", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier="tri")
diag = max(obj.dimensions) or 1.0
welds = []
for i in range(8):  # collapse can land a little over the target: repeat until inside the budget
    n = len(obj.data.polygons)
    if n <= opt["--tris"]:
        break
    if i >= 3:
        # Still stuck: many tiny separate shells/cracks block collapse. Weld at a growing distance
        # (0.05%, 0.1%, 0.2% ... of the object size) so they can merge, then collapse again.
        d = diag * 0.0005 * 2 ** (i - 3)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.remove_doubles(threshold=d)
        bpy.ops.object.mode_set(mode="OBJECT")
        welds.append(round(d, 5))
    m = obj.modifiers.new("dec", "DECIMATE")
    m.ratio = opt["--tris"] * 0.98 / n
    bpy.ops.object.modifier_apply(modifier="dec")
    tri = obj.modifiers.new("tri", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier="tri")
bpy.ops.object.mode_set(mode="EDIT")  # collapse can leave zero-area slivers
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.dissolve_degenerate(threshold=1e-5)
bpy.ops.mesh.quads_convert_to_tris()
bpy.ops.object.mode_set(mode="OBJECT")
co = [v.co for v in obj.data.vertices]
lo = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
hi = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
size = hi - lo
s = opt["--height"] / size.z if opt["--height"] else (opt["--longest"] / max(size) if opt["--longest"] else 1.0)
off = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
for v in obj.data.vertices:
    v.co = (v.co - off) * s
obj.data.update()
tex = []
for img in bpy.data.images:
    w, h = img.size
    if max(w, h) > opt["--tex"]:
        k = opt["--tex"] / max(w, h)
        img.scale(round(w * k), round(h * k))
        img.pack()
    tex.append([img.name, *img.size])
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", use_selection=False)
rep = {"input": str(src), "output": str(out), "triangles_in": tris0,
       "triangles": sum(len(p.vertices) - 2 for p in obj.data.polygons),
       "size_m": [round(x * s, 3) for x in size], "scale": round(s, 4), "textures": tex,
       "seconds": round(time.time() - t0, 1), "extra_welds_m": welds}
rep_path.write_text(json.dumps(rep, indent=1))
print("prep_static:", json.dumps(rep))
