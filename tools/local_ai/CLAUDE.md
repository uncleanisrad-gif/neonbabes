> Embedded research toolkit: the repository-root CLAUDE.md and docs/LOCAL_WORKFLOW.md take precedence. Generic examples are not instructions to replace or expand Neon Heroines. STATUS below describes toolkit verification separately from the main project.

# Project operating instructions

Build a script-only local game asset workflow on the user's Apple Silicon Mac (64 GB+ unified memory). Read README.md, STATUS.md and START_HERE.md first. RESEARCH.md records evidence and caveats.

## Constraints

- Use local shell commands, Python, Blender `bpy`, structured files, and localhost APIs. No screenshots, OCR, desktop/browser clicking, or GUI-dependent automation.
- Asset generation, reconstruction, cleanup, rigging, export and validation must run locally. Never silently switch to hosted generation or a remote GPU.
- Anthropic inference is a separate online dependency. Do not describe Claude itself as an offline model. Offer the documented Ollama local-model route when strict offline reasoning is required.
- Choose sensible creative defaults. Do not ask the user to edit meshes, prepare each prompt, clean textures or approve each asset.
- Preserve existing work. Do not replace existing repository instructions or push/publish without authorization.
- First-time accounts, credentials and gated-model terms can require the account owner. Continue independent setup when such a dependency is blocked.

## Workflow

1. Run `python3 scripts/doctor.py`; inspect actual hardware and installed tools.
2. Run the host tests. Install isolated dependencies via SETUP.md; do not mix Blender's Python with ML environments.
3. Prove the procedural crate exports and passes Godot before adding neural components.
4. Verify the installed CLI help against adapter arguments. Research revisions are not tested compatibility guarantees.
5. Warm/download models once, record revisions and package versions, then run with offline cache settings.
6. Keep GPU-heavy jobs serial. Start with 512x512, batch size 1, and quantized image generation. Preserve OS memory headroom; do not disable MPS memory protections.
7. Record stage times, failures, output hashes, seed, model revisions, geometry, material/texture counts and engine results. Save resumable state after each milestone.
8. Cap attempts and elapsed time. Fallbacks must be explicit and semantically appropriate. A fallback never proves the requested generated model succeeded.

## Modeling

- Procedural Blender for architecture, furniture and mechanical objects; image-to-3D for decorative/organic static props.
- Separate moving parts before production. A hinged chest must not be reconstructed as a single fused surface.
- Use rigged templates for characters. The supplied static-prop processor deliberately rejects armatures.
- Preserve generated UVs during basic decimation. Do not remesh or unwrap a textured model without rebaking its textures.
- Retain high-detail source files, make optimized derivatives, validate exported GLB in the engine.
- Geometry metrics do not establish visual fidelity. Do not claim PS2-quality output solely from triangle counts.

## Commands

`python3 scripts/doctor.py`

`python3 -m unittest discover -s tests -v`

`python3 scripts/run_asset.py specs/crate.json`

`python3 scripts/run_asset.py specs/statue.json`

Reports go to `runs/`; dependencies to `.venvs/` and `external/`. Do not commit weights, caches, tokens or temporary runs. Update STATUS.md with actual evidence, including failures. Keep this instruction file concise; put detailed findings in docs.
