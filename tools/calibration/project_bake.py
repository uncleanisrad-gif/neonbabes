"""Paint a model by projecting orthographic turnaround images onto it, then bake one UV texture.

blender -b --factory-startup --python-exit-code 1 --python tools/calibration/project_bake.py -- \
    IN.blend VIEWS_DIR OUT_DIR [--res 1024] [--views front,left,back,head_front,head_left]

Turnaround images: VIEWS_DIR/albedo_<view>.png with VIEWS_DIR/config.json (fixed ortho framing, render_views.py).
The right side uses the left image mirrored (symmetry assumption). For every face corner the weight of each view
is facing^4 x visibility (ray cast from the corner towards that camera against this model, so hidden areas are
not painted with whatever is in front of them) x the image's alpha; head views win inside their frame.
Writes OUT_DIR/model.blend, model.glb (texture embedded), albedo.png, bake.json.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, views, out = Path(argv[0]), Path(argv[1]), Path(argv[2])
res = int(argv[argv.index("--res") + 1]) if "--res" in argv else 1024
HEAD_PRI = float(argv[argv.index("--head-pri") + 1]) if "--head-pri" in argv else 50.0
MINF = float(argv[argv.index("--min-facing") + 1]) if "--min-facing" in argv else 0.0
MINF_HEAD = float(argv[argv.index("--min-facing-head") + 1]) if "--min-facing-head" in argv else MINF
EXP = float(argv[argv.index("--exp") + 1]) if "--exp" in argv else 8.0
use = (argv[argv.index("--views") + 1] if "--views" in argv else "front,left,back,head_front,head_left").split(",")
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads((views / "config.json").read_text())
AZ = {"front": -90, "back": 90, "left": 180, "right": 0}
cams = []  # (name, image, azimuth, center_z, ortho, mirror, priority)
for v in use:
    base = v.replace("head_", "")
    frame = cfg["head"] if v.startswith("head_") else cfg["body"]
    pri = HEAD_PRI if v.startswith("head_") else 1.0
    cams.append((v, v, AZ[base], frame["center_z"], frame["ortho"], False, pri))
    if base == "left":  # mirrored left image stands in for the unseen right side
        cams.append((v + "_mirror", v, AZ["right"], frame["center_z"], frame["ortho"], True, pri))

bpy.ops.wm.open_mainfile(filepath=str(src))
sc = bpy.context.scene
meshes = [o for o in sc.objects if o.type == "MESH"]
# one UV layout for the whole character: join a copy, smart-project, keep parts as one textured mesh
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
ob.name = "character"
me = ob.data
while me.uv_layers:
    me.uv_layers.remove(me.uv_layers[0])
me.uv_layers.new(name="UVMap")
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")

for _, v, *_ in cams:
    if not bpy.data.images.get(f"albedo_{v}.png"):
        bpy.data.images.load(str(views / f"albedo_{v}.png"))

depsgraph = bpy.context.evaluated_depsgraph_get()
mw = ob.matrix_world


def cam_frame(az):
    a = math.radians(az)
    d = Vector((math.cos(a), math.sin(a), 0))  # from centre towards the camera
    right = Vector((0, 0, 1)).cross(d).normalized()  # image right = forward x up = (-d) x Z = Z x d
    return d, right


# visibility per camera: ray cast towards the camera against this model. "--vis vertex" does it per vertex
# (cheap, but one hidden vertex dims a whole low-poly triangle); default "texel" does it per texel of a
# VIS_RES UV raster, so occlusion edges (hair over a cheek) fall where they really are.
VIS = argv[argv.index("--vis") + 1] if "--vis" in argv else "texel"
VIS_RES = 1024
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromObject(ob, depsgraph)  # object space; ob has identity transform after join (checked below)
assert all(abs(mw[i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4)), "join left a transform"
vis_imgs = []
if VIS == "vertex":
    vis = np.zeros((len(me.vertices), len(cams)), np.float32)
    nrm = [(mw.to_3x3() @ v.normal).normalized() for v in me.vertices]
    for ci, (name, v, az, cz, ortho, mirror, pri) in enumerate(cams):
        d, _ = cam_frame(az)
        for vi, vert in enumerate(me.vertices):
            p = mw @ vert.co
            hit, *_ = sc.ray_cast(depsgraph, p + nrm[vi] * 0.004 + d * 0.002, d, distance=20)
            vis[vi, ci] = 0.0 if hit else 1.0
    for k in range(0, len(cams), 4):
        a = me.color_attributes.new(f"vis{k // 4}", "FLOAT_COLOR", "POINT")
        block = np.ones((len(me.vertices), 4), np.float32)
        block[:, :min(4, len(cams) - k)] = vis[:, k:k + 4]
        a.data.foreach_set("color", block.ravel())
    painted = float((vis.max(1) > 0).mean())
else:
    me.calc_loop_triangles()
    R = VIS_RES
    uvl = me.uv_layers["UVMap"].data
    vis = np.ones((R, R, len(cams)), np.float32)
    covered = 0
    dirs = [cam_frame(c[2])[0] for c in cams]
    for tri in me.loop_triangles:
        uv = np.array([uvl[li].uv[:] for li in tri.loops]) * R - 0.5
        P = np.array([me.vertices[vi].co[:] for vi in tri.vertices])
        n = Vector(tri.normal)
        x0, y0 = np.floor(uv.min(0)).astype(int)
        x1, y1 = np.ceil(uv.max(0)).astype(int)
        xs, ys = np.meshgrid(np.arange(max(0, x0), min(R, x1 + 1)), np.arange(max(0, y0), min(R, y1 + 1)))
        q = np.stack([xs.ravel(), ys.ravel()], 1).astype(float)
        a, b, c = uv
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-12:
            continue
        w0 = ((b[1] - c[1]) * (q[:, 0] - c[0]) + (c[0] - b[0]) * (q[:, 1] - c[1])) / den
        w1 = ((c[1] - a[1]) * (q[:, 0] - c[0]) + (a[0] - c[0]) * (q[:, 1] - c[1])) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)  # slight dilation so edges are covered
        if not inside.any():
            continue
        pos = (np.c_[w0, w1, w2][inside] @ P)
        px, py = q[inside, 0].astype(int), q[inside, 1].astype(int)
        covered += len(px)
        facing = [n.dot(d) > 0.05 for d in dirs]
        for ci, d in enumerate(dirs):
            if not facing[ci]:
                continue
            off = n * 0.004 + d * 0.002
            for k in range(len(px)):
                hit = bvh.ray_cast(Vector(pos[k]) + off, d, 20.0)[0]
                if hit is not None:
                    vis[py[k], px[k], ci] = 0.0
    painted = covered / (R * R)
    for k in range(0, len(cams), 4):
        img = bpy.data.images.new(f"vis{k // 4}", R, R, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        block = np.ones((R, R, 4), np.float32)
        block[..., :min(4, len(cams) - k)] = vis[..., k:k + 4]
        img.pixels.foreach_set(block.ravel())
        vis_imgs.append(img)

# shader: each camera projects its image by world position (orthographic), weighted per pixel by
# facing^4 x priority x visibility x image alpha; normalised sum -> emission, baked into the UV texture
tex = bpy.data.images.new("albedo", res, res)
mat = bpy.data.materials.new("character")
mat.use_nodes = True
nt = mat.node_tree
for nd in list(nt.nodes):
    nt.nodes.remove(nd)
N = nt.nodes.new
L = nt.links.new
geo = N("ShaderNodeNewGeometry")


def vmath(op, a, b=None, val=None):
    n = N("ShaderNodeVectorMath")
    n.operation = op
    L(a, n.inputs[0])
    if b is not None:
        L(b, n.inputs[1])
    if val is not None:
        n.inputs[1].default_value = val
    return n


def math_(op, a, b=None, val=None):
    n = N("ShaderNodeMath")
    n.operation = op
    if isinstance(a, (int, float)):
        n.inputs[0].default_value = a
    else:
        L(a, n.inputs[0])
    if b is not None:
        L(b, n.inputs[1])
    elif val is not None:
        n.inputs[1].default_value = val
    return n


num, den = None, None
for ci, (name, v, az, cz, ortho, mirror, pri) in enumerate(cams):
    d, right = cam_frame(az)
    if mirror:
        right = cam_frame(AZ["left"])[1]
        right = Vector((-right.x, right.y, right.z))
    u = math_("ADD", vmath("DOT_PRODUCT", geo.outputs["Position"], val=right / ortho).outputs["Value"], val=0.5)
    sepz = N("ShaderNodeSeparateXYZ")
    L(geo.outputs["Position"], sepz.inputs[0])
    vv = math_("MULTIPLY_ADD", sepz.outputs["Z"])
    vv.inputs[1].default_value = 1 / ortho
    vv.inputs[2].default_value = 0.5 - cz / ortho
    uv = N("ShaderNodeCombineXYZ")
    L(u.outputs[0], uv.inputs[0])
    L(vv.outputs[0], uv.inputs[1])
    it = N("ShaderNodeTexImage")
    it.image = bpy.data.images.get(f"albedo_{v}.png") or bpy.data.images.load(str(views / f"albedo_{v}.png"))
    it.extension = "CLIP"
    it.interpolation = "Linear"
    L(uv.outputs[0], it.inputs["Vector"])
    # facing remapped so a view only paints surfaces that clearly face it: (dot - MINF) / (1 - MINF), clamped
    dotn = vmath("DOT_PRODUCT", geo.outputs["Normal"], val=d).outputs["Value"]
    mf = MINF_HEAD if v.startswith("head_") else MINF  # close-ups carry fine detail: stricter hand-off
    remap = math_("MULTIPLY_ADD", dotn)
    remap.inputs[1].default_value = 1 / (1 - mf)
    remap.inputs[2].default_value = -mf / (1 - mf)
    face = math_("POWER", math_("MAXIMUM", remap.outputs[0], val=0.0).outputs[0], val=EXP)
    if VIS == "vertex":
        va = N("ShaderNodeVertexColor")
        va.layer_name = f"vis{ci // 4}"
    else:
        va = N("ShaderNodeTexImage")
        va.image = vis_imgs[ci // 4]
        va.interpolation = "Linear"
        uvn = N("ShaderNodeUVMap")
        uvn.uv_map = "UVMap"
        L(uvn.outputs["UV"], va.inputs["Vector"])
    sep = N("ShaderNodeSeparateColor")
    L(va.outputs["Color"], sep.inputs[0])
    ch = sep.outputs[ci % 4] if ci % 4 < 3 else va.outputs["Alpha"]
    w = math_("MULTIPLY", math_("MULTIPLY", face.outputs[0], ch).outputs[0], it.outputs["Alpha"])
    w = math_("MULTIPLY", w.outputs[0], val=pri)
    wc = vmath("SCALE", it.outputs["Color"])
    L(w.outputs[0], wc.inputs["Scale"])
    num = wc if num is None else vmath("ADD", num.outputs[0], wc.outputs[0])
    den = w if den is None else math_("ADD", den.outputs[0], w.outputs[0])
den_safe = math_("MAXIMUM", den.outputs[0], val=1e-4)
inv = math_("DIVIDE", 1.0, den_safe.outputs[0])
colr = vmath("SCALE", num.outputs[0])
L(inv.outputs[0], colr.inputs["Scale"])
em = N("ShaderNodeEmission")
L(colr.outputs[0], em.inputs["Color"])
o_ = N("ShaderNodeOutputMaterial")
L(em.outputs["Emission"], o_.inputs["Surface"])
ti = N("ShaderNodeTexImage")
ti.image = tex
nt.nodes.active = ti
me.materials.clear()
me.materials.append(mat)
sc.render.engine = "CYCLES"
sc.cycles.samples = 1
sc.render.bake.margin = 4
bpy.ops.object.bake(type="EMIT")
tex.filepath_raw = str(out / "albedo.png")
tex.file_format = "PNG"
tex.save()

# final material: texture -> principled base colour (what the game and the comparison read)
for nd in list(nt.nodes):
    if nd != ti:
        nt.nodes.remove(nd)
bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
o_ = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(ti.outputs["Color"], bs.inputs["Base Color"])
nt.links.new(bs.outputs["BSDF"], o_.inputs["Surface"])
for a in [a.name for a in me.color_attributes]:
    me.color_attributes.remove(me.color_attributes[a])
tex.pack()
bpy.ops.wm.save_as_mainfile(filepath=str(out / "model.blend"))
bpy.ops.export_scene.gltf(filepath=str(out / "model.glb"))
(out / "bake.json").write_text(json.dumps({"views": [c[0] for c in cams], "res": res, "verts_visible_somewhere": painted}))
print("BAKED", json.dumps({"verts_visible_somewhere": round(painted, 3)}))
