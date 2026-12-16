"""Measure part cross-sections from orthographic turnaround images (front + side), for build_loft.py.

python -I tools/calibration/measure.py DESIGN.json VIEWS_DIR OUT_rings.json

The design lists parts as I author them (which part, where, how many rings and sides); this script only reads
widths and depths off the turnaround's silhouettes, the way a modeller reads a model sheet. Views used: the
alpha of albedo_front.png and albedo_left.png (front: image right = +X; left: image right = -Y = forward).
Part kinds:
  "z"    vertical loft: {"z": [z0, z1], "rings": n, "pick_x": x, "pick_y": y, "sides": 8}
         per ring height takes the front-view segment nearest pick_x and the side-view segment nearest pick_y
         (or "pick_y": "largest"). "x_clip": [a, b] / "y_clip" bound the extents (e.g. hair hiding the neck).
  "line" loft along a line in the front plane: {"p0": [x, z], "p1": [x, z], "rings": n, "depth_ratio": r,
         "cy": y}: width measured perpendicular to the line in the front view; depth = width * r.
  "rings" authored rings, passed through unchanged: {"rings_xyz": [[x0,x1,y0,y1,z], ...]}.
"mirror": "NAME" adds the part mirrored in X under that name.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

design = json.loads(Path(sys.argv[1]).read_text())
views = Path(sys.argv[2])
cfg = json.loads((views / "config.json").read_text())
RES, ORTHO, CZ = cfg["res"], cfg["body"]["ortho"], cfg["body"]["center_z"]
PX = ORTHO / RES
F = np.asarray(Image.open(views / "albedo_front.png"))[..., 3] > 127
S = np.asarray(Image.open(views / "albedo_left.png"))[..., 3] > 127


def skin(img):
    """Skin-coloured pixels (warm, light, r > g > b): the face outline inside hair, read from the colour image."""
    a = np.asarray(img.convert("RGBA"), dtype=np.float32) / 255
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    return (al > 0.5) & (r > 0.55) & (r > g) & (g > b) & (r - b > 0.12)


MASKS = {}


def masks(part):
    """(front mask, side mask, res, ortho, centre z) for the part's chosen view set and mask kind."""
    key = (part.get("view", "body"), part.get("mask", "alpha"))
    if key not in MASKS:
        pre = "head_" if key[0] == "head" else ""
        fr = cfg["head"] if key[0] == "head" else cfg["body"]
        imgs = [Image.open(views / f"albedo_{pre}front.png"), Image.open(views / f"albedo_{pre}left.png")]
        mk = [skin(i) if key[1] == "skin" else np.asarray(i)[..., 3] > 127 for i in imgs]
        MASKS[key] = (mk[0], mk[1], cfg["res"], fr["ortho"], fr["center_z"])
    return MASKS[key]


def row_segments(mask, z, frame=None, outer=False):
    res, ortho, cz = frame or (RES, ORTHO, CZ)
    px = ortho / res
    r = int(round((cz - z) / px + res / 2))
    if not 0 <= r < res:
        return []
    xs = np.flatnonzero(np.diff(np.r_[0, mask[r].astype(int), 0]))
    segs = [((xs[i] - res / 2) * px, (xs[i + 1] - res / 2) * px) for i in range(0, len(xs), 2)]
    if outer and segs:  # skin masks have holes (eyes, brows, a strand): join gaps narrower than `outer` metres
        gap = outer if isinstance(outer, float) else 1e9
        merged = [list(segs[0])]
        for a, b in segs[1:]:
            if a - merged[-1][1] <= gap:
                merged[-1][1] = b
            else:
                merged.append([a, b])
        return [tuple(m) for m in merged]
    return segs


def pick(segs, target):
    if not segs:
        return None
    if target == "largest":
        return max(segs, key=lambda s: s[1] - s[0])
    inside = [s for s in segs if s[0] <= target <= s[1]]
    return inside[0] if inside else min(segs, key=lambda s: min(abs(s[0] - target), abs(s[1] - target)))


def sample_line(mask, p, d, n, reach=0.25):
    """Extent of the silhouette through point p along unit direction d (front plane), contiguous with p."""
    ts = np.linspace(-reach, reach, 400)
    pts = np.array(p)[None] + ts[:, None] * np.array(d)[None]
    cols = np.round(pts[:, 0] / PX + RES / 2).astype(int)
    rows = np.round((CZ - pts[:, 1]) / PX + RES / 2).astype(int)
    ok = (cols >= 0) & (cols < RES) & (rows >= 0) & (rows < RES)
    inside = np.zeros(len(ts), bool)
    inside[ok] = mask[rows[ok], cols[ok]]
    c = len(ts) // 2
    if not inside[c]:
        hits = np.flatnonzero(inside)
        if not len(hits):
            return None
        c = hits[np.argmin(abs(hits - c))]
    lo = c
    while lo > 0 and inside[lo - 1]:
        lo -= 1
    hi = c
    while hi < len(ts) - 1 and inside[hi + 1]:
        hi += 1
    return ts[lo], ts[hi]


out = {"parts": []}
for part in design["parts"]:
    kind, rings = part["kind"], []
    if kind == "z":
        pending = []
        for z in np.linspace(part["z"][0], part["z"][1], part["rings"]):
            outer = part.get("mask") == "skin" and float(part.get("skin_gap", 1e9))
            ty = -part.get("pick_y", 0.0) if part.get("pick_y") != "largest" else "largest"
            fx = sy = None
            for vw in dict.fromkeys([part.get("view", "body"), "body"]):  # close-up first, body view outside it
                mf, ms, *frame = masks(part | {"view": vw})
                if abs(z - frame[2]) < frame[1] / 2 - 1e-3:
                    fx = pick(row_segments(mf, z, frame, outer), part.get("pick_x", 0.0))
                    sy = pick(row_segments(ms, z, frame, outer), ty)
                    break
            if fx is None or (sy is None and not part.get("carry_side") and not part.get("round")):
                continue
            x0, x1 = fx
            if sy is None and part.get("round"):
                y0 = y1 = 0.0  # replaced by the round rule below
            elif sy is None:  # side hidden (hat, hair over the temple): keep the last measured depth
                if not rings:
                    pending.append((float(z), x0, x1))
                    continue
                y0, y1 = rings[-1][2], rings[-1][3]
            else:
                y0, y1 = -sy[1], -sy[0]  # side image right = -Y
            if "x_clip" in part:
                c = part["x_clip"]
                x0, x1 = max(x0, part.get("pick_x", 0) + c[0]), min(x1, part.get("pick_x", 0) + c[1])
            if part.get("symmetric"):  # occluders (a strand over one brow) cut one side: trust the wider side
                hw = max(abs(x0), abs(x1))
                x0, x1 = -hw, hw
            if part.get("round"):  # hidden in the side view (neck under hair): circular, centred at y_center
                hw = (x1 - x0) / 2
                yc = part.get("y_center", 0.0)
                y0, y1 = yc - hw, yc + hw
            if "y_back" in part:  # back of a part hidden in the turnaround (e.g. skull inside hair): authored
                y1 = part["y_back"]
            if "y_clip" in part:
                y0, y1 = max(y0, part["y_clip"][0]), min(y1, part["y_clip"][1])
            s = part.get("scale", 1.0)
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            rings.append([cx + (x0 - cx) * s, cx + (x1 - cx) * s, cy + (y0 - cy) * s, cy + (y1 - cy) * s, float(z)])
        for z, x0, x1 in pending:  # rings before the first side measurement take its depth
            if rings:
                if part.get("symmetric"):
                    hw = max(abs(x0), abs(x1))
                    x0, x1 = -hw, hw
                rings.insert(0, [x0, x1, rings[0][2], rings[0][3], z])
        rings.sort(key=lambda r: r[4])
        k = int(part.get("median", 0))  # running median of half-widths: removes spikes such as ears
        if k > 1 and len(rings) > k:
            hw = np.array([(r[1] - r[0]) / 2 for r in rings])
            cx = np.array([(r[1] + r[0]) / 2 for r in rings])
            pad = np.pad(hw, k // 2, mode="edge")
            med = np.array([np.median(pad[i:i + k]) for i in range(len(hw))])
            for r, c, m in zip(rings, cx, med):
                r[0], r[1] = float(c - m), float(c + m)
    elif kind == "line":
        p0, p1 = np.array(part["p0"], float), np.array(part["p1"], float)
        axis = (p1 - p0) / np.linalg.norm(p1 - p0)
        perp = np.array([-axis[1], axis[0]])
        for t in np.linspace(0, 1, part["rings"]):
            p = p0 + (p1 - p0) * t
            e = sample_line(F, p, perp, 400)
            if e is None:
                continue
            a, b = e
            c = p + perp * (a + b) / 2
            w = (b - a) * part.get("scale", 1.0)
            dep = w * part.get("depth_ratio", 0.9)
            rings.append({"c": [float(c[0]), part.get("cy", 0.0), float(c[1])], "u": [float(perp[0]), 0, float(perp[1])],
                          "w": float(w), "d": float(dep)})
    elif kind == "rings":
        rings = part["rings_xyz"]
    out["parts"].append({k: v for k, v in part.items() if k not in ("rings_xyz",)} | {"measured": rings})
    if "mirror" in part:
        m = json.loads(json.dumps(out["parts"][-1]))
        m["name"] = part["mirror"]
        for r in m["measured"]:
            if isinstance(r, dict):
                r["c"][0] = -r["c"][0]
                r["u"][0] = -r["u"][0]
            else:
                r[0], r[1] = -r[1], -r[0]
        out["parts"].append(m)
Path(sys.argv[3]).write_text(json.dumps(out, indent=1))
print("MEASURED", {p["name"]: len(p["measured"]) for p in out["parts"]})
