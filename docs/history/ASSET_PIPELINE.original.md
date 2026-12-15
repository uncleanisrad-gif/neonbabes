# Asset pipeline: standards, benchmark and recommendation

_Last run: 2026-12-15, in a cloud Linux container (CPU only, no GPU)._

## The "PS2 quality" standard we test against

PS2 quality here is a visual target, not a polygon count. The numbers below are the
budgets the automatic validator (`tools/assets/validate_asset.py`) enforces. Minimums
catch under-detailed output; maximums catch bloated AI or scan meshes.

| | Characters | Props | Environment pieces |
|---|---|---|---|
| Triangles | 3,000–60,000 (target 8–30k) | 150–8,000 (target 300–3k) | 300–15,000 per module |
| Textures | ≤ 2048 px, painted face, hair and outfit detail in texture | ≤ 1024 px, a power of two | ≤ 1024 px, tiling, about 128–256 px per metre |
| Silhouette | Readable at 64 px tall: hair shape, outfit and gear visible | Recognizable in one glance from the play camera | Strong top and bottom edges, depth from ledges and signs |
| Materials | ≤ 24; toon shader + outline applied in engine | ≤ 8 | ≤ 12; emissive for neon and windows |
| Scale and pivot | Metres; height 1.3–2.2 m; origin at the feet | Metres; origin at the base centre | Metres; 4 m wide grid; origin at the base centre |
| Rig | Humanoid skeleton bound to the mesh (hips, spine, head, arms, legs, feet) | none | none |
| Style | Palette, toon shading and outlines from `shaders/` and `docs/DESIGN.md` | same | same |

Hard failures make the pipeline retry (up to 3 times), then fall back to a known-good
source. The engine check (`tests/asset_check.gd`) then loads each asset in Godot, builds
collision, checks the skeleton and animations, and renders a toon-shaded thumbnail.

## Measured results (request → engine-ready, nobody touching anything)

| Asset | Source | Generate | Validate | Godot import | Engine check | **Total** | Triangles | Verdict |
|---|---|---|---|---|---|---|---|---|
| Vending machine (prop) | Procedural script | 0.6 s | 0.6 s | 3.9 s | 1.9 s | **7.0 s** | 312 | ✅ Usable. On-style, plain textures |
| Facade module (environment) | Procedural script | 0.8 s | 0.8 s | 4.5 s | 1.1 s | **7.1 s** | 744 | ✅ Usable. On-style |
| Road barrier (environment) | Poly Haven (CC0) + auto-decimate | 2.1 s | 0.7 s | 4.6 s | 0.8 s | **8.2 s** | 60,928 → 7,600 | ⚠️ Usable, but photoreal: clashes with the toon look |
| Fire hydrant (prop) | Poly Haven (CC0) + auto-decimate | 2.9 s | 0.9 s | 7.3 s | 1.4 s | **12.5 s** | 86,316 → 2,844 | ❌ **Passed the automatic checks but is not usable**: decimation tore visible cracks, and the file holds two hydrants |
| Heroine base (character) | Licensed VRM model + scripted gear and cleanup | 1.6 s | 1.1 s | 7.6 s | 0.9 s | **11.2 s** | 45,246, 132 bones | ✅ Usable and rigged. Quality well above PS2, but it's a placeholder body |
| Character animations (separate step) | Procedural keyframes (idle, run, jump, fall, spin) | 2.6 s | — | (in the import above) | verified by render | **≈ 3 s** | — | ✅ Works on any humanoid rig; motion is basic |
| My scripted Mei (character) | Procedural script | 0.8 s × 3 | rejected | — | — | — | 6,256 | ❌ Correctly rejected: no skeleton. Also below the quality bar |

**Failure log:** the first run failed 2 of 6 assets because of pipeline bugs (Poly Haven blocks Python's default user agent; my gear attachment method broke on re-import). Both are fixed. On the final run, 5 of 6 passed the automatic checks, and visual review caught 1 false pass (the hydrant). **Lesson: the automatic checks catch scale, pivot, budget, UV and rig problems, but not damage like holes or torn surfaces.** Next improvement: compare the outline before and after decimation, and count open edges.

## Estimates (not measured: they need a paid account or your Mac)

| Approach | Expected time per asset | Expected cost | Notes |
|---|---|---|---|
| Meshy API (image → 3D, textured) | About 2 min generation (Meshy's docs) + about 10 s of our processing | 30 credits ≈ **$0.60** on the $20/month Pro plan (1,000 credits); rigging +5 credits | Has API, auto-rigging and animation endpoints. Commercial rights on paid plans. **Not benchmarked: needs your approval to pay, and the host added to this environment's network settings.** |
| Rodin (Hyper3D) via fal.ai | Not documented | About **$0.40** per generation (third-party host price) | Quality tiers and quad topology option; vendor claims of "production ready" are unverified |
| TRELLIS.2 (Microsoft, MIT license) / Hunyuan3D 2.1 on your M5 Max | Unknown: Mac versions are community ports | Free | Hunyuan3D's license excludes the EU, UK and South Korea. Untested until your Mac is connected |

## Recommendation

- **Environment and props:** procedural scripts first, because they're fast, on-style and pass reliably. Use AI generation (Meshy) for organic or irregular props scripts can't make (rubble, plants, clutter), always through the same validation and fallback. Library scans only as stopgaps, because their style doesn't match.
- **Characters:** licensed anime base models (VRM), customized by script, with scripted gear and animations. AI generators are not recommended for heroines: anime faces and hair from image-to-3D still need hand cleanup, and auto-rigging fails on unclear limbs (Meshy's own docs say so).
- **Animation:** scripted clips work now. For better motion, Meshy's animation API or retargeted motion-capture packs, all through Godot's humanoid retargeting.

Sources: [Meshy API pricing](https://docs.meshy.ai/api/pricing), [Meshy plans](https://meshy.ai/pricing), [Meshy rigging API](https://docs.meshy.ai/en/api/v2/rigging), [Meshy image-to-3D](https://docs.meshy.ai/en/api/v2/image-to-3d), [Rodin on fal.ai](https://fal.ai/models/fal-ai/hyper3d/rodin/v2.5/llms.txt), [TRELLIS.2 model card](https://huggingface.co/microsoft/TRELLIS.2-4B/blob/main/README.md), [Hunyuan3D 2.1 Mac port](https://raw.githubusercontent.com/VladimirTalyzin/hunyuan3d-2.1-mac/main/README.md), [Hunyuan3D 2.0 license](https://huggingface.co/tencent/Hunyuan3D-2/blob/main/LICENSE), [Poly Haven](https://polyhaven.com), [VRM license](https://vrm.dev/licenses/1.0/).

## How to re-run

```bash
BPY_PYTHON=/path/to/python-with-bpy GODOT=/path/to/godot \
  python3 tools/assets/run_pipeline.py tools/assets/requests.json /tmp/asset-report
```
