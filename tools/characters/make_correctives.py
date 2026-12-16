"""Pose-space joint corrective shape keys for a game rig (technique: angle-named joint correctives, as in many
commercial character bases). Real-time engines skin with linear blend skinning (LBS), which collapses elbows and
knees. For each joint we bend it, take Blender's dual-quaternion (volume-preserving) result as the target, convert
the posed difference back to rest space per vertex, and store it as a shape key named "<joint>_<angle>". The game
drives the key by the joint angle (weight = angle / key angle). Garment meshes skinned to the same bones get the
same key, so clothes follow the body.

blender -b --factory-startup --python-exit-code 1 --python tools/characters/make_correctives.py -- IN.glb OUT_DIR

Writes OUT_DIR/correctives.json (volume metrics), OUT_DIR/with_correctives.glb, and close-up renders
OUT_DIR/joint_<name>.png (columns: rest, LBS bent, LBS + corrective, dual-quaternion target).
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = Path(argv[0]), Path(argv[1])
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
sc = bpy.context.scene
arm = next(o for o in sc.objects if o.type == "ARMATURE")
for a in bpy.data.actions:
    pass
if arm.animation_data:
    arm.animation_data.action = None
meshes = [o for o in sc.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
names = [b.name for b in arm.data.bones]


def find(*keys):
    for b in names:
        if all(k.lower() in b.lower() for k in keys):
            return b
    raise SystemExit(f"bone not found: {keys}")


# joint: bone to rotate, world rotation axis, angle (deg). Character faces -Y (glTF import); left side is +X.
JOINTS = [
    ("elbow_L", find("L_LowerArm"), Vector((0, 0, -1)), 110),
    ("elbow_R", find("R_LowerArm"), Vector((0, 0, 1)), 110),
    ("knee_L", find("L_LowerLeg"), Vector((1, 0, 0)), 110),
    ("knee_R", find("R_LowerLeg"), Vector((1, 0, 0)), 110),
]


def reset_pose():
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def bend(bone, axis, deg):
    pb = arm.pose.bones[bone]
    head = pb.head.copy()  # armature space
    ax = (arm.matrix_world.to_3x3().inverted() @ axis).normalized()
    R = Matrix.Translation(head) @ Matrix.Rotation(math.radians(deg), 4, ax) @ Matrix.Translation(-head)
    pb.matrix = R @ pb.matrix
    bpy.context.view_layer.update()


def evaluated(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    co = np.array([v.co for v in me.vertices])
    e.to_mesh_clear()
    return co


def set_dqs(flag):
    for o in meshes:
        for m in o.modifiers:
            if m.type == "ARMATURE":
                m.use_deform_preserve_volume = flag
    bpy.context.view_layer.update()


def blend_mats(o):
    """Per-vertex LBS matrix (mesh object space) for the current pose, with Blender's weight normalisation."""
    mw, mwi = o.matrix_world, o.matrix_world.inverted()
    aw, awi = arm.matrix_world, arm.matrix_world.inverted()
    bm = {}
    for g in o.vertex_groups:
        if g.name in arm.pose.bones and arm.data.bones[g.name].use_deform:
            pb = arm.pose.bones[g.name]
            bm[g.index] = np.array(mwi @ aw @ pb.matrix @ arm.data.bones[g.name].matrix_local.inverted() @ awi @ mw)
    n = len(o.data.vertices)
    M = np.zeros((n, 4, 4))
    tot = np.zeros(n)
    for v in o.data.vertices:
        for g in v.groups:
            if g.group in bm and g.weight > 0:
                M[v.index] += g.weight * bm[g.group]
                tot[v.index] += g.weight
    ok = tot > 1e-6
    M[ok] /= tot[ok, None, None]
    M[~ok] = np.eye(4)
    return M


def rest_co(o):
    return np.array([v.co for v in o.data.vertices])


def thickness(co, joint_head, a_dir, b_dir, sel):
    """Mean distance of selected vertices from the two bone axes meeting at the joint (min of the two)."""
    p = co[sel] - joint_head
    d = []
    for u in (a_dir, b_dir):
        u = u / np.linalg.norm(u)
        t = np.clip(p @ u, 0, None)
        d.append(np.linalg.norm(p - t[:, None] * u, axis=1))
    return float(np.mean(np.minimum(*d)))


# shape keys need a basis
for o in meshes:
    if not o.data.shape_keys:
        o.shape_key_add(name="Basis", from_mix=False)

report = {"source": str(src), "joints": {}}
for jname, bone, axis, deg in JOINTS:
    reset_pose()
    pb = arm.pose.bones[bone]
    parent = pb.parent
    jh_world = arm.matrix_world @ pb.head
    entry = {"bone": bone, "angle_deg": deg, "meshes": {}}
    for o in meshes:
        rest = rest_co(o)
        mwi = o.matrix_world.inverted()
        jh = np.array(mwi @ jh_world)
        # vertices near the joint (12 cm) that this joint's bones actually move
        gids = {g.index for g in o.vertex_groups if g.name in (bone, parent.name if parent else "")}
        near = np.linalg.norm(rest - jh, axis=1) < 0.12
        moved = np.array([any(g.group in gids and g.weight > 0.01 for g in v.groups) for v in o.data.vertices])
        sel = near & moved
        if sel.sum() < 20:
            continue
        up_dir = np.array(mwi.to_3x3() @ (arm.matrix_world.to_3x3() @ (parent.head - parent.tail))) if parent else None
        lo_dir_rest = np.array(mwi.to_3x3() @ (arm.matrix_world.to_3x3() @ (pb.tail - pb.head)))
        set_dqs(False)
        reset_pose()
        lbs_rest = evaluated(o)
        t_rest = thickness(lbs_rest, jh, up_dir, lo_dir_rest, sel)
        bend(bone, axis, deg)
        lo_dir = np.array(mwi.to_3x3() @ (arm.matrix_world.to_3x3() @ (arm.pose.bones[bone].tail - arm.pose.bones[bone].head)))
        lbs = evaluated(o)
        M = blend_mats(o)
        check = np.einsum("nij,nj->ni", M, np.c_[rest, np.ones(len(rest))])[:, :3]
        model_err = float(np.abs(check[sel] - lbs[sel]).max())
        set_dqs(True)
        dqs = evaluated(o)
        set_dqs(False)
        # corrective = rest-space delta that makes LBS land on the DQS target, faded out beyond 12 cm
        fall = np.clip((0.12 - np.linalg.norm(rest - jh, axis=1)) / 0.04, 0, 1) * sel
        target = lbs + (dqs - lbs) * fall[:, None]
        Minv = np.linalg.inv(M)
        rest_target = np.einsum("nij,nj->ni", Minv, np.c_[target, np.ones(len(rest))])[:, :3]
        delta = rest_target - rest
        key = o.shape_key_add(name=f"{jname}_{deg}", from_mix=False)
        key.data.foreach_set("co", (rest + delta).astype(np.float32).ravel())
        key.value = 1.0
        bpy.context.view_layer.update()
        fixed = evaluated(o)
        key.value = 0.0
        # half-angle check: key at 0.5 weight
        reset_pose()
        bend(bone, axis, deg / 2)
        lbs_h = evaluated(o)
        key.value = 0.5
        bpy.context.view_layer.update()
        fixed_h = evaluated(o)
        key.value = 0.0
        set_dqs(True)
        dqs_h = evaluated(o)
        set_dqs(False)
        lo_dir_h = np.array(mwi.to_3x3() @ (arm.matrix_world.to_3x3() @ (arm.pose.bones[bone].tail - arm.pose.bones[bone].head)))
        r = lambda c, ld: round(thickness(c, jh, up_dir, ld, sel) / t_rest, 3)
        entry["meshes"][o.name] = {
            "verts_in_joint": int(sel.sum()), "lbs_model_max_err_mm": round(model_err * 1000, 3),
            "max_delta_mm": round(float(np.linalg.norm(delta, axis=1).max()) * 1000, 1),
            f"thickness_ratio_{deg}": {"lbs": r(lbs, lo_dir), "lbs+corrective": r(fixed, lo_dir), "dqs_target": r(dqs, lo_dir)},
            f"thickness_ratio_{deg // 2}_key_half": {"lbs": r(lbs_h, lo_dir_h), "lbs+corrective": r(fixed_h, lo_dir_h),
                                                    "dqs_target": r(dqs_h, lo_dir_h)},
            "dqs_gap_mm_at_full": round(float(np.linalg.norm(fixed[sel] - dqs[sel], axis=1).mean()) * 1000, 2)}
        # renders (elbow/knee close-up): rest, LBS bent, LBS+key, DQS
        frames = []
        for label, pose_deg, kv, dq in (("rest", 0, 0, False), ("LBS bent", deg, 0, False),
                                         ("LBS + corrective", deg, 1, False), ("DQS target", deg, 0, True)):
            reset_pose()
            if pose_deg:
                bend(bone, axis, pose_deg)
            key.value = kv
            set_dqs(dq)
            frames.append(label)
            cam = sc.camera
            if cam is None:
                cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
                sc.collection.objects.link(cam)
                sc.camera = cam
                cam.data.type = "ORTHO"
                sc.render.engine = "BLENDER_WORKBENCH"
                sc.display.shading.light = "STUDIO"
                sc.display.shading.color_type = "SINGLE"
                sc.display.shading.single_color = (0.75, 0.75, 0.78)
                sc.display.shading.show_cavity = True
                sc.render.resolution_x = sc.render.resolution_y = 512
                sc.render.film_transparent = True
            view = Vector((0, 0, 1)) if jname.startswith("elbow") else Vector((1 if jname.endswith("L") else -1, 0, 0))
            cam.location = jh_world + view * 3
            cam.rotation_euler = (-view).to_track_quat("-Z", "Y").to_euler()
            cam.data.ortho_scale = 0.32
            cam.data.clip_end = 10
            sc.render.filepath = str(out / f"_{jname}_{len(frames)}.png")
            bpy.ops.render.render(write_still=True)
            key.value = 0
            set_dqs(False)
        break  # body mesh only for renders/metrics of this joint (first mesh with enough joint vertices)
    report["joints"][jname] = entry
    # same key on every other skinned mesh (garment layers): repeat the delta computation without renders
    for o in meshes:
        if o.name in entry["meshes"] or (o.data.shape_keys and f"{jname}_{deg}" in o.data.shape_keys.key_blocks):
            continue
        rest = rest_co(o)
        reset_pose()
        bend(bone, axis, deg)
        set_dqs(False)
        lbs = evaluated(o)
        M = blend_mats(o)
        set_dqs(True)
        dqs = evaluated(o)
        set_dqs(False)
        jh = np.array(o.matrix_world.inverted() @ jh_world)
        fall = np.clip((0.12 - np.linalg.norm(rest - jh, axis=1)) / 0.04, 0, 1)
        if (np.linalg.norm(dqs - lbs, axis=1) * fall).max() < 1e-4:
            continue
        target = lbs + (dqs - lbs) * fall[:, None]
        rt = np.einsum("nij,nj->ni", np.linalg.inv(M), np.c_[target, np.ones(len(rest))])[:, :3]
        k = o.shape_key_add(name=f"{jname}_{deg}", from_mix=False)
        k.data.foreach_set("co", rt.astype(np.float32).ravel())
        entry.setdefault("garment_layers", []).append(o.name)
reset_pose()
(out / "correctives.json").write_text(json.dumps(report, indent=1))
bpy.ops.export_scene.gltf(filepath=str(out / "with_correctives.glb"), export_format="GLB", export_morph=True,
                          export_animations=True)
print("CORRECTIVES", json.dumps({j: {m: v[f"thickness_ratio_{JOINTS[0][3]}"] for m, v in e["meshes"].items()}
                                 for j, e in report["joints"].items()}))
