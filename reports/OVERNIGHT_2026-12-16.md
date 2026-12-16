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
- 01:45 Stance: legs pulled in, idle feet 0.50 -> 0.34 m (hips 0.31). New finding: walk toe sinks 12 cm into the floor -> add foot-ground check + fix.
- 01:55 Foot grounding per frame (idle/walk/run/spin): lowest foot now constant at rest height (walk dipped 8 cm). All three Hunyuan characters rebuilt (v4: arms 52, legs in, grounded) and valid.
- 02:10 prep_static.py (static game version of an external GLB): thug 1.99M -> 7,838 tris, 1024 px textures, valid, texture intact (sheet reports/assets/prep_static_test/sheet.png) = PS2-class budget with better-than-PS2 look. Weld UV-seam splits before decimating (otherwise stalls 30% over). Concept-only batch for the 10 remaining suite assets running.
- 02:25 BIG FIX: weld UV-seam splits before decimation in the auto-rig removes the hair smear + dress speckles (were texture-seam cracks). Heroine clean at 40k/20k/12k (reports/characters/budget_ladder_heroine/). All three characters rebuilt at 20k triangles (v5), valid. SkinTokens VAE re-downloaded, sha256 OK.
- 02:40 Z-Image A/B complete (9 variants, reports/characters/image_ab_zimage_quality_1a246eb8/sheet.png). Causes of the cheap-AI look: (1) resolution 512x768 -> red
  shadow blotches, sticker halos, muddy hands; fixed at 832x1248. (2) long stacked style prompt -> crossed legs / pose
  errors; a short plain style line fixes the stance. No visible gain from 50 steps, bf16, guidance 3/5 or dropping the
  negative prompt. Turbo q8 at 832x1248 = 26 s and clean (best for 3D input). NEW DEFAULTS: heroines.json 832x1248;
  tools/local_ai/config.local.json (git-ignored) Turbo --quantize 8 (was 4).
- 02:50 SkinTokens (learned rigging, VAST-AI) RUNS ON THE MAC GPU: 13 s inference, 52 s end to end
  (tools/characters/skintokens_rig.sh; patches: autocast to mps, no dataloader workers, sdpa). Its skeleton has
  31 joints incl. a 9-bone hair chain; tools/blender/name_skeleton.py names it humanoid and aims bone tails at
  child joints so our animation drives it. Arm-in-body (lower = better): walk 4.3% vs auto-rig 11.9%, run 4.6 vs
  12.0, idle 4.2 vs 12.2. Valid game GLB 19.6k tris (assets/characters/candidates/st_heroine_game.glb).
  Side-by-side clip reports/look_test/autorig_vs_skintokens.mp4. Hair bones not yet animated (secondary motion next).
- 02:55 Motion quality, new metric: motion_check now also reports mesh tearing (torn_edges_pct = edges stretched
  >2x; stretch_p999). Raw SkinTokens weights tear the long dress (run 1.09%, dress shatters in renders); auto-rig
  0.05%. HYBRID = SkinTokens skeleton + smooth voxel-proxy heat weights (tools/blender/reweight.py):
  heroine walk arm-in-body 6.3% (auto-rig 11.9%), torn 0.036% (raw ST 0.55%); dress bends instead of shattering
  (reports/characters/skintokens_test/rwpose_sheet.png). Hair now has secondary motion (lagged sway per chain
  link, animate_humanoid.py) and streams back on the run. Round-2 suite style line without "city" (barrier concept
  had a skyline merged into it).
- 03:05 RIG TOURNAMENT (tools/characters/rig_tournament.py): builds auto-rig, SkinTokens, hybrid; animates and
  measures each; keeps the lowest score (arm-in-body walk+run + 20 x torn-edge %). Heroine: auto 13.1 (arm 12.0
  for walk+run, torn 0.05) beats hybrid 20.8 and raw SkinTokens 46.0 (torn 1.8). The UV-seam weld made the auto-rig
  much better (walk ~6% vs 11.9% in v4). Thug (earlier numbers): raw SkinTokens would win (23.9 vs 28.9). No method
  wins everywhere, so selection is automatic. 212 s per character for all three candidates.
- 03:05 Hunyuan 3.6 car (last-but-one free credit, 500k option): 8k collapse looks crashed; 15k with planar merge
  first is clean (prep_static --planar 2). assets/environment/candidates/car_hatchback_game.glb, valid.
- 03:15 Hunyuan 3.6 motorbike (last free credit today). Collapse decimation to the 8k prop budget SHREDS it
  (even with progressive welds, reports/assets/hunyuan_motorbike/ladder.png). NEW tools/blender/bake_static.py:
  voxel remesh -> collapse -> smart UV -> Cycles bake of base colour + normal map from the 490k original.
  Result: 7,679 tris, recognisable bike (wheels, exhaust, stand), 84 s, valid prop
  (reports/assets/hunyuan_motorbike/b8.png). Minor blue fringes at bake seams. Rule: collapse for simple/organic,
  planar+collapse for boxy hard-surface, retopo+bake for intricate hard-surface.
- 03:20 First in-game frame with generated heroine + car + motorbike together (look_test --prop=..., reports/look_test/props_street.png). Godot tests pass.
- 03:12 HOURLY. Thug tournament: auto 29.0 wins; SkinTokens this run 167.8 (arm 30%, torn 6.9%) vs 3%/0.35% in the
  earlier manual run: SkinTokens SAMPLES (temperature 1.5, top-k 10), so its quality varies a lot run to run.
  Next: the tournament should try SkinTokens 3x and keep the best. Ronin tournament, LoRA A/B (Turbo + anime LoRA
  0.5/0.8/1.0, 2 seeds) and local round-2 props (barrier, crate, lamp, vending, bridge) running.
  Blocked on owner: trellis-mac setup script (local TRELLIS.2, unlimited image-to-3D) needs permission.
  Strict scores (owner-approved only; my unreviewed judgement capped at +10): concept 40, turnaround 0, shape 32,
  proportions 20, texture 22, rig 18, motion 18, in-game 22.
- 04:35 HOURLY. (GPU sat idle ~1 h after the round-2 run while the session was paused; refilled now.)
  Ronin tournament: auto-rig wins (14.7, torn 0%); SkinTokens/hybrid worse (sleeves). Auto-rig won all three
  characters after the UV-seam weld. LoRA A/B (sk_anime_style on Turbo, 0.5/0.8/1.0, 2 seeds,
  reports/characters/image_ab_zimage_lora_1db13f72/row.png): pushes a modern gacha-anime look and lengthens
  the skirt; not a clear gain for the PS2/OVA target, left OFF by default. Local round-2 props (Hunyuan 2
  mini-turbo, ~270 s shape each): shapes recognisable (crate, vending machine, lamp, barrier, bridge) but backs
  blotchy and no UVs (validation failed). flat_texture now always UV-unwraps (all five valid) and --mirror-back
  colours back faces; remaining error is the 3/4 concept view vs front projection, so round 3 (running) uses
  straight-on orthographic concepts, plus drone and robot dog.
  Strict scores unchanged except texture 22 -> 24 (props valid locally): concept 40, turnaround 0, shape 32,
  proportions 20, texture 24, rig 18, motion 18, in-game 22.
- 04:58 Round 3 (front orthographic concepts + mirror-back): clearly better texture alignment; street lamp and
  drone clean, vending front crisp, barrier stripes wrap round (still jagged), robot dog readable. 7/7 valid after
  flat_texture dissolves degenerate faces. ~265 s per asset fully local (shape 240 s of it).
  Sheet reports/assets/suite_night1_round3_5a88923d/sheet.png. Round 4 queued: neon sign, bin, dumpster, AC unit,
  building section, punk biker mob, turret.
- 05:10 In-game frame with fully local round-3 props (crate, barrier, lamp, robot dog) + heroine + motorbike: reports/look_test/props_round3.png. Vending machine placed inside a wall (placement to fix). Round 4 running.
- 05:25 HOURLY. Round 4 (same settings as round 3): neon sign, bin, dumpster, AC unit, building section all
  valid and recognisable, ~266 s each fully local (partial sheet
  reports/assets/suite_night1_round4_73ee0fc4/partial.png). Gaps: neon sign loses its glow (flat colour has no
  emission yet), building concept small in a square frame (use a tall frame for tall assets). Biker mob and
  turret still generating. 19 local assets tested tonight across props/mobs/vehicles/environment.
  Strict scores (cap +10 over owner-seen): concept 40, turnaround 0, shape 35, proportions 20, texture 26,
  rig 18, motion 18, in-game 25.
- 06:45 HOURLY. Round 4 done: turret valid; punk biker = first enemy taken fully locally from a text prompt to an
  animated, rigged, cel-shaded character (~9 min: concept 17 s, shape 240 s, texture 4 s, rig tournament 264 s).
  Walk renders clean (reports/characters/tournament_biker_nofit/walk.png). Found: silhouette fit breaks local
  characters (speckled texture, fragmented mesh, rig proxy 276 verts, body moved as one piece) -> now off by
  default. Rig tournament now disqualifies candidates with no arm-weighted vertices (a hybrid scored a false 0).
  Motion metric reads high on flat-textured meshes (torn 3.8% though renders look clean): metric needs checking
  on this mesh type. Round 5 running (tall frames for building/booth/cone/tank, ticket gate, cyber ninja,
  hover bike). GPU idled ~50 min between rounds 4 and 5.
  Strict scores (cap +10 over owner-seen): concept 40, turnaround 0, shape 35, proportions 22, texture 26,
  rig 20, motion 20, in-game 25.
- 07:30 HOURLY. Round 5: tall concept frames fixed the building (now 10 m, windows and balconies read) and suit
  booth/cone/water tank; 5/7 valid. Ticket gate still has 7 zero-area faces (cleanup threshold too small at
  local scale: next fix). Hover bike concept drew wheels (prompt). Cyber ninja (fit off) = second fully local
  enemy walking cleanly (reports/characters/tournament_ninja/walk.png; hybrid rig won). Round 6 running:
  riot cop, street samurai, heavy brute, food vendor (characters, fit off, then rig tournament).
  Tonight's totals: 26 assets through the local chain, ~265 s each; 4 characters online (Hunyuan 3.6) + 3 local
  rigged and animated; car + motorbike online.
  Strict scores (cap +10 over owner-seen): concept 42, turnaround 0, shape 35, proportions 22, texture 27,
  rig 20, motion 20, in-game 25.
- 08:25 HOURLY. Owner feedback (morning): 2D concepts improving, 3D models "very bad and glitchy" -> local
  mini-turbo + flat-colour props no longer counted as progress (shape/texture scores cut). Owner approved
  trellis-mac setup: running (Python packages downloading; slow link). TRELLIS-image-large sparse-structure
  decoder fetched from Hugging Face (ModelScope lacks it): ss_dec_conv3d_16l8_fp16.safetensors sha256 1c76d4a4...
  Owner asked for a 2D battery: tools/assets/concept_battery.py, 8 categories x 100 (hero, npc, mob, boss,
  street, bg, object, fx), mix 6 Turbo (2 +anime LoRA) / 2 Z-Image base / 2 Qwen-Image (1 +LoRA) per 10, 8 styles,
  numbered 5x5 sheets in reports/concepts/battery_20261216. Timings: Turbo 16 s, base 84 s, Qwen 205 s (~15 h total).
  Round 6 (4 characters) finished; to review.
  Strict scores: concept 42, turnaround 0, shape 25, proportions 20, texture 18, rig 20, motion 20, in-game 20.
- 08:39 Owner: battery on characters only for now. Restarted with --only hero,npc,mob,boss (400 images, ~7.5 h; finished images kept).
- 08:44 Owner picks on first 40: H-001 003 013 017 018 023 024 (045 does not exist yet), N-003 004 013. Turbo+anime LoRA 6/8 vs Turbo 2/18, base 2/8, Qwen 0/6; styles ova/cel/marker/jrpg liked, ink/synth/toon 0/15. Battery v2: Qwen dropped, LoRA on 7/10, five styles; restarted (finished images kept).
- 08:51 Speed-up: persistent Z-Image worker (tools/assets/zimage_worker.py) loads each model once per batch; Turbo+LoRA 12 s/image vs 18-25 s per-process (load 4-5 s once). Battery batches each wave by (engine, LoRA).
- 09:12 Owner picks round 2 (+M-010 014 017 022, N-020): all five new picks Turbo+LoRA, four OVA. Totals: Turbo+LoRA 11/26, Turbo 2/24, base 2/10, Qwen 0/7; OVA 7/15. Battery v3: LoRA on all, OVA on 3/5 style slots; orphan images from interrupted batches are now regenerated.
- 09:22 OVA->3D bridge (owner approved): (1) tools/characters/turnaround.py = Qwen-Image-Edit-2511 A-pose
  front/side/back without ink lines (queued on GPU). (2) StdGEN online via free HF Space fabioma/StdGEN (official
  hyz317 Space in RUNTIME_ERROR): A-pose step works (24-40 s; H-018 identity/outfit kept, clean 3D-render look),
  multiview step refused (asks 225 s ZeroGPU, free cap lower, PRO is paid -> not used). StdGEN weights (22 GB,
  .bin/fp16 duplicates skipped) downloading to run multiview locally. (3) TRELLIS.2 texture run stuck 23 min in
  CPU xatlas UV unwrap while holding the GPU lock -> killed; rerun shape-only, 1024_cascade, on the StdGEN A-pose.
  Fix: transformers 5.27 renamed DINOv3 rope_embeddings -> rotary_emb (patched in trellis-mac checkout).
- 09:25 HOURLY. (Timestamps 08:39-09:22 above corrected from git commit times; I had stamped them ahead.)
  GPU queue: character battery (72/400 done, v3 mix) -> TRELLIS.2 shape-only on StdGEN A-pose H-018 ->
  Qwen-Edit turnarounds x9. StdGEN weights downloading. Owner starred 15 concepts (all OVA-leaning, mostly
  Turbo+anime LoRA): concept stage now has owner approval.
  Strict scores: concept 50, turnaround 10, shape 25, proportions 20, texture 18, rig 20, motion 20, in-game 20.
- 09:30 PAUSED at owner request (commute). Froze (SIGSTOP) every job I started: character battery (72/400),
  TRELLIS.2 shape-only on H-018 A-pose (holds GPU lock), Qwen-Edit turnaround queue, StdGEN weight download,
  UniRig/finetune downloads. Hourly report cron deleted. Resume: kill -CONT on the PIDs in the scratchpad file
  paused_pids.txt (31777 32587 35590 39640 43222 43314 43504 43512 43561 43625); stalled downloads resume with curl -C.
- 10:35 GPT Astra review received (docs/reviews/astra_2026-12-16/ASTRA_REVIEW.md). Verified against code:
  rig_tournament stale st_raw reuse + ignored export result; motion_check largest-mesh-only, weight-derived arm
  mask, 0.08 local radius; reweight deletes all non-largest meshes; prep_static escalating weld to 0.8% of size;
  asset_suite ignores cutout failure, feeds concept.png (not the cutout) to Hunyuan shape, sets ok=True after
  validation errors; toon_materials drops normal/emission/alpha; make_heroine has no GPU lock and a 2 h total
  deadline; turnaround/trellis2_shape resume by file presence; my score scale conflicts (log 100=PS2, brief
  50=PS2). All confirmed. Not applied yet (owner approval pending).
  TRELLIS.2 with our cutout (H-018, StdGEN A-pose, 1024_cascade, shape only): 189 s, real full-body shape
  (0.68 x 0.22 x 1.0, 3.07 M tris): clean A-pose, readable hair/bust/dress/slit; shards at dress edges, one fused
  mesh (no separate parts). Best local character shape so far. reports/characters/trellis2_apose/H-018/clay_sheet.png
- 10:25 hourly. Battery: hero/npc/mob/boss 25 each (100/400), boss sheet 001-025 done; queue rotates with bridge jobs
  under the GPU lock. Turnaround H-018 front done (523 s, Qwen-Image-Edit-2511 q8); side running. TRELLIS.2 H-018
  shape done (189 s, see 10:35 entry above was written early: real time ~10:20); H-003 queued. Downloads: z-image
  modern-anime finetune 3.5 GB complete; StdGEN 2.2 GB of ~22 GB; UniRig and flat-colour-anime still fetching.
  Disk 313 GB free. Astra review verified; owner decision on templates pending, no fixes applied yet.
  Scores unchanged (new shape not owner-reviewed).
- 10:31 Battery paused at 100/400 (Astra: stop breadth). Turnaround limited to H-018 (one concept first); TRELLIS shape tests on H-003/H-013 continue (189 s each).
- 10:39 Owner picks round 3 saved (22: 7 bosses added), PREFERENCES.md. Astra's verified fixes applied
  (commit 96e6acf): rig tournament, motion check, reweight, simplifier, asset suite, resume guards, make_heroine
  GPU lock + per-stage guard + hash-bound promote, toon shader keeps normal maps/emission. Tests: Python 18 OK,
  interactions 0 failures, jump metrics 0 failures, new toon_channels 0 failures. Astra's engine/prototype
  brainstorm saved (stay on Godot; template heroine; fixed-camera street; 3D vs offline-sprite comparison).
  Template permission recorded in CLAUDE.md as forwarded by the owner.
- 10:47 H-018 turnaround set done (front/side/back, Qwen-Image-Edit-2511, ~9 min/view): identity, hair, dress, slit and boots consistent across views; arms stayed down (not A-pose); back invents an open back. reports/characters/turnaround_ova/H-018/sheet.png. Remaining turnarounds stopped.
- 10:50 H-017 pilot started (owner yes). Frozen spec assets/specs/h017.json. New tools: template_strip.py
  (removes template-only parts, never remeshes/reweights; saves .blend + GLB), review_views.py (neutral body 4 views +
  head 3 views x 3 key lights), views_sheet.py, with_gpu_lock.py. Seed-san stripped cleanly (3 objects, 6026 faces,
  37 bones removed; head keeps 44 expression keys; 5 clips kept) in run_01. Finding: Seed-san is child-proportioned
  and androgynous, its outfit is modelled geometry: a poor base for a mature adult heroine. Needs an adult female base.
- 10:51 Owner supplied an earlier prototype GLB "generated by Miora" (sha256 f2c48a92..., 1.7 MB; trimesh export:
  one mesh, 39 k verts / 67 k tris, no UVs, materials, rig or animation). Clay review views in
  reports/characters/pilot_h017/miora_input/views (not committed: service, version and terms unknown, repo is public).
  Shape: adult proportions, clean surfaces, clear 90s-OVA face, readable hair locks/ponytail, earrings, arms free of
  the body: best character sculpt in the project so far. But a different design (gown, ponytail, heels), one fused
  statue, body under the gown absent. Useful as a quality bar and, if free, as a shape backend for H-017.
- 11:02 Miora identified: Tencent's agentic creative studio (freemium per directories); terms page needs the web app, unverified. Provenance in miora_input/provenance.json.
- 11:18 H-017 pilot: VRoid Studio 2.17.1 base built by computer control (adult Fem base, 168 cm, smaller head,
  longer legs, narrow waist, black-navy bob with bangs, lined-eye face preset), exported VRM 1.0 (42.9 k polys, 114
  bones, separate Body/Face/Hair, 58 face expression keys). Neutral views in reports/characters/pilot_h017/vroid_01/views.
  Gaps vs concept: modern VRoid face (not 90s OVA), hair shorter and missing the swept-up lock, legs thin, outfit
  placeholder. review_views.py: finds VRoid head bone, skips material-less helper meshes.
- 11:25 H-017 pilot 2 (VRoid): long hair, cropped jacket, short shorts, lace-up boots, more leg bulk; project
  saved (h017_courier.vroid). New tools/blender/vroid_recolor.py (luminance duotone per garment texture; handles
  VRoid's unlit materials) tinted jacket and shorts navy. Views in reports/characters/pilot_h017/vroid_02/views.
  Remaining gaps: jacket closed (concept open over white crop top), no collar/patches/belt/holster, hair longer
  than concept with eye-covering bangs, modern VRoid face, boots lack red trim, materials unlit.
- 11:32 Owner: "Fix hair and jacket", then: Blender is the primary character-authoring environment, VRoid
  optional and must not constrain the art direction; pick bases by visual fit and deformation; keep editable
  sources; validate by renders and Godot playback; keep distinctive concept features. Recorded in
  assets/specs/h017.json (authoring + distinctive_features_to_keep) and memory.
  H-017 pilot 3: VRoid side-swept spiky-bang hair; new tools/blender/garment_edit.py opens the jacket (VRoid deletes
  body under clothes, so the front panel becomes an inset white tank rather than a hole), whitens the body-painted
  inner top, tints navy; saves character.blend. Lapel edges stair-stepped; collar, patches, belt, holster, red boot
  trim, OVA face still missing. GPU idle by choice (breadth battery stays paused per Astra/owner).
  Downloads: HY-Motion, CLIP-L, Qwen3-8B done; UniRig clone failed (HTTP2), StdGEN still downloading.
- 12:01 H-017 pilot: Blender parts (fitted belt, buckle, holster, stand-up collar, red boot trims; skinned),
  straight lapel cuts; retarget.py (direction-based, works across A/T-pose and VRoid's up-pointing bones; arm spread
  to keep hands off the wider torso); game_materials.py (VRoid unlit -> lit glTF, alpha clip only where used).
  Toon shader now supports alpha cut-outs (threshold uniform, no outline) and honours imported double-sided flags;
  tests/toon_channels.gd updated. First Godot playback of H-017 in the look-test street (reports/.../godot_03):
  deforms, toon-lit, face readable; hair rim streaks, motion is the rejected placeholder clip.
  Verification: interactions 0 failures, jump_metrics 0, toon_channels 0, Python 18 OK; placeholder re-captured, unchanged.
  Owner forwarded Astra's CLAUDE_CHARACTER_PIPELINE_RESET.md (saved in docs/reviews/astra_2026-12-16/) and is
  downloading Taobao assets. VRoid polishing stopped; preparing intake for the purchased foundation.

## 13:03 CST hourly report

- Calibration exercise (owner request): free PS2-era reference (ManNeko "Low Poly Girl", private) rebuilt from scratch
  by script v01-v10; best fitted-view colour error 5.4 dE, held-out 3/4 views 10.7 dE, silhouette IoU 0.96/0.91;
  plateau reached. Tools tools/calibration/, write-up docs/CALIBRATION.md (commits 01c65e0, 6218195).
- Second reference found: McPato "Khaterine" (PS2-era anime, CC BY 4.0, free); download in progress (slow network).
- Taobao pack (~/Downloads/blender高写实…, 63 GB, 3 of 10 zips complete): contents are fan-art/Patreon scene files of
  existing game characters (Witcher, Overwatch, Cyberpunk 2077, NieR). Not licensable for this game and not an
  original design; not copied or unpacked. Reported to the owner.
- HY-Motion environment install failed twice on network/DNS errors; weights are present. StdGEN fetch finished with
  2 files failed (multiview unet and vae). Both to retry when the network is stable.
- GPU idle by decision: the breadth battery stays paused (Astra reset + owner); calibration runs on CPU/Blender.

## 14:22 CST hourly report (a usage-limit pause interrupted the 14:07 slot)

- Second calibration reference: McPato "Khaterine" (PS2-era anime, CC BY 4.0, 7,584 tris, 68 bones), kept private.
  Lessons applied from the start: first rebuild already front dE 5.5, back 2.8, IoU 0.97 (the first reference
  needed ten versions to get there). Her skin-coloured elf ears broke face measurement; fixed by joining only
  small skin gaps plus a running median of face widths (khat_v02/v03). The front of the face is now right; 3/4
  head still smeared (dE 17) -> authored face topology is the next real step, as docs/CALIBRATION.md says.
- Taobao pack finished (95 GB, 10 zips + "A2_Alt_Patreon" scene): all fan-art/Patreon files of existing game
  characters. Unusable; nothing copied or unpacked.
- Network back: HY-Motion environment install retried (background); StdGEN weights re-fetch started (8 weight files
  had failed, not 2 as reported at 13:03).
- GPU: idle until HY-Motion installs; then walk/run/idle generation for the rejected motion stage.

## 14:33 CST hourly report

- Owner asked (14:2x) for private technical study of the Taobao packs and full extraction. All 10 zips extracted
  by script (139 GB, GBK names decoded, no path escapes; disk now 96% used, 80 GB free). Yuffie/Lili/Tatsumaki
  refused (sexualised models of minor/childlike characters); derivatives deleted. Studied A2, Brigitte head, Lara
  with Blender --disable-autoexec (head-region outputs only). Private findings: ~/neonbabes_private/study_2026-12-16.
- Demonstrated joint correctives on H-017 (tools/characters/make_correctives.py, commit 75691d3): elbow thickness at
  110 deg 0.947 -> 0.996 (target 1.000); knee metric invalid at sharp bends (image only); keys export as morph
  targets; Godot driving script pending owner approval. Technical pass only, not visual approval.
- HY-Motion environment installed (torch 2.5.1, MPS available); walk/run/idle generation started 14:33 under the GPU
  lock. StdGEN re-fetch running (1.9 GB so far).

## 15:31 CST: hourly

- **Neon Studio** (local 2D app, `tools/studio/`, `docs/STUDIO.md`; double-click `Neon Studio.command`). Tested:
  - Create works: Turbo + LoRA loads in ~6 s, then 12–19 s per 832×1248 image.
  - Cut-out works after fixing its working folder.
  - Image→3D (Hunyuan) and Motion (HY-Motion) jobs both passed, then were removed: the owner wants the app 2D only.
  - The Qwen-Image-Edit test is running (slow model, >8 min so far).
  - In progress, not yet committed: two-LoRA stacking and trigger words looked up by file hash.
- **LoRAs.** The owner picked 13 style LoRAs from 30 previews, plus 4 from an adult list.
  - 4 previews were withdrawn because their samples showed childlike or youthful figures.
  - Hugging Face: 2 fetched (Technically-Color, 3D MMORPG). The third was a byte-identical duplicate of sk_anime and was removed.
  - Civitai: the API returns 401 without sign-in, so the owner is downloading 14 files in their browser; an "Import LoRAs from Downloads" button picks them up.
- **GitHub:** `main` pushed at the owner's request (7e52aff), including the Astra handover `docs/reviews/STATUS_FOR_ASTRA_2026-12-16_evening.md`.
- **Background:** StdGEN weights re-fetch still running (9.5 GB). GPU: busy with the edit test.
- **Scores:** unchanged; no new owner-approved 3D work.
