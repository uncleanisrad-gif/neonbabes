> Embedded research toolkit: the repository-root CLAUDE.md and docs/LOCAL_WORKFLOW.md take precedence. Generic examples are not instructions to replace or expand Neon Heroines. STATUS below describes toolkit verification separately from the main project.

# Verification status

Prepared 15 December 2026.

## Completed here

- Researched current primary documentation, model cards, upstream repositories and selected Mac ports.
- Recorded three upstream Git source revisions with `git ls-remote`.
- Created the handoff instructions, setup stages, example jobs, static-prop pipeline and headless validation script.
- Passed eight Python tests on Windows / Python 3.12.10: valid jobs, invalid IDs/values/prompts, process failure reporting, timeout termination, literal prompt arguments and exhausted deadlines.
- Python source compilation passed, including the Blender script (syntax only).
- Bash syntax, JSON parsing and local documentation-link checks passed.
- The read-only doctor ran and correctly reported that this host is not the target Mac.

## Not executed here

- Mac installation, MFLUX inference, Hunyuan/SF3D inference and offline cache completeness.
- Blender `bpy` runtime, GLB generation/export or Godot/GDScript runtime.
- GPU memory measurements, M5 Max speed, end-to-end sub-ten-minute completion or PS2-quality art assessment.
- Character rigs, skins, animations, VRM conversion, aesthetic scoring, playable game creation or GitHub publication.

## Important implementation limits

- This is a starter to advance another LLM's work, not a fully qualified production asset service.
- It processes one job per command. Do not launch multiple GPU-heavy jobs concurrently; no cross-process GPU lock is implemented.
- One AI attempt per job; failures before Blender processing produce an explicitly labelled procedural placeholder. Failures during Blender/engine validation produce a failed report rather than a second repair attempt.
- Runtime deadlines terminate the process group on macOS. The host tests verify timeout handling on Windows; macOS process-group cleanup still needs a target-machine test.
- Offline environment flags are not network isolation. Initial model/segmentation downloads and a disconnected acceptance test remain necessary.
- Per-job reports include output hash, specification and stage commands/times. A full model-revision/package/peak-memory manifest still needs to be added after target setup.
- Godot checks convex-shape construction, not gameplay collision accuracy; it does not save a finished collider scene.
- Numerical geometry checks cannot establish visual/semantic correctness. `art_quality` remains `not_evaluated`.

Next: follow START_HERE.md on the actual Mac and replace these pending items with dated evidence.
