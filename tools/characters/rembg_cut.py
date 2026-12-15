"""Cut out the subject of a concept image to RGBA (Hunyuan's bundled rembg/u2net, offline).
Run with the hunyuan3d-mlx venv python: rembg_cut.py in.png out_rgba.png"""
import sys
from PIL import Image
from hy3dgen.rembg import BackgroundRemover

im = BackgroundRemover()(Image.open(sys.argv[1]).convert("RGB"))
im.save(sys.argv[2])
print("rembg_cut:", sys.argv[2], im.size)
