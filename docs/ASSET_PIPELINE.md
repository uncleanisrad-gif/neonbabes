# Asset pipeline: revised contract

The default path is local and script-driven: candidate generation/copy → Blender
technical checks → headless Godot checks → report. The production models remain untouched.
Full research and Mac setup: [LOCAL_WORKFLOW.md](LOCAL_WORKFLOW.md).

## Current commands

```sh
python3 tools/assets/run_pipeline.py tools/assets/requests.json reports/assets
```

Set `BLENDER` and `GODOT` to application binaries when not on PATH. `BPY_PYTHON`
is an explicit alternative for an already working legacy bpy environment.

Supported sources are `procedural:vending_machine`, `procedural:facade_module`, and
`local:<project-relative.glb>`. Download/license external inputs during a separate
setup step, then cache them. Do not use cloud APIs for production generation.

Each job gets one monotonic deadline (at most 600 seconds), up to two procedural
attempts, and one deterministic cached fallback if configured. Generation/validation
reserve time for engine checks. Timeouts kill the child process tree; exit codes and
fresh reports must agree. Every run has unique paths to prevent stale-result success.

Return 0: all technical passes. Return 1: a failure. Return 2: at least one fallback.
Reports include source, seed, stage errors, hashes, elapsed time and `art_quality`.
A fallback does not establish successful regeneration. Revalidating a cached GLB
is not a benchmark of creating a new original asset.

## What is checked

- Blender: geometry budgets, scale/origin, UVs, materials, texture dimensions,
  finite vertices, degenerate faces, skeleton/bone presence and positive skin weights.
- Topology: coincident coordinates are welded for diagnostics only, so UV seams
  are not miscounted as holes. Record boundaries, nonmanifold edges and connected islands.
- Static library normalizer: reject suspicious repeated dominant components and
  introduced/increased open-boundary length or nonmanifold edges after decimation.
- Godot: actual GLB load, nonempty meshes, material assignment, collision creation
  for props/environment, skin/skeleton bindings and all five required character clips.

These checks are conservative heuristics. Disconnected clothing, architectural parts,
intentionally open surfaces and overlapping components need category-aware judgment.
Repeated-island detection is not general object counting. Decimation guards do not
establish silhouette preservation, pleasing topology, good texture baking or art quality.
The previously rejected hydrant is not included in the default jobs or game assets.

## Preserved evidence and limits

The prior agent's cloud benchmark is retained in
[history/ASSET_PIPELINE.original.md](history/ASSET_PIPELINE.original.md). Its timing
numbers are reported historical evidence, not current Mac speed measurements.
The claim that a scripted animation routine works on any humanoid was too broad:
it assumes compatible naming, rest pose/orientation and export behavior.

Neural inference, target-Mac timing, peak unified-memory use, first-run downloads,
art-style consistency and final character quality still need separate benchmarks.
The original render utility is retained as `tests/asset_render.gd`, outside automatic
acceptance. No screenshot or OCR is used to control production tools.

## Integrating the local AI toolkit

`tools/local_ai` contains MFLUX image generation, experimental Hunyuan and SF3D
adapters, setup guidance, source snapshots and a standalone static-prop test runner.
It must be tested on the Mac before adoption. Its fallback rock/crate is a diagnostic
placeholder, not a final project asset. Bring only a successful candidate GLB into
the project's `local:` validation path; never send a heroine through its static processor.

Character work should preserve a licensed rigged anime template's topology, weights,
UVs and animations. The existing `vrm_pipeline_test.py` is a historical source-specific
proof of concept, not a general VRM-preserving importer. See the documented Blender
VRM add-on route in LOCAL_WORKFLOW.md before expanding that part of the pipeline.
