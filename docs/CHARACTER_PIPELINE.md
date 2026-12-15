# Original heroines, by script

Owner decision (2026-12-15): the three heroines are **original designs**, made by script with the
local AI toolkit (`tools/local_ai`), not customised third-party base models and not by operating apps on screen.

## One command (on the Mac)

```bash
python3 tools/characters/make_heroine.py mei      # or aiko, rin, all
```

Designs and prompts: `tools/characters/heroines.json` (from the concepts in DESIGN.md).

| Stage | Tool | Status |
|---|---|---|
| 1. Concept image (front, A-pose, white background) | MFLUX Z-Image-Turbo, local | **not yet run** (needs the Mac) |
| 2. 3D shape from the image | Hunyuan3D Mac port, local | **not yet run** (needs the Mac) |
| 3. Texture painted onto the shape | Hunyuan3D paint, local | **not yet run** (needs the Mac) |
| 4. Clean, decimate, rig (22 bones) and skin | `tools/blender/autorig_humanoid.py` | **tested** |
| 5. Animate (idle, run, jump, fall, spin) | `tools/blender/animate_humanoid.py` | **tested** |
| 6. Validate (character standard) | `tools/assets/validate_asset.py` | **tested** |
| 7. Engine check (loads, skin, 5 animations) | `tests/asset_check.gd` | **tested** |

Retries: if rigging fails (usually arms touching the body), the next seed is tried, up to 3 attempts,
with no time cap (owner decision 2026-12-15; a 2-hour stall guard stops frozen processes, and times are reported against the old 10-minute target). Results go to `reports/characters/run_<id>/`.
`--promote` copies a passing heroine into `assets/characters/`. Nothing is replaced otherwise.

## What was measured (cloud Linux container, 2026-12-15)

Stages 4–7 were tested on a stand-in for an AI mesh: the placeholder heroine posed into an A-pose and flattened
to one static, unrigged mesh (31,431 vertices, 42,230 triangles, layered clothing).

- **Result:** technical pass in **5.6 s** for stages 4–7 together. 73 degenerate faces were removed, the mesh was decimated to
  40,000 triangles, all vertices were weighted, the validator found no errors, and Godot loaded it with all 5 animations.
- **Renders:** idle/run/jump/fall/spin renders showed sensible deformation (arms, knees, torso twist, no torn geometry).
- **Weights:** Blender's heat weighting fails on layered clothing. The rigger then weights a voxel-remeshed outer shell
  and transfers those weights to the real mesh. This was the fix that made it work (81 hidden inner shells removed).

## Honest risks (not yet measured)

- **Speed:** unknown until run on the M5 Max. Image-to-3D plus texturing is the slow part.
- **Quality:** the biggest unknown. Image-to-3D tends to produce figurine-like meshes: fused hair and fingers,
  soft faces, lighting baked into the texture. The toon shader and outlines help; a face texture pass may be needed.
- **Rig limits:** no finger, face or hair bones. Hair and skirts move rigidly with the body.
- **Licence:** Hunyuan3D's licence has territorial conditions (excludes the EU, UK and South Korea). Confirm it fits
  where you live before shipping anything made with it. Z-Image-Turbo is Apache-2.0.

First run downloads the models (tens of GB):
`python3 tools/characters/make_heroine.py mei --allow-downloads`. Setup steps: docs/MAC_SETUP.md section 7.
