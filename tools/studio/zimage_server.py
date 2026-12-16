"""Long-lived Z-Image worker for Neon Studio (runs in the images venv).

.venvs/images/bin/python -I tools/studio/zimage_server.py '<json: {"engine": "turbo"|"zbase", "argv": [...]}>'
Loads the model once (with its LoRA), then reads one JSON job per stdin line:
  {"prompt", "seed", "width", "height", "output", "steps"?, "negative"?}
and prints one JSON result line per job: {"output", "ok", "seconds", "error"?}. Prints {"ready": true, "load_seconds"}
after loading. Exits on EOF.
"""
import json
import sys
import time
import traceback

from mflux.models.z_image.cli.z_image_generate import ZImageCommand, build_parser as base_parser
from mflux.models.z_image.cli.z_image_turbo_generate import ZImageTurboCommand, build_parser as turbo_parser

spec = json.loads(sys.argv[1])
cmd, parser = (ZImageTurboCommand, turbo_parser) if spec["engine"] == "turbo" else (ZImageCommand, base_parser)
sys.argv = [sys.argv[0]] + spec["argv"] + ["--prompt", "x", "--width", "832", "--height", "1248", "--output", "x.png"]
args = parser().parse_args()  # mflux's parser reads sys.argv only
t0 = time.monotonic()
model = cmd.load(args)
print(json.dumps({"ready": True, "load_seconds": round(time.monotonic() - t0, 1)}), flush=True)
base_steps = args.num_inference_steps if hasattr(args, "num_inference_steps") else None
for line in sys.stdin:
    if not line.strip():
        continue
    j = json.loads(line)
    rec = {"output": j["output"]}
    t0 = time.monotonic()
    try:
        args.width, args.height, args.output = int(j["width"]), int(j["height"]), j["output"]
        if j.get("steps") and hasattr(args, "num_inference_steps"):
            args.num_inference_steps = int(j["steps"])
        if hasattr(args, "negative_prompt") and j.get("negative") is not None:
            args.negative_prompt = j["negative"]
        cmd.generate(model, args, int(j["seed"]), j["prompt"]).save(path=j["output"], export_json_metadata=False)
        rec["ok"] = True
    except Exception:
        rec["ok"], rec["error"] = False, traceback.format_exc()[-800:]
    rec["seconds"] = round(time.monotonic() - t0, 1)
    print(json.dumps(rec), flush=True)
