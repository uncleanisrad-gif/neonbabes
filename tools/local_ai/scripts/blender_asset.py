"""Run inside Blender. Static props only; never route a rigged character here."""
import argparse
import json
import math
from pathlib import Path
import random
import sys

import bpy
import bmesh
from mathutils import Vector


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = .85
    return mat


def box(name, location, scale, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    return obj


def procedural(kind, seed):
    rng = random.Random(seed)
    if kind == "crate":
        wood = material("wood", (.29, .15, .065))
        trim = material("trim", (.43, .26, .12))
        box("crate_body", (0, 0, .5), (.9, .9, .9), wood)
        for x in (-.46, .46):
            for y in (-.46, .46):
                box("corner", (x, y, .5), (.08, .08, 1), trim)
        for z in (.06, .94):
            for x in (-.46, .46):
                box("side_rail", (x, 0, z), (.08, .92, .08), trim)
            for y in (-.46, .46):
                box("front_rail", (0, y, z), (.92, .08, .08), trim)
    else:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.5)
        obj = bpy.context.object
        obj.name = "fallback_rock"
        for vert in obj.data.vertices:
            vert.co *= rng.uniform(.8, 1.15)
        obj.data.materials.append(material("stone", (.32, .33, .3)))


def bounds(objects):
    coords = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    return Vector([min(v[i] for v in coords) for i in range(3)]), Vector([max(v[i] for v in coords) for i in range(3)])


def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def tris(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--primitive", choices=["crate", "rock"])
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    spec = json.loads(args.spec.read_text())
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    if args.input:
        bpy.ops.import_scene.gltf(filepath=str(args.input))
        if any(obj.type == "ARMATURE" for obj in bpy.context.scene.objects):
            raise ValueError("Rigged model rejected: use a character-specific pipeline")
    else:
        procedural(args.primitive, spec["seed"])
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not objects or not sum(tris(o) for o in objects):
        raise ValueError("No mesh triangles")
    for obj in objects:
        if obj.data.shape_keys:
            raise ValueError("Shape keys require a character-specific pipeline")
        world = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = world
        activate(obj)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.context.view_layer.update()
    low, high = bounds(objects)
    extent = max(high - low)
    if not math.isfinite(extent) or extent <= 0:
        raise ValueError("Invalid dimensions")
    center = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    factor = spec["size_m"] / extent
    for obj in objects:
        obj.location = (obj.location - center) * factor
        obj.scale *= factor
        activate(obj)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    original_triangles = sum(tris(o) for o in objects)
    budget = int(spec["triangle_budget"])
    if original_triangles > budget:
        for obj in objects:
            activate(obj)
            modifier = obj.modifiers.new("budget", "DECIMATE")
            modifier.ratio = min(1.0, budget * .95 / original_triangles)
            bpy.ops.object.modifier_apply(modifier=modifier.name)
    for obj in objects:
        activate(obj)
        modifier = obj.modifiers.new("triangles", "TRIANGULATE")
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    # Preserve existing UVs. No remesh/unwrap is done after texture generation.
    image_nodes = [node for obj in objects for mat in obj.data.materials
                   if mat and mat.use_nodes for node in mat.node_tree.nodes
                   if node.type == "TEX_IMAGE"]
    image_missing = any(node.image is None for node in image_nodes)
    images = {node.image for node in image_nodes if node.image}
    texture_sizes = []
    for image in images:
        width, height = image.size
        if width <= 0 or height <= 0:
            image_missing = True
            continue
        scale = min(1, spec["texture_limit"] / max(width, height))
        if scale < 1:
            image.scale(max(1, int(width * scale)), max(1, int(height * scale)))
        image.pack()
        texture_sizes.append(list(image.size))
    triangle_count = sum(tris(o) for o in objects)
    vertices = [v for o in objects for v in o.data.vertices]
    finite = all(math.isfinite(c) for v in vertices for c in v.co)
    uv_ok = all(o.data.uv_layers.active is not None for o in objects
                if any(mat and mat.use_nodes and any(n.type == "TEX_IMAGE" for n in mat.node_tree.nodes)
                       for mat in o.data.materials))
    materials = {m for o in objects for m in o.data.materials if m}
    degenerate = sum(p.area <= 1e-12 for o in objects for p in o.data.polygons)
    nonmanifold = 0
    for obj in objects:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        nonmanifold += sum(not e.is_manifold for e in bm.edges)
        bm.free()
    bpy.context.view_layer.update()
    low, high = bounds(objects)
    metrics = {
        "blender_version": bpy.app.version_string, "triangles": triangle_count,
        "source_triangles": original_triangles, "vertices": len(vertices),
        "materials": len(materials), "texture_sizes": texture_sizes,
        "finite_vertices": finite, "textured_meshes_have_uvs": uv_ok,
        "missing_images": image_missing, "degenerate_faces": degenerate,
        "nonmanifold_edges": nonmanifold, "dimensions_m": list(high - low),
        "collision_bounds": {"min": list(low), "max": list(high)},
        "art_quality": "not_evaluated",
        "passed": 0 < triangle_count <= budget and finite and uv_ok and not image_missing and degenerate == 0 and 0 < len(materials) <= 8,
        "note": "Nonmanifold count is diagnostic; collision is separately tested in Godot."
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "metrics.json").write_text(json.dumps(metrics, indent=2))
    if not metrics["passed"]:
        raise ValueError("Technical validation failed; see metrics.json")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=str(args.output / "asset.glb"), export_format="GLB",
                             use_selection=True, export_yup=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output / "asset.blend"))
    print(json.dumps(metrics))


if __name__ == "__main__":
    main()
