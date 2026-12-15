"""Normalize a downloaded library model (glTF) to project conventions:
metres, base-centred origin, textures at most 1024 px, single GLB.
python normalize_library_asset.py <in.gltf> <out.glb> [max_triangles]"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assets"))
from topology import blender_measure, damage_errors

args = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else sys.argv[1:]
src, out = Path(args[0]), Path(args[1])
max_tris = int(args[2]) if len(args) > 2 else 0
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
if not meshes or any(o.type == "ARMATURE" for o in bpy.data.objects):
    raise ValueError("Static meshes required; rigged assets need a character-specific processor")
before = blender_measure(meshes)
if before["repeated_dominant_components"]:
    raise ValueError("Possible multiple copies in source; select the intended object before normalization")
pts = [o.matrix_world @ v.co for o in meshes for v in o.data.vertices]
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
offset = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
for o in bpy.data.objects:
    if o.parent is None:
        o.location -= offset
if max_tris:
    total = sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons)
    if total > max_tris:
        ratio = max_tris / total * 0.95
        for o in meshes:
            mod = o.modifiers.new("Decimate", "DECIMATE")
            mod.ratio = ratio
            bpy.context.view_layer.objects.active = o
            with bpy.context.temp_override(object=o, active_object=o):
                bpy.ops.object.modifier_apply(modifier=mod.name)
        print(f"decimated {total} -> {sum(len(p.vertices) - 2 for o in meshes for p in o.data.polygons)} triangles")
bpy.context.view_layer.update()
after = blender_measure(meshes)
damage = damage_errors(before, after)
if damage:
    raise ValueError("; ".join(damage))
for img in bpy.data.images:
    w, h = img.size
    if max(w, h) > 1024:
        f = 1024 / max(w, h)
        img.scale(int(w * f), int(h * f))
        img.pack()
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB")
print("ok", out)
