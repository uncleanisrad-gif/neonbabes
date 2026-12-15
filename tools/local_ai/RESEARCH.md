# Research and recommended decisions

Prepared 15 December 2026 for an Apple Silicon MacBook with 64 GB+ unified memory. The reported M5 Max was not independently inspected. **No runtime or quality benchmark in this package was measured on that machine.** Recommendations below combine documented capabilities with engineering judgment; community speed reports are labelled.

## 1. Recommended stack

| Layer | Choice | Evidence and qualification |
|---|---|---|
| Agent | Claude Code with local shell access | Supports file edits, shell commands and noninteractive runs. Actual Anthropic inference remains hosted. |
| Core geometry | Blender background Python | Deterministic scripts, direct scene access, no UI automation required. |
| Images | MFLUX + quantized Z-Image-Turbo | Native MLX implementation and CLI; benchmark 512 px first. |
| AI reconstruction | Hunyuan3D Mac community port | Shape through MPS, 2.0 paint through MLX; promising but experimental. |
| Reconstruction alternative | Official Stable Fast 3D | Explicit experimental MPS support and UV-textured output; build dependencies and gated weights complicate setup. |
| Characters | Reusable rigged Blender base; evaluate MPFB | More controllable than independently regenerating anatomy, topology and skinning. |
| VRM handling | VRM Add-on for Blender | Documented Python import/export operations. |
| Engine checks | Godot headless CLI | Load GLB, check materials/collision and later run gameplay tests. |

This is a **hybrid local workflow**. A wall kit, door hinge or grid-aligned floor should generally be built parametrically. A decorative owl statue may benefit from image-to-3D. An animated character needs a stable skeleton and skinning, not merely an attractive mesh. These are recommendations, not claims that one generator wins every benchmark.

## 2. Give Claude direct access through commands

Claude Code supports noninteractive `claude -p`, tool allowlists and structured output. Keep a concise project `CLAUDE.md`, explicit commands and durable status files. Sources: [programmatic operation](https://code.claude.com/docs/en/headless), [project memory](https://code.claude.com/docs/en/memory).

For Blender, use a fresh background process for each job:

```sh
"/Applications/Blender.app/Contents/MacOS/Blender" \
  --background --factory-startup --python-exit-code 1 \
  --python scripts/blender_asset.py -- --spec specs/crate.json --output runs/example --primitive crate
```

The script separator keeps application arguments distinct from job arguments; a Python exception becomes a failing exit code. Source: [Blender command-line reference](https://docs.blender.org/manual/it/5.0/advanced/command_line/arguments.html).

Use `bpy.data` for inspection and construction where possible; explicitly set selection/mode/context around necessary `bpy.ops` calls. Avoid assumptions about the user's current scene or preferences. Put ML packages in external environments and pass files between processes rather than installing PyTorch into Blender. Serialize Blender mutation; isolate crashes and reclaim model memory by ending processes.

A Blender MCP bridge is optional, not required. The community [MCP for Blender](https://github.com/ahujasid/mcp-for-blender) exposes direct control but introduces another running component and features outside this project's local-only scope. Start with CLI scripts; introduce a small MCP wrapper around proven commands only if the chosen agent cannot run a shell. A screenshot tool is not needed to query meshes, objects, materials or bones.

Pre-authorize the required project operations through Claude's permissions. `CLAUDE.md` describes behavior; it does not itself grant execution permissions. Tool rules and sandboxing are separate controls. Do not assume that an allowlisted editable Python script is an OS isolation boundary. Source: [Claude permissions](https://code.claude.com/docs/en/permissions).

## 3. Local images on Apple Silicon

[MFLUX](https://github.com/mflux-community/mflux) supplies native MLX image-generation commands. Its [Z-Image documentation](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/z_image/README.md) documents the Turbo CLI, quantized checkpoints and nine-step examples. The [original Z-Image-Turbo model card](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo) identifies an Apache-2.0 license. This is my preferred starting candidate for a new setup; it is not a measured speed winner on the user's Mac.

Keep a FLUX.1-schnell comparison available: its [model card](https://huggingface.co/black-forest-labs/FLUX.1-schnell) documents Apache-2.0 and 1–4-step generation. The MFLUX maintainers' [FLUX.1 documentation](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/flux/README.md) now treats it as maintained legacy functionality and points toward newer families. Do not inherit FLUX dev-model licensing assumptions from schnell.

Use one centered object, ample border, simple background, even lighting and visible silhouette. Avoid contact shadows, text, multiple views in a single collage and disconnected fine parts. Save prompt, seed and checkpoint revision. Single-view reconstruction must infer the unseen back; a prompt cannot guarantee geometric truth. A generated beauty image is not automatically a usable UV texture atlas.

For larger workflow graphs, [ComfyUI supports a separate macOS environment](https://docs.comfy.org/installation/manual_install). Its [API documentation](https://github.com/Comfy-Org/docs/blob/main/development/api-development/sdks-design.mdx) distinguishes the familiar `/prompt` and `/history` server routes from its versioned API. It can be driven without screenshots, but pin the server and nodes. For this project, direct CLIs avoid an additional graph server and custom-node dependency chain.

## 4. Image-to-3D: promising Mac options, not CUDA assumptions

The [Hunyuan3D Mac port](https://github.com/shivampkumar/hunyuan3d-mlx) documents CLI shape, paint and full-pipeline commands. It labels the project WIP, warns of MPS paint memory use and quality differences, and recommends MLX paint. Its author reports **86.8 seconds for mini-turbo shape and 62.6 seconds for 2.0-turbo MLX paint on an M4 Max 40-core GPU**. These are component measurements reported by the maintainer, not our end-to-end timings, not M5 measurements, and not evidence that every asset meets a ten-minute limit. The supplied adapter invokes shape and paint separately to release memory between them.

The original [Hunyuan macOS issue](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/issues/151) distinguishes shape support from texture requirements. Do not infer that a working MPS shape stage proves the original CUDA texture pipeline works on a Mac.

[Official Stable Fast 3D](https://github.com/Stability-AI/stable-fast-3d) documents experimental MPS support, OpenMP requirements and testing on an M1 Max with 64 GB. It recommends MPS fallback and cautions about memory/performance. Its [model card](https://huggingface.co/stabilityai/stable-fast-3d) describes UV-textured single-image reconstruction, gated access and a conditional Community License. A fallback adapter is supplied, but its environment is not installed by the starter installer.

A [community SF3D MLX port](https://github.com/bahaehmimdi/stable-fast-3d-mlx) advertises much faster inference. However, its [implementation plan](https://github.com/bahaehmimdi/stable-fast-3d-mlx/blob/main/mlx_port/PLAN.md) contains integration/deferred-work notes that need reconciliation with the README. I would investigate it after a working baseline rather than build the first unattended pipeline around its headline speed.

[TripoSR](https://github.com/VAST-AI-Research/TripoSR) is a useful permissively licensed reference, but dependency/backend adaptation still needs verification. The official [TRELLIS repository](https://github.com/microsoft/TRELLIS) specifies a CUDA-oriented environment. Neither should be assumed plug-and-play merely because the Mac has substantial memory. A CPU fallback that eventually finishes is not proof of an acceptable production workflow.

## 5. VRoid and characters

VRoid Studio's official [export instructions](https://vroid.pixiv.help/hc/en-us/articles/15760756822297-I-want-to-learn-more-about-the-VRM-export-feature) describe a GUI workflow and distinguish `.vroid` editing data from exported `.vrm`. I did **not verify a supported public headless authoring/export API**. That is a research limitation, not proof that no private or third-party interface exists. Do not base full autonomy on an invented CLI or reverse-engineered preset edits.

The [VRM Add-on's Python examples](https://vrm-addon-for-blender.info/en-us/scripting-api/) document `bpy.ops.import_scene.vrm` and `bpy.ops.export_scene.vrm` plus metadata and human-bone settings. Once a licensed VRM exists, downstream Blender processing can be scripted. MToon materials, expressions and spring bones need separate engine compatibility checks; renaming `.vrm` to `.glb` does not solve those differences.

For unattended character creation, evaluate [MPFB's developer interfaces](https://static.makehumancommunity.org/mpfb/developer/index.html) or a project-owned stylized rigged base. Pin the add-on version and asset packs. Reuse skeletons, topology, UV layouts and animation clips; vary proportions within tested limits, clothing and materials. Automatic weights must pass pose tests. Deformation, foot sliding, joint range and self-intersection need validation; a static turnaround does not prove animation readiness.

The supplied scripts intentionally stop at static props. Characters should get their own processor that preserves armatures, shape keys and skin weights. VRoid remains an optional source of an already exported template, not a mandatory manual step.

## 6. What “local and free” actually means

- Blender/Godot and local ML software can run without paying per asset. Storage, initial downloads, hardware and electricity still exist.
- Running the Claude Code executable locally does not mean Anthropic's model weights run locally. Hosted-model account costs and transmitted prompts/tool results remain distinct from local asset computation.
- [Ollama documents connecting Claude Code](https://docs.ollama.com/integrations/claude-code) to a local Anthropic-compatible endpoint. Choose a downloaded local model, not a `:cloud` model. It is an alternative model inside the agent application, not local Claude. Benchmark tool calling and context-memory use before relying on it.
- Offline flags reduce accidental downloads; they are not a firewall. Cache every dependency, then perform a network-disconnected acceptance run. The [Ollama FAQ](https://docs.ollama.com/faq) covers local configuration and cloud-feature controls.
- Code licenses, weight licenses and asset licenses are separate. Hunyuan's [2.0 Community License](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/main/LICENSE) includes territorial conditions; SF3D's model card includes commercial revenue conditions. Preserve exact applicable terms rather than labelling either unrestricted. [VRoid guidelines](https://vroid.com/en/studio/guidelines) distinguish provided items from items with special clauses. Check each template and animation source independently.

## 7. Reliability and the ten-minute target

Adopt a fixed asset schema, isolated run folders, explicit output paths, deterministic seeds, per-stage timeouts and structured reports. Keep heavy GPU work serial even with 64 GB+. Close/unload models between stages initially; optimize persistent workers only after measuring startup cost and peak memory. Do not copy CUDA VRAM claims into Mac unified-memory requirements.

Provisional per-job budget: image 90 s, shape 180 s, paint 180 s, Blender/export 90 s, validation/report 60 s. These are allocation goals, not measured estimates. The supplied runner reserves 90 seconds for final processing and validation; it does not yet implement a learned scheduler or automatic quality retries.

Run at least three static-prop types with three seeds each. Record successful usable assets, technical failures, semantic/art failures, fallbacks, cold/warm timings and peak memory. Report the complete distribution, not just the fastest successful run. Measure character rigging and animation separately before claiming it fits the same budget.

Procedural fallbacks can preserve game iteration, but a rock replacing an owl statue is a **placeholder**, not fulfillment of that asset request. A fallback is exit code 2 in the starter pipeline, a true failure is 1, and a technical pass is 0. Technical success still requires art and gameplay validation.

## 8. Game-ready validation

Blender checks dimensions, finite vertices, triangle budget, degenerates, material slots, UV presence and texture dimensions. Godot checks actual GLB loading, mesh/material presence and creation of convex collision shapes through its [headless command-line interface](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html). Add export/reimport checks for rigs and animations before character support.

The current collision test establishes that shapes can be built, not that the collider matches gameplay. Doors, holes, concave rooms and moving parts require purpose-built colliders. Add automated test scenes for placement, walking, interaction and clipping.

Do not confuse “no screenshots for control” with an inability to produce reference renders. Optional renders can be generated directly by Blender scripts, without screen capture or OCR. This starter does not use image-based control or bundle an aesthetic scorer. If later visual scoring is desired, keep it local and separate from hard geometry checks. A mesh passing every numerical test can still be unattractive or semantically wrong.
