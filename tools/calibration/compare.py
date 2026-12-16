"""Compare two render_views.py folders (reference vs candidate) and say where they differ.

python -I tools/calibration/compare.py REF_VIEWS CAND_VIEWS OUT_DIR [--label NAME]

Per view:
  iou        silhouette intersection-over-union (alpha > 0.5)
  de_mean    mean CIE76 colour difference of the unlit albedo, over the union of both silhouettes, both composited
             on the same grey (so a missing or extra region counts too). ~2.3 is a just-noticeable difference.
  de_p95     95th percentile of that difference; de_gt10 share of union pixels with a clearly visible error (>10)
  form_ssim  structural similarity of the grey shape renders (1 = identical shading)
Writes OUT_DIR/metrics.json and OUT_DIR/diff_sheet.png (rows: reference, candidate, colour-error heat map, shape
error heat map) so the numbers can be checked by eye. Thresholds for "no perceptible difference" in this project:
iou >= 0.98, de_mean <= 3, de_p95 <= 10, form_ssim >= 0.95 in every view. They are a judgement aid, not approval.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

BG = np.array([0.24, 0.24, 0.27])
VIEWS = ["front", "back", "left", "right", "q_fl", "q_fr", "head_front", "head_left", "head_q_fl"]
PASS = {"iou": 0.98, "de_mean": 3.0, "de_p95": 10.0, "form_ssim": 0.95}


def load(p):
    a = np.asarray(Image.open(p).convert("RGBA"), dtype=np.float64) / 255.0
    return a[..., :3], a[..., 3]


def comp(rgb, alpha):
    return rgb * alpha[..., None] + BG * (1 - alpha[..., None])


def to_lab(rgb):
    c = np.where(rgb > 0.04045, ((rgb + 0.055) / 1.055) ** 2.4, rgb / 12.92)
    xyz = c @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T
    xyz /= np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def box(x, r=5):
    k = 2 * r + 1
    c = np.cumsum(np.cumsum(np.pad(x, ((r + 1, r), (r + 1, r)), mode="edge"), 0), 1)
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def ssim(a, b, mask):
    mu_a, mu_b = box(a), box(b)
    va, vb, cov = box(a * a) - mu_a ** 2, box(b * b) - mu_b ** 2, box(a * b) - mu_a * mu_b
    c1, c2 = 0.01 ** 2, 0.03 ** 2
    s = ((2 * mu_a * mu_b + c1) * (2 * cov + c2)) / ((mu_a ** 2 + mu_b ** 2 + c1) * (va + vb + c2))
    return float(s[mask].mean()) if mask.any() else 1.0, s


def heat(err, vmax):
    t = np.clip(err / vmax, 0, 1)
    return np.stack([t, np.clip(1.5 - abs(t - 0.5) * 3, 0, 1) * (t > 0.02), 1 - t], -1) * (err > 0)[..., None]


def main():
    ref, cand, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    label = sys.argv[sys.argv.index("--label") + 1] if "--label" in sys.argv else cand.parent.name
    out.mkdir(parents=True, exist_ok=True)
    res, tiles = {}, []
    for v in VIEWS:
        if not (ref / f"albedo_{v}.png").exists() or not (cand / f"albedo_{v}.png").exists():
            continue
        (ra, ral), (ca, cal) = load(ref / f"albedo_{v}.png"), load(cand / f"albedo_{v}.png")
        (rf, rfl), (cf, cfl) = load(ref / f"form_{v}.png"), load(cand / f"form_{v}.png")
        mr, mc = ral > 0.5, cal > 0.5
        union = mr | mc
        iou = float((mr & mc).sum() / max(1, union.sum()))
        de = np.linalg.norm(to_lab(comp(ra, ral)) - to_lab(comp(ca, cal)), axis=-1)
        du = de[union] if union.any() else np.zeros(1)
        g_r, g_c = comp(rf, rfl).mean(-1), comp(cf, cfl).mean(-1)
        fs, smap = ssim(g_r, g_c, union)
        res[v] = {"iou": round(iou, 4), "de_mean": round(float(du.mean()), 2), "de_p95": round(float(np.percentile(du, 95)), 2),
                  "de_gt10": round(float((du > 10).mean()), 4), "form_ssim": round(fs, 4)}
        res[v]["pass"] = bool(iou >= PASS["iou"] and du.mean() <= PASS["de_mean"]
                          and np.percentile(du, 95) <= PASS["de_p95"] and fs >= PASS["form_ssim"])
        col = [comp(ra, ral), comp(ca, cal), heat(de * union, 30), heat((1 - np.clip(smap, 0, 1)) * union, 0.5)]
        tiles.append((v, [Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)).resize((256, 256)) for c in col]))
    worst = {k: (min if k in ("iou", "form_ssim") else max)(r[k] for r in res.values()) for k in PASS}
    summary = {"label": label, "views": res, "worst": worst, "views_passing": sum(r["pass"] for r in res.values()),
               "views_total": len(res), "thresholds": PASS}
    (out / "metrics.json").write_text(json.dumps(summary, indent=1))
    sheet = Image.new("RGB", (256 * len(tiles), 256 * 4 + 24), (20, 20, 24))
    d = ImageDraw.Draw(sheet)
    for i, (v, cols) in enumerate(tiles):
        for j, im in enumerate(cols):
            sheet.paste(im, (i * 256, 24 + j * 256))
        r = res[v]
        d.text((i * 256 + 4, 4), f"{v} iou {r['iou']:.3f} dE {r['de_mean']:.1f} ss {r['form_ssim']:.2f}",
               fill=(120, 255, 120) if r["pass"] else (255, 200, 120))
    sheet.save(out / "diff_sheet.png")
    print("COMPARE", json.dumps({"label": label, "passing": f"{summary['views_passing']}/{summary['views_total']}",
                                 "worst": worst}))


if __name__ == "__main__":
    main()
