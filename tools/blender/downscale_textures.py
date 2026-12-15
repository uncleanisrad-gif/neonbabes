"""Downscale every texture of a (rigged, animated) GLB to a maximum size, keeping skin and animation.
blender -b --python tools/blender/run_script.py -- tools/blender/downscale_textures.py in.glb out.glb [max_px=2048]"""
import sys
from pathlib import Path
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
src, out = Path(argv[0]), Path(argv[1])
mx = int(argv[2]) if len(argv) > 2 else 2048
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src))
for img in bpy.data.images:
    w, h = img.size
    if max(w, h) > mx:
        s = mx / max(w, h)
        img.scale(round(w * s), round(h * s))
        img.pack()
        print("downscale", img.name, (w, h), "->", tuple(img.size))
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_animations=True, export_skins=True,
                          export_image_format="AUTO")
print("wrote", out)
