"""Measure arm-through-body clipping in every animation of a skinned GLB (objective motion test).

blender -b --python tools/blender/run_script.py -- tools/blender/motion_check.py in.glb report.json

For each action and every 2nd frame: evaluate the skinned mesh, split vertices into ARM (dominant weight on
upper arm / forearm / hand) and BODY (everything else), and count ARM vertices that lie inside the BODY
surface (nearest BODY point within 8 cm with the arm vertex behind its normal). Reports the worst and mean
percentage of arm vertices inside the body per action, plus which frame is worst. Lower is better.
UNCALIBRATED DIAGNOSTIC (Astra review, 2026-12-16): largest mesh only, arm mask taken from the weights under
test, mesh-local 8 cm search, vertex-count (not area) weighted. No pass threshold is established; compare
runs of the same asset only, and judge quality from renders.
Also reports mesh tearing/stretching: stretch_p999 = the 99.9th percentile edge-length ratio (posed / rest)
and torn_edges_pct = edges stretched over 2x (a skirt skinned to separate legs shreds; owner, 2026-12-16).
"""
import json
import re
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
src, rep_path = Path(argv[0]), Path(argv[1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
mesh = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
ARM_RE = re.compile(r"(upper_?arm|lower_?arm|forearm|hand|elbow|wrist)", re.I)
gname = {g.index: g.name for g in mesh.vertex_groups}
is_arm = []
for v in mesh.data.vertices:
    best = max(v.groups, key=lambda g: g.weight, default=None)
    is_arm.append(bool(best and ARM_RE.search(gname.get(best.group, ""))))
arm_idx = [i for i, a in enumerate(is_arm) if a]
report = {"asset": str(src), "arm_vertices": len(arm_idx), "actions": {}}
report["metric_status"] = "uncalibrated_diagnostic"
report["scope"] = "largest_mesh_only; weight-derived arm mask; mesh-local distances"
if not arm_idx:
    raise RuntimeError("No arm-weighted vertices: clipping is unknown, not zero")
EDGES = [tuple(e.vertices) for e in mesh.data.edges]
REST = [(mesh.data.vertices[a].co - mesh.data.vertices[b].co).length for a, b in EDGES]
dg = bpy.context.evaluated_depsgraph_get()
scn = bpy.context.scene
for act in bpy.data.actions:
    rig.animation_data_create()
    rig.animation_data.action = act
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    f0, f1 = (int(x) for x in act.frame_range)
    worst, total, n, worst_f = 0.0, 0.0, 0, f0
    s999, torn = 0.0, 0.0
    for f in range(f0, f1 + 1, 2):
        scn.frame_set(f)
        ev = mesh.evaluated_get(dg)
        me = ev.to_mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        body_faces = [fc for fc in bm.faces if not all(is_arm[v.index] for v in fc.verts)]
        bm2 = bmesh.new()
        vmap = {}
        for fc in body_faces:
            if sum(is_arm[v.index] for v in fc.verts) == 0:
                vs = []
                for v in fc.verts:
                    if v.index not in vmap:
                        vmap[v.index] = bm2.verts.new(v.co)
                    vs.append(vmap[v.index])
                try:
                    bm2.faces.new(vs)
                except ValueError:
                    pass
        bm2.normal_update()
        tree = BVHTree.FromBMesh(bm2)
        inside = 0
        for i in arm_idx:
            co = me.vertices[i].co
            hit = tree.find_nearest(co, 0.08)
            if hit[0] is not None and (co - hit[0]).dot(hit[1]) < -0.004:
                inside += 1
        pct = 100.0 * inside / max(len(arm_idx), 1)
        ratios = sorted((me.vertices[a].co - me.vertices[b].co).length / r for (a, b), r in zip(EDGES, REST) if r > 1e-5)
        if ratios:
            s999 = max(s999, ratios[int(len(ratios) * 0.999) - 1])
            torn = max(torn, 100.0 * sum(1 for x in ratios if x > 2.0) / len(ratios))
        total += pct
        n += 1
        if pct > worst:
            worst, worst_f = pct, f
        bm.free()
        bm2.free()
        ev.to_mesh_clear()
    report["actions"][act.name] = {"worst_pct": round(worst, 2), "mean_pct": round(total / max(n, 1), 2),
                                   "worst_frame": worst_f, "stretch_p999": round(s999, 2),
                                   "torn_edges_pct": round(torn, 3)}
    print(act.name, report["actions"][act.name], flush=True)
rep_path.write_text(json.dumps(report, indent=1))
