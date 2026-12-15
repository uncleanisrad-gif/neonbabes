# Local production workflow

The target is the owner's reported M5 Max MacBook with **64 GB or more unified memory**.
This revision was prepared and tested on Windows. Mac GPU inference is not yet measured.

## Recommended architecture

Claude Code local shell → project JSON asset jobs → Blender background Python →
GLB → headless Godot checks → candidate report. For selected organic/decorative
props, insert MFLUX image generation and a benchmarked local reconstruction backend.

The complete prior research, source links, setup commands, model candidates, source
revisions and starter scripts are included in [tools/local_ai](../tools/local_ai/README.md).
The project's current instructions take precedence over that toolkit's generic
starting-project examples. Do not create a second game or replace the current character.

## Production paths

| Asset | Current reliable route | Candidate upgrade |
|---|---|---|
| Facades, vending machines, mechanical props | Existing Blender generators | Better materials and parametric detail |
| Existing licensed assets | Copy cached GLB and validate | Source-specific normalization with damage checks |
| Organic/decorative props | Existing cached assets | MFLUX Z-Image-Turbo → Hunyuan Mac port → Blender |
| Heroines | Existing licensed rigged anime placeholder | Original high-quality template customization with tested skinning |
| Animations | Existing five clips | Better original/appropriately licensed clips after playtest priorities |

MFLUX's [MLX Z-Image implementation](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/z_image/README.md)
provides direct CLI generation. The [Hunyuan Mac port](https://github.com/shivampkumar/hunyuan3d-mlx)
documents MPS shape generation and MLX 2.0 texturing, but labels itself work in progress.
[Official SF3D](https://github.com/Stability-AI/stable-fast-3d) documents experimental MPS support.
These are candidates to test, not a claim that the Mac already meets the ten-minute target.

## Run the current pipeline on macOS

Install the standard Godot **4.6** release and Blender (the revision's verification
report records the version tested here). Open a terminal at the project root:

```sh
export GODOT="/Applications/Godot.app/Contents/MacOS/Godot"
export BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
"$GODOT" --headless --editor --import
python3 tools/assets/run_pipeline.py tools/assets/requests.json reports/assets
```

No `pip install bpy` is required for this route. `tools/blender/run_script.py`
normalizes command arguments so the existing generators work inside Blender.
The legacy `BPY_PYTHON` override remains available for a known working environment.

The default request list regenerates vending/facade candidates and validates the
cached barrier/animated heroine. It no longer references an absent Linux VRM file,
downloads assets mid-job, or retries the rejected unrigged character. The originals
remain in `docs/history` and the original git bundle.

Every invocation creates a fresh `reports/assets/run_<id>/` directory. Each job has
one total deadline, fresh candidate/report paths, checked exit codes and optional
same-asset cached fallback. Return values: 0 = all technical passes; 1 = at least
one failure; 2 = technical output includes a fallback. A technical pass is not art approval.
Production `assets/` are never automatically overwritten.

`tests/asset_check.gd` uses GLTFDocument directly: no Xvfb, screen capture or rendered
thumbnail is required. `tests/asset_render.gd` retains the original optional render
utility, which is not used as a control or acceptance mechanism.

## Neural backend setup after the next milestone is chosen

The experimental toolkit is self-contained under `tools/local_ai`; its command paths
are relative to that directory. Its `.gdignore` prevents importing a nested Godot project.
Read its setup documentation and run `python3 scripts/doctor.py` there first.

Do **not** install a newer Godot through a generic package-manager command over the
project's pinned 4.6 installation. Install only missing ML dependencies, in separate
environments. Cache image, segmentation, shape and texture weights, record exact
revisions/licenses, and test without networking. Offline environment flags alone
are not network isolation. Preserve model memory headroom; run heavy stages serially.

The toolkit's `scripts/run_asset.py` is a prototype backend benchmark. A successful
GLB can be copied into a project-local staging directory and referenced by a
`local:<path>.glb` request in the project pipeline. There is intentionally no automatic
promotion or silent fallback from a failed AI model to a supposedly finished asset.

## Characters and VRoid

Do not claim Remote Control supplies a supported VRoid creation API. The research
did not verify one. [VRoid's export documentation](https://vroid.pixiv.help/hc/en-us/articles/15760756822297-I-want-to-learn-more-about-the-VRM-export-feature)
describes GUI operations. The [Blender VRM add-on](https://vrm-addon-for-blender.info/en-us/scripting-api/)
does expose Python import/export. Starting from a usable licensed VRM or rigged blend
file is compatible with unattended downstream customization.

The supplied `vrm_pipeline_test.py` is an older proof of concept that uses standard
glTF import and a particular sample's bone metadata. It does **not** preserve all
VRM semantics. Expressions, MToon, spring bones and constraints need a dedicated
tested adapter; swapping a file extension is insufficient. The current default
pipeline reuses the already animated GLB and never re-runs that proof of concept.

The quality goal is polished original anime art, with late-PS2 as a minimum aspiration
and modern anime games as references. This is not equivalent to a polygon budget.
Do not replace the heroine with a low-detail procedural base merely to hit ten minutes.
Ask whether first-time hero creation can exceed the per-model production budget;
fast variants of a prepared template are a different task from a new hero from scratch.

## Local computation versus local Claude

Local asset generation is compatible with hosted Claude orchestration, but prompts,
logs and tool outputs sent to Claude are not wholly offline. For fully on-device
reasoning, [Ollama's Claude Code integration](https://docs.ollama.com/integrations/claude-code)
supports a local endpoint with a local model. That is a different reasoning model,
whose tool reliability and shared-memory requirements must be tested. No such model
has been selected or downloaded for this project.
