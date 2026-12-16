# Review brief for GPT Astra — Neon Heroines asset pipeline (2026-12-16)

Prepared by Claude (Claude Code on the owner's Mac) for an independent review before work continues.
The owner wants a critical second opinion: what is wrong, what is wasted effort, what you would do next.

## How to read this repository

You are reviewing the private GitHub repository `uncleanisrad-gif/neonbabes`, branch `main`. You probably
cannot run it (it needs an Apple-silicon Mac, Blender, Godot 4.6 and ~265 GB of model weights that are not
in git), so judge from the code, the log and the images.

| What | Where |
|---|---|
| Project rules | `CLAUDE.md` (root) |
| Project background | `docs/HANDOFF.md`, `docs/CHARACTER_PIPELINE.md`, `docs/ASSET_PIPELINE.md`, `docs/NEXT_QUESTIONS.md` |
| Complete work log, failures and owner picks included | `reports/OVERNIGHT_2026-12-16.md` |
| Owner's starred concepts | `reports/concepts/battery_20261216/picks.txt` |
| Visual evidence (file names say what each shows and what the owner APPROVED / REJECTED) | `docs/reviews/astra_2026-12-16/*.jpg` |
| This brief | `docs/reviews/astra_2026-12-16/REVIEW_BRIEF.md` |

Generated 3D models, concept images and run folders are deliberately not in git (size); the images above
summarise them.

## The project in one paragraph

A Godot 4.6 corridor platformer: three swappable adult anime heroines, rain-soaked neon city, cel shading,
optional CRT filter. Read `CLAUDE.md` (project rules), `docs/HANDOFF.md`, `docs/CHARACTER_PIPELINE.md`,
`docs/ASSET_PIPELINE.md`. The goal of the current work is an **asset production protocol**: prompt -> 2D
concept -> 3D model -> texture -> rig -> motion -> in game, reaching at least PS2-era quality (ideally
nearer PS4), running mostly locally on an Apple M5 Max (40-core GPU, 64 GB). Free online services are
allowed; paid ones are not.

## Where things stand (honest)

Strict scores the owner agreed to (only owner-approved results earn credit; PS2 minimum = 50, PS4 = 100):
concept 50, turnaround views 10, 3D shape 25, proportions 20, texture 18, rig 20, motion 20, in-game 20.

**What the owner approved**
- 2D concepts. The owner starred 15 from a battery of mixed models and styles
  (`reports/concepts/battery_20261216/picks.txt`; sheets in images 01-02). The picks clearly favour Z-Image Turbo plus the
  `sk_anime_style` LoRA (0.7) in a 1990s anime OVA style. Starred so far:
  - Turbo + LoRA: 11 of 26
  - Turbo alone: 2 of 24
  - Z-Image base: 2 of 10
  - Qwen-Image: 0 of 7
- The untextured "clay" shape of a heroine made with Hunyuan3D (2026-12-15).

**What the owner rejected**
- Hunyuan-painted textures.
- Character proportions.
- The heroine's walk ("hands going in and out of her body, joints poorly animated").
- All local 3D output so far: "very bad and glitchy".

**Core problem now:** the owner's preferred concepts are 2D OVA drawings, and image-to-3D models (Hunyuan,
TRELLIS) misread their ink lines and painted shading as geometry. The proposed fix, approved by the owner
and only just started:
1. **Bridge to a clean reference.** Convert each concept to a clean A-pose 3D-render reference: StdGEN's
   canonicalize step (done online for H-018/H-003/H-013, see
   image 03) and Qwen-Image-Edit front/side/back turnarounds
   (queued).
2. **Build the 3D model from those views.** Use multi-view image-to-3D (Hunyuan3D-2mv, TRELLIS.2,
   StdGEN multiview run locally).
3. **Keep the model simple.** Flat colour regions only; the OVA look comes from the toon shader (outlines,
   stepped light bands, controlled face normals), not from textures.

## Main code to review

| Area | Files |
|---|---|
| Concepts | `tools/assets/concept_battery.py`, `tools/assets/zimage_worker.py` (persistent mflux worker), `tools/characters/image_ab.py`, `tools/characters/heroines.json` |
| Asset suites | `tools/assets/asset_suite.py`, `tools/assets/suites/night1_round*.json` |
| Static 3D cleanup | `tools/blender/prep_static.py` (decimate), `tools/blender/bake_static.py` (remesh + Cycles bake), `tools/blender/flat_texture.py` (front-projection flat colour) |
| Rigging | `tools/blender/autorig_humanoid.py`, `tools/characters/skintokens_rig.sh`, `tools/blender/name_skeleton.py`, `tools/blender/reweight.py`, `tools/characters/rig_tournament.py` |
| Motion | `tools/blender/animate_humanoid.py` (procedural walk/run/jump), `tools/blender/motion_check.py` (arm-in-body %, edge-stretch metrics) |
| OVA→3D bridge | `tools/characters/turnaround.py`, `tools/characters/stdgen_online.py` |
| Engine | `shaders/toon.gdshader`, `scripts/toon_materials.gd`, `scripts/look_test.gd` |
| Run log | `reports/OVERNIGHT_2026-12-16.md` (complete chronological log with failures) |

## Models available locally (downloaded overnight)

- **2D concepts:**
  - Z-Image Turbo and base.
  - Qwen-Image-2512 and Qwen-Image-Edit-2511.
  - Anime LoRAs and one anime fine-tune.
- **3D shape:**
  - Hunyuan3D-2 (full, mini and multi-view).
  - TRELLIS.2-4B with DINOv3 and RMBG-2.0. It needed patches; its first run hung in xatlas UV unwrapping.
- **StdGEN:** downloading.
- **Rigging:**
  - SkinTokens, patched to run on Apple's GPU (MPS).
  - UniRig, not yet tried.
- **Motion:** HY-Motion with CLIP and Qwen3-8B, not yet tried.
- **Online, free tier:**
  - Hunyuan 3D Studio v3.6: the best shapes so far, but limited daily credits.
  - StdGEN Hugging Face Space: only the A-pose step fits the free GPU limit.

## Known weaknesses I (Claude) am aware of

- **Validation was over-trusted.** Overnight I counted validator passes as progress; the owner judged the
  visuals bad. Quality must be judged on close-up renders.
- **Local 3D is too low-quality.** Hunyuan mini-turbo at about 6k triangles plus flat front projection
  gives blobby shapes and smeared backs.
- **Rigging and motion are weak.** The auto-rig is heuristic, and SkinTokens output is random from run to
  run. The motion metric reads high on flat-textured meshes and needs checking.
- **The procedural walk is crude.** HY-Motion is unused.
- **Time went to breadth.** Many prop types were tried before characters, which the owner cares about most,
  were solved.

## What the owner wants from you

1. **Overall:** is the pipeline direction right for "2D OVA concept → in-game 3D character", or is there a
   better route? Consider:
   - a template-based anime base body and VRM workflow;
   - a different generator;
   - 2.5D sprites;
   - shader-first approaches.
2. **Code review:** correctness bugs, fragile hacks, wasted complexity, anything that breaks the project
   rules in `CLAUDE.md`.
3. **Evidence review:** do you agree with the scores? Which results are genuinely promising?
4. **Next 3 steps,** concrete and in priority order, with what "done" looks like.

## How to return your review

- Preferred: commit your review as **one Markdown file**, `docs/reviews/astra_2026-12-16/ASTRA_REVIEW.md`,
  on a **new branch `astra-review`**, and open a pull request into `main`. Do not push to `main`.
- If you cannot write to the repository, give the same document in your reply; the owner will carry it back.
- Start each finding with a severity: CRITICAL / IMPORTANT / MINOR / IDEA, and name the file and function
  it concerns.
- Code changes: on the `astra-review` branch as small, separate commits, or as unified diffs in the review.
- End with your **next 3 steps**, each with what "done" looks like.

Claude will check each finding against the code and tell the owner which it agrees with and why. Nothing
is merged without the owner's approval.
