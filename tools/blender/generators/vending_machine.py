"""Prop: street vending machine. python vending_machine.py <out.glb> [seed]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from genlib import Builder  # noqa: E402
import textures as T  # noqa: E402

out = Path(sys.argv[1])
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 0
tex_dir = out.parent

b = Builder("VendingMachine")
body = b.material("Body", (0.1, 0.24, 0.3), roughness=0.5, metallic=0.3)
trim = b.material("Trim", (0.55, 0.57, 0.62), roughness=0.35, metallic=0.8)
dark = b.material("Dark", (0.04, 0.04, 0.05))
disp = b.material("Display", emission=1.2, image=b.image(f"vend_display_{seed}", T.vending_display(seed=seed), tex_dir))
btn = b.material("Buttons", emission=0.6, image=b.image(f"vend_buttons_{seed}", T.vending_buttons(), tex_dir))
sign = b.material("Sign", emission=2.0, image=b.image(f"vend_sign_{seed}", T.glyphs(128, 512, (1.0, 0.25, 0.65), (0.08, 0.02, 0.08), seed, 5), tex_dir))

b.box((0, 0, 0.95), (0.9, 0.75, 1.8), body, bevel=0.03)
b.box((0, 0, 1.87), (0.94, 0.79, 0.06), trim, bevel=0.015)
for x in (-0.38, 0.38):
    for y in (-0.3, 0.3):
        b.box((x, y, 0.025), (0.1, 0.1, 0.05), dark)
b.box((-0.1, -0.385, 1.22), (0.6, 0.02, 0.98), disp, uv_rect=(0, 0, 1, 1), uv_face="front")
b.box((0.33, -0.385, 1.22), (0.17, 0.02, 0.98), btn, uv_rect=(0, 0, 1, 1), uv_face="front")
b.box((0, -0.4, 1.8), (0.92, 0.05, 0.14), sign, uv_rect=(0, 0, 1, 1), uv_face="front")
b.box((-0.1, -0.38, 0.42), (0.62, 0.03, 0.24), dark)
b.box((-0.1, -0.395, 0.5), (0.58, 0.02, 0.05), trim, bevel=0.005)
b.box((0, -0.385, 0.12), (0.88, 0.02, 0.12), trim)
for i in range(6):
    b.box((0.455, 0.1, 0.5 + i * 0.08), (0.01, 0.4, 0.03), dark)
b.finish(out)
print("ok", out)
