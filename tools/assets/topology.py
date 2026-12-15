"""Conservative geometry diagnostics; no Blender dependency.

Weld coincident coordinates for measurement only so UV seams do not look like
holes. Repeated dominant islands are a heuristic, not semantic recognition.
"""
from collections import Counter
import math


def measure(vertices, faces, precision=6):
    if any(not math.isfinite(c) for v in vertices for c in v):
        raise ValueError("Non-finite vertex coordinate")
    unique, remap, positions = {}, [], []
    for v in vertices:
        key = tuple(round(float(c), precision) for c in v)
        if key not in unique:
            unique[key] = len(positions)
            positions.append(key)
        remap.append(unique[key])
    parent = list(range(len(positions)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    edges = Counter()
    welded_faces = []
    for face in faces:
        ids = [remap[i] for i in face]
        if len(set(ids)) < 3:
            continue
        welded_faces.append(ids)
        for a, b in zip(ids, ids[1:] + ids[:1]):
            if a == b:
                continue
            edges[tuple(sorted((a, b)))] += 1
            parent[find(a)] = find(b)
    groups = {}
    for ids in welded_faces:
        group = groups.setdefault(find(ids[0]), {"vertices": set(), "triangles": 0})
        group["vertices"].update(ids)
        group["triangles"] += len(ids) - 2
    components = []
    total = sum(g["triangles"] for g in groups.values())
    for group in groups.values():
        pts = [positions[i] for i in group["vertices"]]
        low = [min(v[i] for v in pts) for i in range(3)]
        high = [max(v[i] for v in pts) for i in range(3)]
        components.append({"triangles": group["triangles"], "center": [(a + b) / 2 for a, b in zip(low, high)],
                           "dimensions": [b - a for a, b in zip(low, high)]})
    components.sort(key=lambda c: c["triangles"], reverse=True)
    repeated = []
    dominant = [c for c in components if c["triangles"] >= total * .2]
    for i, a in enumerate(dominant):
        for j, b in enumerate(dominant[i + 1:], i + 1):
            dims_similar = all(abs(x - y) <= max(x, y, .001) * .08 for x, y in zip(a["dimensions"], b["dimensions"]))
            counts_similar = min(a["triangles"], b["triangles"]) >= .9 * max(a["triangles"], b["triangles"])
            separate = math.dist(a["center"], b["center"]) > .6 * max(a["dimensions"])
            if dims_similar and counts_similar and separate:
                repeated.append([i, j])
    boundary = [edge for edge, count in edges.items() if count == 1]
    return {"welded_vertices": len(positions), "boundary_edges": len(boundary),
            "boundary_length": sum(math.dist(positions[a], positions[b]) for a, b in boundary),
            "nonmanifold_edges": sum(count > 2 for count in edges.values()),
            "component_count": len(components), "largest_components": components[:8],
            "repeated_dominant_components": repeated}


def damage_errors(before, after):
    errors = []
    if after["boundary_length"] > before["boundary_length"] * 1.1 + .01:
        errors.append("Decimation introduced/increased open-boundary length")
    if after["nonmanifold_edges"] > before["nonmanifold_edges"]:
        errors.append("Decimation increased nonmanifold edges")
    return errors


def blender_measure(meshes):
    vertices, faces = [], []
    for obj in meshes:
        offset = len(vertices)
        vertices.extend(tuple(obj.matrix_world @ v.co) for v in obj.data.vertices)
        faces.extend([offset + i for i in poly.vertices] for poly in obj.data.polygons)
    return measure(vertices, faces)
