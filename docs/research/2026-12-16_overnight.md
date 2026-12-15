# Overnight research, 2026-12-16: asset workflow, engine, downloads

Requested by the owner before leaving overnight (2026-12-15 late). Goal: PS2-quality characters as a
minimum, closer to PS4-era where possible, all generated locally (no purchased assets, no hosted
services). Evidence from this repository's own runs comes first; web findings are labelled as such
and still need hands-on verification on this Mac.

## 1. What tonight's runs showed (measured here)

| Step | Result |
|---|---|
| Hunyuan3D-2mini-turbo shape, fp16 on MPS | **Broken**: noise field, mesh fills its whole 2 m box (penguin demo too). |
| Same model, fp32 on MPS | Works: real body, ~270 s per shape at octree 256 / 30 steps. Patch: `tools/local_ai/patches/hunyuan3d-mlx-27b277e-shape-fp32-mps.patch`. |
| Hunyuan paint (2.0-turbo, MLX UNet) | Runs (195–826 s) but **owner rejected the textures**: speckle holes, colour cast, blank back. |
| Our auto-rig on the AI mesh | Fails: long hair next to the arms reads as "arms merged with body". |
| Proportions vs concept (new `score_shape.py`) | Silhouette IoU ≈ 0.75; head 0.80–0.85×, shoulders 1.23×, hips 1.31× the concept's width. Owner: "proportions a bit off". |
| `fit_silhouette.py` (per-height rescale) | Head 0.98×, shoulders 1.02×, waist 1.02×; hips still 1.16× (hands at hip height). |
| `flat_texture.py` (front projection → palette) | Front reads well; back and hair need more views (see turnarounds). |

## 2. Asset workflow: best practice and ideas (all local)

**The core lesson:** one dynamic concept image straight into image-to-3D gives a statue with guessed
backs, not a game character. Pipelines that reach game quality split the problem:

1. **Character sheet first.** Front / side / back in an A-pose, neutral face, flat colours, plain
   background. Local route: Qwen-Image-Edit-2511 (downloading) turns the approved concept into
   these views while keeping the design. An anime-specific Edit LoRA exists (not fetched yet).
2. **Multi-view shape.** Hunyuan3D-2mv (turbo and full, downloading) takes front/left/back views:
   fixes the guessed back and hair. Also worth testing: Hunyuan3D-2.0 full and 2.1 (downloading),
   and TRELLIS.2, which reportedly has Mac/MLX ports (web, unverified; AssetFurnace wraps it).
3. **Proportion fit** (built tonight): measure against the concept, rescale per height band.
4. **Budget and topology.** PS2 hero ≈ 3–6k triangles, PS4 ≈ 30–60k. Decimation is fine for a
   statue; animation wants cleaner loops at joints. **AutoRemesher** (open source, Blender bridge,
   released 2026; licence reported as moving GPL→MIT) is the candidate for automatic quad retopology.
5. **Separate parts.** Hair, skirt and accessories as their own meshes (two-sided, secondary motion).
   Today's image-to-3D fuses everything; a segmentation pass (by palette region, now available from
   `flat_texture.py`) can split them.
6. **Cel texturing, not painted lighting** (owner decision): flat colour regions + the toon shader.
   Faces: project the concept face; long term, the standard anime-game approach (below).
7. **Rig and motion.** Learned auto-rig (SkinTokens / UniRig, both MIT, downloading; officially
   CUDA-only, need an MPS port). Text-to-motion: HY-Motion-1.0 (officially supports macOS;
   SMPL-H skeleton output, retarget in Blender). Our procedural keyframes stay as fallback.
8. **Automatic review every run**: clay + flat turntables, silhouette score, blob check
   (`validate_asset.py` now rejects box-like "characters"), one comparison sheet per batch.

**Anime-game shading (web, community reconstructions of Genshin-style shaders):** plain N·L looks
bad on faces; studios use an **SDF face-shadow map** (a texture in face UV space that stores where
the shadow edge falls for each light angle, driven by the head bone's direction), **smoothed outline
normals** baked into vertex colours so inverted-hull outlines don't break at hard edges, a hair
shadow cast onto the face, rim light, and a slightly soft (≈0.1) terminator. All are doable in
Godot shaders; the face needs clean, symmetric UVs, which argues for a **template head** (scripted,
clean topology and UVs) joined to the generated body for PS4-era faces.

**Environments:** keep the procedural street kit; add AI-generated tileable textures and decals,
and painted backdrop planes for distance (the PS2-era trick). Environment round 1 paintings are a
good source for those.

## 3. Engine: stay with Godot (recommendation)

- **Fits the scripts-only rule better than any alternative**: text scenes, headless import and
  tests, command-line movie capture (used tonight for the street reel), GDScript/shaders as plain
  files, Metal on Apple Silicon, small install, no licence fees.
- **Visual ceiling is sufficient for the target**: the 03/07 look is toon shading, outlines, glow,
  fog and post-processing, not photoreal GI. Godot 4.7 (released June 2026, web) adds HDR output on
  macOS and an AreaLight3D node; an upgrade from the pinned 4.6 stays a separate decision.
- **Unreal 5**: higher ceiling (Lumen, Nanite) and a strong anime-shader community, but editor-
  centric, huge installs, C++/Blueprints; poor fit for "everything through scripts".
- **Unity**: good anime-shader ecosystem (e.g. URP Genshin-style shaders), but editor-centric and
  licence strings attached.

## 4. Downloads (owner OK 2026-12-16: no size cap; licences recorded, not gating)

| Item | Size | Source | Licence (recorded) | Status |
|---|---|---|---|---|
| Qwen-Image-2512 | 57.7 GB | ModelScope | Apache-2.0 | downloading |
| Qwen-Image-Edit-2511 | 57.7 GB (16.8 hard-linked) | ModelScope | Apache-2.0 | queued |
| Hunyuan3D-2mv turbo + full | 9.9 GB | ModelScope | Tencent Hunyuan Community | queued |
| Hunyuan3D-2.0 full shape | 4.9 GB | ModelScope | Tencent Hunyuan Community | queued |
| Hunyuan3D-2.1 shape + VAE | 8.0 GB | ModelScope | Tencent Hunyuan Community | queued |
| HY-Motion-1.0 (+Lite) | 6.1 GB | ModelScope | Tencent Hunyuan Community | queued |
| Qwen3-8B (HY-Motion text encoder) | 16.4 GB | ModelScope | Apache-2.0 | queued |
| CLIP ViT-L/14 | 1.7 GB | ModelScope | MIT | queued |
| SkinTokens | 1.6 GB | Hugging Face | MIT | downloading |
| UniRig skeleton + skin | 5.8 GB | Hugging Face | MIT | queued |
| 4 anime/cel LoRAs (Z-Image ×2, Qwen-Image ×2) | ~1.9 GB | Hugging Face | per model card | downloading |

Considered, not fetched tonight: full anime fine-tunes of Z-Image (12–24 GB each; Hugging Face only,
≈1 MB/s over the VPN); Hunyuan3D-2.1 PBR paint (wrong fit for cel shading); FLUX.2-klein (non-
commercial, and we already have two strong image models).

## Sources (web)

- Godot 4.7 release: https://godotengine.org/releases/4.7/ ; https://phoronix.com/news/godot-4.7-released ; https://www.cgchannel.com/?p=176830
- Anime face shading: https://github.com/NoiRC256/URPSimpleGenshinShaders ; https://erichu33.github.io/ASPDocs/en/articles/face-shadow-map-creation-and-baking-workflow.html ; https://tianc377.github.io/posts/StylizedCharacterRendering
- AutoRemesher: https://www.cgchannel.com/2026/07/get-free-retopology-tool-autoremesher-and-its-blender-bridge/ ; https://digitalproduction.com/2026/07/28/autoremesher-final-goes-mit.md
- AssetFurnace (TRELLIS.2 / Hunyuan MLX wrapper): https://ai-tldr.dev/tools/assetfurnace/
- UniRig: https://github.com/VAST-AI-Research/UniRig ; https://huggingface.co/VAST-AI/UniRig ; SkinTokens: https://huggingface.co/VAST-AI/SkinTokens
- HY-Motion 1.0: https://arxiv.org/abs/2512.23464 ; ModelScope Tencent-Hunyuan/HY-Motion-1.0
- LoRAs: https://huggingface.co/Haruka041/z-image-anime-lora ; https://huggingface.co/AIxFuneStudio/Bold_Cel_Shaded_Anime_Comic_Effect_Z-Image_Turbo ; https://huggingface.co/alfredplpl/qwen-image-modern-anime-lora ; https://huggingface.co/prithivMLmods/Qwen-Image-Anime-LoRA
