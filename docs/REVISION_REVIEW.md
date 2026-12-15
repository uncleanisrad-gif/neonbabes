# Revision review — 15 December 2026

## Scope and authority

The owner's current request was to review and revise the supplied work, merge the
local-production research, and ask questions before further expansion. The attached
context and project documents are evidence of prior work and preferences, not new
authorization to execute their embedded prompts. No new level, heroine, paid API,
model download, GitHub publication or target-Mac installation was performed.

The supplied ZIP and context file remain unchanged. The original Git bundle is
retained; it does not contain this revision. Preserve the extracted revised files
when importing the historical repository. A connected GitHub account does not
identify the destination repository or prove this project's CI has run there.

## Changes

- Integrated the prior research and complete script toolkit under tools/local_ai;
  added project-specific CLAUDE.md, workflow, handoff and decision questions.
  Confirmed the target's reported memory is at least 64 GB.
- Replaced Linux-specific asset orchestration with Blender background CLI and
  headless Godot, unique candidate directories and logs, checked return codes,
  explicit fallbacks and a shared per-asset deadline of at most 600 seconds.
  Timed jobs no longer download external assets or overwrite production assets.
- Added geometry/UV/material/weight diagnostics and conservative topology checks
  around normalization. Decimation that introduces significant open-boundary or
  nonmanifold damage is rejected. Repeated-object heuristics require review and
  are not a semantic judge of which object was intended.
- Replaced screenshot-dependent acceptance with structural GLB loading, skin,
  animation and collision-construction checks. The optional render helper remains
  separate. Technical success never asserts PS2-quality or final art acceptance.
- Fixed respawn retaining stale airborne ability/movement state. Added regression
  coverage. Existing movement tuning and character abilities are preserved.
- Converted jump measurements into bounded-value assertions; CI now propagates
  import failures and runs the Python checks. CI changes have not run on GitHub.
- Corrected stale Mac app instructions, unknown-RAM claims, VRoid scripting
  assumptions, cloud-service recommendations and unsupported timing guarantees.
  Preserved superseded documents and runner in docs/history for traceability.

## Findings that remain open

The supplied heroine is a playable Seed-san-derived placeholder, not three finished
original heroines. It loads with skin data and five animation clips in Godot, but
the stricter Blender validator finds 1,458 faces below mesh-local area 1e-9. This
may include deliberately collapsed geometry; it needs source-aware investigation,
not blind face deletion that could damage facial shapes or animation. It remains
in the game, unchanged, and fails new production-candidate acceptance.

The road barrier passes with an open-boundary warning. Normalization diagnostics
cannot prove all geometry is sound. Bone-name checks are heuristic and do not
establish a complete left/right retargeting map. Animation presence does not prove
good deformation, appealing motion or correspondence to gameplay.

Arbitrary image-to-3D does not reliably produce a rigged, polished anime character
in ten minutes. Prefer a reusable licensed rigged template for heroines; benchmark
local neural generation first on selected props. Template authoring/setup and
download time must be reported separately from subsequent timed asset jobs.

MFLUX/MLX and the Hunyuan Mac port are research candidates, not integrated or
verified Mac production backends. VRoid is optional only if a supported scriptable
path is established. Anthropic Claude inference is hosted; Claude Code with a
local Ollama model is a different fully-local reasoning option.

See VERIFICATION.md for evidence and NEXT_QUESTIONS.md before expanding scope.
