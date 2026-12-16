"""Retarget animation clips from one rigged GLB onto a rigged character .blend, by bone direction.

blender -b --factory-startup --python-exit-code 1 --python tools/blender/retarget.py -- target.blend source.glb map.json out_dir

map.json: {"root": ["src_hips", "tgt_hips"],
           "bones": [["src_bone", "tgt_bone"] or ["src_from_bone", "src_to_bone", "tgt_bone"], ...],
           "actions": ["idle", ["run", "walk"]]}   (a pair exports the source clip under a new name)
Every mapped target limb (its joint to the next mapped joint) is rotated so that it points where its source bone (or the source chain from
src_from_bone's head to src_to_bone's tail) points in that frame; this works across different rest poses (an A-pose
source onto a T-pose target). Twist about the bone axis is not carried. The root also copies the source's rotation
change from rest and its height-scaled translation. Unmapped bones (fingers, hair, spring bones) keep their rest
pose. Saves character.blend, character.glb (all clips) and retarget_report.json in out_dir.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
tgt_path, src_path, map_path, out = (Path(a).resolve() for a in argv[:4])
spec = json.loads(map_path.read_text())
out.mkdir(parents=True, exist_ok=False)

bpy.ops.wm.open_mainfile(filepath=str(tgt_path))
tgt = next(o for o in bpy.data.objects if o.type == "ARMATURE")
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(src_path))
imported = [o for o in bpy.data.objects if o not in before]
src = next(o for o in imported if o.type == "ARMATURE")
scene = bpy.context.scene

missing = [n for pair in spec["bones"] for n in pair[:-1] if n not in src.data.bones]
missing += [pair[-1] for pair in spec["bones"] if pair[-1] not in tgt.data.bones]
missing += [n for n, a in zip(spec["root"], (src, tgt)) if n not in a.data.bones]
if missing:
    raise SystemExit(f"unknown bones: {missing}")


def depth(name):
    b, d = tgt.data.bones[name], 0
    while b.parent:
        b, d = b.parent, d + 1
    return d


src_w = src.matrix_world.to_3x3()
tgt_wi = tgt.matrix_world.to_3x3().inverted()
chains = sorted(spec["bones"], key=lambda p: depth(p[-1]))
mapped = {p[-1] for p in chains} | {spec["root"][1]}


def anatomical_rest(pair):
    """Rest direction of the limb in target armature space. Importers may give glTF bones arbitrary tails (VRoid
    bones all point up), so measure from this joint to the next mapped joint below it; end bones (hand, head,
    toe) take the source bone's rest direction instead."""
    bone = tgt.data.bones[pair[-1]]
    todo = list(bone.children)
    while todo:
        c = todo.pop(0)
        if c.name in mapped:
            return c.head_local - bone.head_local
        todo.extend(c.children)
    a = src.data.bones[pair[0]]
    z = src.data.bones[pair[1]] if len(pair) == 3 else a
    return tgt_wi @ (src_w @ (z.tail_local - a.head_local))


# "spread": [{"bones": [...], "axis": "Y", "deg": d}] turns those limbs' directions rigidly about a target-space axis,
# e.g. swinging arms away from a wider torso than the source's so the hands stop passing through the body.
spread = {}
for sp_rule in spec.get("spread", []):
    for name in sp_rule["bones"]:
        spread[name] = Matrix.Rotation(math.radians(sp_rule["deg"]), 3, sp_rule.get("axis", "Y"))
rest_dir = {p[-1]: tgt.data.bones[p[-1]].matrix_local.to_3x3().inverted() @ anatomical_rest(p) for p in chains}
s_root, t_root = spec["root"]
s_h = src.data.bones[s_root].head_local.z
t_h = tgt.data.bones[t_root].head_local.z
scale = t_h / s_h
s_rest = src.matrix_world @ src.data.bones[s_root].matrix_local
t_rest = tgt.data.bones[t_root].matrix_local

report = {"source": str(src_path), "target": str(tgt_path), "scale": scale, "actions": {}}
tgt.animation_data_create()
src_actions = {a.name: a for a in bpy.data.actions}
for a in src_actions.values():
    a.name = "src__" + a.name  # free the names for the retargeted clips
for entry in spec["actions"]:
    act_name, out_name = (entry, entry) if isinstance(entry, str) else entry
    sact = src_actions.get(act_name)
    if sact is None:
        raise SystemExit(f"source has no action {act_name!r}")
    src.animation_data.action = sact
    if hasattr(src.animation_data, "action_slot") and sact.slots:
        src.animation_data.action_slot = sact.slots[0]
    f0, f1 = (int(round(x)) for x in sact.frame_range)
    new = bpy.data.actions.new(out_name)
    tgt.animation_data.action = new
    for pb in tgt.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = Matrix.Identity(4)
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        # root: rotation change from rest, translation scaled by hip height
        sp = src.matrix_world @ src.pose.bones[s_root].matrix
        rot = (sp.to_3x3() @ s_rest.to_3x3().inverted())
        rot = tgt_wi @ rot @ tgt.matrix_world.to_3x3()
        m = (rot @ t_rest.to_3x3()).to_4x4()
        m.translation = t_rest.translation + tgt_wi @ (sp.translation - s_rest.translation) * scale
        tpb = tgt.pose.bones[t_root]
        tpb.matrix = m
        bpy.context.view_layer.update()
        tpb.keyframe_insert("rotation_quaternion", frame=f)
        tpb.keyframe_insert("location", frame=f)
        for pair in chains:
            a = src.pose.bones[pair[0]]
            b = src.pose.bones[pair[1]] if len(pair) == 3 else a
            d = tgt_wi @ (src_w @ (b.tail - a.head))
            if pair[-1] in spread:
                d = spread[pair[-1]] @ d
            pb = tgt.pose.bones[pair[-1]]
            pb.matrix_basis = Matrix.Identity(4)
            bpy.context.view_layer.update()
            m0 = pb.matrix.copy()
            q = (m0.to_3x3() @ rest_dir[pair[-1]]).rotation_difference(d)
            m = (q.to_matrix() @ m0.to_3x3()).to_4x4()
            m.translation = m0.translation
            pb.matrix = m
            bpy.context.view_layer.update()
            pb.keyframe_insert("rotation_quaternion", frame=f)
    report["actions"][new.name] = {"from": act_name, "frames": [f0, f1]}
    tgt.animation_data.action = None
    track = tgt.animation_data.nla_tracks.new()
    track.name = new.name
    track.strips.new(new.name, f0, new)

for o in imported:
    bpy.data.objects.remove(o, do_unlink=True)
for a in [a for a in bpy.data.actions if a.name.startswith("src__")]:
    bpy.data.actions.remove(a)
for pb in tgt.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
scene.frame_set(0)
bpy.ops.wm.save_as_mainfile(filepath=str(out / "character.blend"))
bpy.ops.export_scene.gltf(filepath=str(out / "character.glb"), export_image_format="AUTO",
                          export_animation_mode="NLA_TRACKS")
(out / "retarget_report.json").write_text(json.dumps(report, indent=1))
print("RETARGET", json.dumps(report["actions"]))
