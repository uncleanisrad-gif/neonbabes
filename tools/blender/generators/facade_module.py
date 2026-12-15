"""Environment piece: 4 m x 6 m modular building facade.
python facade_module.py <out.glb> [seed]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
from genlib import Builder  # noqa: E402
import textures as T  # noqa: E402

out = Path(sys.argv[1])
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0
rng = np.random.default_rng(seed)
tex_dir = out.parent

b = Builder("FacadeModule")
b.texel = 0.25  # concrete texture repeats every 4 m
wall = b.material("Wall", image=b.image(f"fac_concrete_{seed}", T.concrete(seed=seed), tex_dir), roughness=0.9)
trim = b.material("Trim", (0.22, 0.22, 0.25), roughness=0.6, metallic=0.4)
metal = b.material("Metal", (0.5, 0.52, 0.55), roughness=0.4, metallic=0.7)
win = [b.material(f"Window{i}", emission=1.0, image=b.image(f"fac_window_{seed}_{i}", T.windows(seed=seed * 10 + i), tex_dir)) for i in range(2)]
shut = b.material("Shutter", image=b.image(f"fac_shutter_{seed}", T.shutter(), tex_dir), roughness=0.6, metallic=0.5)
neon_col = [(0.2, 0.95, 1.0), (1.0, 0.25, 0.65), (1.0, 0.75, 0.2)][seed % 3]
neon = b.material("Neon", emission=3.0, image=b.image(f"fac_neon_{seed}", T.glyphs(128, 512, neon_col, (0.03, 0.03, 0.05), seed, 6), tex_dir))
blade_col = [(1.0, 0.25, 0.65), (0.2, 0.95, 1.0), (0.6, 0.4, 1.0)][seed % 3]
blade = b.material("Blade", emission=3.0, image=b.image(f"fac_blade_{seed}", np.rot90(T.glyphs(128, 512, blade_col, (0.03, 0.03, 0.05), seed + 7, 5)).copy(), tex_dir))

b.box((0, 0, 3.0), (4.0, 0.4, 6.0), wall)
# ground floor: shutter, lintel, neon sign
b.box((0, -0.21, 1.0), (3.2, 0.04, 2.0), shut, uv_rect=(0, 0, 1, 1), uv_face="front")
b.box((0, -0.26, 2.08), (3.4, 0.14, 0.16), trim, bevel=0.02)
b.box((0, -0.3, 2.45), (2.8, 0.1, 0.4), neon, uv_rect=(0, 0, 1, 1), uv_face="front")
# upper floors: windows with frames and sills
for z in (3.5, 5.0):
    for k, x in enumerate((-1.0, 1.0)):
        b.box((x, -0.205, z), (1.1, 0.02, 1.0), win[(k + int(z)) % 2], uv_rect=(0, 0, 1, 1), uv_face="front")
        b.box((x, -0.25, z + 0.55), (1.26, 0.1, 0.08), trim)
        b.box((x, -0.25, z - 0.55), (1.26, 0.1, 0.08), trim)
        b.box((x - 0.6, -0.25, z), (0.08, 0.1, 1.02), trim)
        b.box((x + 0.6, -0.25, z), (0.08, 0.1, 1.02), trim)
        b.box((x, -0.3, z - 0.62), (1.36, 0.2, 0.06), metal, bevel=0.01)
# floor ledge and cornice
b.box((0, -0.04, 2.8), (4.0, 0.52, 0.12), trim, bevel=0.02)
b.box((0, -0.06, 5.88), (4.0, 0.56, 0.24), trim, bevel=0.03)
# AC unit, drain pipe, blade sign
ax = 1.4 if rng.random() < 0.5 else -0.6
b.box((ax, -0.42, 4.2), (0.7, 0.44, 0.45), metal, bevel=0.02)
b.cylinder((ax, -0.645, 4.2), 0.02, 0.17, trim, 12, axis="y")
b.cylinder((-1.92, -0.28, 0.0), 6.0, 0.06, metal, 10)
b.box((-1.65, -0.6, 4.3), (0.12, 0.7, 2.2), blade, uv_rect=(0, 0, 1, 1), uv_face="left")
b.box((-1.65, -0.26, 5.3), (0.06, 0.1, 0.06), metal)
b.box((-1.65, -0.26, 3.3), (0.06, 0.1, 0.06), metal)
b.finish(out)
print("ok", out)
