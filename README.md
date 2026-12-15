# Neon Heroines — revised prototype handoff

A Godot **4.6** corridor platformer with three swappable anime heroines, controller
play, cel shading and a rainy neon city. The current heroine is a licensed animated
placeholder. The original design and gameplay are preserved.

This revision integrates the local asset-production research, corrects portability
and validation issues, and stops before new content expansion. See
[review and changes](docs/REVISION_REVIEW.md), [handoff](docs/HANDOFF.md),
[local workflow](docs/LOCAL_WORKFLOW.md), and [questions for the owner](docs/NEXT_QUESTIONS.md).

## Run from source

Install the standard Godot 4.6 build from the [official archive](https://godotengine.org/download/archive/4.6-stable/).
From this directory:

```sh
godot --headless --editor --import
godot --path .
```

On macOS, replace `godot` with `/Applications/Godot.app/Contents/MacOS/Godot`.
Connect a controller before launching. Controls and design are in [DESIGN.md](docs/DESIGN.md).
This ZIP is source, not a newly exported/notarized Mac application.

## Verification

```sh
python3 -m unittest discover -s tests/python -v
godot --headless -s tests/interactions.gd
godot --headless -s tests/jump_metrics.gd
```

Tests now enforce jump thresholds as well as printing measurements. The technical
asset check is headless and does not use screenshots or OCR. Visual quality and
Mac/controller performance require separate evaluation. See [verification](docs/VERIFICATION.md).

## Rebuild/validate asset candidates

```sh
BLENDER="/Applications/Blender.app/Contents/MacOS/Blender" \
GODOT="/Applications/Godot.app/Contents/MacOS/Godot" \
python3 tools/assets/run_pipeline.py tools/assets/requests.json reports/assets
```

This uses Blender's own Python. Candidate files and logs are isolated under a new
run directory; shipped assets are not overwritten. Cached same-asset fallbacks are
explicitly labelled. A technical pass is not a claim of final art quality.

The experimental MFLUX/Hunyuan/SF3D research and scripts are in
[tools/local_ai](tools/local_ai/README.md). They have not been benchmarked on the Mac.
Use the project's [local workflow](docs/LOCAL_WORKFLOW.md) before those generic examples.

## Continue in another LLM

Open this folder in a local coding agent and say:

> Read CLAUDE.md, docs/HANDOFF.md, docs/VERIFICATION.md and docs/NEXT_QUESTIONS.md.
> This is an existing game. Preserve its design and assets. The review is complete;
> ask for the unresolved expansion decisions before starting a new milestone.

`docs/history/` contains the superseded handoff/pipeline files. The bundled
`neon-heroines.gitbundle` is **the original history**, not a commit of these revisions.
The revision ZIP's working files are authoritative. No repository was created or pushed.

The default batch currently returns exit 1 because the supplied heroine fails the stricter near-zero-area check. This is recorded in docs/VERIFICATION.md; its unchanged game placeholder remains playable.
