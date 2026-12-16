"""Rig a character three ways, animate each, measure motion quality, keep the best (no human input).

python3 tools/characters/rig_tournament.py in.glb out_dir --height 1.72 [--tris 20000]

Candidates (2026-12-16 findings: no single method wins on every character):
  auto    tools/blender/autorig_humanoid.py (heuristic skeleton, smooth heat weights)
  st      SkinTokens learned skeleton + its own weights (best joint placement; can tear long skirts)
  hybrid  SkinTokens skeleton + smooth heat weights (tools/blender/reweight.py)
Each is animated (animate_humanoid.py) and measured (motion_check.py). Score, lower is better:
  arm-in-body % (walk + run means) + 20 x torn-edge % (walk + run)
Tearing is weighted heavily because a shredding skirt reads far worse than a forearm grazing a hip.
Writes out_dir/tournament.json and copies the lowest-scoring rig to out_dir/best_candidate.glb (textures <= 2048).
The winner is only the least bad candidate: acceptance stays "unreviewed" until the owner approves it.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")


def bl(script, *args, log=None):
    cmd = [BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python",
           str(ROOT / "tools/blender/run_script.py"), "--", str(ROOT / script), *map(str, args)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    if log:
        Path(log).write_text(r.stdout[-20000:] + r.stderr[-20000:])
    return r.returncode == 0


def score(motion):
    a = motion["actions"]
    arm = a["walk"]["mean_pct"] + a["run"]["mean_pct"]
    torn = a["walk"]["torn_edges_pct"] + a["run"]["torn_edges_pct"]
    return round(arm + 20 * torn, 2), round(arm, 2), round(torn, 3)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("src")
    p.add_argument("out")
    p.add_argument("--height", type=float, required=True)
    p.add_argument("--tris", type=int, default=20000)
    a = p.parse_args()
    src, out = Path(a.src).resolve(), Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=False)  # one fresh folder per run: no stale rigs from earlier runs
    res, t0 = {"input": str(src), "candidates": {}}, time.time()

    def finish(name, rigged):
        t = time.time()
        anim = out / f"{name}_anim.glb"
        ok = bl("tools/blender/animate_humanoid.py", rigged, anim, log=out / f"{name}_anim.log") and \
            bl("tools/blender/motion_check.py", anim, out / f"{name}_motion.json")
        c = {"ok": ok}
        if ok:
            m = json.loads((out / f"{name}_motion.json").read_text())
            c["arm_vertices"] = m.get("arm_vertices", 0)
            if c["arm_vertices"] < 200:
                # No vertex follows the arm bones (weights collapsed onto the body): the clip test then
                # measures nothing and scores a false 0. Disqualify (punk biker hybrid, 2026-12-16).
                c["ok"], c["error"] = False, f"only {c['arm_vertices']} arm-weighted vertices"
            else:
                c["score"], c["arm_pct"], c["torn_pct"] = score(m)
        c["seconds"] = round(time.time() - t, 1)
        res["candidates"][name] = {**res["candidates"].get(name, {}), **c}
        print(name, res["candidates"][name], flush=True)

    t = time.time()
    if bl("tools/blender/autorig_humanoid.py", src, out / "auto_rig.glb", out / "auto_rig.json", a.height, a.tris,
          log=out / "auto_rig.log"):
        res["candidates"]["auto"] = {"rig_seconds": round(time.time() - t, 1)}
        finish("auto", out / "auto_rig.glb")
    else:
        res["candidates"]["auto"] = {"ok": False, "error": "autorig failed (see auto_rig.log)"}

    t = time.time()
    static = out / "static.glb"
    st_ok = bl("tools/blender/prep_static.py", src, static, out / "static.json", "--tris", a.tris,
               "--height", a.height, "--tex", 2048)
    if st_ok:
        env = {**os.environ, "ST_TRANSFER": "1"}
        r = subprocess.run(["zsh", str(ROOT / "tools/characters/skintokens_rig.sh"), static, out / "st_raw.glb"],
                           capture_output=True, text=True, env=env)
        (out / "st.log").write_text(r.stdout[-20000:] + r.stderr[-20000:])
        st_ok = r.returncode == 0 and (out / "st_raw.glb").exists() and bl("tools/blender/name_skeleton.py", out / "st_raw.glb",
                                                    out / "st_rig.glb", out / "st_names.json")
    if st_ok:
        res["candidates"]["st"] = {"rig_seconds": round(time.time() - t, 1)}
        finish("st", out / "st_rig.glb")
        t = time.time()
        if bl("tools/blender/reweight.py", out / "st_rig.glb", out / "hybrid_rig.glb", out / "hybrid.json"):
            res["candidates"]["hybrid"] = {"rig_seconds": round(time.time() - t, 1)}
            finish("hybrid", out / "hybrid_rig.glb")
    else:
        res["candidates"]["st"] = {"ok": False, "error": "SkinTokens or skeleton naming failed (see st.log)"}

    ok = {k: v for k, v in res["candidates"].items() if v.get("ok") and "score" in v}
    if not ok:
        res["winner"] = None
        (out / "tournament.json").write_text(json.dumps(res, indent=1))
        sys.exit("no candidate rig passed")
    win = min(ok, key=lambda k: ok[k]["score"])
    res["winner"] = win
    if not bl("tools/blender/downscale_textures.py", out / f"{win}_anim.glb", out / "best_candidate.glb", 2048):
        res["error"] = "winning candidate export failed"
        (out / "tournament.json").write_text(json.dumps(res, indent=1))
        sys.exit("winning candidate export failed")
    res["acceptance"] = "unreviewed"
    res["metric_status"] = "uncalibrated_diagnostic"
    res["seconds"] = round(time.time() - t0, 1)
    (out / "tournament.json").write_text(json.dumps(res, indent=1))
    print("winner:", win, ok[win], "total", res["seconds"], "s")


if __name__ == "__main__":
    main()
