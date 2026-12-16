"""Inventory a third-party character source unchanged, before any adaptation (Astra pipeline reset, step 2).

blender -b --factory-startup --python-exit-code 1 --python tools/characters/inspect_source.py -- \
    SOURCE OUT_DIR [--keep-hidden]

SOURCE: .blend, .fbx, .glb/.gltf/.vrm, .obj (a .pmx needs the MMD Tools extension; reported, not guessed).
OUT_DIR (must not exist) receives:
  inventory.json   source sha256 + size, Blender version that saved a .blend, add-on/driver dependencies,
                   every object (type, collection, visibility, parent, modifiers), meshes (verts, triangles,
                   materials, UV layers, shape keys by name, vertex groups, which armature), materials and
                   their image files (missing ones flagged), armatures (bones, humanoid-name guesses, rest pose
                   arm angle -> T/A-pose), actions, overall height.
  baseline.glb     the scene exported as-is (visible meshes, armatures, shape keys, actions), for review renders
                   (tools/blender/review_views.py) and a Godot import check. Nothing is modified or cleaned.
The source file itself is never written. Keep purchased sources outside the public repository and record the
store URL and licence next to inventory.json by hand (licence.json); this script does not judge licences.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = Path(argv[0]).resolve(), Path(argv[1]).resolve()
out.mkdir(parents=True, exist_ok=False)
inv = {"source": str(src), "size_bytes": src.stat().st_size,
       "sha256": hashlib.sha256(src.read_bytes()).hexdigest(), "blender": bpy.app.version_string,
       "warnings": []}

ext = src.suffix.lower()
if ext == ".blend":
    bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False)
    inv["saved_with_blender"] = ".".join(map(str, bpy.data.version))
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(src))
    elif ext in (".glb", ".gltf", ".vrm"):
        bpy.ops.import_scene.gltf(filepath=str(src))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(src))
    elif ext == ".pmx":
        if not hasattr(bpy.ops, "mmd_tools") or not hasattr(bpy.ops.mmd_tools, "import_model"):
            raise SystemExit("PMX needs the MMD Tools extension (free, GPL, extensions.blender.org); not installed")
        bpy.ops.mmd_tools.import_model(filepath=str(src))
    else:
        raise SystemExit(f"unsupported source type {ext}")

# dependencies: drivers, python-scripted properties and add-on-owned data that a plain Blender will not run
deps = set()
for idb in list(bpy.data.objects) + list(bpy.data.meshes) + list(bpy.data.armatures) + list(bpy.data.shape_keys):
    ad = getattr(idb, "animation_data", None)
    if ad and ad.drivers:
        deps.add(f"drivers on {idb.name} ({len(ad.drivers)})")
for t in bpy.data.texts:
    deps.add(f"text block {t.name}" + (" (registered script)" if t.use_module else ""))
for ob in bpy.data.objects:
    for k in ob.keys():
        if k.startswith(("rig_id", "arp_", "mmd_", "rigify", "MToon", "vrm")):
            deps.add(f"custom property {k} on {ob.name}")
inv["dependencies"] = sorted(deps)

HUMANOID = {"hips": ("hips", "pelvis"), "spine": ("spine",), "chest": ("chest", "spine2", "upperchest"),
            "neck": ("neck",), "head": ("head",), "upper_arm": ("upperarm", "upper_arm", "uparm", "arm"),
            "forearm": ("lowerarm", "forearm", "elbow"), "hand": ("hand", "wrist"),
            "thigh": ("upperleg", "thigh", "upleg"), "shin": ("lowerleg", "shin", "calf", "knee"),
            "foot": ("foot", "ankle"), "toe": ("toe",)}


def arm_angle(arm):
    """Degrees below horizontal of the left upper arm in rest pose (0 = T-pose, ~30-45 = A-pose)."""
    cands = [b for b in arm.data.bones if any(k in b.name.lower().replace(".", "").replace(" ", "")
                                               for k in ("upperarm", "upper_arm", "leftarm", "l_arm", "arml"))]
    cands = sorted(cands or [b for b in arm.data.bones if "arm" in b.name.lower()], key=lambda b: len(b.name))
    for b in cands:
        # measure joint to joint: glTF importers often give bones arbitrary tails (VRoid's all point up)
        end = b.children[0].head_local if b.children else b.tail_local
        v = (arm.matrix_world.to_3x3() @ (end - b.head_local))
        if abs(v.x) > 1e-4:
            return round(math.degrees(math.atan2(-v.z, abs(v.x))), 1), b.name
    return None, None


objs, meshes, arms = [], [], []
zmin, zmax = 1e9, -1e9
for ob in bpy.data.objects:
    objs.append({"name": ob.name, "type": ob.type, "collections": [c.name for c in ob.users_collection],
                 "hidden": ob.hide_get() if ob.name in bpy.context.view_layer.objects else True,
                 "hide_render": ob.hide_render, "parent": ob.parent.name if ob.parent else None,
                 "modifiers": [f"{m.type}:{m.name}" for m in getattr(ob, "modifiers", [])]})
    if ob.type == "MESH":
        me = ob.data
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        step = max(1, len(me.vertices) // 2000)
        if any(ob.material_slots) and not ob.hide_render:  # skip helper meshes (bone shapes, colliders)
            for v in (ob.matrix_world @ me.vertices[i].co for i in range(0, len(me.vertices), step)):
                zmin, zmax = min(zmin, v.z), max(zmax, v.z)
        arm_mod = next((m.object.name for m in ob.modifiers if m.type == "ARMATURE" and m.object), None)
        meshes.append({"name": ob.name, "verts": len(me.vertices), "tris": tris,
                       "materials": [s.material.name if s.material else None for s in ob.material_slots],
                       "uv_layers": [u.name for u in me.uv_layers],
                       "shape_keys": [k.name for k in me.shape_keys.key_blocks] if me.shape_keys else [],
                       "vertex_groups": len(ob.vertex_groups), "armature": arm_mod})
    elif ob.type == "ARMATURE":
        names = [b.name for b in ob.data.bones]
        low = [n.lower().replace(".", "").replace("_", "").replace(" ", "") for n in names]
        found = {}
        for k, keys in HUMANOID.items():  # earlier keys are more specific, so try them first
            found[k] = next((min((names[i] for i, n in enumerate(low) if t in n), key=len)
                             for t in keys if any(t in n for n in low)), None)  # shortest = least decorated
        ang, ang_bone = arm_angle(ob)
        arms.append({"name": ob.name, "bones": len(names), "humanoid_guess": found,
                     "missing_humanoid": [k for k, v in found.items() if v is None],
                     "rest_arm_angle_deg": ang, "arm_bone_measured": ang_bone,
                     "rest_pose": None if ang is None else ("T" if ang < 15 else "A" if ang < 60 else "arms down")})

mats, images = [], {}
for m in bpy.data.materials:
    if m.users == 0:
        continue
    imgs = [n.image for n in (m.node_tree.nodes if m.use_nodes else []) if n.type == "TEX_IMAGE" and n.image]
    mats.append({"name": m.name, "images": [i.name for i in imgs],
                 "node_types": sorted({n.type for n in m.node_tree.nodes}) if m.use_nodes else []})
    for i in imgs:
        path = bpy.path.abspath(i.filepath) if i.filepath else ""
        images[i.name] = {"size": list(i.size), "packed": bool(i.packed_file), "path": path,
                          "missing": not i.packed_file and (not path or not Path(path).exists()) and i.size[0] == 0}
missing = [k for k, v in images.items() if v["missing"]]
if missing:
    inv["warnings"].append(f"{len(missing)} missing texture(s): {missing[:10]}")

inv.update({"objects": objs, "meshes": meshes, "armatures": arms, "materials": mats, "images": images,
            "actions": [{"name": a.name, "frames": list(a.frame_range)} for a in bpy.data.actions],
            "height_m": round(zmax - zmin, 3) if zmax > zmin else None,
            "totals": {"meshes": len(meshes), "verts": sum(m["verts"] for m in meshes),
                       "tris": sum(m["tris"] for m in meshes),
                       "shape_keys": sum(max(0, len(m["shape_keys"]) - 1) for m in meshes)}})
if inv["height_m"] and not 1.3 < inv["height_m"] < 2.2:
    inv["warnings"].append(f"height {inv['height_m']} m: unit scale probably not metres")

keep_hidden = "--keep-hidden" in argv
try:
    bpy.ops.export_scene.gltf(filepath=str(out / "baseline.glb"), export_image_format="AUTO",
                              use_visible=not keep_hidden, export_animation_mode="ACTIONS")
    inv["baseline_glb"] = str(out / "baseline.glb")
except Exception as e:  # report, do not hide: an export failure is a finding about the source
    inv["warnings"].append(f"glTF export failed: {e}")
(out / "inventory.json").write_text(json.dumps(inv, indent=1, ensure_ascii=False))
print("INVENTORY", json.dumps({"totals": inv["totals"], "height_m": inv["height_m"],
                               "armatures": [(a["name"], a["bones"], a["rest_pose"]) for a in arms],
                               "dependencies": len(inv["dependencies"]), "warnings": inv["warnings"]},
                              ensure_ascii=False))
