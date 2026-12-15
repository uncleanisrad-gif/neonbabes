# Overnight log, 2026-12-16

Goal (owner): prompt → 2D concept → 3D asset → in-game, at least PS2 fidelity by morning.
Every step is logged here as it finishes, failures included. Times are local (CST).

## Pipeline status (updated through the night)

| Stage | Current best | Status |
|---|---|---|
| Prompt → 2D concept | Z-Image-Turbo 512×768 (round 4) | quality A/B running (resolution, precision, steps, guidance, prompt, LoRAs) |
| 2D → turnaround views | — | waits for Qwen-Image-Edit-2511 |
| Views → 3D shape | Hunyuan3D-2mini-turbo fp32, single view | batch 1 running; 2.0 / 2.1 / 2mv / TRELLIS.2 when downloaded |
| Proportions | fit_silhouette.py | head 0.98×, shoulders 1.02× (hips 1.16×) |
| Texture | flat_texture.py (cel palette + projected face) | front good; back/hair need side & back views |
| Rig | own auto-rig fails on long hair | SkinTokens / UniRig port pending |
| Motion | procedural walk | HY-Motion pending |
| In-game | look_test.tscn street + walk capture | waits for a rigged model |

## Log

- 00:23 round 1 asset suite (12 assets: 2 characters, 2 mobs, 6 props, car, bridge, building) queued behind the image A/B; log reports/assets/night1_round1.log

## Scoring rubric for hourly progress (owner, 01:20: first estimates were too optimistic)

100% = PS2-minimum quality for that stage. Only owner-seen and approved output earns credit;
tool work that has not produced an approved result counts for at most 10%. My own judgement of a
render can move a score by at most 10 points until the owner has seen it. Recalibrated baseline 01:20:
concept 30, turnaround 0, shape 15, proportions 10, texture 5, rig 0, motion 5, in-game 5.

- 00:53 Owner-made Hunyuan 3D Studio v3.6 heroine: auto-rig first try (30 s, 40k tris, 19 bones, 0 unweighted), animate OK, validation passes after texture downscale; walks in street (reports/look_test/ref36_walk.mp4). Issues: neon blows out white dress (needs toon material), hair-back smear after decimation, wide idle stance. Hunyuan text prompt crashes page under automation; image upload works (ronin10 generating).

- 01:05 Ronin10 via Hunyuan 3.6 (my upload, 1 free credit): auto-rig failed (sleeves merge arms) -> shoulder proportion fallback -> rigged, valid, 40k tris.
- 01:05 MOTION (owner: hands go through body, joints poor). New motion_check.py: walk had 32% of arm vertices inside the body at arm angle 72; 52 deg -> 11.8% (floor). Default now 52. Ronin sleeves still 17%. Next: elbow/shoulder weights, HY-Motion text-to-motion walk, joint smoothness metric.

- 01:10 Street thug mob: suite concept (Z-Image-Turbo) -> Hunyuan 3.6 online (free credit 2/4) -> auto-rig first try 27 s, 40k tris, 1.80 m, valid. Motion clipping at floor (walk mean 11.3%). 2 credits left; vehicle concepts not generated yet.

- 01:20 Shape batch 1 (local Hunyuan 2mini-turbo, heroine 06): octree 384/512 + 50 steps cost 2.4-5.6x time (646-1477 s vs 265 s) for no visible gain -> keep 256/30. BUG: fit_silhouette output breaks flat_texture (black noise on all fitted runs) -> fix. Local shapes far below online Hunyuan 3.6 (soft detail, fused fingers): online route wins for heroines; local stays fallback/props.
- 01:25 Tried clearing stale custom normals in fit_silhouette: NOT the cause (still striped noise), reverted. Open bug, low priority (online route supersedes local shapes for characters).
- 01:30 Toon shader: neon point lights scaled 0.35 / capped 0.6 on characters (white dress blew out pink/cyan). Godot tests pass. Before/after walk rendering.

## 01:35 hourly
- Z-Image quality A/B (07_keyart, seed 101), 4/9 done. Resolution is the main cause of the "cheap AI" tells:
  512x768 (A, 43 s) red shadow blotches, sticker halo, muddy gauntlet; 832x1248 q8 (B, 114 s) clean;
  bf16 (C, 143 s) a bit more detail; 50 steps (D, 232 s) ~ C for 2x time. Remaining: guidance 3/5, no negative,
  short prompt, Turbo reference. Still in all: page-curl/"art book" border and crossed legs -> prompt wording.
- Shape batch 1 done (see 01:20). Downloads: Qwen-Image-2512 (54 GB) done, HY-Motion + CLIP done,
  Qwen-Image-Edit-2511 / TRELLIS.2 / Qwen3-8B in progress; SkinTokens VAE re-downloading (was corrupted by a duplicate curl).
- Scores 01:35 (strict rubric): concept 35, turnaround 0, shape 25, proportions 20, texture 15, rig 10, motion 10, in-game 15.
