"""Read-only machine inventory. Does not install or load any model."""
import json
import platform
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def command(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=10)
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def main():
    is_mac = platform.system() == "Darwin"
    ram = command(["sysctl", "-n", "hw.memsize"]) if is_mac else None
    config = json.loads((ROOT / "config.example.json").read_text())
    local = ROOT / "config.local.json"
    if local.exists():
        config.update(json.loads(local.read_text()))
    inventory = {
        "os": platform.platform(), "architecture": platform.machine(),
        "target_mac": is_mac and platform.machine() == "arm64",
        "ram_gib": round(int(ram) / 2**30, 1) if ram else None,
        "disk_free_gib": round(shutil.disk_usage(ROOT).free / 2**30, 1),
        "python": platform.python_version(),
        "tools": {name: shutil.which(name) for name in ("brew", "uv", "git", "claude", "ollama")},
        "blender": command([config["blender"], "--version"]),
        "godot": command([config["godot"], "--version"]),
        "xcode_cli": command(["xcode-select", "-p"]) if is_mac else None,
        "note": "Presence is not an inference or compatibility test. No M5 performance has been inferred."
    }
    print(json.dumps(inventory, indent=2))


if __name__ == "__main__":
    main()
