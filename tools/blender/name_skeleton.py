"""Give a learned (SkinTokens/UniRig) skeleton with generic bone names (bone_0, bone_1, ...) humanoid names,
so tools/blender/animate_humanoid.py and the game can drive it. Extra chains (hair, skirt, tails) are kept and
named hair.NN / extra.NN for secondary motion; stray non-skinned helper meshes are removed.

blender -b --python tools/blender/run_script.py -- tools/blender/name_skeleton.py in.glb out.glb report.json

Recognition is by topology and position (character upright, facing -Y, left = +X):
  root = hips; root children going down = legs (thigh, shin, foot, toe...); child going up = spine chain up
  to the first branching bone = chest region; its children: the two most lateral chains = arms (shoulder,
  upper_arm, forearm, hand), the most upward = neck, head, then anything after the head = hair.
Exit 1 (with the reason in the report) if no humanoid layout is found.
"""
import json
import sys
from pathlib import Path

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
src, out, rep_path = Path(argv[0]), Path(argv[1]), Path(argv[2])
report = {"input": str(src), "ok": False}


def fail(msg):
    report["error"] = msg
    rep_path.write_text(json.dumps(report, indent=1))
    print("NAME_SKELETON FAILED:", msg)
    sys.exit(1)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
rig = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
if rig is None:
    fail("no armature")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
skinned = [o for o in meshes if any(m.type == "ARMATURE" for m in o.modifiers) and len(o.vertex_groups)]
for o in meshes:
    if o not in skinned:  # e.g. SkinTokens' 42-vertex joint marker
        bpy.data.objects.remove(o, do_unlink=True)
report["removed_helper_meshes"] = len(meshes) - len(skinned)

W = rig.matrix_world
bones = rig.data.bones
pos = {b.name: W @ b.head_local for b in bones}
tail = {b.name: W @ b.tail_local for b in bones}


def chain(b):
    """Follow single children from b; stop at a branch or the end."""
    out = [b]
    while len(out[-1].children) == 1:
        out.append(out[-1].children[0])
    return out


def sub_min_z(b):
    return min([pos[b.name].z, tail[b.name].z] + [sub_min_z(c) for c in b.children])


def sub_max_z(b):
    return max([pos[b.name].z, tail[b.name].z] + [sub_max_z(c) for c in b.children])


def sub_max_x(b):
    return max([abs(pos[b.name].x), abs(tail[b.name].x)] + [sub_max_x(c) for c in b.children])


roots = [b for b in bones if b.parent is None]
if len(roots) != 1:
    fail(f"{len(roots)} root bones")
root = roots[0]
rz = pos[root.name].z
legs = [c for c in root.children if sub_min_z(c) < rz * 0.4]
ups = [c for c in root.children if c not in legs and sub_max_z(c) > rz * 1.3]
if len(legs) != 2 or not ups:
    fail(f"root children: {len(legs)} legs, {len(ups)} spines")
names = {root.name: "hips"}
for leg in legs:
    s = "L" if sub_max_x(leg) and (pos[chain(leg)[-1].name].x > 0) else "R"
    for i, b in enumerate(chain(leg)):
        names[b.name] = ["thigh", "shin", "foot", "toe"][i] + "." + s if i < 4 else f"toe{i - 3}.{s}"
spine = chain(max(ups, key=sub_max_z))
for i, b in enumerate(spine):
    names[b.name] = ["spine", "chest", "upper_chest"][i] if i < 3 else f"spine{i}"
top = spine[-1]
kids = list(top.children)
if len(kids) < 3:
    fail(f"spine top {top.name} has {len(kids)} children (need two arms and a neck)")
neck = max(kids, key=lambda c: sub_max_z(c) - sub_max_x(c))
arms = sorted([c for c in kids if c is not neck], key=sub_max_x, reverse=True)[:2]
for a in arms:
    c = chain(a)
    s = "L" if pos[c[-1].name].x > 0 else "R"
    labels = ["shoulder", "upper_arm", "forearm", "hand"] if len(c) >= 4 else ["upper_arm", "forearm", "hand"]
    for i, b in enumerate(c):
        names[b.name] = (labels[i] if i < len(labels) else f"finger{i - len(labels) + 1}") + "." + s
for c in kids:
    if c is not neck and c not in arms:
        for i, b in enumerate(chain(c)):
            names[b.name] = f"extra.{c.name}.{i:02d}"
nc = chain(neck)
names[nc[0].name] = "neck"
if len(nc) > 1:
    names[nc[1].name] = "head"
hair = 0
def name_rest(b):
    global hair
    for c in b.children:
        if c.name not in names:
            names[c.name] = f"hair.{hair:02d}"
            hair += 1
        name_rest(c)
name_rest(root)
if len(set(names.values())) != len(names):
    fail("duplicate names: " + str(sorted(names.values())))
report.update(ok=True, bones=len(bones), mapping=dict(names), hair_bones=hair)
# Learned skeletons give joint positions only; their bone tails point anywhere. Aim each tail at its child
# (the next joint) so rest directions are meaningful for procedural animation; leaves continue the parent's
# direction. Skin weights bind to joint heads, which do not move.
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
eb = rig.data.edit_bones
for e in eb:
    kids = [c for c in e.children]
    if len(kids) == 1 or (kids and e.name in names and names[e.name] in ("upper_chest",)):
        tgt = kids[0].head if len(kids) == 1 else sum((c.head for c in kids), kids[0].head * 0) / len(kids)
        if (tgt - e.head).length > 1e-4:
            e.tail = tgt.copy()
    elif not kids and e.parent is not None:
        d = (e.head - e.parent.head)
        if d.length > 1e-4:
            e.tail = e.head + d.normalized() * max(0.03, d.length * 0.5)
for e in eb:
    if e.name in names and names[e.name] == "upper_chest" and len(e.children) > 1:
        neck = [c for c in e.children if names.get(c.name) == "neck"]
        if neck:
            e.tail = neck[0].head.copy()
bpy.ops.object.mode_set(mode="OBJECT")
for old, new in names.items():
    bones[old].name = new  # renames vertex groups of skinned meshes too
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB")
rep_path.write_text(json.dumps(report, indent=1))
print("name_skeleton:", len(names), "bones,", hair, "hair")
