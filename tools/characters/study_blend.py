"""Technical study of a character .blend: topology, hair construction, garment layers, materials, expressions, rig.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python tools/characters/study_blend.py -- \
    SOURCE.blend OUT_DIR

For private study of reference files. The source is opened read-only and never saved; embedded scripts and drivers
do not run (--disable-autoexec). OUT_DIR (keep it outside the repository for third-party files) receives
study.json (facial shape keys/actions only are named) and head_edges.npz (head-region wire, rest pose) for
tools/characters/study_draw.py. Nothing below the neck is rendered.
"""
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = Path(argv[0]), Path(argv[1])
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(src), load_ui=False, use_scripts=False)
sc = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
res = {"source": str(src), "blender_saved": ".".join(map(str, bpy.data.version)),
       "autoexec": bool(bpy.app.autoexec_fail is False and bpy.context.preferences.filepaths.use_scripts_auto_execute)}

visible = [o for o in sc.objects if o.type == "MESH" and o.visible_get() and not o.hide_render]
hidden = [o for o in sc.objects if o.type == "MESH" and not (o.visible_get() and not o.hide_render)]
res["meshes_visible"] = len(visible)
res["meshes_hidden"] = [o.name for o in hidden][:60]


def kind(o):
    on = o.name.lower()
    if any(x in on for x in ("body", "head", "face", "skin")) and not any(x in on for x in ("hair", "brow", "lash")):
        return "body"
    n = (o.name + " " + " ".join(s.material.name for s in o.material_slots if s.material)).lower()
    for k, keys in (("hair", ("hair", "bang", "fringe", "ponytail", "tail", "braid", "lash", "brow")),
                    ("eye", ("eye", "iris", "pupil", "cornea", "tear")),
                    ("mouth", ("teeth", "tongue", "mouth")),
                    ("body", ("body", "skin", "head", "face"))):
        if any(x in n for x in keys):
            return k
    return "garment/other"


FACE_WORDS = ("eye", "lid", "blink", "wink", "brow", "mouth", "lip", "smile", "frown", "jaw", "cheek", "teeth", "tongue",
              "nose", "sneer", "pucker", "funnel", "viseme", "vrc.", "aa", "ih", "ou", "angry", "sad", "happy", "surpris",
              "fear", "disgust", "squint", "look", "pupil", "iris", "expression")


CORR_WORDS = ("jcm", "cor_", "corr", "bend", "elbow", "knee", "shoulder", "arms up", "arm up", "hands up", "thigh",
              "forearm", "collar", "fix")


def islands(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    seen, sizes = set(), []
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, n = [f], 0
        seen.add(f.index)
        while stack:
            g = stack.pop()
            n += 1
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        sizes.append(n)
    poles = Counter(len(v.link_edges) for v in bm.verts)
    bm.free()
    return sizes, poles


def mat_info(m):
    if not m or not m.node_tree:
        return {"name": m.name if m else None}
    nodes = m.node_tree.nodes
    imgs = [(n.image.name, list(n.image.size), n.image.colorspace_settings.name) for n in nodes
            if n.type == "TEX_IMAGE" and n.image]
    types = Counter(n.type for n in nodes)
    groups = sorted({n.node_tree.name for n in nodes if n.type == "GROUP" and n.node_tree})
    alpha = any(l.to_socket.name == "Alpha" for l in m.node_tree.links)
    return {"name": m.name, "node_types": dict(types.most_common(12)), "groups": groups, "images": imgs[:8],
            "alpha_linked": alpha, "render_method": getattr(m, "surface_render_method", None),
            "toon_hints": [t for t in ("SHADERTORGB", "VALTORGB", "LAYER_WEIGHT", "FRESNEL") if t in types]}


body = max((o for o in visible if kind(o) == "body"), key=lambda o: len(o.data.polygons), default=None)
body_bvh = None
if body:
    ev = body.evaluated_get(dg)
    body_bvh = BVHTree.FromObject(ev, dg)
    bmw = body.matrix_world

meshes = []
for o in visible:
    me = o.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    quads = sum(1 for p in me.polygons if len(p.vertices) == 4)
    sizes, poles = islands(me)
    info = {"name": o.name, "kind": kind(o), "verts": len(me.vertices), "faces": len(me.polygons), "tris": tris,
            "quad_share": round(quads / max(1, len(me.polygons)), 3), "islands": len(sizes),
            "island_faces_median": sorted(sizes)[len(sizes) // 2] if sizes else 0,
            "poles": {k: v for k, v in sorted(poles.items()) if k != 4},
            "modifiers": [f"{m.type}:{m.name}" for m in o.modifiers],
            "shape_keys_face": [k.name for k in me.shape_keys.key_blocks if any(w in k.name.lower() for w in FACE_WORDS)][:200]
            if me.shape_keys else [],
            "shape_keys_total": len(me.shape_keys.key_blocks) if me.shape_keys else 0,
            "shape_keys_corrective": [k.name for k in me.shape_keys.key_blocks if any(w in k.name.lower() for w in CORR_WORDS)][:80]
            if me.shape_keys else [],
            "vertex_groups": len(o.vertex_groups), "uv_layers": [u.name for u in me.uv_layers],
            "materials": [s.material.name for s in o.material_slots if s.material]}
    if body_bvh and o != body and info["kind"] in ("garment/other", "hair"):
        # garment layer: distance of this mesh's vertices from the body surface (sampled)
        inv = bmw.inverted()
        ds = []
        for i in range(0, len(me.vertices), max(1, len(me.vertices) // 400)):
            p = inv @ (o.matrix_world @ me.vertices[i].co)
            hit = body_bvh.find_nearest(p)
            if hit[0] is not None:
                ds.append(hit[3])
        if ds:
            ds.sort()
            info["offset_from_body_mm"] = {"p10": round(ds[len(ds) // 10] * 1000, 1),
                                           "median": round(ds[len(ds) // 2] * 1000, 1),
                                           "p90": round(ds[9 * len(ds) // 10] * 1000, 1)}
    meshes.append(info)
res["meshes"] = meshes
res["materials"] = [mat_info(m) for m in bpy.data.materials if m.users][:80]

arms = []
for a in (o for o in sc.objects if o.type == "ARMATURE"):
    bones = a.data.bones
    deform = [b for b in bones if b.use_deform]
    face_words = ("eye", "lid", "brow", "lip", "mouth", "jaw", "cheek", "tongue", "nose", "teeth")
    face = [b.name for b in deform if any(w in b.name.lower() for w in face_words)]
    cons = Counter(c.type for pb in a.pose.bones for c in pb.constraints)
    drivers = 0
    for idb in list(bpy.data.objects) + list(bpy.data.shape_keys):
        ad = getattr(idb, "animation_data", None)
        if ad:
            drivers += len(ad.drivers)
    arms.append({"name": a.name, "bones": len(bones), "deform_bones": len(deform), "face_deform_bones": len(face),
                 "face_bone_sample": face[:30], "constraints": dict(cons.most_common(10)), "drivers_total": drivers,
                 "bone_collections": [c.name for c in a.data.collections][:30],
                 "has_twist": sum("twist" in b.name.lower() for b in deform),
                 "has_corrective": sum(any(w in b.name.lower() for w in ("corr", "helper", "bulge", "fix")) for b in deform)})
res["armatures"] = arms
res["actions_face"] = [a.name for a in bpy.data.actions if any(w in a.name.lower() for w in FACE_WORDS)][:80]
res["actions_total"] = len(bpy.data.actions)
res["texts"] = [t.name for t in bpy.data.texts]
res["totals"] = {"tris": sum(m["tris"] for m in meshes),
                 "by_kind": {k: sum(m["tris"] for m in meshes if m["kind"] == k) for k in
                             ("body", "hair", "eye", "mouth", "garment/other")}}
(out / "study.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))

# head-region edge dump: rest-pose base mesh (no modifiers), only edges inside the head box. No full-body output.
import numpy as np
pts = []
for o in visible:
    pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
zmax_all = max(p.z for p in pts)
head_body = body
if head_body is None:
    head_body = max(visible, key=lambda o: len(o.data.vertices))
hv = np.array([head_body.matrix_world @ v.co for v in head_body.data.vertices])
ztop = float(hv[:, 2].max())
zlo = ztop - 0.30  # top 30 cm: head, hair and neck
hc = hv[hv[:, 2] > zlo][:, :2].mean(0)  # head centre in plan; drop scene props outside a 30 cm radius
dump = {}
for o in visible:
    me = o.data
    co = np.array([o.matrix_world @ v.co for v in me.vertices]) if len(me.vertices) else np.zeros((0, 3))
    if not len(co):
        continue
    ed = np.array([e.vertices[:] for e in me.edges], dtype=np.int64).reshape(-1, 2)
    near = np.linalg.norm(co[:, :2] - hc, axis=1) < 0.30
    keep = (co[ed[:, 0], 2] > zlo) & (co[ed[:, 1], 2] > zlo) & near[ed[:, 0]] & near[ed[:, 1]]
    if keep.sum() == 0:
        continue
    seg = np.stack([co[ed[keep, 0]], co[ed[keep, 1]]], 1).astype(np.float32)
    dump[f"{kind(o)}|{o.name}"] = seg
np.savez_compressed(out / "head_edges.npz", **dump)
res["head_box"] = {"z_top": round(ztop, 3), "z_low": round(zlo, 3), "meshes": sorted(dump)}
(out / "study.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
print("STUDY", json.dumps(res["totals"]), "meshes", len(meshes), "armatures", [(a["name"], a["bones"]) for a in arms])
