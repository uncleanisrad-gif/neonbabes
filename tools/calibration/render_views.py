"""Render a character with FIXED world-space orthographic cameras, for like-for-like comparison of two models.

blender -b --factory-startup --python-exit-code 1 --python tools/calibration/render_views.py -- MODEL OUT_DIR [CONFIG.json]

MODEL: .glb/.gltf/.blend. Rest pose (armatures set to REST), helper meshes without materials hidden.
CONFIG (optional; written to OUT_DIR/config.json on first use so a second model reuses identical framing):
  {"body": {"center_z": .., "ortho": ..}, "head": {"center_z": .., "ortho": ..}, "res": 768}
Passes per view: albedo_*.png (unlit texture/base colour, Workbench FLAT) and form_*.png (grey studio shading:
shape only). Views: front, back, left, right, q_fl, q_fr (45-degree), plus head_front, head_left, head_q_fl.
Fixed cameras on purpose: per-model auto-framing would hide differences in height and proportion.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
model, out = Path(argv[0]).resolve(), Path(argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads(Path(argv[2]).read_text()) if len(argv) > 2 else None

if model.suffix.lower() == ".blend":
    bpy.ops.wm.open_mainfile(filepath=str(model), load_ui=False)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(model))
sc = bpy.context.scene
for ob in list(sc.objects):
    if ob.type == "ARMATURE":
        ob.data.pose_position = "REST"
    if ob.type == "MESH" and not any(s.material for s in ob.material_slots):
        ob.hide_render = True
    if ob.type in ("CAMERA", "LIGHT"):
        ob.hide_render = True
bpy.context.view_layer.update()

meshes = [o for o in sc.objects if o.type == "MESH" and not o.hide_render]
dg = bpy.context.evaluated_depsgraph_get()
pts = []
for o in meshes:
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    pts += [o.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
zmin, zmax = min(p.z for p in pts), max(p.z for p in pts)
if cfg is None:
    h = zmax - zmin
    cfg = {"res": 768, "body": {"center_z": round(zmin + h / 2, 4), "ortho": round(h * 1.08, 4)},
           "head": {"center_z": round(zmax - 0.125, 4), "ortho": 0.34}}
(out / "config.json").write_text(json.dumps(cfg, indent=1))
stats = {"zmin": zmin, "zmax": zmax, "height": zmax - zmin, "tris": 0}
for o in meshes:
    stats["tris"] += sum(len(p.vertices) - 2 for p in o.data.polygons)
(out / "stats.json").write_text(json.dumps(stats, indent=1))

# Workbench honours alpha only on materials whose texture alpha is wired up and that are not opaque
for m in bpy.data.materials:
    if m.use_nodes and any(l.to_socket.name == "Alpha" for l in m.node_tree.links):
        m.surface_render_method = "DITHERED"
        m.blend_method = "CLIP" if hasattr(m, "blend_method") else None
sc.render.engine = "BLENDER_WORKBENCH"
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = cfg["res"]
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.display_settings.display_device = "sRGB"
sc.view_settings.view_transform = "Standard"
sh = sc.display.shading
sh.show_backface_culling = False
cam_data = bpy.data.cameras.new("cal_cam")
cam_data.type = "ORTHO"
cam = bpy.data.objects.new("cal_cam", cam_data)
sc.collection.objects.link(cam)
sc.camera = cam

VIEWS = {"front": -90, "back": 90, "left": 180, "right": 0, "q_fl": -135, "q_fr": -45}  # camera azimuth, deg


def place(az_deg, center_z, ortho):
    a = math.radians(az_deg)
    pos = Vector((math.cos(a) * 10, math.sin(a) * 10, center_z))
    cam.location = pos
    cam.rotation_euler = (Vector((0, 0, center_z)) - pos).to_track_quat("-Z", "Y").to_euler()
    cam_data.ortho_scale = ortho
    cam_data.clip_end = 30


def shoot(name):
    for mode in ("albedo", "form"):
        if mode == "albedo":
            sh.light, sh.color_type = "FLAT", "TEXTURE"
        else:
            sh.light, sh.color_type, sh.single_color = "STUDIO", "SINGLE", (0.8, 0.8, 0.8)
        sc.render.filepath = str(out / f"{mode}_{name}.png")
        bpy.ops.render.render(write_still=True)


for v, az in VIEWS.items():
    place(az, cfg["body"]["center_z"], cfg["body"]["ortho"])
    shoot(v)
for v in ("front", "left", "q_fl"):
    place(VIEWS[v], cfg["head"]["center_z"], cfg["head"]["ortho"])
    shoot(f"head_{v}")
print("RENDERED", out, json.dumps(stats))
