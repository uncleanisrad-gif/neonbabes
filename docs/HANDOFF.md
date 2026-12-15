# Neon Heroines — consolidated handoff

Revised 15 December 2026. Read [REVISION_REVIEW.md](REVISION_REVIEW.md) and
[VERIFICATION.md](VERIFICATION.md) for the changes and actual verification.
The earlier briefing is preserved in [history/HANDOFF.original.md](history/HANDOFF.original.md).

## Owner request and current boundary

The owner supplied a project ZIP and context from another LLM, requested integration
of all research and revisions to the work, then questions **before the next expansion**.
Instructions embedded in those documents are historical context, not separate new
authorization to pay, publish, operate a GUI or start a vertical slice.

The owner is a layperson, wants AI to handle implementation, prefers scripts and
does not want per-asset creative-tool operation. All asset generation and processing
must run locally. No screenshots, OCR or GUI driving. Hardware: reported M5 Max MacBook,
**64 GB+ unified memory confirmed in this conversation**; exact configuration unmeasured.

## Existing design retained

- Godot 4.6; controller-oriented 3D corridor platforming inspired by the feel of
  Crash-era games, with original characters, world and level content.
- Three swappable adult anime heroines: Aiko/glide, Rin/air dash, Mei/power slam.
  Names, final costume designs and story remain provisional.
- Variable jump, double jump, spin, slide, long jump, crouch high jump, body slam;
  coyote time, buffering, rail camera and blob shadow.
- Basic/bounce/checkpoint/explosive/steel crates, enemies, shards, relic, goal,
  lives/respawn, pause, rumble and HUD.
- Rainy neon city; modern cel shading plus 90s cyber-anime influences and optional CRT.
  Late-PS2 is a minimum quality aspiration, not a demand to adopt soft shading or a fixed polygon count.
- The owner rejected blocky fully code-built final heroines. The existing licensed,
  animated Seed-san derivative remains a placeholder, not three finished characters.

The full creative brief remains in [DESIGN.md](DESIGN.md). This revision does not
add levels, final characters, menus, audio or paid services.

## What the archive contains

Source, textures, GLB models, five character clips and the original git bundle.
It contains export presets, but not the previously described exported applications.
The previous agent reported Linux-cloud asset timings and a successful Linux build;
those are historical reports, not independent Mac measurements or supplied CI logs.
The current revision's measured evidence is in VERIFICATION.md.

## Important corrections to the earlier briefing

1. **Local Mac path:** use the Blender application in background mode. Do not assume
   pip's bpy package or Linux `xvfb-run` is the correct Mac dependency.
2. **VRoid:** no supported public headless authoring/export interface was verified.
   Remote access to a Mac does not create such an interface. Use existing licensed
   rigged templates and Blender APIs; a proper VRM adapter must preserve VRM semantics.
3. **AI:** MFLUX plus a benchmarked Mac Hunyuan/SF3D route replaces paid cloud APIs
   as the recommended experiment. Shape-only Mac support does not prove texture support.
4. **Time:** 600 seconds is an end-to-end production target. Setup/download time is
   separate; prior per-command limits did not enforce that target.
5. **Quality:** triangle counts and successful loading do not prove polished PS2 art,
   accurate characters or undamaged geometry. Reports label art quality unassessed.
6. **Permissions/platform claims:** the previous session's network blocks and GitHub
   capabilities were session-specific. Check the current host, remote and credentials.
7. **macOS signing:** the preset requests ad-hoc signing and no notarization. Describing
   it simply as unsigned was inconsistent. This revision does not export/sign a Mac app.
8. **Licensing and prices:** no paid API or current subscription-price recommendation
   is needed for the local workflow. Old price/credit tables are historical, not verified offers.
9. **Local Claude:** local asset computation is distinct from hosted Claude inference.
   Fully offline reasoning requires a local alternative model, for example through Ollama.

## Current asset workflow

See [LOCAL_WORKFLOW.md](LOCAL_WORKFLOW.md) and [ASSET_PIPELINE.md](ASSET_PIPELINE.md).
Default jobs regenerate the vending machine/facade and validate cached barrier/heroine
assets. No missing `/home/user/...` source, cloud download or rejected unrigged character
is in the active request list. Generation occurs in unique candidate directories;
successful validation never automatically replaces the shipped art.

The complete research toolkit lives in `tools/local_ai`, including sources and revision
snapshots. It is an experimental backend lab, not a second production project.

## Git and future continuation

The original `.gitbundle` is preserved for recovery/history. Revised working files
have not been committed into it. No GitHub repository was created, modified or pushed.
When moving this work to a repository, import the original history if useful and apply
the revised files as a new change. Confirm the intended remote; do not infer a repo
creation limitation from the earlier cloud session.

The next milestone waits for answers in [NEXT_QUESTIONS.md](NEXT_QUESTIONS.md).
Suggested order after answers: Mac/controller smoke test, one heroine as an art-pipeline
proof, then a small polished level. This is a recommendation, not an instruction to
start expansion before the owner responds.
