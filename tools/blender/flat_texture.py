"""Flat-colour (cel) texturing for an image-to-3D character shape. Headless Blender.

blender --background --factory-startup --python tools/blender/flat_texture.py -- \
    shape.glb concept_rgba.png out.glb report.json [--tris 50000] [--colors 8] [--face-texture]

Replaces Hunyuan paint (owner 2026-12-15: painted textures wrong; cel look wants flat regions).
1. Decimate the shape to a game budget (no UVs exist yet, so no rebake is needed).
2. Project the concept (RGBA, background removed) orthographically from the front (-Y), fitting the
   mesh's front bounds to the mask's bounds; ray-cast to keep only front-visible faces.
3. k-means the concept's opaque pixels into a small palette; give each visible face its colour.
4. Faces no view reaches (back, sides) take the nearest labelled face's region over the surface.
5. A few majority-filter passes remove line-art speckle. One material per region, plain colour:
   the toon shader adds light, shadow bands and outlines. The darkest top-of-head region is named
   "Hair" (two-sided in ToonMaterials).
6. --face-texture: the head's front-visible faces get UVs into the concept and an image material
   ("Face"), so eyes and mouth stay crisp.
7. --mirror-back: faces seen from the back (+Y) take the colour at the same (x, z) of the front view,
   assuming front/back look alike (crates, machines, barriers). Without it the whole back was filled
   from the nearest front region, which left large wrong-colour blotches (round-2 props, 2026-12-16).
Always ends with a smart UV unwrap (plain-colour materials need no texture, but game assets must have UVs).
"""
import json
import sys
from collections import Counter, deque
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]  # direct or via run_script.py
src, concept, out, report_path = map(Path, argv[:4])
opt = {"--tris": 50000, "--colors": 8, "--height": 0.0, "--longest": 0.0}
face_texture = "--face-texture" in argv
mirror_back = "--mirror-back" in argv
for i, a in enumerate(argv):
    if a in opt:
        opt[a] = float(argv[i + 1]) if a in ("--height", "--longest") else int(argv[i + 1])
rep = {"input": str(src), "concept": str(concept)}

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for m in list(obj.data.materials):
    obj.data.materials.clear()
    break

# 1. decimate
tris0 = sum(len(p.vertices) - 2 for p in obj.data.polygons)
if tris0 > opt["--tris"]:
    mod = obj.modifiers.new("dec", "DECIMATE")
    mod.ratio = opt["--tris"] / tris0
    bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.dissolve_degenerate(threshold=1e-5)  # collapse leaves zero-area slivers (drone, 2026-12-16)
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.quads_convert_to_tris()
bpy.ops.object.mode_set(mode="OBJECT")
me = obj.data
rep["triangles_in"], rep["triangles"] = tris0, len(me.polygons)

# 2. projection setup
img = bpy.data.images.load(str(concept))
W, H = img.size
px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1]  # row 0 = top
alpha = px[..., 3] > 0.5
ys, xs = np.nonzero(alpha)
mx0, mx1, my0, my1 = xs.min(), xs.max(), ys.min(), ys.max()
co = np.array([v.co for v in me.vertices])
x0, x1, z0, z1 = co[:, 0].min(), co[:, 0].max(), co[:, 2].min(), co[:, 2].max()


def to_px(p):
    u = mx0 + (p[0] - x0) / (x1 - x0) * (mx1 - mx0)
    v = my1 - (p[2] - z0) / (z1 - z0) * (my1 - my0)
    return u, v


bvh = BVHTree.FromPolygons([tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
front = Vector((0, -1, 0))
n_f = len(me.polygons)
visible = np.zeros(n_f, bool)
uv_img = np.zeros((n_f, 2))
for p in me.polygons:
    c = p.center
    uv_img[p.index] = to_px(c)
    if p.normal.dot(front) < 0.15:
        continue
    hit = bvh.ray_cast(c + front * 1e-3, front)
    if hit[0] is None:
        u, v = uv_img[p.index]
        if 0 <= int(v) < H and 0 <= int(u) < W and alpha[int(v), int(u)]:
            visible[p.index] = True
rep["front_visible_faces"] = int(visible.sum())
if mirror_back:
    back = Vector((0, 1, 0))
    nb = 0
    for p in me.polygons:
        if visible[p.index] or p.normal.dot(back) < 0.15:
            continue
        hit = bvh.ray_cast(p.center + back * 1e-3, back)
        if hit[0] is None:
            u, v = uv_img[p.index]
            if 0 <= int(v) < H and 0 <= int(u) < W and alpha[int(v), int(u)]:
                visible[p.index] = True
                nb += 1
    rep["back_mirrored_faces"] = nb

# 3. palette: k-means in Lab with lightness down-weighted, so light and shadow of one material
#    stay one region; then a 2D mode filter on the concept's label map removes line art and speckle.
def srgb_to_lab(c):
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


LW = 0.35  # lightness weight
lab_img = srgb_to_lab(px[..., :3]) * np.array([LW, 1, 1])
pix = lab_img[alpha]
rng = np.random.default_rng(0)
sample = pix[rng.choice(len(pix), min(60000, len(pix)), replace=False)]
k = opt["--colors"]
order = np.argsort(sample[:, 0])
cent = sample[order[np.linspace(0, len(order) - 1, k).astype(int)]].copy()
for _ in range(30):
    lab = np.argmin(((sample[:, None] - cent[None]) ** 2).sum(-1), 1)
    for j in range(k):
        if (lab == j).any():
            cent[j] = sample[lab == j].mean(0)
label_img = np.full((H, W), -1)
label_img[alpha] = np.argmin(((pix[:, None] - cent[None]) ** 2).sum(-1), 1)
# mode filter (box votes per label via integral images)
R = max(3, int(0.006 * max(H, W)))
votes = np.zeros((k, H, W), np.float32)
for j in range(k):
    m = (label_img == j).astype(np.float32)
    ii = np.pad(m, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    y0 = np.clip(np.arange(H) - R, 0, H); y1 = np.clip(np.arange(H) + R + 1, 0, H)
    x0_ = np.clip(np.arange(W) - R, 0, W); x1_ = np.clip(np.arange(W) + R + 1, 0, W)
    votes[j] = ii[y1][:, x1_] - ii[y0][:, x1_] - ii[y1][:, x0_] + ii[y0][:, x0_]
label_img = np.where(alpha, votes.argmax(0), -1)
# display colour of each region: median sRGB of its pixels, lightness kept (the toon shader shades it)
cent_rgb = np.array([np.median(px[..., :3][label_img == j], 0) if (label_img == j).any() else [0.5] * 3
                     for j in range(k)])

labels = np.full(n_f, -1)
for f in np.nonzero(visible)[0]:
    u, v = uv_img[f]
    if 0 <= int(v) < H and 0 <= int(u) < W and label_img[int(v), int(u)] >= 0:
        labels[f] = int(label_img[int(v), int(u)])

# 4. propagate over face adjacency (multi-source BFS)
bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
adj = [[g.index for e in f.edges for g in e.link_faces if g.index != f.index] for f in bm.faces]
bm.free()
q = deque(np.nonzero(labels >= 0)[0].tolist())
while q:
    f = q.popleft()
    for g in adj[f]:
        if labels[g] < 0:
            labels[g] = labels[f]
            q.append(g)
labels[labels < 0] = 0

# 5. majority filter
for _ in range(6):
    new = labels.copy()
    for f in range(n_f):
        if adj[f]:
            c = Counter(labels[g] for g in adj[f])
            lab, n = c.most_common(1)[0]
            if n >= 2 and lab != labels[f]:
                new[f] = lab
    labels = new

# small islands (< 0.4% of faces) join the neighbouring region they touch most
for _ in range(3):
    seen = np.zeros(n_f, bool)
    for f0 in range(n_f):
        if seen[f0]:
            continue
        comp, q2, border = [f0], deque([f0]), Counter()
        seen[f0] = True
        while q2:
            f = q2.popleft()
            for g in adj[f]:
                if labels[g] == labels[f0]:
                    if not seen[g]:
                        seen[g] = True
                        comp.append(g)
                        q2.append(g)
                else:
                    border[labels[g]] += 1
        if len(comp) < 0.004 * n_f and border:
            labels[comp] = border.most_common(1)[0][0]

used = sorted(set(labels.tolist()))
centers_z = {j: np.mean([me.polygons[f].center.z for f in np.nonzero(labels == j)[0]]) for j in used}
area = {j: sum(me.polygons[f].area for f in np.nonzero(labels == j)[0]) for j in used}
lum = {j: float(cent_rgb[j] @ np.array([0.2126, 0.7152, 0.0722])) for j in used}
height = z1 - z0
dark_top = [j for j in used if lum[j] < 0.25 and centers_z[j] > z0 + 0.55 * height]
hair = max(dark_top, key=lambda j: area[j]) if dark_top else None

names = {}
for j in used:
    names[j] = "Hair" if j == hair else f"Region{j}"
mats = {}
for j in used:
    m = bpy.data.materials.new(names[j])
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    lin = [c ** 2.2 if c > 0.04045 else c / 12.92 for c in cent_rgb[j]]  # sRGB pixels -> linear factor
    bsdf.inputs["Base Color"].default_value = (*lin, 1)
    bsdf.inputs["Roughness"].default_value = 0.8
    me.materials.append(m)
    mats[j] = len(me.materials) - 1
for p in me.polygons:
    p.material_index = mats[labels[p.index]]
    p.use_smooth = True

# 6. optional face texture: head = top 13% of height, front-visible faces
if face_texture:
    head_z = z1 - 0.13 * height
    fm = bpy.data.materials.new("Face")
    fm.use_nodes = True
    tex = fm.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    fm.node_tree.links.new(tex.outputs["Color"], fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    me.materials.append(fm)
    face_idx = len(me.materials) - 1
    uvl = me.uv_layers.new(name="UVMap")
    n_face = 0
    for p in me.polygons:
        for li in p.loop_indices:
            u, v = to_px(me.vertices[me.loops[li].vertex_index].co)
            uvl.data[li].uv = (u / W, 1 - v / H)
        if visible[p.index] and p.center.z > head_z and names[labels[p.index]] != "Hair":
            p.material_index = face_idx
            n_face += 1
    rep["face_texture_faces"] = n_face

# real-world scale (--height or --longest metres), origin at the base centre
co = np.array([v.co for v in me.vertices])
lo, hi = co.min(0), co.max(0)
scale = 1.0
if opt["--height"] > 0:
    scale = opt["--height"] / (hi[2] - lo[2])
elif opt["--longest"] > 0:
    scale = opt["--longest"] / (hi - lo).max()
off = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
for v in me.vertices:
    v.co = tuple((np.array(v.co) - off) * scale)
me.update()
rep["scale"] = round(float(scale), 4)
rep["size_m"] = [round(float(x), 3) for x in (hi - lo) * scale]

if not me.uv_layers:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
rep["palette"] = [{"name": names[j], "rgb": [round(float(c), 3) for c in cent_rgb[j]],
                   "faces": int((labels == j).sum())} for j in used]
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", use_selection=False)
rep["output"] = str(out)
rep["ok"] = True
report_path.write_text(json.dumps(rep, indent=1))
print("flat_texture:", json.dumps({k: rep[k] for k in ("triangles", "front_visible_faces")}), [p["name"] for p in rep["palette"]])
