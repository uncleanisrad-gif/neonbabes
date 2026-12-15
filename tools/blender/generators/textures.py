"""Procedural texture painters (numpy, sRGB 0..1, row 0 = top)."""
import numpy as np


def glyphs(h, w, color, bg, seed=0, cells=6, glow=True):
    """Fake signage lettering: stroke-built glyphs in a row of cells."""
    rng = np.random.default_rng(seed)
    img = np.ones((h, w, 3), np.float32) * np.array(bg, np.float32)
    cw = w / cells
    for c in range(cells):
        x0, x1 = int(c * cw + cw * 0.15), int((c + 1) * cw - cw * 0.15)
        y0, y1 = int(h * 0.18), int(h * 0.82)
        t = max(2, int(min(x1 - x0, y1 - y0) * 0.12))
        for _ in range(rng.integers(3, 6)):
            if rng.random() < 0.5:  # horizontal stroke
                y = rng.integers(y0, y1 - t)
                a, b = sorted(rng.integers(x0, x1, 2))
                img[y:y + t, a:max(b, a + t)] = color
            else:  # vertical stroke
                x = rng.integers(x0, x1 - t)
                a, b = sorted(rng.integers(y0, y1, 2))
                img[a:max(b, a + t), x:x + t] = color
    if glow:
        img = np.clip(img + 0.25 * np.array(color) * _blur(np.any(img != bg, axis=2).astype(np.float32))[..., None], 0, 1)
    return img


def _blur(m, r=6):
    k = np.ones(r) / r
    m = np.apply_along_axis(lambda x: np.convolve(x, k, "same"), 0, m)
    return np.apply_along_axis(lambda x: np.convolve(x, k, "same"), 1, m)


def vending_display(h=512, w=256, seed=0):
    rng = np.random.default_rng(seed)
    img = np.ones((h, w, 3), np.float32) * np.array([0.08, 0.1, 0.14])
    rows, cols = 4, 4
    palette = [(0.95, 0.2, 0.35), (0.2, 0.8, 0.95), (1.0, 0.8, 0.2), (0.4, 0.95, 0.5), (0.9, 0.9, 0.95), (0.7, 0.35, 1.0)]
    for r in range(rows):
        top = int(h * (0.06 + r * 0.235))
        img[top + int(h * 0.19):top + int(h * 0.2), :] = (0.55, 0.6, 0.7)  # shelf
        for c in range(cols):
            col = np.array(palette[rng.integers(len(palette))])
            x0 = int(w * (0.08 + c * 0.225))
            x1 = x0 + int(w * 0.15)
            y0, y1 = top + int(h * 0.04), top + int(h * 0.19)
            img[y0:y1, x0:x1] = col
            img[y0:y1, x0 + 2:x0 + 5] = np.minimum(col + 0.4, 1)  # highlight
            img[y0 + (y1 - y0) // 3:y0 + (y1 - y0) // 2, x0:x1] = (0.95, 0.95, 0.95)  # label
            img[y1 + 3:y1 + 9, x0 + 2:x1 - 2] = (0.2, 0.95, 0.6)  # price LED
    yy, xx = np.mgrid[0:h, 0:w]
    sheen = ((xx + yy * 0.6) % 300 < 40).astype(np.float32) * 0.08  # glass reflection band
    return np.clip(img + sheen[..., None], 0, 1)


def vending_buttons(h=512, w=128):
    img = np.ones((h, w, 3), np.float32) * np.array([0.16, 0.18, 0.22])
    for i in range(8):
        y = int(h * (0.08 + i * 0.07))
        img[y:y + 14, int(w * 0.3):int(w * 0.7)] = (0.95, 0.75, 0.2) if i % 3 else (0.2, 0.9, 0.95)
    img[int(h * 0.7):int(h * 0.74), int(w * 0.4):int(w * 0.6)] = (0.02, 0.02, 0.02)  # coin slot
    img[int(h * 0.8):int(h * 0.9), int(w * 0.2):int(w * 0.8)] = (0.05, 0.25, 0.3)  # card reader
    return img


def concrete(size=512, seed=0, base=(0.34, 0.33, 0.36)):
    n = 0.6 * __import__("numpy").stack([_n(size, 8, seed), _n(size, 32, seed + 1), _n(size, 64, seed + 2)]).mean(0)
    img = np.ones((size, size, 3), np.float32) * np.array(base) * (0.75 + 0.5 * n[..., None])
    # rain streaks and grime toward the bottom
    rng = np.random.default_rng(seed)
    for _ in range(40):
        x = rng.integers(0, size)
        y0 = rng.integers(0, size // 2)
        img[y0:, x:x + rng.integers(1, 4)] *= 0.85
    grad = np.linspace(1.0, 0.75, size)[:, None, None]
    # panel seams every 1/4
    img[:, ::size // 4][:] *= 0.6
    img[::size // 4, :] *= 0.6
    return np.clip(img * grad, 0, 1)


def _n(size, cells, seed):
    rng = np.random.default_rng(seed)
    g = rng.random((cells + 1, cells + 1))
    t = np.linspace(0, cells, size, endpoint=False)
    i = t.astype(int)
    f = t - i
    f = f * f * (3 - 2 * f)
    a = g[i][:, i]
    b = g[i][:, i + 1]
    c = g[i + 1][:, i]
    d = g[i + 1][:, i + 1]
    fy, fx = f[:, None], f[None, :]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def windows(h=256, w=256, seed=0):
    rng = np.random.default_rng(seed)
    lit = rng.random() < 0.7
    warm = np.array([1.0, 0.78, 0.45]) if rng.random() < 0.6 else np.array([0.55, 0.85, 1.0])
    base = warm * (0.9 if lit else 0.12)
    img = np.ones((h, w, 3), np.float32) * base
    # blinds
    for y in range(0, h, 12):
        img[y:y + 3] *= 0.6
    # silhouette clutter
    for _ in range(rng.integers(0, 3)):
        x0 = rng.integers(0, w - 60)
        img[h - rng.integers(60, 140):, x0:x0 + rng.integers(20, 60)] *= 0.35
    img[:, w // 2 - 3:w // 2 + 3] = (0.15, 0.15, 0.18)  # mullion
    return np.clip(img, 0, 1)


def shutter(h=256, w=512):
    img = np.ones((h, w, 3), np.float32) * np.array([0.45, 0.47, 0.5])
    for y in range(0, h, 10):
        img[y:y + 2] *= 0.55
    rng = np.random.default_rng(3)
    for _ in range(6):  # graffiti blobs
        cy, cx = rng.integers(40, h - 40), rng.integers(40, w - 40)
        yy, xx = np.mgrid[0:h, 0:w]
        m = ((yy - cy) ** 2 / rng.integers(200, 900) + (xx - cx) ** 2 / rng.integers(800, 3000)) < 1
        img[m] = rng.choice([(0.95, 0.2, 0.6), (0.2, 0.9, 0.9), (1.0, 0.85, 0.2)])
    return img
