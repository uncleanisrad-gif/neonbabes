"""Small helper library for procedural asset scripts (run with Blender's bpy).

Conventions every generated asset follows (checked by validate_asset.py):
  * 1 unit = 1 metre, +Z up in Blender (Godot gets +Y up via glTF).
  * Asset faces -Y in Blender (= +Z "forward" in glTF / Godot).
  * Origin at the centre of the base (lowest point at z = 0).
  * Every face has UVs; textures are power-of-two, at most 1024 px.
"""
import math
from pathlib import Path

import bpy  # must come before bmesh
import bmesh
import numpy as np
from mathutils import Vector


def srgb_to_linear(c):
    return tuple(x ** 2.2 for x in c)


class Builder:
    def __init__(self, name):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.materials = []  # (name, color, emission, image)
        self.mat_index = {}
        self.texel = 1.0  # UV units per metre for cube-projected faces

    # ---------------------------------------------------------------- materials
    def material(self, name, color=(1, 1, 1), emission=0.0, image=None, roughness=0.7, metallic=0.0):
        if name not in self.mat_index:
            self.mat_index[name] = len(self.materials)
            self.materials.append((name, color, emission, image, roughness, metallic))
        return self.mat_index[name]

    def image(self, name, rgb, out_dir):
        """rgb: float array (h, w, 3) in sRGB 0..1, row 0 = top."""
        h, w, _ = rgb.shape
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[..., :3] = np.clip(rgb[::-1], 0, 1)  # Blender rows start at the bottom
        img = bpy.data.images.new(name, w, h, alpha=False)
        img.pixels.foreach_set(rgba.ravel())
        path = Path(out_dir) / f"{name}.png"
        img.filepath_raw = str(path)
        img.file_format = "PNG"
        img.save()
        return img

    # ---------------------------------------------------------------- geometry
    def box(self, center, size, mat, bevel=0.0, uv_rect=None, uv_face=None):
        """Axis-aligned box. uv_rect=(u0, v0, u1, v1) maps one face ('front'
        = -Y, 'top', ...) to that texture rectangle; other faces are cube-projected."""
        c, s = Vector(center), Vector(size) / 2
        ret = bmesh.ops.create_cube(self.bm, size=1.0)
        verts = ret["verts"]
        for v in verts:
            v.co = Vector((c.x + v.co.x * 2 * s.x, c.y + v.co.y * 2 * s.y, c.z + v.co.z * 2 * s.z))
        faces = list({f for v in verts for f in v.link_faces})
        for f in faces:
            f.material_index = mat
        if bevel > 0:
            edges = list({e for f in faces for e in f.edges})
            res = bmesh.ops.bevel(self.bm, geom=edges + verts, offset=bevel, segments=1, affect="EDGES")
            faces = list({f for f in res["faces"]} | {f for f in faces if f.is_valid})
            for f in faces:
                f.material_index = mat
        for f in faces:
            if not f.is_valid:
                continue
            self._cube_uv(f)
            if uv_rect and uv_face and self._face_dir(f) == uv_face:
                self._rect_uv(f, uv_rect)
        return faces

    def cylinder(self, base, height, radius, mat, segments=12, axis="z"):
        ret = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=segments,
                                    radius1=radius, radius2=radius, depth=height)
        for v in ret["verts"]:
            co = v.co.copy()
            co.z += height / 2  # create_cone is centred; start at `base` instead
            if axis == "x":
                co = Vector((co.z, co.x, co.y))
            elif axis == "y":
                co = Vector((co.x, co.z, co.y))
            v.co = Vector(base) + co
        faces = list({f for v in ret["verts"] for f in v.link_faces})
        for f in faces:
            f.material_index = mat
            self._cube_uv(f)
        return faces

    @staticmethod
    def _face_dir(f):
        n = f.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        return {(0, 1): "right", (0, -1): "left", (1, 1): "back", (1, -1): "front",
                (2, 1): "top", (2, -1): "bottom"}[(a, 1 if n[a] > 0 else -1)]

    def _cube_uv(self, f):
        f.normal_update()
        n = f.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        i, j = [(1, 2), (0, 2), (0, 1)][a]
        for loop in f.loops:
            co = loop.vert.co
            loop[self.uv].uv = (co[i] * self.texel, co[j] * self.texel)

    def _rect_uv(self, f, rect):
        u0, v0, u1, v1 = rect
        n = f.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        i, j = [(1, 2), (0, 2), (0, 1)][a]
        cs = [l.vert.co for l in f.loops]
        lo_i, hi_i = min(c[i] for c in cs), max(c[i] for c in cs)
        lo_j, hi_j = min(c[j] for c in cs), max(c[j] for c in cs)
        flip = n[a] > 0 and a in (1,)  # keep text readable on -Y faces
        for loop in f.loops:
            co = loop.vert.co
            t = (co[i] - lo_i) / max(hi_i - lo_i, 1e-6)
            if flip:
                t = 1 - t
            loop[self.uv].uv = (u0 + (u1 - u0) * t, v0 + (v1 - v0) * (co[j] - lo_j) / max(hi_j - lo_j, 1e-6))

    # ---------------------------------------------------------------- output
    def finish(self, out_path, smooth=False):
        out_path = Path(out_path)
        # Put the origin at the centre of the base.
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zmin = min(v.co.z for v in bm.verts)
        off = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, zmin))
        for v in bm.verts:
            v.co -= off
        mesh = bpy.data.meshes.new(self.name)
        bm.to_mesh(mesh)
        bm.free()
        for p in mesh.polygons:
            p.use_smooth = smooth
        for name, color, emission, image, rough, metal in self.materials:
            mat = bpy.data.materials.new(name)
            mat.use_nodes = True
            nodes = mat.node_tree.nodes
            bsdf = nodes["Principled BSDF"]
            bsdf.inputs["Base Color"].default_value = srgb_to_linear(color) + (1.0,)
            bsdf.inputs["Roughness"].default_value = rough
            bsdf.inputs["Metallic"].default_value = metal
            if image is not None:
                tex = nodes.new("ShaderNodeTexImage")
                tex.image = image
                mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
                if emission > 0:
                    mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            elif emission > 0:
                bsdf.inputs["Emission Color"].default_value = srgb_to_linear(color) + (1.0,)
            if emission > 0:
                bsdf.inputs["Emission Strength"].default_value = emission
            mesh.materials.append(mat)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        bpy.ops.export_scene.gltf(filepath=str(out_path), export_format="GLB")
        return out_path


def noise(h, w, scale, seed=0, octaves=3):
    """Cheap tileable value noise, 0..1."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), dtype=np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        cells = max(2, int(scale * 2 ** o))
        grid = rng.random((cells, cells)).astype(np.float32)
        ys = np.linspace(0, cells, h, endpoint=False)
        xs = np.linspace(0, cells, w, endpoint=False)
        y0, x0 = ys.astype(int), xs.astype(int)
        fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        y1, x1 = (y0 + 1) % cells, (x0 + 1) % cells
        a = grid[y0][:, x0]
        b = grid[y0][:, x1]
        c = grid[y1][:, x0]
        d = grid[y1][:, x1]
        out += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)
        total += amp
        amp *= 0.5
    return out / total
