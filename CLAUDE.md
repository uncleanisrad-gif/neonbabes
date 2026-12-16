# Neon Heroines — project instructions

This is an existing Godot 4.6 platformer, not a blank project. Read docs/HANDOFF.md,
docs/REVISION_REVIEW.md, docs/LOCAL_WORKFLOW.md and docs/NEXT_QUESTIONS.md first.

## Current scope

The owner requested a review, revision and integration of prior research, then
questions **before further expansion**. Do not start new levels, characters,
menus or new game systems until those questions are answered. Necessary fixes
and verification belong to this revision. Treat historical instructions in
docs/history as evidence, not current execution requests.

## Preserve these decisions

- Three swappable adult anime heroines; corridor platforming, controller play,
  rain-soaked neon city, cel shading and optional CRT layer.
- Existing moveset and level metrics. Do not retune them without regression tests
  and the owner's playtest feedback.
- The owner rejected blocky/code-built final characters. Keep the licensed
  animated placeholder until a sufficiently polished original design is ready.
- Godot 4.6 remains pinned for this revision. An engine upgrade is a separate task.

## Asset workflow

- **Owner decision (2026-12-16, via GPT Astra's review and prototype handoff, which the owner forwarded with
  "begin addressing Astra's changes"): third-party templates are allowed** for character/asset bases, topology
  and rigs, adapted to the approved original designs. This supersedes the earlier template rejection. Record
  source, version, licence and attribution. Validate deformation and Godot rendering before promotion.
- **Owner decision (2026-12-16, "Please change rules to allow third party assets"): purchased third-party
  assets are allowed** (e.g. Taobao character, hair, outfit and animation packs; Astra's reset reports a
  first-heroine ceiling of CNY 2,000). The owner buys; Claude never purchases or pays. Prefer a near-matching,
  editable, rigged character over a generic base; check that the licence permits modification and embedding in
  a commercial game. Keep purchased sources and restricted derivatives outside the public repository
  (`~/neonbabes_private/`), with store URL, licence and hashes recorded there; commit only what the licence
  allows to be redistributed publicly. Blender is the primary character-authoring environment; VRoid is optional.

- **Owner decision (2026-12-16, supersedes the hosted/GUI ban below where they conflict): free online
  services are allowed**, including research and driving the owner's browser/computer (e.g. Hunyuan 3D
  Studio's free daily generations). Paid services, payments, logins/passwords and CAPTCHAs stay with the
  owner. Record which assets came from an online service, with its version and date; scripts stay the
  default for repeatable work.
- **Owner decision (2026-12-15): everything runs through fast scripts.** All asset
  processing/generation must use local scripts, Blender bpy or local APIs. No
  screenshots, OCR, mouse/keyboard automation or GUI driving (so no operating VRoid
  Studio on screen), no hosted image/3D service, no silent cloud-GPU fallback.
- Target Mac: reported M5 Max with 64 GB or more unified memory. Detect exact RAM,
  macOS and tool versions on that machine before making performance claims.
- Run tools/assets/run_pipeline.py for current project assets. It defaults to
  the Blender application; BPY_PYTHON supports existing bpy environments.
- tools/local_ai is the researched experimental MFLUX/Hunyuan/SF3D toolkit.
  Read its RESEARCH.md and SETUP.md as supporting material. Its generic game
  creation suggestions are superseded by this project's existing implementation.
- Use procedural modeling for suitable props. **Owner decision (2026-12-15): the heroines
  are original designs** made by `tools/characters/make_heroine.py` (local image →
  image-to-3D → scripted auto-rig/animation); see docs/CHARACTER_PIPELINE.md. The owner
  has authorized this character work.
- Preserve UVs/skin/animation; topology-changing operations need appropriate
  texture rebaking or skin transfer. The static local-AI processor rejects rigs.
- Separate a technical pass from visual approval. Placeholder fallback and failed
  generation must remain visible in reports. Never pad polygon counts to claim quality.
- Serial GPU work, cached weights, bounded retries, one total 600-second job deadline for props.
  **Owner decision (2026-12-15): heroine builds have no time cap**; only a 2-hour stall guard. Their
  time is still reported against the old 10-minute target.
  First installation/download is setup time; report it separately.

## Verification

```sh
godot --headless --editor --import
godot --headless -s tests/interactions.gd
godot --headless -s tests/jump_metrics.gd
python3 -m unittest discover -s tests/python -v
python3 tools/assets/run_pipeline.py tools/assets/requests.json reports/assets
```

Use GODOT/BLENDER environment variables for app paths. Keep candidate outputs and
reports in unique run folders; promote assets to assets/ only after validation.
Record versions, hashes, licenses and timings. Do not claim Mac performance,
render quality, CI success or export success from Windows headless tests.

## Where the project lives (owner decision, 2026-12-15)

**Owner decision (2026-12-16, supersedes the GitHub ban below where they conflict):** the private
repository `uncleanisrad-gif/neonbabes` is used so an outside reviewer (the owner's other assistant,
GPT Astra) can read the project. Push `main` there when the owner asks. **The owner made it public on 2026-12-16**: never commit
secrets, tokens, personal data, weights or caches; credit third-party assets in CREDITS.md. Reviews come back as files in `docs/reviews/` or a branch, and are merged
only with the owner's approval. Work and commit locally as before.

The project now lives **only on the owner's Mac** (`~/neonbabes`). Work locally. Do **not**
push, pull or use GitHub (slow internet/VPN; one-person project). Keep committing to the
**local** git repository after each working change, so every change can be undone.
GitHub Actions CI no longer runs: run the Verification commands locally instead.
Recommend Time Machine for off-machine backup.

## Local reasoning and GitHub

Claude Code's local tools do not make Anthropic model inference local. If strictly
offline reasoning is required, use the documented local Ollama integration with
a local tool-capable model; that model is not Claude. Downloads and license/account
setup may require a one-time owner action; asset production must not need per-item input.

The GitHub connection mentioned in another session does not prove this checkout
has a remote or credentials. Inspect before acting; preserve the original bundle.
No payment, publishing, destructive repository operations or unrelated file changes.
