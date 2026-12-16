"""Baseline intake for a third-party character source (Astra pipeline reset, step 2): import unchanged, inventory,
neutral renders next to the concept, Godot import and capture. Nothing is adapted.

python3 tools/characters/intake.py SOURCE NAME [--concept PNG] [--keep-hidden]

SOURCE stays where it is (keep purchased files in ~/neonbabes_private/, outside the public repository).
Writes reports/heroine_01/baseline/NAME/ (git-ignored): inventory.json, baseline.glb, views/ (sheet_body.png,
sheet_head.png), godot/capture.png, godot/godot.log, intake.json (steps, exit codes, seconds).
The Godot copy goes to assets/characters/candidates/intake_NAME.glb, which .gitignore excludes.
Every step is reported, failures included; a failed step stops the steps that need its output.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
GODOT = os.environ.get("GODOT", "/Applications/Godot.app/Contents/MacOS/Godot")
IMAGES_PY = ROOT / "tools/local_ai/.venvs/images/bin/python"
BL = [BLENDER, "--background", "--factory-startup", "--python-exit-code", "1", "--python"]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src, name = Path(args[0]).resolve(), args[1]
    concept = sys.argv[sys.argv.index("--concept") + 1] if "--concept" in sys.argv else \
        str(ROOT / "reports/concepts/battery_20261216/hero/H-017.png")
    out = ROOT / "reports/heroine_01/baseline" / name
    if out.exists():
        raise SystemExit(f"{out} exists: pick a new NAME (runs are never overwritten)")
    out.parent.mkdir(parents=True, exist_ok=True)
    steps = []

    def run(label, cmd, log, cwd=ROOT):
        t = time.time()
        with open(log, "w") as f:
            code = subprocess.call(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
        steps.append({"step": label, "exit": code, "seconds": round(time.time() - t, 1), "log": str(log)})
        print(f"{label}: exit {code} ({steps[-1]['seconds']} s)")
        return code == 0

    logs = ROOT / "reports/heroine_01/baseline" / f".{name}_logs"
    logs.mkdir(exist_ok=True)
    extra = ["--keep-hidden"] if "--keep-hidden" in sys.argv else []
    ok = run("inspect", BL + ["tools/characters/inspect_source.py", "--", str(src), str(out)] + extra,
             logs / "inspect.log")
    glb = out / "baseline.glb"
    if ok and glb.exists():
        run("views", [sys.executable, "tools/local_ai/scripts/with_gpu_lock.py", "--"] + BL +
            ["tools/blender/review_views.py", "--", str(glb), str(out / "views")], logs / "views.log")
        run("sheet", [str(IMAGES_PY), "-I", "tools/characters/views_sheet.py", str(out / "views"),
                      "--concept", concept], logs / "sheet.log")
        cand = ROOT / f"assets/characters/candidates/intake_{name}.glb"
        shutil.copy(glb, cand)
        if run("godot_import", [GODOT, "--headless", "--editor", "--import", "--path", "."], logs / "import.log"):
            (out / "godot").mkdir(exist_ok=True)
            run("godot_capture", [GODOT, "--path", ".", "scenes/look_test.tscn", "--",
                                  f"--capture={out / 'godot/capture.png'}", "--frames=90",
                                  f"--heroine=res://assets/characters/candidates/{cand.name}"], logs / "capture.log")
    else:
        steps.append({"step": "views/godot", "skipped": "inspect failed or produced no baseline.glb"})
    shutil.move(str(logs), str(out / "logs"))
    report = {"source": str(src), "name": name, "concept": concept, "steps": steps,
              "technical_pass": all(s.get("exit") == 0 for s in steps if "exit" in s) and len(steps) >= 5,
              "visual_acceptance": "pending owner review"}
    (out / "intake.json").write_text(json.dumps(report, indent=1))
    print("INTAKE", json.dumps({"out": str(out), "technical_pass": report["technical_pass"]}))
    return 0 if report["technical_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
