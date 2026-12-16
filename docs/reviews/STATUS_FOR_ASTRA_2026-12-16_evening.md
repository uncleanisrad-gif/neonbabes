# Status for Astra: 16 Dec 2026, evening

Written by Claude for the outside reviewer. It covers work since Astra's review and prototype handoff
(`docs/reviews/astra_2026-12-16/`). Details are in `reports/OVERNIGHT_2026-12-16.md` (local) and the commits up to this one.

## Scores (strict, owner-approval based; PS2 = 50, PS4 = 100)

| Area | Score | Change today | Why it hasn't moved |
|---|---|---|---|
| Concept art | 50 | = | 22 owner picks; default recipe now fixed (below) |
| Turnaround | 10 | = | H-018 set exists; turnaround consistency not approved |
| 3D shape | 25 | = | clay shape approved; no new owner-approved mesh |
| Proportions | 22 | = | calibration plateaued (below) |
| Texture | 20 | = | Hunyuan paint rejected; projection bake is still a technical pass only |
| Rig | 25 | = | joint correctives demo is a technical pass, not yet in Godot |
| Motion | 20 | = | HY-Motion clips generated, not retargeted or reviewed |
| In-game | 20 | = | — |

No score moved: none of today's work has been owner-approved in game yet.

## What was done

1. **Calibration against a known reference (Khaterine).** A loft builder plus projection bake was measured against
   fixed-camera renders. Best result: silhouette IoU 0.956 front / 0.906 side, ΔE 5.4 / 10.7. It plateaued at about
   v10. On Khaterine (v01–v03), the front matched well (IoU 0.97, ΔE 5.5); the 3/4 head smears (ΔE 17).
   Lessons are in `docs/CALIBRATION.md`. The reference model stays private.
2. **Private study of the owner's purchased packs.** Done with Blender scripts, autoexec off, outside the repo.
   Only technique-level findings come into the project:
   - angle-named joint correctives, with the same keys repeated on garments;
   - concentric face-loop topology;
   - FACS/ARKit expression channels with Action-constraint presets;
   - layered eyes (tear line plus highlight shell);
   - garments driven by Data Transfer weights, Mask modifiers and Corrective Smooth.

   Not useful for us: particle hair, realistic PBR materials, and 60–80-bone face rigs (too heavy for a platformer).
   No pack asset or derivative is in this repository or the game. Characters who are minors in canon were excluded
   from the study entirely.
3. **Joint-correctives demo on our own H-017.** Tool: `tools/characters/make_correctives.py`. It inverts the
   linear-blend-skinning result towards the dual-quaternion target and stores the difference as rest-space shape keys.
   - Elbow thickness at 110°: 0.947 → 0.996 (target 1.000); the collapse went from 5.3% to 0.4%.
   - Four morph targets were exported. The key overshoots by 1.6% when applied at half weight.
   - The knee metric is unreliable at sharp bends, so the images are the only knee evidence.
   - A Godot driver for these keys counts as a new system, so it waits for the owner's approval.
4. **Private template extractor** (`tools/characters/extract_template.py`). It keeps the main rig only, strips
   scripts, props and explicit shape keys, and renders a guarded head-only clay check. The templates themselves stay private.
5. **HY-Motion 1.0 runs on Apple GPU.** It needed an MPS patch (`tools/local_ai/patches/`) and a Git LFS fetch.
   Walk, run and idle clips were generated (79 s for 6 clips). Retargeting onto H-017 is the next motion step.
6. **Neon Studio** (`tools/studio/`, `docs/STUDIO.md`). The owner asked for a local app so the owner can make 2D images
   without going through Claude.
   - Create: Z-Image Turbo, Z-Image base or Qwen-Image, plus LoRAs, with category and style presets and img2img.
   - Edit: Qwen-Image-Edit 2511. Cut out: background removal.
   - Serial GPU lock, a persistent model worker (about 6 s load, then 12–19 s per 832×1248 image), and a JSON
     sidecar per image.
   - The app listens on 127.0.0.1 only.
   - By owner decision it is 2D only; 3D and motion stay with Claude and Blender.
7. **LoRA selection.** The owner starred 13 style LoRAs from 30 previews (retro and 90s anime, neo-noir, neon
   cyberpunk, Omar Dogan-like, Technically-Color, 3D MMORPG), plus four adult ones for private use.
   - The Hugging Face ones were fetched by script; the owner downloads the Civitai ones while signed in.
   - Weights are git-ignored. Source and SHA-256 are recorded in the LoRA folder's `MANIFEST.json`.

## Owner's current preferences (for any concept work)

- Recipe: Z-Image Turbo q8, 832×1248, 9 steps, sk_anime LoRA at 0.7, and a short 90s OVA style line.
- Preferred look: 80s–90s painted anime, film grain, night neon, strong silhouettes.
- Avoid: long stacked style prompts, which cross the legs, and sizes under 1 MP.
- Qwen-Image has never been picked for characters.

## Known problems and open items

- Proportions are the bottleneck. Calibration shows the loft-plus-bake route plateaus, so better shape needs a
  better foundation (a licensed rigged base adapted to H-018) rather than more loft tuning.
- **Your earlier SkinTokens finding still stands.** The stage reuses `st_raw.glb` without checking the return code,
  and the "0.5% torn reads clean" threshold is uncalibrated. This is not fixed yet; it is queued before any further
  SkinTokens use.
- Disk is 96% full (about 80 GB free).
- The StdGEN weights re-fetch is still running.

## Questions where Astra's view would help

1. Is a licensed rigged base adapted to H-018 the right next step for proportions, or is there a scripted
   shape-correction route we haven't tried?
2. Corrective shape keys in Godot 4.6: drive them in a GDScript per frame, or bake them into animation tracks at import?
3. Any objection to HY-Motion (SMPL-X) → VRoid-rig retargeting as the motion path, versus hand-keyed loops for the platformer?
