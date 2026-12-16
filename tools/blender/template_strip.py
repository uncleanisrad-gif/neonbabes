"""Strip a licensed template character down to a clean base: body, head (with expression keys), hair, rig.

blender -b --factory-startup --python tools/blender/template_strip.py -- in.glb out.blend out.glb report.json

Removes whole objects and body-mesh faces listed below (Seed-san's backpack, robot arm, gauntlet, helper
sphere) and the bones that only drive them. Never joins, remeshes or re-weights: topology, UVs, weights and
shape keys of everything kept stay as authored (Astra review, 2026-12-16). Saves an editable .blend (the
source of truth) and a GLB for checks. Report lists what was removed and what was kept.
"""
import json
import sys
from pathlib import Path

import bmesh
import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
src, blend_out, glb_out, rep_out = (Path(p).resolve() for p in argv[:4])

DROP_OBJECTS = {"Gauntlet", "Icosphere", "robo_arm"}
DROP_MATERIALS = {"backpack_metal", "backpack_nm", "backpack_plastic", "robo_face", "glass", "green_emit",
                  "anim_logo"}
DROP_BONE_PREFIXES = ("bag_rope", "bagpack", "robo_")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
report = {"input": str(src), "removed_objects": [], "removed_faces": {}, "removed_bones": [], "kept": {}}

for o in [o for o in bpy.data.objects if o.name in DROP_OBJECTS]:
    report["removed_objects"].append(o.name)
    bpy.data.objects.remove(o, do_unlink=True)

for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    names = [m.name if m else "" for m in o.data.materials]
    drop = {i for i, n in enumerate(names) if n in DROP_MATERIALS}
    if not drop:
        continue
    bm = bmesh.new()
    bm.from_mesh(o.data)
    faces = [f for f in bm.faces if f.material_index in drop]
    report["removed_faces"][o.name] = len(faces)
    bmesh.ops.delete(bm, geom=faces, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(o.data)
    bm.free()
    for i in sorted(drop, reverse=True):  # drop the now-unused material slots
        o.active_material_index = i
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.material_slot_remove()

rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for b in [b for b in rig.data.edit_bones if b.name.startswith(DROP_BONE_PREFIXES)]:
    report["removed_bones"].append(b.name)
    rig.data.edit_bones.remove(b)
bpy.ops.object.mode_set(mode="OBJECT")
for o in bpy.data.objects:
    if o.type == "MESH":
        for g in [g for g in o.vertex_groups if g.name in report["removed_bones"]]:
            o.vertex_groups.remove(g)

for o in bpy.data.objects:
    if o.type == "MESH":
        report["kept"][o.name] = {"vertices": len(o.data.vertices), "materials": [m.name for m in o.data.materials if m],
                                  "shape_keys": len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0}
report["bones"] = len(rig.data.bones)
report["actions"] = [a.name for a in bpy.data.actions]

blend_out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
bpy.ops.export_scene.gltf(filepath=str(glb_out), export_animations=True)
rep_out.write_text(json.dumps(report, indent=1))
print("STRIP", json.dumps({k: report[k] for k in ("removed_objects", "removed_faces", "bones")}))
