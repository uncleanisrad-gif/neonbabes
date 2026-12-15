# Untitled Heroines Platformer

A late-90s-style 3D corridor platformer with cel-shading and three swappable heroines.
Made in Godot 4.6. See [docs/DESIGN.md](docs/DESIGN.md) for the design.

## Play the prototype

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
tests/                  headless checks
```

## Tests

```bash
godot --headless -s res://tests/jump_metrics.gd   # jump heights and distances
godot --headless -s res://tests/interactions.gd   # crate and enemy rules
```
