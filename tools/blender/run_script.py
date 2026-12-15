"""Bridge existing bpy scripts to the Blender application with ordinary argv."""
import runpy
import sys
from pathlib import Path

args = sys.argv[sys.argv.index("--") + 1:]
if not args:
    raise ValueError("Expected a Python script after --")
script = Path(args[0]).resolve()
sys.path.insert(0, str(script.parent))
sys.argv = [str(script), *args[1:]]
runpy.run_path(str(script), run_name="__main__")
