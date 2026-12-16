"""Extract a private base template (main character's rig + meshes) from a third-party .blend, and render clay head views.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python tools/characters/extract_template.py -- \
    SOURCE.blend OUT_DIR [--armature NAME]

For PRIVATE experiments with owner-supplied reference files; OUT_DIR must be outside the repository. Keeps the
armature with the most deform bones (or --armature) and the visible meshes it deforms; deletes everything else
(scene props, other figures, cameras, lights), all text blocks and Python drivers, and every shape key whose name
matches an explicit-anatomy word list. Saves OUT_DIR/template.blend (sources stay untouched) and template.json, and
renders untextured clay head views (front, 3/4, side) to OUT_DIR/head_{view}.png. Nothing below the neck is rendered.
"""
import json
import math
import re
import sys
from pathlib import Path

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = Path(argv[0]), Path(argv[1])
want = argv[argv.index("--armature") + 1] if "--armature" in argv else None
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False, use_scripts=False)
sc = bpy.context.scene

EXPLICIT = re.compile(r"(vagin|anus|anal|genit|\bgens?\b|gen_|gens |labia|clit|penis|prolapse|nipple|areola|"
                      r"puss|crotch|gape|grip|orgasm|ahegao|cum|semen|erect|breast|boob|butt|ass\b|glute)", re.I)

arms = [o for o in sc.objects if o.type == "ARMATURE"]
if want:
    arm = bpy.data.objects[want]
else:
    arm = max(arms, key=lambda a: sum(b.use_deform for b in a.data.bones))


def deformed_by(o, a):
    return any(m.type == "ARMATURE" and m.object == a for m in o.modifiers) or o.parent == a


keep = {arm}
for o in sc.objects:
    if o.type == "MESH" and deformed_by(o, arm) and o.visible_get() and not o.hide_render:
        keep.add(o)
# hair/accessories parented to kept meshes or to bones of the kept armature
for o in sc.objects:
    if o.type == "MESH" and o.parent in keep and o.visible_get():
        keep.add(o)
removed = [o.name for o in sc.objects if o not in keep]
for o in list(sc.objects):
    if o not in keep:
        bpy.data.objects.remove(o, do_unlink=True)
for t in list(bpy.data.texts):
    bpy.data.texts.remove(t)

dropped_keys, kept_keys, drivers_removed = 0, 0, 0
for o in keep:
    ad = getattr(o, "animation_data", None)
    if o.type == "MESH" and o.data.shape_keys:
        sk = o.data.shape_keys
        if sk.animation_data:
            for d in list(sk.animation_data.drivers):
                if d.driver.type == "SCRIPTED":
                    sk.animation_data.drivers.remove(d)
                    drivers_removed += 1
        for k in list(sk.key_blocks)[1:]:
            if EXPLICIT.search(k.name):
                o.shape_key_remove(k)
                dropped_keys += 1
            else:
                kept_keys += 1
    if ad:
        for d in list(ad.drivers):
            if d.driver.type == "SCRIPTED":
                ad.drivers.remove(d)
                drivers_removed += 1
bpy.ops.outliner.orphans_purge(do_recursive=True)

meshes = [o for o in keep if o.type == "MESH"]
arm.data.pose_position = "REST"
bpy.context.view_layer.update()
info = {"source": str(src), "armature": arm.name, "deform_bones": sum(b.use_deform for b in arm.data.bones),
        "meshes": {o.name: {"verts": len(o.data.vertices), "tris": sum(len(p.vertices) - 2 for p in o.data.polygons),
                            "shape_keys": len(o.data.shape_keys.key_blocks) - 1 if o.data.shape_keys else 0}
                   for o in meshes},
        "removed_objects": len(removed), "explicit_keys_removed": dropped_keys, "keys_kept": kept_keys,
        "script_drivers_removed": drivers_removed}

# head framing from the head bone
hb = next((b for b in arm.data.bones if b.name.lower() in ("head", "j_bip_c_head", "head_x") or
           re.fullmatch(r"(c_)?head(\.x)?", b.name.lower())), None)
if hb is None:
    hb = max((b for b in arm.data.bones if "head" in b.name.lower()), key=lambda b: (arm.matrix_world @ b.head_local).z)
# Frame from the evaluated (rest-pose) vertices weighted to the head bone, and refuse to render unless that region is
# head-sized and at the top of the figure: a scene pose the rig does not control must never put the body in frame.
dg = bpy.context.evaluated_depsgraph_get()
body = max(meshes, key=lambda o: len(o.data.vertices))
if hb.name not in body.vertex_groups:  # e.g. Rigify DEF-spine.006: take the deform group with the highest cluster
    e = body.evaluated_get(dg)
    me = e.to_mesh()
    best = None
    for g in body.vertex_groups:
        if g.name not in arm.data.bones or not arm.data.bones[g.name].use_deform:
            continue
        zs = [(body.matrix_world @ me.vertices[v.index].co).z for v in body.data.vertices
              if v.index < len(me.vertices) and any(x.group == g.index and x.weight > 0.5 for x in v.groups)]
        if len(zs) > 200 and (best is None or sum(zs) / len(zs) > best[0]):
            best = (sum(zs) / len(zs), g.name)
    e.to_mesh_clear()
    if best:
        hb = arm.data.bones[best[1]]
info["head_bone"] = hb.name
allz, head_pts = [], []
for o in meshes:
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    gi = o.vertex_groups[hb.name].index if hb.name in o.vertex_groups else None
    for v in o.data.vertices:
        if v.index >= len(me.vertices):
            break
        p = o.matrix_world @ me.vertices[v.index].co
        allz.append(p.z)
        if gi is not None and any(g.group == gi and g.weight > 0.5 for g in v.groups):
            head_pts.append(p)
    e.to_mesh_clear()
info["height_m"] = round(max(allz) - min(allz), 3) if allz else 0
render_ok = False
if len(head_pts) > 50:
    lo = Vector([min(p[i] for p in head_pts) for i in range(3)])
    hi = Vector([max(p[i] for p in head_pts) for i in range(3)])
    hc = (lo + hi) / 2
    size = hi - lo
    render_ok = 0.12 < size.z < 0.40 and max(allz) - hi.z < 0.25 and 1.3 < info["height_m"] < 2.3
    info["head_box_m"] = [round(x, 3) for x in size]
    info["head_center"] = [round(x, 3) for x in hc]
info["head_render"] = "ok" if render_ok else "skipped: head region not verified (posed/partial scene)"

sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "SINGLE"
sc.display.shading.single_color = (0.78, 0.76, 0.74)
sc.display.shading.show_cavity = True
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"
sc.render.use_compositing = False  # pin-up scenes carry compositor/sequencer setups that replace the image
sc.render.use_sequencer = False
sc.render.resolution_percentage = 100
sc.render.image_settings.color_mode = "RGBA"
sc.render.resolution_x = sc.render.resolution_y = 768
for o in meshes:
    for m in o.modifiers:
        if m.type == "PARTICLE_SYSTEM":
            m.show_render = m.show_viewport = False  # strand hair renders as fuzz in Workbench
cam = bpy.data.objects.new("tpl_cam", bpy.data.cameras.new("tpl_cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = 0.36
cam.data.clip_end = 20
sc.collection.objects.link(cam)
sc.camera = cam
# facing direction: most rigs face -Y
for view, az in ((("front", -90), ("q", -45), ("side", 0)) if render_ok else ()):
    a = math.radians(az)
    d = Vector((math.cos(a), math.sin(a), 0))
    cam.location = hc + d * 4
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(out / f"head_{view}.png")
    bpy.ops.render.render(write_still=True)
bpy.data.objects.remove(cam, do_unlink=True)
for o in meshes:
    for m in o.modifiers:
        if m.type == "PARTICLE_SYSTEM":
            m.show_render = m.show_viewport = True
arm.data.pose_position = "POSE"
bpy.ops.wm.save_as_mainfile(filepath=str(out / "template.blend"), compress=True, copy=True)
(out / "template.json").write_text(json.dumps(info, indent=1, ensure_ascii=False))
print("TEMPLATE", json.dumps({k: info[k] for k in ("armature", "deform_bones", "height_m", "explicit_keys_removed",
                                                    "keys_kept", "removed_objects")}))
