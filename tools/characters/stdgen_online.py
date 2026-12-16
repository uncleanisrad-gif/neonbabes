"""StdGEN (CVPR 2025, anime-specific image -> layered 3D) through a free Hugging Face Space (ONLINE service).

tools/local_ai/.venvs/online/bin/python -I tools/characters/stdgen_online.py out_dir concept.png [--space fabioma/StdGEN]

Steps: arbitrary_to_apose -> apose_to_multiview -> multiview_to_mesh (body / clothes / hair + whole) ->
refine_mesh. Every output is copied into out_dir with provenance.json (service, space, date, input sha256,
per-step seconds), as CLAUDE.md requires for online assets. The official hyz317/StdGEN Space was in
RUNTIME_ERROR on 2026-12-16; fabioma/StdGEN (a community duplicate, ZeroGPU) was RUNNING.
"""
import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path

from gradio_client import Client, handle_file

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("image")
ap.add_argument("--space", default="fabioma/StdGEN")
ap.add_argument("--no-refine", action="store_true")
ap.add_argument("--apose-only", action="store_true", help="free ZeroGPU limit: later steps ask for 225 s and are refused without PRO")
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
img = Path(a.image)
prov = {"service": "Hugging Face Space (StdGEN, CVPR 2025)", "space": a.space,
        "date": time.strftime("%Y-%m-%d %H:%M"), "input": str(img),
        "input_sha256": hashlib.sha256(img.read_bytes()).hexdigest(), "steps": {}}


def save(src, name):
    p = src["path"] if isinstance(src, dict) else src
    if not p:
        return None
    dst = out / (name + Path(p).suffix)
    shutil.copy(p, dst)
    return dst


def step(name, fn):
    t0 = time.monotonic()
    try:
        r = fn()
        prov["steps"][name] = {"ok": True, "seconds": round(time.monotonic() - t0, 1)}
        return r
    except Exception as e:
        prov["steps"][name] = {"ok": False, "seconds": round(time.monotonic() - t0, 1), "error": str(e)[-600:]}
        (out / "provenance.json").write_text(json.dumps(prov, indent=1))
        raise
    finally:
        (out / "provenance.json").write_text(json.dumps(prov, indent=1))
        print(name, prov["steps"].get(name), flush=True)


c = Client(a.space, verbose=False)
apose = step("apose", lambda: c.predict(handle_file(str(img)), 52, api_name="/arbitrary_to_apose"))
apose_png = save(apose, "apose")
if a.apose_only:
    raise SystemExit(0)
gallery = step("multiview", lambda: c.predict(handle_file(str(apose_png)), 50, api_name="/apose_to_multiview"))
views = []
for i, g in enumerate(gallery):
    views.append(save(g["image"] if isinstance(g, dict) and "image" in g else g, f"view_{i}"))
meshes = step("mesh", lambda: c.predict([{"image": handle_file(str(v)), "caption": None} for v in views],
                                        api_name="/multiview_to_mesh"))
names = ["part_1", "part_2", "part_3", "whole"]
paths = [save(m, f"mesh_{n}") for m, n in zip(meshes, names)]
if not a.no_refine:
    refined = step("refine", lambda: c.predict(*[handle_file(str(p)) for p in paths[:3]], 50,
                                               api_name="/refine_mesh"))
    for m, n in zip(refined, ["part_3", "part_1", "part_2", "whole"]):
        save(m, f"refined_{n}")
prov["files"] = sorted(p.name for p in out.iterdir())
(out / "provenance.json").write_text(json.dumps(prov, indent=1))
print("done", out)
