"""Pipeline test: import a VRM (glTF-based) model, restyle it and attach
code-built hard-surface gear, then export a GLB for Godot. No GUI needed.

python vrm_pipeline_test.py <in.vrm> <out.glb>
"""
import json
import math
import shutil
import struct
import sys
import tempfile
from pathlib import Path

import bpy  # must come before bmesh
import bmesh
from mathutils import Vector

src, out = Path(sys.argv[-2]), Path(sys.argv[-1])

# Find the right forearm bone from the VRM humanoid map.
data = src.read_bytes()
n = struct.unpack("<I", data[12:16])[0]
gltf = json.loads(data[20:20 + n])
human = gltf["extensions"]["VRMC_vrm"]["humanoid"]["humanBones"]
names = {k: gltf["nodes"][v["node"]].get("name") for k, v in human.items()}

bpy.ops.wm.read_factory_settings(use_empty=True)
tmp = Path(tempfile.mkdtemp()) / "model.glb"
shutil.copy(src, tmp)
bpy.ops.import_scene.gltf(filepath=str(tmp))

arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
# Cleanup: remove importer-made bone display shapes, then helper meshes
# that are not skinned to the skeleton.
for pb in arm.pose.bones:
    pb.custom_shape = None
for o in list(bpy.data.objects):
    if o.type == "MESH" and not any(m.type == "ARMATURE" for m in o.modifiers):
        print("removed unskinned helper mesh:", o.name)
        bpy.data.objects.remove(o)
lower = arm.data.bones[names["rightLowerArm"]]
hand = arm.data.bones[names["rightHand"]]
a = arm.matrix_world @ lower.head_local
b = arm.matrix_world @ hand.head_local
print("forearm", tuple(round(x, 3) for x in a), "->", tuple(round(x, 3) for x in b))

# Restyle: hair and outfit colors toward Mei's palette (multiplies textures).
for mat in bpy.data.materials:
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if not bsdf:
        continue
    lname = mat.name.lower()
    if "hair" in lname:
        bsdf.inputs["Base Color"].default_value = (0.03, 0.025, 0.04, 1)

# Build a segmented gauntlet around the forearm.
bm = bmesh.new()
axis = (b - a)
length = axis.length
d = axis.normalized()
u = d.cross(Vector((0, 0, 1)))
if u.length < 1e-4:
    u = d.cross(Vector((0, 1, 0)))
u.normalize()
v = d.cross(u).normalized()
rings = []
profile = [(0.1, 0.048), (0.25, 0.056), (0.5, 0.06), (0.75, 0.058), (0.95, 0.055), (1.1, 0.05)]
seg = 16
for t, r in profile:
    c = a + axis * t
    rings.append([bm.verts.new(c + (u * math.cos(2 * math.pi * i / seg) + v * math.sin(2 * math.pi * i / seg)) * r) for i in range(seg)])
for r0, r1 in zip(rings, rings[1:]):
    for i in range(seg):
        bm.faces.new((r0[i], r0[(i + 1) % seg], r1[(i + 1) % seg], r1[i]))
for ring in (rings[0], rings[-1]):
    bm.faces.new(ring)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm_uv = bm.loops.layers.uv.new("UVMap")
for f in bm.faces:  # simple cylindrical UVs
    for loop in f.loops:
        p = loop.vert.co - a
        loop[bm_uv].uv = (math.atan2(p.dot(v), p.dot(u)) / (2 * math.pi) + 0.5, p.dot(d) / length)
mesh = bpy.data.meshes.new("Gauntlet")
bm.to_mesh(mesh)
for p in mesh.polygons:
    p.use_smooth = True
mat = bpy.data.materials.new("Gauntlet")
mat.use_nodes = True
mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.5, 0.012, 0.016, 1)
mesh.materials.append(mat)
g = bpy.data.objects.new("Gauntlet", mesh)
bpy.context.scene.collection.objects.link(g)
# Skin it 100% to the forearm bone: the standard, export-safe way to attach gear.
g.parent = arm
group = g.vertex_groups.new(name=lower.name)
group.add(list(range(len(mesh.vertices))), 1.0, "REPLACE")
mod = g.modifiers.new("Armature", "ARMATURE")
mod.object = arm

bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB")
print("exported", out)
