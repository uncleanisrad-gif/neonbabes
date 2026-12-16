"""Rebuild a character's materials as plain lit glTF materials for the game, then export.

blender -b --factory-startup --python-exit-code 1 --python tools/blender/game_materials.py -- in.blend out_dir

VRoid exports MToon/unlit materials, most with alpha cut-out. Godot imports those unshaded, and the game's toon
conversion (scripts/toon_materials.gd) leaves alpha materials as imported, so the character ignored scene
lighting and glowed. Here each material with one texture becomes texture -> Principled BSDF (roughness 1,
specular 0, no emission). It stays opaque unless the texture is actually transparent where the mesh samples it
(alpha < 0.5 at more than `--alpha-share` of the material's face UV centres, default 2 %); those (eyes, lashes,
hair strand tips) get an alpha clip at 0.5, which glTF exports as MASK. Saves character.blend, character.glb and
materials_report.json; animations (NLA tracks) are exported as in retarget.py.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = Path(argv[0]).resolve(), Path(argv[1]).resolve()
share = float(argv[argv.index("--alpha-share") + 1]) if "--alpha-share" in argv else 0.02
# Materials whose name contains one of these always get the alpha clip (hair cards and face decals need their
# holes even where face-centre samples happen to land on opaque texels).
force = argv[argv.index("--clip-names") + 1].split(",") if "--clip-names" in argv else ["_HAIR", "_EYE", "_FACE"]
out.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.open_mainfile(filepath=str(src))

samples = {}  # material -> list of alpha samples at face UV centres
alpha_cache = {}


def alpha_of(img):
    if img.name not in alpha_cache:
        w, h = img.size
        alpha_cache[img.name] = (np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[..., 3], w, h)
    return alpha_cache[img.name]


def texture(mat):
    tex = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE" and n.image] if mat and mat.use_nodes else []
    return tex[0].image if len(tex) == 1 else None


for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
    me = ob.data
    if not me.uv_layers:
        continue
    uv = me.uv_layers.active.data
    for p in me.polygons:
        mat = ob.material_slots[p.material_index].material if ob.material_slots else None
        img = texture(mat)
        if img is None:
            continue
        a, w, h = alpha_of(img)
        u = np.mean([uv[li].uv[0] for li in p.loop_indices]) % 1.0
        v = np.mean([uv[li].uv[1] for li in p.loop_indices]) % 1.0
        samples.setdefault(mat.name, []).append(a[min(int(v * h), h - 1), min(int(u * w), w - 1)])

report = {}
for mat in bpy.data.materials:
    img = texture(mat)
    if img is None:
        continue
    s = np.array(samples.get(mat.name, [1.0]))
    clip = float((s < 0.5).mean()) > share or (any(k in mat.name for k in force) and "SKIN" not in mat.name)
    nt = mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    if clip:
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0.5
        nt.links.new(tex.outputs["Alpha"], gt.inputs[0])
        nt.links.new(gt.outputs["Value"], bsdf.inputs["Alpha"])
        mat.surface_render_method = "DITHERED"
    mat.use_backface_culling = False
    report[mat.name] = {"image": img.name, "faces_sampled": int(len(s)),
                        "transparent_share": round(float((s < 0.5).mean()), 4), "alpha": "MASK" if clip else "OPAQUE"}

bpy.ops.wm.save_as_mainfile(filepath=str(out / "character.blend"))
bpy.ops.export_scene.gltf(filepath=str(out / "character.glb"), export_image_format="AUTO",
                          export_animation_mode="NLA_TRACKS")
(out / "materials_report.json").write_text(json.dumps(report, indent=1))
print("MATERIALS", json.dumps({k: v["alpha"] for k, v in report.items()}))
