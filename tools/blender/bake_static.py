"""Low-poly game version of a dense static model by RETOPOLOGY + TEXTURE BAKE (for shapes collapse cannot reduce).

blender -b --python tools/blender/run_script.py -- tools/blender/bake_static.py in.glb out.glb report.json \
    --tris N (--longest M | --height M) [--tex 1024] [--voxel-div 160] [--normal]

Collapse decimation shreds intricate hard-surface models (a 490k-face motorbike at 7k: torn spikes, 2026-12-16).
Here the high model is voxel-remeshed (closed, clean manifold, resolution = longest side / --voxel-div), that
clean shell is collapse-decimated to the budget, UV-unwrapped (smart project) and its base colour (and, with
--normal, a tangent-space normal map) is baked from the original with Cycles (selected-to-active, small cage).
The topology changes, so textures are rebaked, never reused. Real-world scale, base-centre origin.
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
opt = {"--tris": 8000, "--longest": 0.0, "--height": 0.0, "--tex": 1024, "--voxel-div": 160}
for i, a in enumerate(argv):
    if a in opt:
        opt[a] = type(opt[a])(argv[i + 1])
want_normal = "--normal" in argv
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for o in bpy.data.objects:
    o.select_set(o in meshes)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
hi = bpy.context.view_layer.objects.active
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
tris_in = sum(len(p.vertices) - 2 for p in hi.data.polygons)

# Real size and base-centre origin on the HIGH model first, so the bake happens at final scale.
co = [v.co for v in hi.data.vertices]
lo_v = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
hi_v = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
size = hi_v - lo_v
s = opt["--height"] / size.z if opt["--height"] else (opt["--longest"] / max(size) if opt["--longest"] else 1.0)
off = Vector(((lo_v.x + hi_v.x) / 2, (lo_v.y + hi_v.y) / 2, lo_v.z))
for v in hi.data.vertices:
    v.co = (v.co - off) * s
hi.data.update()
longest = max(size) * s

# Low: voxel remesh -> collapse to budget.
low = hi.copy()
low.data = hi.data.copy()
low.name = "low"
bpy.context.collection.objects.link(low)
for m in list(low.modifiers):
    low.modifiers.remove(m)
low.data.materials.clear()
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = low
low.select_set(True)
rm = low.modifiers.new("rm", "REMESH")
rm.mode, rm.voxel_size, rm.use_remove_disconnected = "VOXEL", longest / opt["--voxel-div"], False
bpy.ops.object.modifier_apply(modifier="rm")
remesh_tris = len(low.data.polygons) * 2
tri = low.modifiers.new("tri", "TRIANGULATE")
bpy.ops.object.modifier_apply(modifier="tri")
for _ in range(5):
    n = len(low.data.polygons)
    if n <= opt["--tris"]:
        break
    m = low.modifiers.new("dec", "DECIMATE")
    m.ratio = opt["--tris"] * 0.98 / n
    bpy.ops.object.modifier_apply(modifier="dec")
    tri = low.modifiers.new("tri", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier="tri")
for p in low.data.polygons:
    p.use_smooth = True
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")

# Bake targets.
T = opt["--tex"]
mat = bpy.data.materials.new("baked")
mat.use_nodes = True
nt = mat.node_tree
bsdf = nt.nodes["Principled BSDF"]
img_c = bpy.data.images.new("baked_color", T, T)
n_c = nt.nodes.new("ShaderNodeTexImage")
n_c.image = img_c
nt.links.new(n_c.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.6
low.data.materials.append(mat)
scn = bpy.context.scene
scn.render.engine = "CYCLES"
scn.cycles.device = "GPU"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
except Exception:
    scn.cycles.device = "CPU"
scn.cycles.samples = 1
bk = scn.render.bake
bk.use_selected_to_active, bk.use_cage = True, False
bk.cage_extrusion = longest / opt["--voxel-div"] * 2
bk.max_ray_distance = longest / opt["--voxel-div"] * 6
bk.margin = 8
bpy.ops.object.select_all(action="DESELECT")
hi.select_set(True)
low.select_set(True)
bpy.context.view_layer.objects.active = low
nt.nodes.active = n_c
bk.use_pass_direct, bk.use_pass_indirect, bk.use_pass_color = False, False, True
t_b = time.time()
bpy.ops.object.bake(type="DIFFUSE")
baked = ["color"]
if want_normal:
    img_n = bpy.data.images.new("baked_normal", T, T)
    img_n.colorspace_settings.name = "Non-Color"
    n_n = nt.nodes.new("ShaderNodeTexImage")
    n_n.image = img_n
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.nodes.active = n_n
    bpy.ops.object.bake(type="NORMAL")
    nt.links.new(n_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    baked.append("normal")
bake_s = time.time() - t_b
for img in (img_c,) + ((img_n,) if want_normal else ()):
    img.pack()
bpy.data.objects.remove(hi, do_unlink=True)
bpy.ops.object.select_all(action="DESELECT")
low.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", use_selection=True)
rep = {"input": str(src), "output": str(out), "method": "voxel remesh + collapse + smart UV + Cycles bake",
       "triangles_in": tris_in, "remesh_triangles": remesh_tris, "triangles": len(low.data.polygons),
       "size_m": [round(x * s, 3) for x in size], "voxel_m": round(longest / opt["--voxel-div"], 4),
       "baked": baked, "texture_px": T, "bake_seconds": round(bake_s, 1), "seconds": round(time.time() - t0, 1)}
rep_path.write_text(json.dumps(rep, indent=1))
print("bake_static:", json.dumps(rep))
