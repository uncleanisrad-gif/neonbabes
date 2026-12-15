"""Rig a static humanoid mesh (e.g. from image-to-3D) with a game skeleton, by script.

    blender -b --python tools/blender/run_script.py -- tools/blender/autorig_humanoid.py IN.glb OUT.glb REPORT.json [height_m] [triangle_budget]

Assumes an upright character facing -Y (Blender front) in a T- or A-pose with legs apart,
which is what the concept prompt asks for. Steps:
  1. Join meshes, scale to height, feet on the floor, centred.
  2. Find landmarks by slicing the mesh horizontally: two leg columns low down, a torso
     column with two arm columns beside it higher up. Arm and leg lines are fitted to those.
  3. Build a 22-bone humanoid skeleton on those landmarks.
  4. Skin with Blender's automatic (heat) weights; if any vertex ends up unweighted,
     weight a voxel-remeshed proxy instead and transfer its weights to the real mesh.
  5. Export a skinned GLB and a JSON report (landmarks, method, unweighted count).
Exit code 0 = rigged; 1 = could not find a humanoid layout (the report says why).
"""
import bpy
import bmesh
import json
import sys
import time
from pathlib import Path
from mathutils import Matrix, Vector

src, out, report_path = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
target_h = float(sys.argv[4]) if len(sys.argv) > 4 else 1.65
tri_budget = int(sys.argv[5]) if len(sys.argv) > 5 else 40000
t0 = time.time()
report = {"input": str(src), "ok": False}


def fail(msg):
    report["error"] = msg
    report_path.write_text(json.dumps(report, indent=2))
    print("AUTORIG FAILED:", msg)
    sys.exit(1)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
for o in [o for o in bpy.data.objects if o.type != "MESH"]:
    bpy.data.objects.remove(o)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
if not meshes:
    fail("no mesh in input")
for o in meshes:
    o.modifiers.clear()
    o.data.shape_keys and o.shape_key_clear()
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
body = bpy.context.view_layer.objects.active
body.parent = None
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
body.name = "Body"
tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
report["input_triangles"] = tris
if tris > tri_budget:
    # Image-to-3D meshes are dense; collapse decimation keeps UVs (no texture rebake needed).
    # Weld the vertex splits along UV seams first, or collapse stalls well over budget (prep_static, 2026-12-16).
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(body.data)
    bm.free()
    for _ in range(4):
        n = len(body.data.polygons)
        if n <= tri_budget:
            break
        dec = body.modifiers.new("decimate", "DECIMATE")
        dec.ratio = tri_budget * 0.98 / n
        bpy.ops.object.modifier_apply(modifier="decimate")
        bm = bmesh.new()
        bm.from_mesh(body.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(body.data)
        bm.free()
    report["decimated_to"] = len(body.data.polygons)

# Clean degenerate (near-zero-area) faces. Safe here: the mesh is still static, with no
# skin weights or shape keys that could be damaged.
bm = bmesh.new()
bm.from_mesh(body.data)
before = len(bm.faces)
bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-4)
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-9], context="FACES")
bm.to_mesh(body.data)
bm.free()
report["degenerate_faces_removed"] = before - len(body.data.polygons)

# 1. normalise: height, floor, centre
co = [v.co.copy() for v in body.data.vertices]
lo = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
hi = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
if hi.z - lo.z < max(hi.x - lo.x, hi.y - lo.y) * 0.8:
    fail("mesh is not upright (wider than tall)")
s = target_h / (hi.z - lo.z)
off = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
body.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation(-off))
body.data.update()
bpy.context.view_layer.update()
H = target_h
P = [v.co.copy() for v in body.data.vertices]


def clusters(z0, z1, gap=0.025):
    """Split the vertices in a horizontal band into side-by-side columns along X."""
    xs = sorted((p.x, p) for p in P if z0 <= p.z < z1)
    groups, cur = [], []
    for x, p in xs:
        if cur and x - cur[-1].x > gap:
            groups.append(cur)
            cur = []
        cur.append(p)
    if cur:
        groups.append(cur)
    return [g for g in groups if len(g) > 8]


def centre(pts):
    return sum(pts, Vector()) / len(pts)


# 2a. legs: two columns in the lower body. Crotch = highest band that still has two.
leg_l, leg_r, crotch = [], [], None
for i in range(4, 60):
    z = H * i / 120
    g = clusters(z, z + H / 120)
    sides = [c for c in g if abs(centre(c).x) > 0.02]
    left = [c for c in sides if centre(c).x > 0]
    right = [c for c in sides if centre(c).x < 0]
    if left and right:
        leg_l.append(centre(max(left, key=len)))
        leg_r.append(centre(max(right, key=len)))
        crotch = z
    elif crotch is not None and z > H * 0.3:
        break
if crotch is None or crotch < H * 0.25:
    report["warning_legs"] = "legs not separable (long skirt or legs together); using proportions"
    crotch = H * 0.47
    leg_l = [Vector((0.09 * H / 1.65, 0, z * H)) for z in (0.05, 0.25, 0.45)]
    leg_r = [Vector((-p.x, p.y, p.z)) for p in leg_l]
foot_x = {"L": leg_l[0].x, "R": leg_r[0].x}
hip_x = {"L": leg_l[-1].x, "R": leg_r[-1].x}

# 2b. arms: columns beside the torso between crotch and shoulder height.
arm = {"L": [], "R": []}
for i in range(int(crotch / H * 120), 104):
    z = H * i / 120
    g = clusters(z, z + H / 120)
    if len(g) < 3:
        continue
    g.sort(key=lambda c: centre(c).x)
    for side, c in (("R", g[0]), ("L", g[-1])):
        x = centre(c).x
        if (x > 0) == (side == "L") and abs(x) > 0.12 * H / 1.65:
            arm[side].extend(c)
for side in "LR":
    if len(arm[side]) < 40:
        fail(f"could not find the {side} arm apart from the torso (arms must not touch the body)")
landmarks = {}
for side, sign in (("L", 1), ("R", -1)):
    pts = arm[side]
    tip = max(pts, key=lambda p: abs(p.x))           # hand tip: furthest out
    top = max(pts, key=lambda p: p.z - abs(p.x) * 0.2)
    torso_edge = min(abs(p.x) for p in pts)
    # Sleeves / off-shoulder clothing merge the upper arm with the torso, so the arm cluster can start well
    # below the real shoulder: never put the shoulder lower than anime-adult proportions (~0.80 H).
    shoulder = Vector((sign * max(torso_edge, 0.12 * H / 1.65) * 0.85, 0, max(top.z - 0.02 * H, 0.80 * H)))
    report.setdefault("shoulder_from_proportion", {})[side] = top.z - 0.02 * H < 0.80 * H
    d = tip - shoulder
    landmarks[side] = {"shoulder": shoulder, "elbow": shoulder + d * 0.45, "wrist": shoulder + d * 0.82, "tip": tip}
    if d.length < 0.25 * H:
        fail(f"{side} arm too short ({d.length:.2f} m); arms probably merged with the body")

shoulder_z = (landmarks["L"]["shoulder"].z + landmarks["R"]["shoulder"].z) / 2
head_top = H
neck_z = shoulder_z + 0.04 * H
report["landmarks"] = {"crotch": crotch, "shoulder_z": shoulder_z,
                       "arm_droop_deg": [round(__import__("math").degrees(__import__("math").atan2(
                           landmarks[s]["shoulder"].z - landmarks[s]["tip"].z, abs(landmarks[s]["tip"].x - landmarks[s]["shoulder"].x))), 1) for s in "LR"]}

# 3. skeleton
bpy.ops.object.armature_add(enter_editmode=True, location=(0, 0, 0))
rig = bpy.context.object
rig.name = "Armature"
rig.data.name = "Armature"
eb = rig.data.edit_bones
eb.remove(eb[0])


def bone(name, head, tail, parent=None, connect=False):
    b = eb.new(name)
    b.head, b.tail = Vector(head), Vector(tail)
    if parent:
        b.parent = eb[parent]
        b.use_connect = connect
    return b


hip_z = crotch + 0.06 * H
bone("hips", (0, 0, hip_z), (0, 0, hip_z + 0.08 * H))
bone("spine", (0, 0, hip_z + 0.08 * H), (0, 0, hip_z + 0.17 * H), "hips", True)
bone("chest", (0, 0, hip_z + 0.17 * H), (0, 0, neck_z - 0.02 * H), "spine", True)
bone("neck", (0, 0, neck_z - 0.02 * H), (0, 0, neck_z + 0.05 * H), "chest", True)
bone("head", (0, 0, neck_z + 0.05 * H), (0, 0, head_top), "neck", True)
for side, sign in (("L", 1), ("R", -1)):
    L = landmarks[side]
    bone(f"shoulder.{side}", (sign * 0.02 * H, 0, L["shoulder"].z), L["shoulder"], "chest")
    bone(f"upper_arm.{side}", L["shoulder"], L["elbow"], f"shoulder.{side}", True)
    bone(f"forearm.{side}", L["elbow"], L["wrist"], f"upper_arm.{side}", True)
    bone(f"hand.{side}", L["wrist"], L["tip"], f"forearm.{side}", True)
    hx, fx = hip_x[side], foot_x[side]
    knee = Vector(((hx + fx) / 2, -0.01 * H, (hip_z + 0.045 * H) / 2))
    ankle = Vector((fx, 0.0, 0.045 * H))
    bone(f"thigh.{side}", (hx, 0, hip_z - 0.02 * H), knee, "hips")
    bone(f"shin.{side}", knee, ankle, f"thigh.{side}", True)
    bone(f"foot.{side}", ankle, (fx, -0.08 * H, 0.01 * H), f"shin.{side}", True)
for b in eb:  # roll: consistent so animation axes behave on both sides
    b.roll = 0.0
bpy.ops.object.mode_set(mode="OBJECT")

# 4. skinning
def weigh(target):
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")


def unweighted(obj):
    names = {b.name for b in rig.data.bones}
    idx = {g.index for g in obj.vertex_groups if g.name in names}
    return sum(1 for v in obj.data.vertices if not any(g.group in idx and g.weight > 1e-4 for g in v.groups))


weigh(body)
method = "heat"
missing = unweighted(body)
report["heat_unweighted"] = missing
if missing:
    # Heat weighting fails on non-manifold or self-intersecting meshes: weigh a clean
    # voxel proxy instead and copy the weights across.
    for g in list(body.vertex_groups):
        body.vertex_groups.remove(g)
    proxy = body.copy()
    proxy.data = body.data.copy()
    bpy.context.collection.objects.link(proxy)
    proxy.modifiers.clear()
    rm = proxy.modifiers.new("remesh", "REMESH")
    rm.mode, rm.voxel_size = "VOXEL", 0.012
    bpy.context.view_layer.objects.active = proxy
    bpy.ops.object.modifier_apply(modifier="remesh")
    # Layered clothing leaves hidden inner shells after remeshing; the heat solver fails
    # on the whole mesh if any island can't "see" a bone. Keep only the outer shell.
    bm = bmesh.new()
    bm.from_mesh(proxy.data)
    seen, islands = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, isl = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            isl.append(x)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        islands.append(isl)
    islands.sort(key=len, reverse=True)
    report["proxy_islands_removed"] = len(islands) - 1
    bmesh.ops.delete(bm, geom=[v for isl in islands[1:] for v in isl], context="VERTS")
    bm.to_mesh(proxy.data)
    bm.free()
    weigh(proxy)
    counts = {g.name: 0 for g in proxy.vertex_groups}
    for v in proxy.data.vertices:
        for g in v.groups:
            if g.weight > 1e-4:
                counts[proxy.vertex_groups[g.group].name] += 1
    report["proxy_vertices"] = len(proxy.data.vertices)
    report["proxy_bone_vertices"] = counts
    for b in rig.data.bones:
        body.vertex_groups.new(name=b.name)
    dt = body.modifiers.new("dt", "DATA_TRANSFER")
    dt.object, dt.use_vert_data = proxy, True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src, dt.layers_vgroup_select_dst = "ALL", "NAME"
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_move_to_index(modifier="dt", index=0)
    bpy.ops.object.modifier_apply(modifier="dt")
    bpy.data.objects.remove(proxy)
    method = "voxel_proxy_transfer"
    missing = unweighted(body)
bpy.context.view_layer.objects.active = body
bpy.ops.object.vertex_group_normalize_all(lock_active=False)

report.update({"ok": missing == 0, "weight_method": method, "unweighted_vertices": missing,
               "vertices": len(body.data.vertices), "bones": len(rig.data.bones),
               "seconds": round(time.time() - t0, 1)})
if missing:
    fail(f"{missing} vertices still unweighted after proxy transfer")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", use_selection=True)
report_path.write_text(json.dumps(report, indent=2, default=str))
print("AUTORIG OK", json.dumps(report, default=str))
