"""Validate a GLB against the project's asset standards (run with bpy).
python validate_asset.py <asset.glb> <prop|environment|character> <report.json>

Fails (exit 1) on hard rule violations; warnings are reported but pass.
"""
import json
import math
import sys
from pathlib import Path

import bpy

STANDARDS = {
    # tris: (min, max) - min guards against under-detailed output, max against
    # bloated AI meshes. size: (min, max) of the largest dimension in metres.
    "prop": {"tris": (150, 8000), "size": (0.1, 4.0), "tex_max": 1024, "materials_max": 8, "rig": False},
    "environment": {"tris": (300, 15000), "size": (1.0, 20.0), "tex_max": 1024, "materials_max": 12, "rig": False},
    "character": {"tris": (3000, 60000), "size": (1.3, 2.2), "tex_max": 2048, "materials_max": 24, "rig": True},
}
HUMANOID = {  # required bone -> accepted name fragments (VRM, Mixamo, Blender rigs)
    "hips": ["hips", "pelvis"], "spine": ["spine", "chest"], "head": ["head"],
    "upperarm": ["upperarm", "upper_arm", "shoulder"], "lowerarm": ["lowerarm", "forearm", "elbow"],
    "hand": ["hand", "wrist"], "upperleg": ["upperleg", "upleg", "thigh"],
    "lowerleg": ["lowerleg", "leg", "shin", "calf", "knee"], "foot": ["foot", "ankle"],
}

path, category, report_path = Path(sys.argv[-3]), sys.argv[-2], Path(sys.argv[-1])
std = STANDARDS[category]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(path))

errors, warnings = [], []
# Blender's glTF importer adds display shapes for bones; they are not part of the asset.
bone_shapes = {pb.custom_shape for o in bpy.data.objects if o.type == "ARMATURE" for pb in o.pose.bones if pb.custom_shape}
meshes = [o for o in bpy.data.objects if o.type == "MESH" and o not in bone_shapes]
if not meshes:
    errors.append("no mesh")

tris, degenerate, no_uv = 0, 0, []
lo = [math.inf] * 3
hi = [-math.inf] * 3
for o in meshes:
    me = o.data
    if not me.uv_layers:
        no_uv.append(o.name)
    for p in me.polygons:
        tris += len(p.vertices) - 2
        if p.area < 1e-9:
            degenerate += 1
    for v in me.vertices:
        w = o.matrix_world @ v.co
        for i in range(3):
            lo[i] = min(lo[i], w[i])
            hi[i] = max(hi[i], w[i])
dims = [hi[i] - lo[i] for i in range(3)] if meshes else [0, 0, 0]
size = max(dims)

if not std["tris"][0] <= tris <= std["tris"][1]:
    errors.append(f"triangles {tris} outside {std['tris']}")
if category == "character":
    size = dims[2]  # judge characters by height: a T-pose arm span can be wider
if not std["size"][0] <= size <= std["size"][1]:
    errors.append(f"largest dimension {size:.2f} m outside {std['size']} (wrong scale?)")
if category == "character" and (dims[2] < dims[1] or dims[2] < 0.6 * dims[0]):
    errors.append("character is not upright (Z is not its tallest axis)")
if meshes and abs(lo[2]) > 0.05 * max(size, 1):
    errors.append(f"origin not at base: lowest point z={lo[2]:.3f}")
cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
if meshes and max(abs(cx), abs(cy)) > 0.15 * max(size, 1):
    warnings.append(f"origin off-centre ({cx:.2f}, {cy:.2f})")
if no_uv:
    errors.append(f"meshes without UVs: {no_uv}")
if degenerate:
    warnings.append(f"{degenerate} zero-area faces")

mats = [m for m in bpy.data.materials if m.users]
if len(mats) > std["materials_max"]:
    errors.append(f"{len(mats)} materials > {std['materials_max']}")
tex = []
for img in bpy.data.images:
    w, h = img.size
    tex.append([img.name, w, h])
    if max(w, h) > std["tex_max"]:
        errors.append(f"texture {img.name} {w}x{h} > {std['tex_max']}")
    if w & (w - 1) or h & (h - 1):
        warnings.append(f"texture {img.name} {w}x{h} not power of two")

bones = 0
humanoid_found = []
arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
if arms:
    names = [b.name.lower().replace("_", "").replace(".", "") for a in arms for b in a.data.bones]
    bones = len(names)
    humanoid_found = [h for h, keys in HUMANOID.items() if any(k.replace("_", "") in n for k in keys for n in names)]
if std["rig"]:
    if not arms:
        errors.append("character has no skeleton")
    elif len(humanoid_found) < len(HUMANOID):
        errors.append(f"skeleton missing humanoid bones: {sorted(set(HUMANOID) - set(humanoid_found))}")
    skinned = [o for o in meshes if any(m.type == "ARMATURE" for m in o.modifiers) or o.parent in arms]
    if arms and not skinned:
        errors.append("meshes are not bound to the skeleton")

report = {
    "asset": str(path), "category": category, "ok": not errors, "errors": errors, "warnings": warnings,
    "triangles": tris, "dimensions_m": [round(d, 3) for d in dims], "materials": len(mats),
    "textures": tex, "bones": bones, "humanoid_bones": humanoid_found,
}
report_path.write_text(json.dumps(report, indent=1))
print(json.dumps({k: report[k] for k in ("ok", "errors", "warnings", "triangles", "dimensions_m")}))
sys.exit(0 if not errors else 1)
