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


class Progress:
    """Per-step progress line on stdout; a small decoded preview every few steps."""
    preview_path, every = None, 3

    def call_in_loop(self, t, seed, prompt, latents, config, time_steps):
        n = config.num_inference_steps
        rec = {"progress": t + 1, "total": n}
        if self.preview_path and (t + 1) % self.every == 0 and t + 1 < n:
            try:
                import numpy as np
                from PIL import Image
                from mflux.models.z_image.latent_creator import ZImageLatentCreator
                lat = ZImageLatentCreator.unpack_latents(latents=latents, height=config.height, width=config.width)
                img = model.vae.decode(lat)
                a = np.squeeze(np.array(img.astype(mx.float32)))
                if a.shape[0] in (3, 4) and a.shape[-1] not in (3, 4):
                    a = a.transpose(1, 2, 0)
                a = np.clip((a[..., :3] + 1) * 127.5, 0, 255).astype("uint8")
                im = Image.fromarray(a)
                im.thumbnail((384, 384))
                tmp = self.preview_path + ".tmp.jpg"
                im.save(tmp, quality=80)
                import os
                os.replace(tmp, self.preview_path)
                rec["preview"] = self.preview_path
            except Exception as e:  # a failed preview never stops the image
                rec["preview_error"] = repr(e)[:200]
        print(json.dumps(rec), flush=True)


import mlx.core as mx  # noqa: E402

PROG = Progress()
model.callbacks.register(PROG)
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
        PROG.preview_path = j.get("preview")
        PROG.every = 3 if int(j.get("steps") or 9) <= 12 else 5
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
