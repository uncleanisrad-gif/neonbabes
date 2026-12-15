"""Builds Mei (the brawler heroine) as a low-poly toon mesh and exports a GLB.

Run with Blender's Python (pip package `bpy`, or `blender -b -P`):
    python build_mei.py <output.glb>

Everything is generated from numbers in this file: body profiles, clothing,
hair strands and a painted face texture. Blender: +Z is up, she faces -Y,
her right side is -X. A-pose so she can be rigged later.
"""
import math
import sys
from pathlib import Path

import bpy  # must come before bmesh
import bmesh
import numpy as np
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)

OUT = Path(next((a for a in sys.argv[1:] if a.endswith(".glb")), "mei.glb")).resolve()

# ----------------------------------------------------------------- palette (sRGB)
PALETTE = {
    "Skin": (1.0, 0.86, 0.78),
    "Face": (1.0, 1.0, 1.0),  # uses the painted texture
    "Hair": (0.16, 0.13, 0.19),
    "Top": (0.95, 0.92, 0.86),
    "Band": (0.14, 0.13, 0.17),
    "Skirt": (0.17, 0.16, 0.21),
    "Belt": (0.42, 0.14, 0.14),
    "Sleeve": (0.12, 0.11, 0.15),
    "Sock": (0.13, 0.12, 0.17),
    "Boot": (0.72, 0.12, 0.14),
    "Sole": (0.2, 0.16, 0.16),
    "Gauntlet": (0.72, 0.12, 0.14),
    "Steel": (0.62, 0.64, 0.7),
    "Glove": (0.14, 0.13, 0.17),
    "Strap": (0.2, 0.17, 0.2),
    "Tie": (0.8, 0.14, 0.18),
}
MAT_NAMES = list(PALETTE)
M = {name: i for i, name in enumerate(MAT_NAMES)}

# ----------------------------------------------------------------- body profiles
# (z, half-width x, half-depth y, y offset). Front is -Y.
TORSO = [
    (0.86, 0.07, 0.06, 0.0),
    (0.90, 0.15, 0.10, 0.0),
    (0.95, 0.172, 0.11, 0.005),
    (1.00, 0.165, 0.105, 0.005),
    (1.06, 0.125, 0.085, 0.0),
    (1.12, 0.128, 0.087, 0.0),
    (1.19, 0.14, 0.095, -0.005),
    (1.26, 0.148, 0.10, -0.01),
    (1.33, 0.152, 0.095, -0.005),
    (1.40, 0.165, 0.085, 0.0),
    (1.445, 0.105, 0.07, 0.0),
    (1.48, 0.05, 0.045, 0.0),
]
HEAD = [
    (1.535, 0.012, 0.012, -0.055),
    (1.555, 0.045, 0.05, -0.035),
    (1.585, 0.072, 0.08, -0.018),
    (1.62, 0.088, 0.097, -0.008),
    (1.66, 0.096, 0.105, 0.0),
    (1.71, 0.099, 0.109, 0.004),
    (1.76, 0.093, 0.104, 0.006),
    (1.80, 0.075, 0.088, 0.006),
    (1.83, 0.045, 0.055, 0.005),
    (1.845, 0.008, 0.008, 0.005),
]
HEAD_CENTER = Vector((0.0, 0.0, 1.69))
BUSTS = [  # (center, radii) ellipsoids under the crop top
    (Vector((0.068, -0.072, 1.265)), Vector((0.07, 0.072, 0.068))),
    (Vector((-0.068, -0.072, 1.265)), Vector((0.07, 0.072, 0.068))),
    (Vector((0.0, -0.068, 1.27)), Vector((0.06, 0.06, 0.05))),
]


def profile(table, z):
    z = min(max(z, table[0][0]), table[-1][0])
    for a, b in zip(table, table[1:]):
        if a[0] <= z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0.0
            return tuple(a[i] + (b[i] - a[i]) * t for i in range(1, 4))
    return table[-1][1:]


def surface_y(table, x, z, side):
    """y of the body surface at (x, z); side -1 = front, +1 = back."""
    rx, ry, yo = profile(table, z)
    k = max(0.0, 1.0 - (x / rx) ** 2) if rx > 0 else 0.0
    y = yo + side * ry * math.sqrt(k)
    if table is TORSO and side < 0:
        for c, r in BUSTS:
            q = 1.0 - ((x - c.x) / r.x) ** 2 - ((z - c.z) / r.z) ** 2
            if q > 0:
                y = min(y, c.y - r.y * math.sqrt(q))
    return y


# ----------------------------------------------------------------- mesh helpers
bm = bmesh.new()
uv_layer = bm.loops.layers.uv.new("UVMap")


def add_loft(rings, mat, cap_start=True, cap_end=True, mat_fn=None):
    """rings: list of lists of Vector, same count each. Quads between rings."""
    vrings = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for a, b in zip(vrings, vrings[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = M[mat_fn(f.calc_center_median()) if mat_fn else mat]
    for ring, flip, do in ((vrings[0], True, cap_start), (vrings[-1], False, cap_end)):
        if not do:
            continue
        center = sum((v.co for v in ring), Vector()) / n
        cv = bm.verts.new(center)
        for i in range(n):
            j = (i + 1) % n
            verts = (cv, ring[j], ring[i]) if flip else (cv, ring[i], ring[j])
            f = bm.faces.new(verts)
            f.material_index = M[mat_fn(f.calc_center_median()) if mat_fn else mat]


def horizontal_ring(z, rx, ry, yo, n, cx=0.0, wobble=None):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        s = wobble(i) if wobble else 1.0
        pts.append(Vector((cx + rx * s * math.cos(t), yo + ry * s * math.sin(t), z)))
    return pts


def frame(tangent, hint):
    t = tangent.normalized()
    v = (hint - t * hint.dot(t))
    if v.length < 1e-6:
        v = Vector((0, 1, 0)) - t * t.y
    v.normalize()
    u = t.cross(v).normalized()
    return u, v


def tube(points, widths, thicks, n, mat, hint_fn, mat_fn=None, caps=(True, True)):
    """Loft along a polyline. widths/thicks are half-sizes per point.
    hint_fn(p) gives the 'thickness' direction at p (e.g. outward from the head)."""
    rings = []
    for k, p in enumerate(points):
        if k == 0:
            tan = points[1] - points[0]
        elif k == len(points) - 1:
            tan = points[-1] - points[-2]
        else:
            tan = points[k + 1] - points[k - 1]
        u, v = frame(tan, hint_fn(p))
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            ring.append(p + u * (widths[k] * math.cos(a)) + v * (thicks[k] * math.sin(a)))
        rings.append(ring)
    add_loft(rings, mat, caps[0], caps[1], mat_fn)


def ellipsoid(center, radii, mat, segments=12, rings=8, keep=None):
    verts = {}
    grid = []
    for r in range(rings + 1):
        phi = math.pi * r / rings
        row = []
        for s in range(segments):
            th = 2 * math.pi * s / segments
            p = Vector((
                center.x + radii.x * math.sin(phi) * math.cos(th),
                center.y + radii.y * math.sin(phi) * math.sin(th),
                center.z + radii.z * math.cos(phi),
            ))
            row.append(p)
        grid.append(row)
    vgrid = [[bm.verts.new(p) for p in row] for row in grid]
    for r in range(rings):
        for s in range(segments):
            s2 = (s + 1) % segments
            quad = [vgrid[r][s], vgrid[r][s2], vgrid[r + 1][s2], vgrid[r + 1][s]]
            if keep and not all(keep(v.co) for v in quad):
                continue
            if r == 0:
                f = bm.faces.new((quad[0], quad[3], quad[2])) if False else None
            f = bm.faces.new(list(reversed(quad))) if True else None
            f.material_index = M[mat]


def lerp(a, b, t):
    return a + (b - a) * t


def polyline(points, samples):
    """Resample a polyline (list of Vector) into `samples` evenly spaced points."""
    lengths = [0.0]
    for a, b in zip(points, points[1:]):
        lengths.append(lengths[-1] + (b - a).length)
    total = lengths[-1]
    out = []
    for i in range(samples):
        d = total * i / (samples - 1)
        for k in range(len(points) - 1):
            if lengths[k] <= d <= lengths[k + 1] or k == len(points) - 2:
                seg = lengths[k + 1] - lengths[k]
                t = (d - lengths[k]) / seg if seg > 0 else 0.0
                out.append(points[k].lerp(points[k + 1], min(max(t, 0.0), 1.0)))
                break
    return out


def interp(values, i, count):
    """Piecewise-linear lookup of `values` (evenly spaced keys) at sample i of count."""
    x = i / (count - 1) * (len(values) - 1)
    k = min(int(x), len(values) - 2)
    return lerp(values[k], values[k + 1], x - k)


# ----------------------------------------------------------------- torso
def torso_mat(c):
    ax = abs(c.x)
    if c.z > 1.44:
        return "Skin"
    if c.z > 1.35 and ax > 0.105:
        return "Skin"
    if c.z >= 1.215:
        return "Top"
    if c.z >= 1.19:
        return "Band"
    if c.z >= 1.075:
        return "Skin"
    return "Skirt"


add_loft([horizontal_ring(z, rx, ry, yo, 20) for z, rx, ry, yo in TORSO], "Skin", mat_fn=torso_mat)
for c, r in BUSTS:
    ellipsoid(c, r, "Top", 12, 8, keep=lambda p: p.z > 1.2)
# crop top lower band ring, slightly proud of the bust
add_loft([horizontal_ring(z, rx + 0.004, ry + 0.004, yo - 0.002, 20) for z, (rx, ry, yo) in
          ((z, profile(TORSO, z)) for z in (1.19, 1.215))], "Band", False, False)

# neck
add_loft([horizontal_ring(z, 0.04, 0.04, 0.008, 12) for z in (1.42, 1.5, 1.58)], "Skin", False, False)

# head (face texture is mapped later by planar projection)
add_loft([horizontal_ring(z, rx, ry, yo, 20) for z, rx, ry, yo in HEAD], "Face")

# shoulders
for s in (1, -1):
    ellipsoid(Vector((s * 0.16, 0.0, 1.385)), Vector((0.058, 0.055, 0.05)), "Skin", 10, 6)

# ----------------------------------------------------------------- skirt, belt, suspenders
def pleat(i):
    return 1.0 if i % 2 == 0 else 0.9


skirt_rings = [horizontal_ring(1.06, 0.14, 0.1, 0.0, 28)]
for z, rx, ry in ((1.0, 0.172, 0.12), (0.93, 0.2, 0.15), (0.86, 0.228, 0.175)):
    skirt_rings.append(horizontal_ring(z, rx, ry, 0.005, 28, wobble=pleat))
add_loft(skirt_rings, "Skirt", False, False)
add_loft([horizontal_ring(z, rx, ry, 0.0, 24) for z, rx, ry in ((1.05, 0.15, 0.108), (1.105, 0.138, 0.098))], "Belt", False, False)
ellipsoid(Vector((0.0, -0.106, 1.078)), Vector((0.025, 0.01, 0.022)), "Steel", 8, 4)  # buckle

for s in (1, -1):
    x = s * 0.088
    pts = []
    for z in np.linspace(1.09, 1.40, 9):
        pts.append(Vector((x, surface_y(TORSO, x, z, -1) - 0.008, z)))
    pts.append(Vector((x, -0.035, 1.438)))
    pts.append(Vector((x, 0.035, 1.438)))
    for z in np.linspace(1.40, 1.09, 6):
        pts.append(Vector((x, surface_y(TORSO, x, z, 1) + 0.008, z)))
    n = len(pts)
    tube(pts, [0.012] * n, [0.004] * n, 4, "Strap",
         hint_fn=lambda p: Vector((0, p.y, 0)) if abs(p.y) > 0.01 else Vector((0, 0, 1)), caps=(False, False))

# ----------------------------------------------------------------- arms and hands
def arm(s):
    S = Vector((s * 0.165, 0.0, 1.385))
    E = Vector((s * 0.33, 0.01, 1.17))
    W = Vector((s * 0.47, -0.02, 0.97))
    pts = polyline([S, E, W], 12)
    radii = [interp([0.05, 0.046, 0.04, 0.034, 0.036, 0.034, 0.027], i, 12) for i in range(12)]

    def arm_mat(c):
        t = (S - c).length / ((S - E).length + (E - W).length)
        return "Skin" if t < 0.32 else "Sleeve"

    tube(pts, radii, [r * 0.92 for r in radii], 12, "Skin", hint_fn=lambda p: Vector((0, -1, 0)), mat_fn=arm_mat)
    direction = (W - E).normalized()

    if s < 0:  # her right arm: the gauntlet
        g0 = E.lerp(W, 0.12)
        gpts = polyline([g0, W + direction * 0.02], 7)
        gr = [0.052, 0.058, 0.06, 0.06, 0.058, 0.055, 0.05]
        tube(gpts, gr, gr, 12, "Gauntlet", hint_fn=lambda p: Vector((0, -1, 0)),
             mat_fn=lambda c: "Steel" if (c - g0).length > 0.2 or (c - g0).length < 0.03 else "Gauntlet")
        ellipsoid(E + Vector((s * 0.005, 0.01, 0.0)), Vector((0.045, 0.045, 0.045)), "Steel", 10, 6)
        fist = W + direction * 0.085
        ellipsoid(fist, Vector((0.055, 0.06, 0.065)), "Gauntlet", 12, 8)
        ellipsoid(fist + Vector((s * 0.02, -0.035, -0.02)), Vector((0.04, 0.035, 0.04)), "Steel", 10, 6)
    else:  # fingerless glove + hand
        palm = W + direction * 0.06
        hand = polyline([W, palm, W + direction * 0.15], 6)
        widths = [0.026, 0.038, 0.042, 0.04, 0.03, 0.012]
        thick = [0.022, 0.02, 0.018, 0.016, 0.014, 0.008]
        tube(hand, widths, thick, 10, "Glove", hint_fn=lambda p: Vector((1, 0, 0)),
             mat_fn=lambda c: "Glove" if (c - W).length < 0.085 else "Skin")
        thumb = [palm + Vector((s * -0.01, -0.02, 0.0)), palm + Vector((s * -0.005, -0.05, -0.03)),
                 palm + Vector((0.0, -0.065, -0.06))]
        tube(thumb, [0.013, 0.012, 0.004], [0.012, 0.011, 0.004], 8, "Skin", hint_fn=lambda p: Vector((1, 0, 0)))


arm(1)
arm(-1)

# ----------------------------------------------------------------- legs and boots
for s in (1, -1):
    H = Vector((s * 0.085, 0.0, 0.95))
    K = Vector((s * 0.095, -0.012, 0.50))
    A = Vector((s * 0.105, 0.012, 0.085))
    pts = polyline([H, K, A], 16)
    radii = [interp([0.09, 0.085, 0.074, 0.06, 0.049, 0.05, 0.054, 0.047, 0.038, 0.031], i, 16) for i in range(16)]

    def leg_mat(c):
        if c.z > 0.645:
            return "Skin"
        if c.z > 0.615:
            return "Band"
        return "Sock"

    tube(pts, radii, radii, 14, "Skin", hint_fn=lambda p: Vector((0, -1, 0)), mat_fn=leg_mat)

    # boot shaft with a folded cuff
    boot = [Vector((A.x, A.y, z)) + (K - A).normalized() * 0.0 for z in (0.06, 0.12, 0.2, 0.27, 0.3, 0.33)]
    br = [0.062, 0.06, 0.064, 0.068, 0.078, 0.078]
    tube(boot, br, br, 14, "Boot", hint_fn=lambda p: Vector((0, -1, 0)),
         mat_fn=lambda c: "Boot" if c.z < 0.29 else "Sole", caps=(False, False))
    foot = [Vector((A.x, 0.05, 0.06)), Vector((A.x, 0.0, 0.065)), Vector((A.x * 1.02, -0.08, 0.055)),
            Vector((A.x * 1.04, -0.14, 0.045)), Vector((A.x * 1.04, -0.17, 0.04))]
    tube(foot, [0.048, 0.05, 0.052, 0.046, 0.028], [0.05, 0.055, 0.045, 0.035, 0.02], 12, "Boot",
         hint_fn=lambda p: Vector((0, 0, 1)))
    sole = [Vector((A.x, 0.06, 0.014)), Vector((A.x * 1.03, -0.12, 0.014)), Vector((A.x * 1.04, -0.18, 0.016))]
    tube(sole, [0.052, 0.056, 0.03], [0.014, 0.014, 0.012], 8, "Sole", hint_fn=lambda p: Vector((0, 0, 1)))

# ----------------------------------------------------------------- hair
def outward(p):
    return p - HEAD_CENTER


def head_front(x, z, pad):
    return surface_y(HEAD, x, z, -1) - pad


# cap: an ellipsoid over the skull with the face cut out
ellipsoid(Vector((0.0, 0.008, 1.70)), Vector((0.108, 0.12, 0.155)), "Hair", 20, 12,
          keep=lambda p: p.z > 1.575 and not (p.y < -0.02 and p.z < 1.77))

# bangs
for x, tip_z in ((-0.078, 1.70), (-0.052, 1.675), (-0.026, 1.705), (0.0, 1.69),
                 (0.026, 1.71), (0.052, 1.675), (0.078, 1.70)):
    root = Vector((x * 0.8, -0.085, 1.80))
    midz = (1.80 + tip_z) / 2 + 0.02
    mid = Vector((x * 1.02, head_front(x, midz, 0.022), midz))
    tip = Vector((x * 1.12, head_front(x * 1.12, tip_z, 0.012), tip_z))
    tube([root, mid, tip], [0.03, 0.024, 0.002], [0.012, 0.01, 0.002], 6, "Hair", hint_fn=outward)

# side locks framing the face
for s in (1, -1):
    pts = [Vector((s * 0.08, -0.05, 1.77)), Vector((s * 0.1, -0.075, 1.64)),
           Vector((s * 0.103, -0.072, 1.52)), Vector((s * 0.108, -0.06, 1.41))]
    tube(pts, [0.03, 0.026, 0.02, 0.003], [0.014, 0.013, 0.011, 0.003], 6, "Hair", hint_fn=outward)

# long back hair, gathered and tied low
for x in (-0.07, -0.035, 0.0, 0.035, 0.07):
    pts = [Vector((x, 0.1, 1.76)), Vector((x * 1.1, 0.14, 1.64))]
    for z, conv in ((1.5, 0.95), (1.38, 0.8), (1.25, 0.6), (1.13, 0.35), (1.03, 0.12), (0.92, 0.25)):
        xx = x * conv
        pts.append(Vector((xx, max(surface_y(TORSO, xx, z, 1), 0.06) + 0.025, z)))
    n = len(pts)
    w = [0.04, 0.048, 0.05, 0.05, 0.045, 0.035, 0.018, 0.004]
    tube(pts, w, [0.02] * (n - 1) + [0.004], 6, "Hair",
         hint_fn=lambda p: Vector((p.x * 0.3, 1.0, 0.0)), caps=(True, True))
tie_y = surface_y(TORSO, 0.0, 1.03, 1) + 0.025
add_loft([horizontal_ring(z, 0.03, 0.022, tie_y, 10) for z in (1.015, 1.045)], "Tie", True, True)

# ----------------------------------------------------------------- face texture
def paint_face(size=512):
    img = np.zeros((size, size, 4), dtype=np.float32)
    skin = np.array(PALETTE["Skin"] + (1.0,), dtype=np.float32)
    img[:] = skin
    v, u = np.mgrid[0:size, 0:size].astype(np.float32) / (size - 1)  # row 0 = bottom (Blender)

    def put(mask, color, alpha=1.0):
        c = np.array(color, dtype=np.float32)
        img[mask, :3] = img[mask, :3] * (1 - alpha) + c * alpha

    for s in (-1, 1):
        u0, v0 = 0.5 + s * 0.205, 0.415
        au, av = 0.085, 0.06
        dx, dy = (u - u0) / au, (v - v0) / av
        r = np.sqrt(dx ** 2 + dy ** 2)
        put((r < 1.0) & (dy < 0.75), (0.98, 0.97, 0.97))
        iu = u0 - s * 0.006
        ir = np.sqrt(((u - iu) / (0.58 * au)) ** 2 + ((v - (v0 - 0.004)) / (0.92 * av)) ** 2)
        grad = np.clip((v - (v0 - av)) / (2 * av), 0, 1)[..., None]
        iris = (1 - grad) * np.array([0.78, 0.3, 0.2]) + grad * np.array([0.32, 0.08, 0.08])
        m = (ir < 1.0) & (dy < 0.78)
        img[m, :3] = iris[m]
        put((ir < 0.5) & (dy < 0.78), (0.14, 0.04, 0.05))
        put(((u - (iu + s * 0.02)) ** 2 / 0.018 ** 2 + (v - (v0 + 0.02)) ** 2 / 0.022 ** 2) < 1, (1, 1, 1))
        put(((u - (iu - s * 0.022)) ** 2 + (v - (v0 - 0.025)) ** 2) < 0.007 ** 2, (1, 0.9, 0.9))
        # upper lash line, thicker and winged at the outer corner
        outer = np.clip(s * dx, 0, 1)
        lash = (r > 0.82) & (r < 1.12 + 0.25 * outer) & (dy > 0.05 - 0.3 * outer) & (np.abs(dx) < 1.25)
        put(lash, (0.1, 0.06, 0.08))
        wing = (s * dx > 0.9) & (s * dx < 1.35) & (np.abs(dy - 0.35 - 0.5 * (s * dx - 0.9)) < 0.18)
        put(wing, (0.1, 0.06, 0.08))
        put((r > 0.92) & (r < 1.03) & (dy < -0.35) & (np.abs(dx) < 0.7), (0.45, 0.25, 0.25), 0.7)
        # brow
        bx = (u - (u0 - s * 0.01)) / 0.09
        put((np.abs(bx) < 1) & (np.abs(v - (v0 + 0.135 - 0.03 * bx ** 2 + 0.012 * s * bx)) < 0.007),
            (0.2, 0.14, 0.16))
        # blush
        put(((u - (u0 + s * 0.02)) / 0.06) ** 2 + ((v - 0.29) / 0.025) ** 2 < 1, (1.0, 0.55, 0.55), 0.35)

    put((np.abs(u - 0.503) < 0.004) & (np.abs(v - 0.255) < 0.012), (0.85, 0.6, 0.55))  # nose
    mx = (u - 0.5) / 0.045
    put((np.abs(mx) < 1) & (np.abs(v - (0.145 + 0.012 * mx ** 2)) < 0.0045), (0.6, 0.25, 0.28))  # smile
    return img


face = bpy.data.images.new("mei_face", 512, 512, alpha=True)
face.pixels.foreach_set(paint_face().ravel())
tex_path = OUT.with_name("mei_face.png")
face.filepath_raw = str(tex_path)
face.file_format = "PNG"
face.save()

# planar UVs for the head (front projection); everything else gets a dummy UV
for f in bm.faces:
    for loop in f.loops:
        co = loop.vert.co
        if f.material_index == M["Face"]:
            loop[uv_layer].uv = ((co.x + 0.1) / 0.2, (co.z - 1.53) / 0.3)
        else:
            loop[uv_layer].uv = (0.5, 0.5)

# ----------------------------------------------------------------- object, materials, export
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
mesh = bpy.data.meshes.new("Mei")
bm.to_mesh(mesh)
bm.free()
for poly in mesh.polygons:
    poly.use_smooth = True

for name in MAT_NAMES:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = tuple(c ** 2.2 for c in PALETTE[name]) + (1.0,)
    bsdf.inputs["Roughness"].default_value = 0.8
    if name == "Face":
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = face
        node.extension = "EXTEND"
        mat.node_tree.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    mesh.materials.append(mat)

obj = bpy.data.objects.new("Mei", mesh)
bpy.context.scene.collection.objects.link(obj)
print(f"Mei: {len(mesh.vertices)} verts, {len(mesh.polygons)} faces")

bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", use_selection=False)
print("exported", OUT)
