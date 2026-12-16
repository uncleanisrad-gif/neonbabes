"""Persistent Z-Image worker: load the model once, generate many images (runs in the images venv).

.venvs/images/bin/python -I tools/assets/zimage_worker.py jobs.json
jobs.json: {"engine": "turbo"|"zbase", "argv": [shared CLI args incl. --model/--quantize/--lora...],
            "jobs": [{"prompt", "seed", "width", "height", "output"}]}
Prints one JSON line per image: {"output", "ok", "seconds", "error"}; the first also carries load_seconds.
Saves ~model-load time per image versus one CLI process per image.
"""
import json
import sys
import time
import traceback

from mflux.models.z_image.cli.z_image_generate import ZImageCommand, build_parser as base_parser
from mflux.models.z_image.cli.z_image_turbo_generate import ZImageTurboCommand, build_parser as turbo_parser

spec = json.load(open(sys.argv[1]))
cmd, parser = (ZImageTurboCommand, turbo_parser) if spec["engine"] == "turbo" else (ZImageCommand, base_parser)
first = spec["jobs"][0]
sys.argv = [sys.argv[0]] + spec["argv"] + ["--prompt", first["prompt"], "--width", str(first["width"]),
                                           "--height", str(first["height"]), "--output", first["output"]]
args = parser().parse_args()  # mflux's CommandLineParser reads sys.argv only
t0 = time.monotonic()
model = cmd.load(args)
load = round(time.monotonic() - t0, 1)
for i, j in enumerate(spec["jobs"]):
    args.width, args.height, args.output = j["width"], j["height"], j["output"]
    t0 = time.monotonic()
    rec = {"output": j["output"]}
    try:
        cmd.generate(model, args, int(j["seed"]), j["prompt"]).save(path=j["output"], export_json_metadata=False)
        rec["ok"] = True
    except Exception:
        rec["ok"], rec["error"] = False, traceback.format_exc()[-600:]
    rec["seconds"] = round(time.monotonic() - t0, 1)
    if i == 0:
        rec["load_seconds"] = load
    print(json.dumps(rec), flush=True)
