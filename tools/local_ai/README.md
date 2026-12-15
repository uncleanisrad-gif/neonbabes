> Embedded research toolkit: the repository-root CLAUDE.md and docs/LOCAL_WORKFLOW.md take precedence. Generic examples are not instructions to replace or expand Neon Heroines. STATUS below describes toolkit verification separately from the main project.

# Local game asset pipeline — Claude handoff

Research date: 15 December 2026. Target: Apple Silicon MacBook, reported M5 Max, **64 GB or more unified memory**. The target Mac was not accessible during preparation.

**Recommended architecture:** Claude Code runs local commands; Blender runs background Python; MFLUX generates images through MLX; a separately installed Hunyuan3D Mac port reconstructs and textures selected props; Godot checks the exported GLB. Use procedural geometry for predictable objects and reusable rigs for characters.

This is a research-backed starter repository, not a claim of a fully validated Mac installation. It includes an executable static-prop pipeline, failure handling, environment detection, and a concrete implementation brief for the receiving LLM. No screenshots, OCR, mouse control, or cloud asset-generation APIs are used.

## Start in the next LLM

Copy this entire folder to your Mac and open it in **Claude Code with local terminal access**. Paste the contents of [START_HERE.md](START_HERE.md). A normal browser conversation without local tools cannot execute these scripts.

Read [RESEARCH.md](RESEARCH.md) for the decisions and sources, [SETUP.md](SETUP.md) for installation, and [CLAUDE.md](CLAUDE.md) for working instructions. Existing game repositories should receive this directory as a subfolder; merge instructions rather than replacing existing ones.

## Quick commands on the Mac

```sh
python3 scripts/doctor.py
python3 -m unittest discover -s tests -v
bash scripts/setup_mac.sh base
bash scripts/setup_mac.sh images
# After reviewing the model terms described in SETUP.md:
bash scripts/setup_mac.sh hunyuan
python3 scripts/run_asset.py specs/crate.json
# Initial model download and warm-up only:
python3 scripts/run_asset.py specs/statue.json --allow-downloads
# Subsequent production runs use offline cache flags by default:
python3 scripts/run_asset.py specs/statue.json
```

`base` requires Homebrew already installed. Setup commands download software; production commands are local. Do not run these Mac setup commands on Windows. Paths are relative to this folder except application binaries, which can be overridden in `config.local.json`.

## What is supplied

| File | Purpose |
|---|---|
| `CLAUDE.md`, `START_HERE.md` | Persistent constraints and the next execution task |
| `RESEARCH.md`, `SETUP.md` | Sourced decisions, tradeoffs, local/offline distinction |
| `config.example.json`, `sources.lock.json` | Tool paths, research revisions, candidate versions |
| `scripts/doctor.py` | Detect OS, architecture, RAM, disk, and tool availability |
| `scripts/setup_mac.sh` | Separate base, image, and experimental 3D installation |
| `scripts/run_asset.py` | Sequential subprocess pipeline, deadline, logs, explicit fallback |
| `scripts/blender_asset.py` | Procedural crate/rock, static GLB cleanup, scale, export, metrics |
| `godot/validate.gd` | Headless GLB load, mesh/material checks, convex-collision smoke check |
| `specs/*.json` | Reproducible example asset jobs |
| `tests/test_runner.py` | Deadline, subprocess-failure, spec, and path tests |
| `STATUS.md` | Tested here versus still requiring target-Mac verification |

Each run creates a unique folder under `runs/` containing the input specification, logs, intermediate assets, `asset.glb`, `asset.blend`, validation JSON, and `run.json`. A fallback is explicitly labelled; it is never counted as successful AI generation or proof of PS2-quality art.

## Boundaries

- The supplied Blender processor handles **static props only**. It refuses rigged imports. Character generation, skinning, animation and a playable game remain tasks for the receiving LLM, with a staged plan in `START_HERE.md`.
- Geometry/import checks do not prove visual quality. No automated art-quality scorer is supplied.
- The 600-second deadline is a target for prepared, cached runs. First installs and downloads must be measured separately. There is no measured M5 Max speed claim.
- Actual Anthropic Claude inference is hosted. To keep the reasoning model local too, use a local model through Ollama's Claude Code integration; that model is not Claude. See `SETUP.md`.
- No credentials, model weights, external source code or commercial assets are bundled. No GitHub repository has been changed or published.
