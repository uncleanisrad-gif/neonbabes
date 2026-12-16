"""Re-skin a rigged GLB with smooth weights, keeping its skeleton (e.g. a SkinTokens joint layout).

blender -b --python tools/blender/run_script.py -- tools/blender/reweight.py in.glb out.glb report.json [--mix 0.0]

Learned rigs place joints well (arms clip the body less) but their per-vertex weights tear long skirts and
coats (motion_check torn_edges_pct 1.1% on the run vs 0.05% for heat weights, 2026-12-16). This replaces the
weights with Blender heat weights, falling back to a voxel-remeshed proxy (outer shell only) whose weights are
transferred back, the same method as autorig_humanoid.py. --mix M keeps M of the original weights (0..1).
"""
import json
import sys
import time
from pathlib import Path

import bmesh
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
src, out, rep_path = Path(argv[0]), Path(argv[1]), Path(argv[2])
mix = float(argv[argv.index("--mix") + 1]) if "--mix" in argv else 0.0
t0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
# Only a single skinned mesh is supported. Never delete other parts (hair, eyes, clothes): fail instead.
skinned = [o for o in bpy.data.objects if o.type == "MESH"
           and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)]
if len(skinned) != 1:
    raise RuntimeError(f"{len(skinned)} skinned meshes: multipart reweighting is not implemented; "
                       "preserving all source parts")
body = skinned[0]
names = [b.name for b in rig.data.bones]
orig = {}
if mix > 0:
    gi = {g.index: g.name for g in body.vertex_groups}
    for v in body.data.vertices:
        orig[v.index] = {gi[g.group]: g.weight for g in v.groups if g.group in gi}

# Detach: keep the world-space rest shape, drop modifiers and groups.
for m in list(body.modifiers):
    body.modifiers.remove(m)
mw = body.matrix_world.copy()
body.parent = None
body.matrix_world = mw
for g in list(body.vertex_groups):
    body.vertex_groups.remove(g)
rig.animation_data_clear()
for pb in rig.pose.bones:
    pb.matrix_basis.identity()


def weigh(target):
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")


def unweighted(obj):
    idx = {g.index for g in obj.vertex_groups if g.name in names}
    return sum(1 for v in obj.data.vertices if not any(g.group in idx and g.weight > 1e-4 for g in v.groups))


weigh(body)
method, missing = "heat", unweighted(body)
report = {"input": str(src), "heat_unweighted": missing}
if missing:
    for g in list(body.vertex_groups):
        body.vertex_groups.remove(g)
    proxy = body.copy()
    proxy.data = body.data.copy()
    proxy.parent = None
    proxy.matrix_world = body.matrix_world
    bpy.context.collection.objects.link(proxy)
    proxy.modifiers.clear()
    rm = proxy.modifiers.new("remesh", "REMESH")
    rm.mode, rm.voxel_size = "VOXEL", 0.012
    bpy.context.view_layer.objects.active = proxy
    bpy.ops.object.modifier_apply(modifier="remesh")
    bm = bmesh.new()
    bm.from_mesh(proxy.data)
    seen, islands = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, isl = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            isl.append(x)
            for e in x.link_edges:
                o = e.other_vert(x)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        islands.append(isl)
    islands.sort(key=len, reverse=True)
    bmesh.ops.delete(bm, geom=[v for isl in islands[1:] for v in isl], context="VERTS")
    bm.to_mesh(proxy.data)
    bm.free()
    weigh(proxy)
    for n in names:
        body.vertex_groups.new(name=n)
    dt = body.modifiers.new("dt", "DATA_TRANSFER")
    dt.object, dt.use_vert_data = proxy, True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src, dt.layers_vgroup_select_dst = "ALL", "NAME"
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.modifier_move_to_index(modifier="dt", index=0)
    bpy.ops.object.modifier_apply(modifier="dt")
    bpy.data.objects.remove(proxy)
    if not any(m.type == "ARMATURE" for m in body.modifiers):
        am = body.modifiers.new("Armature", "ARMATURE")
        am.object = rig
    body.parent = rig
    body.matrix_parent_inverse = rig.matrix_world.inverted()
    method, missing = "voxel_proxy_transfer", unweighted(body)
if mix > 0:
    for v in body.data.vertices:
        o = orig.get(v.index, {})
        cur = {body.vertex_groups[g.group].name: g.weight for g in v.groups}
        for n in set(o) | set(cur):
            w = (1 - mix) * cur.get(n, 0.0) + mix * o.get(n, 0.0)
            if n not in body.vertex_groups:
                body.vertex_groups.new(name=n)
            body.vertex_groups[n].add([v.index], w, "REPLACE")
bpy.context.view_layer.objects.active = body
bpy.ops.object.vertex_group_normalize_all(lock_active=False)
report.update(ok=missing == 0, weight_method=method, mix=mix, unweighted_vertices=missing,
              vertices=len(body.data.vertices), bones=len(names), seconds=round(time.time() - t0, 1))
rep_path.write_text(json.dumps(report, indent=1))
if missing:
    print("REWEIGHT FAILED", missing, "unweighted")
    sys.exit(1)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", use_selection=True)
print("reweight:", json.dumps(report))
