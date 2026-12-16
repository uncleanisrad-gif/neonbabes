"""Neutral review renders of a character (Astra review: judge in plain light before fog/bloom/CRT).

blender -b --factory-startup --python tools/blender/review_views.py -- in.(glb|blend) out_dir [--clay]

Writes out_dir/body_{front,three_quarter,profile,back}.png (full body, one soft key + fill + rim) and
out_dir/head_{front,three_quarter,profile}_{left,right,top}.png (head and shoulders under three key-light
directions), plus sheet_body.png and sheet_head.png. --clay renders a plain grey material to judge shape.
Rest pose; orthographic-free perspective camera at eye height; grey background; Eevee.
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = Path(argv[0]).resolve(), Path(argv[1]).resolve()
clay = "--clay" in argv
out.mkdir(parents=True, exist_ok=True)

if src.suffix == ".blend":
    bpy.ops.wm.open_mainfile(filepath=str(src))
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(src))
scn = bpy.context.scene
for o in [o for o in scn.objects if o.type in ("CAMERA", "LIGHT")]:
    bpy.data.objects.remove(o, do_unlink=True)
for o in scn.objects:  # rest pose, not frame 0 of a clip
    if o.animation_data:
        o.animation_data.action = None
rig = next((o for o in scn.objects if o.type == "ARMATURE"), None)
if rig:
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
# Skip helper meshes (bone-display spheres etc. with no materials): they would wreck the framing.
for o in [o for o in scn.objects if o.type == "MESH" and not any(o.data.materials)]:
    o.hide_render = True
meshes = [o for o in scn.objects if o.type == "MESH" and not o.hide_render]
if clay:
    m = bpy.data.materials.new("clay")
    m.diffuse_color = (0.72, 0.72, 0.72, 1)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.72, 0.72, 0.72, 1)
    for o in meshes:
        for i in range(len(o.material_slots)):
            o.material_slots[i].material = m
bpy.context.view_layer.update()

lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
for o in meshes:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
height = hi.z - lo.z
centre = (lo + hi) / 2
head = None
if rig:
    hb = next((b for b in rig.data.bones if b.name.lower().startswith("head") or b.name.endswith("_C_Head")), None)
    if hb:
        head = rig.matrix_world @ hb.head_local
head = head or Vector((centre.x, centre.y, hi.z - 0.12 * height))
# glTF characters face -Y after import (front looks toward -Y).
FRONT = Vector((0, -1, 0))

scn.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in \
    bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys() else "BLENDER_EEVEE"
scn.render.resolution_x, scn.render.resolution_y = 768, 1152
scn.view_settings.view_transform = "Standard"
world = bpy.data.worlds.new("w") if not scn.world else scn.world
scn.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.36, 0.37, 0.4, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6

cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
scn.collection.objects.link(cam)
scn.camera = cam


def light(name, direction, energy, size=2.0):
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy, ld.angle = energy, math.radians(size * 10)
    lo_ = bpy.data.objects.new(name, ld)
    scn.collection.objects.link(lo_)
    lo_.rotation_euler = (-Vector(direction)).to_track_quat("-Z", "Y").to_euler()
    return lo_


def aim(target, yaw_deg, dist, lens):
    d = FRONT.copy()
    d.rotate(__import__("mathutils").Euler((0, 0, math.radians(yaw_deg))))
    cam.location = target + d * dist
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.lens = lens


def render(path):
    scn.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


VIEWS = {"front": 0, "three_quarter": 35, "profile": 90, "back": 180}
key = light("key", (-0.5, -1.0, 0.8), 3.0)
fill = light("fill", (0.8, -0.6, 0.2), 1.0)
rim = light("rim", (0.2, 1.0, 0.6), 1.5)
for v, yaw in VIEWS.items():
    aim(Vector((centre.x, centre.y, centre.z)), yaw, height * 1.9, 50)
    render(out / f"body_{v}.png")
KEYS = {"left": (-1.0, -0.8, 0.4), "right": (1.0, -0.8, 0.4), "top": (0.0, -0.3, 1.0)}
for kname, kdir in KEYS.items():
    key.rotation_euler = (-Vector(kdir)).to_track_quat("-Z", "Y").to_euler()
    for v in ("front", "three_quarter", "profile"):
        aim(head + Vector((0, 0, -0.04)), VIEWS[v], height * 0.5, 50)
        render(out / f"head_{v}_{kname}.png")
print("VIEWS", out)
