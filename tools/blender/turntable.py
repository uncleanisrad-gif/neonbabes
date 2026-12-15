"""Review turntable for a character or prop GLB (headless Blender).

blender --background --factory-startup --python tools/blender/turntable.py -- in.glb out_dir [frames] [mode]

mode: "texture" (default; uses the model's materials, EEVEE) or "clay" (grey Workbench, shows shape only).
Writes out_dir/frame_####.png. Join them with ffmpeg. The model is centred and its height normalised
to 1.7 m so every review uses the same framing. Review aid only; nothing here edits the asset.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]  # direct or via run_script.py
src, out = Path(argv[0]), Path(argv[1])
frames = int(argv[2]) if len(argv) > 2 else 72
mode = argv[3] if len(argv) > 3 else "texture"
out.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
pivot = bpy.data.objects.new("pivot", None)
bpy.context.scene.collection.objects.link(pivot)
for o in bpy.context.scene.objects:
    if o.parent is None and o is not pivot:
        o.parent = pivot
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()  # real (skinned) vertex positions, not stale bound boxes
pts = []
for o in meshes:
    ev = o.evaluated_get(dg)
    m = ev.to_mesh()
    pts += [o.matrix_world @ v.co for v in m.vertices]
    ev.to_mesh_clear()
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
height = max(hi.z - lo.z, 1e-3)
horiz = max((hi.x - lo.x) ** 2 + (hi.y - lo.y) ** 2, 1e-6) ** 0.5  # widest extent while spinning
s = min(1.7 / height, 1.55 / horiz)  # frame is 1.65 m wide at 4.6 m: wide props (cars) fit too
pivot.scale = (s, s, s)
pivot.location = (-(lo.x + hi.x) / 2 * s, -(lo.y + hi.y) / 2 * s, -lo.z * s)
print(f"turntable: {src.name} bounds {tuple(round(v, 3) for v in (hi - lo))} m")

# Turn the model, not the camera: an empty spins everything once over the frames.
spin = bpy.data.objects.new("spin", None)
bpy.context.scene.collection.objects.link(spin)
pivot.parent = spin
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
spin.rotation_euler = (0, 0, 0)
spin.keyframe_insert("rotation_euler", frame=1)
spin.rotation_euler = (0, 0, math.tau * frames / (frames + 1))
spin.keyframe_insert("rotation_euler", frame=frames)

scn = bpy.context.scene
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scn.collection.objects.link(cam)
# Aim at the middle of short, wide things (cars, barriers) instead of a standing character's chest height.
cam.location = (0, -4.6, min(0.92, max(0.35, height * s * 0.5)))
cam.rotation_euler = (math.radians(90), 0, 0)
cam.data.lens = 100  # frames about 2.2 m of height at 4.6 m
scn.camera = cam
scn.frame_start, scn.frame_end = 1, frames
scn.render.resolution_x, scn.render.resolution_y = 720, 960
scn.render.image_settings.file_format = "PNG"
scn.render.filepath = str(out / "frame_")

world = bpy.data.worlds.new("w")
scn.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.05, 0.07, 1)
if mode == "clay":
    scn.render.engine = "BLENDER_WORKBENCH"
    scn.display.shading.light = "STUDIO"
    scn.display.shading.color_type = "SINGLE"
    scn.display.shading.single_color = (0.75, 0.72, 0.7)
    scn.display.shading.show_cavity = True
else:
    scn.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in {
        e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items} else "BLENDER_EEVEE"
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    for name, loc, energy, color in (("key", (2.5, -3.0, 3.0), 600, (1, 0.95, 0.9)),
                                     ("rim", (-2.0, 2.5, 2.5), 500, (1.0, 0.4, 0.8)),
                                     ("fill", (-3.0, -2.0, 1.0), 200, (0.4, 0.8, 1.0))):
        L = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
        L.data.energy, L.data.color, L.data.size = energy, color, 2.0
        L.location = loc
        L.rotation_euler = (Vector((0, 0, 1.0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scn.collection.objects.link(L)
bpy.ops.render.render(animation=True)
print("turntable: wrote", frames, "frames to", out)
