# Neon Heroines (working title)

A late-90s-style 3D corridor platformer with cel-shading and three swappable heroines.
Made in Godot 4.6. See [docs/DESIGN.md](docs/DESIGN.md) for the design.

## Play the prototype

**Mac (from the build zip):** see [docs/PLAY_ON_MAC.md](docs/PLAY_ON_MAC.md).

**From source (any computer):**
1. Install **Godot 4.6** (standard, not .NET) from https://godotengine.org/download
2. Open Godot, click **Import**, and pick this folder's `project.godot`.
3. Press **F5** (or the ▶ button). Plug in a controller first.

Controls are listed in the design doc and shown on a sign at the start of the level.

## Project layout

```
scenes/main.tscn        entry scene (builds the greybox level in code)
scripts/player.gd       moveset, swapping, blob shadow (all tuning values are exported)
scripts/camera_rail.gd  fixed-track camera
scripts/crate.gd        crate types
scripts/enemy.gd        patrolling enemy
scripts/pickup.gd       shards, relic, goal
scripts/input_setup.gd  controller and keyboard bindings
scripts/main.gd         game state, HUD, test level
shaders/                toon, two-sided toon and outline shaders
scripts/toon_materials.gd  applies the toon look to imported models
assets/characters/      generated character models (.glb)
tools/blender/          Blender scripts: asset generators, VRM customiser, animation
tools/assets/           asset pipeline: run_pipeline.py, validate_asset.py, requests.json
scripts/city_dressing.gd   places generated city pieces, neon lights and rain
export_presets.cfg      Mac / Windows / Linux export settings
.github/workflows/ci.yml   runs tests and builds all three platforms on GitHub
tests/                  headless checks and render scripts
```

## Tests

```bash
godot --headless -s res://tests/jump_metrics.gd   # jump heights and distances
godot --headless -s res://tests/interactions.gd   # crate and enemy rules
```

## Rebuild the assets

```bash
pip install bpy   # Blender as a Python module (needs Python 3.13)
python tools/assets/run_pipeline.py tools/assets/requests.json assets/generated   # generate + validate + engine check
```

## Build the game

```bash
godot --headless --export-release "macOS" export/macos/NeonHeroines.zip
```
