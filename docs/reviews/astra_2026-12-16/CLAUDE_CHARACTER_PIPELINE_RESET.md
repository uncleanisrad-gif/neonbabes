# Neon Heroines: reset the character pipeline

Research and recommendations, 16 December 2026. Handoff for Claude.

## Decision and scope

**CRITICAL — `docs/CHARACTER_PIPELINE.md`: stop treating a successfully exported character as a successful character design.** The latest comparison fails at identity and silhouette before we reach technical questions about rigging. Recommend retiring VRoid as the mandatory heroine foundation and making Blender the canonical editable source. Keep Godot for the first proof; an engine migration cannot repair the pictured model.

The owner has now specified **up to ¥2,000 for the first heroine, purchased assets plus Claude, and no commissioned modelling**. Third-party templates are explicitly authorized. These constraints supersede earlier free-only planning and suggestions to hire an artist. They do not constitute an instruction to purchase a particular product. This document makes no purchases and changes no game code.

**The most credible route is a licensed, editable, already attractive anime character plus compatible parts, adapted through bounded Blender scripts.** Buying only a generic anatomical base shifts too much difficult design work back onto Claude. Prefer a near-finished character with the right face, body language and hair construction, even if its initial clothing differs.

I found no evidence that justifies promising an unattended, original, reference-faithful, animation-ready PS4/PS5-standard heroine from arbitrary images, under ten minutes, within this budget. The proposal below is a controlled production experiment, not that promise. “Original character” can mean a new design made from licensed foundations; it need not mean constructing every vertex from zero.

This supplements [the independent review](ASTRA_REVIEW.md) and [the engine/prototype handoff](CLAUDE_ENGINE_AND_VISUAL_PROTOTYPE.md). Those contain the earlier code review, Hirokazu Yokohara research and console-era presentation lessons. This update uses the new image and current tool documentation; it is not a fresh audit of the latest repository commit. Neither the Mac pipeline nor the suggested scripts were executed here.

## What the supplied image actually shows

**CRITICAL — latest character comparison / proposed `specs/heroine_01.yaml`: the asset has lost the design's defining forms.**

| Feature | Reference | Current model | Required intervention |
|---|---|---|---|
| Hair | Swept, raised crown, distinct chunky masses | Long, straight, comparatively flat | Replace or substantially rebuild the hairstyle; recolouring cannot solve it |
| Face | Stronger, expressive OVA face | Small, pale, poorly readable face at this scale | Inspect closeups; select a better head foundation and test face shading |
| Jacket | Tall collar, shoulder/sleeve volume, visible structure | Thin sleeves and a flattened upper-body silhouette | Separate garment geometry with collar, cuffs, thickness and controlled volume |
| Shorts/belt | Substantial forms and clear construction | Broad flat colour regions | Improve garment shape, waistband, openings and accessory placement |
| Boots | Chunky toe and substantial sole | Narrower, more delicate silhouette | Buy or build a closer boot component |
| Finish | Designed lines and shadow shapes | Flat, washed-out presentation | Look development after silhouette correction |

The screenshot does not establish topology, skinning quality, polygon count or performance. The reference pose and T-pose are different; do not claim exact proportion errors from a naive pixel overlay. Use matched camera and pose for comparison, and separate orthographic inspection from the intended gameplay view.

**IMPORTANT — `specs/heroine_01.yaml`: define “PS4/PS5 quality” as observable acceptance criteria.** Console generation is not an asset specification. For this project, require a recognizable face and hairstyle, coherent OVA proportions, deliberate shadows and outlines, convincing garment volume, usable facial expressions, clean movement, and good presentation in the actual game. More polygons, 4K textures and a PBR label are not substitutes.

## What high-end anime games teach us

**IMPORTANT — proposed `art/materials/` and `art/rigs/`: stylized fidelity is authored across modelling, shading and animation.** Arc System Works describes deliberately controlling shading on individual body parts and carefully crafting limited animation and facial expressions. This is evidence for coordinated artistic control, not an off-the-shelf “anime shader” solving the whole problem. [Developer interview: Guilty Gear Strive](https://www.unrealengine.com/developer-interviews/how-guilty-gear--strive--hits-an-ultra-combo-with-groundbreaking-visuals-and-gameplay).

The earlier Xrd production presentation documents edited normals, vertex-driven shadow control and outline techniques. Apply those principles to a restrained 90s OVA treatment rather than copying a different game's visual identity. Use clean shape transitions, intentional shadow colours, controlled facial shading and stable outlines. [Arc System Works GDC presentation](https://media.gdcvault.com/gdc2015/presentations/Motomura_Junya_GuiltyGearXrd.pdf).

My recommendation is to spend effort on the forms that read in silhouette: head, hair, collar, sleeves, shorts and boots. Tiny surface detail comes later. Use composition, staging, lighting, animation and sound to build scene richness, but do not use post-processing to conceal a failed hero model. A carefully framed 2.5D prototype remains a reasonable fallback, subject to the owner's gameplay decision.

## Which production route is defensible?

**CRITICAL — `docs/CHARACTER_PIPELINE.md`: choose one primary route and constrain experiments.**

| Route | Assessment under these constraints | Decision |
|---|---|---|
| VRoid presets and clothing textures | Can be useful for prototypes; the current result is far from the target | Remove as mandatory foundation; retain only as a control or if a specific asset genuinely fits |
| Claude builds a hero from primitive meshes | Scriptability is high; artistic difficulty remains extremely high | Do not make this the default |
| Whole-character image-to-3D, then automatic rigging | Fast proposals, uncertain identity, topology and deformation | Research branch only |
| Generic body plus unrelated clothing packs | Better anatomy, but substantial fitting and head/hair work | Use only when compatibility and style are demonstrated |
| Close-matching, editable rigged character plus compatible parts | Preserves the most hard-won work | Preferred first experiment |
| Commissioned specialist adaptation | Excluded by the owner | Do not recommend or procure |

Blender is an authoring environment, not an autonomous artist. Switching tools succeeds only if the new pipeline preserves a better starting asset and makes changes it can actually verify.

## AI generation: useful capabilities, missing guarantees

**IMPORTANT — generator adapters: distinguish vendor capability from proven project results.** The following are plausible tools to evaluate, not a performance ranking or an approved shopping list.

| Tool | Verified capability / limitation | Recommended role |
|---|---|---|
| TRELLIS.2 | Official setup targets Linux, NVIDIA GPUs with at least 24 GB and CUDA. Published generation timings use an H100 | Geometry proposals and selected static parts; do not transfer H100 timings to a Mac |
| Hunyuan3D 2.1 | Shape and PBR texture generation. README claims macOS support, while installation instructions use CUDA packages and compiled components | Existing working Mac integration can be tested; platform claims do not prove full end-to-end performance on this Mac |
| Meshy | Scriptable image-to-3D and associated processing APIs | Bounded comparison candidate; inspect face, hands, separated parts and motion |
| Tripo | Scriptable generation, including downstream rigging/retargeting capabilities | Alternative comparison candidate, not another permanent dependency by default |
| Rodin Gen-2.5 | API accepts up to five images, provides raw/quad mesh options and several material modes | Compare form fidelity; quad output alone does not demonstrate joint-aware topology |

Sources: [TRELLIS.2 repository](https://github.com/microsoft/TRELLIS.2), [Hunyuan3D 2.1 repository](https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1), [Meshy image-to-3D API](https://docs.meshy.ai/en/api/v2/image-to-3d), [Tripo API](https://developers.tripo3d.ai/en/docs/quick-start), [Rodin Gen-2.5 API](https://docs.hyper3d.ai/en/api-specification/rodin-gen2-5).

Local open-weight versions and hosted services are separate products; do not assume an older local integration represents a vendor's current hosted quality. Equally, a hosted demo does not establish a reproducible local Mac workflow. Large unified memory does not make CUDA-only dependencies compatible with Metal.

Meshy's own experimental agent-rigging report describes human skeleton confirmation and final polishing. Its examples do not establish unattended production of this project's anime heroine. This is particularly useful evidence against conflating an agent's ability to issue modelling commands with reliable artistic completion. [MeshyRig research report](https://www.meshy.ai/blog/meshyrig-agent-driven-rigging).

If an online comparison is subsequently selected, test at most two services on the same approved inputs and camera views. Record model version, cost, elapsed time, clean-up operations and actual engine results. A free trial or separately agreed credit allocation can fund that test; it should not silently consume the asset budget. Avoid “shaded” textures with baked lighting when they conflict with the intended dynamic toon lighting.

Use image generation for concept exploration, palette variants, and provisional reference sheets. Generated front/side/back views can contradict one another: inspect and reconcile them before treating them as modelling specifications. Keep the already working local image setup unless a specific demonstrated deficiency requires replacement.

## A ¥2,000 purchase strategy

**IMPORTANT — proposed `procurement/heroine_01.md`: spend on finished design work, not a toolbox collection.** These are spending caps, not vendor quotes or claims about market prices.

| Allocation | Cap | Purchase condition |
|---|---:|---|
| Editable, rigged character foundation | ¥900 | Face/profile/proportions already close; commercial game use and source deliverables verified |
| Hair, jacket/shorts, boots or compatible outfit components | ¥600 | Required shapes and actual fit are demonstrated; prefer the same body ecosystem |
| Suitable animation pack | ¥200 | Missing useful motions, compatible skeleton or demonstrated retargeting |
| Reserve for a necessary tool or replacement component | ¥300 | A concrete bottleneck has been reproduced; otherwise leave unspent |
| **Total maximum** | **¥2,000** | Reallocate within the cap when a better complete package exists |

Do not spend the whole amount at once. A complete near-matching character can be worth more than several cheap generic packs. Conversely, a more expensive asset with the wrong face is still the wrong purchase.

### Taobao procurement brief

**IMPORTANT — `procurement/heroine_01.md`: Taobao is a marketplace, not proof of authorship or game readiness.** I have not verified a specific Taobao listing suitable for this heroine, so there is no defensible purchase-ready basket yet. Prefer an identifiable original creator and inspect the exact package before buying. Useful search terms include:

- `日式赛璐璐 女性角色 Blender 源文件 商用`
- `动漫游戏角色 绑定 表情 blend FBX 商用授权`
- `动漫角色 短发 发束 模型 Blender`
- `角色服装 短夹克 短裤 战斗靴 绑定`

Ask sellers:

> 我用于原创商业游戏，需要可编辑的 Blender 源文件。请确认：是否为原创或有合法转售授权；是否允许修改并打包进商业游戏；交付是否包含 .blend、贴图、完整骨骼、蒙皮和表情形态键；衣服、头发、身体是否独立对象；支持哪个 Blender 版本；是否依赖付费插件；能否提供正面、侧面、背面、线框，以及抬臂、屈肘、下蹲、眨眼的演示？如果是服装，请说明适配的具体身体和骨架。请提供完整授权条款。

Reject collections of ripped commercial-game characters, image-only “models,” merged decorative statues, incompatible outfits without a fitting plan, and licences limited to avatar use where commercial-game embedding is not established. “Commercial use” in a listing can refer to renders or streaming rather than distributing an asset inside a game; check the actual terms.

Because the project repository is public, keep purchased source assets and restricted derivatives outside it unless their licence expressly permits public redistribution. Store source URLs, licence records and hashes in a manifest; do not automatically commit the purchased `.blend` or textures.

Shortlist a maximum of five candidates. Rank them first by face/profile and silhouette, then editable components, deformation evidence, licensing, export compatibility and price. Reject a candidate requiring wholesale facial redesign even if its technical feature list is impressive.

## Tools worth using—and tools to defer

**IMPORTANT — environment manifest: use a small, pinned toolchain.**

| Tool | Recommendation |
|---|---|
| Blender | Core authoring, Python automation, saved checkpoints, renders and export. Pin a version compatible with the purchased asset and add-ons |
| Godot | Validate the heroine in the actual target renderer, camera and gameplay conditions |
| Existing rig / Rigify | Preserve a working rig whenever practical; bake the export skeleton's motion rather than expecting engine support for Blender control constraints |
| Auto-Rig Pro | Conditional purchase if rigging/export is a demonstrated bottleneck; not a cure for a bad face, bad mesh or badly fitted clothing |
| Quad Remesher | Optional for selected mesh cleanup; avoid remeshing an already good face/body and destroying useful topology |
| RetopoFlow | Artist-oriented retopology tools; not a drop-in autonomous solution for the current no-manual-modelling constraint |
| Marvelous Designer | Defer. Finished garment assets are a better first purchase here; simulation adds pattern, fitting, topology and export work |
| Substance Painter | Defer until actual texture authoring demands exceed the existing tools |
| Character Creator | Poor fit for this Mac-only plan; current official requirements are Windows-based |

Auto-Rig Pro documents Godot/glTF export and shape-key support, but extra bones and the difference between Blender deformation and engine skinning still need attention. Preserve hair/clothing bones intentionally and test the exported result. [Auto-Rig Pro export documentation](https://www.lucky3d.fr/auto-rig-pro/doc/ge_export_doc.html).

Marvelous Designer supports current Apple Silicon Macs, but its GPU acceleration requirements differ from basic application support. Its Python API also does not, by itself, establish a fully headless production workflow. Buying it would not remove the need to design this jacket's shape. [System requirements](https://www.marvelousdesigner.com/en-au/manuals/articles/47358219834649), [Python API](https://developer.marvelousdesigner.com/python.html).

Other documentation: [RetopoFlow](https://docs.retopoflow.com/v3/), [Quad Remesher](https://exoside.com/quadremesher/quadremesher-doc/), [Painter Python API](https://experienceleague.adobe.com/en/docs/substance-3d-dev/painter-python/api/api-overview), [Character Creator requirements](https://www.reallusion.com/character-creator/download.html).

## Replacement workflow for Claude

**CRITICAL — proposed `tools/characters/`: automate constrained operations and require visual evidence.** No screenshot/OCR-driven UI control is needed. Use Blender's Python interfaces and scripted engine tests. Rendering images for visual assessment is essential and is different from driving the application's buttons through screenshots.

1. **Write a design contract.** Record the approved reference, adult proportions, crown silhouette, bang direction, face/profile, collar, sleeve volume, shorts and boot shape. State which features cannot change. Choose gameplay and portrait cameras before optimizing tiny details.
2. **Import the purchased foundation unchanged.** Save source hashes, dependency versions and a baseline. Render front/side/back and diagnostic motion. Export it to Godot immediately. This separates source defects from later adaptation defects.
3. **Solve head and hair first.** Use existing facial morphs, bounded proportional edits and compatible hair parts. Preserve eye/mouth structure and expression shapes. If the face requires wholesale resculpting, replace the candidate rather than pretending parameter tweaks will suffice.
4. **Adapt clothing as separate parts.** Prefer garments made for the same body. Use controlled cage/deformation methods for fit, then transfer and inspect weights. Keep jacket, collar, hair and rigid accessories distinguishable; never apply “keep largest mesh” to the character. Do not flatten garment volume into texture paint.
5. **Build the OVA look in Godot early.** Establish base colours, controlled shadows, outline width and face lighting on the actual exported character. Blender preview shaders are not the delivered engine material. Test neutral, warm and cool lighting; avoid losing the face in either flat white or excessive shadow.
6. **Preserve and test the rig.** Keep useful weights, corrective shapes and facial keys. Avoid casually changing rest pose or applying nonlinear shape edits to the basis while leaving expressions inconsistent. Check blink, mouth shapes, arm raise, elbow bend, crouch, walk and turn. Inspect sleeve/shoulder, shorts/hip and boot/ankle regions.
7. **Export a reproducible GLB and validate the round trip.** Check morph names, skeleton/rest transforms, material slots, normals, alpha, scale and animations. Bake control-rig animation where necessary. Compare engine renders with the Blender diagnostics.
8. **Optimize only the accepted asset.** Profile at the intended camera and on the target Mac. Then tune material count, texture size, transparency and LOD. Do not decimate the face to an arbitrary triangle target before establishing quality.

Godot recommends glTF for this workflow. Blender's glTF material export supports defined material representations, not arbitrary shader graphs, so engine look development must be a first-class task. [Godot 4.6 format guidance](https://docs.godotengine.org/en/4.6/tutorials/assets_pipeline/importing_3d_scenes/available_formats.html), [Blender glTF documentation](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html), [Godot spatial shaders](https://docs.godotengine.org/en/4.6/tutorials/shaders/shader_reference/spatial_shader.html).

**IMPORTANT — proposed `reports/heroine_01/`: separate technical validity from artistic approval.** A report should state independently whether the file imports, the rig deforms, the reference is matched and the owner has accepted the visual result. Do not manufacture a single “quality score” that turns a successful export into a passed heroine.

Suggested local structure—not files already implemented:

```text
neonbabes/
  specs/heroine_01.yaml
  procurement/heroine_01.md
  manifests/heroine_01.sources.json
  tools/characters/
    inspect_source.py
    adapt_character.py
    render_checks.py
    export_character.py
  game/art/characters/heroine_01/   # Only files permitted by licence
  reports/heroine_01/
    baseline/
    head_hair/
    deformation/
    engine/

private-art/                       # Outside the public Git checkout
  heroine_01/source/
  heroine_01/checkpoints/
  heroine_01/licenses/
```

Every modification should start from a named checkpoint and record parameters, changed objects and output paths. Set a bounded retry limit—initially two revisions per failed feature—then report whether the asset choice or method must change. This is an experiment-management rule, not a claim that two attempts are sufficient.

The first heroine establishes the template and will take longer than a routine variant. Keep the earlier ten-minute target only as a future benchmark for generating variants from a validated foundation; measure it on the actual Mac before promising it.

## Suggested documentation change

**IMPORTANT — `docs/CHARACTER_PIPELINE.md`: replace the production decision explicitly.** This is a proposed insertion, not an applied diff or a claim about the current file's exact contents:

```diff
@@ New production decision section
+## Heroine production decision — 2026-12-16
+Budget ceiling for the first heroine: CNY 2,000.
+Use purchased, licensed, editable assets plus Claude; no commissioned modelling.
+Use Blender as the canonical editable source and validate in Godot early.
+VRoid is optional, not a mandatory heroine foundation.
+Select for face, hair and silhouette fidelity before technical feature count.
+Whole-character AI generation remains experimental until it passes the same
+identity, deformation and engine checks as a purchased foundation.
+Keep import validity, deformation validity and visual acceptance separate.
+Keep restricted source assets outside the public repository.
+Do not promise unattended ten-minute creation of the first production heroine.
```

## Paste this into Claude

> Read this pipeline reset alongside the existing review. Our first-heroine budget is at most ¥2,000. Use purchased assets plus your scripted work; do not propose commissioned modelling. Preserve the approved OVA design. Do not automatically continue with VRoid or replace it with another generic anime model.
>
> First inspect what has changed in the repository since the earlier review. Report the exact current revision and separate old findings from new evidence. Then prepare a shortlist of at most five licensed editable foundations, with source links, current prices, face/profile views, component structure, rig/expression evidence, Blender dependencies and game-distribution terms. Do not purchase anything during this research step.
>
> Prefer a near-matching character over an anatomical base requiring wholesale redesign. Prepare scripted Blender import, baseline renders and Godot export checks around the chosen asset. Keep purchased sources outside the public repository. Solve the head and hair before finishing clothes or animation. Use renders for visual assessment and APIs/scripts for tool control; do not use screenshot/OCR UI automation.
>
> Preserve good topology, weights and expressions. Keep clothing and accessories separate. After each bounded change, save a checkpoint and show the relevant evidence. A successful export is not visual acceptance. If you cannot reach the design with the selected foundation and bounded edits, report that limitation and propose a better foundation or an explicit scope tradeoff. Do not hide the mismatch with shaders, distant cameras or a positive quality score.

## Next three steps and definitions of done

1. **Select a defensible foundation before buying.** Done means a maximum-five shortlist with verifiable deliverables, licence terms, current price, face/profile evidence and explicit adaptation risks; a recommended basket within ¥2,000; and no unsupported claim that a generic base is close enough. If none fits, say so and keep the budget unspent.
2. **Prove the head and hair with the selected source asset.** Done means reproducible front, profile and three-quarter renders plus a Godot view, a readable face and the intended hair silhouette, with blink/mouth tests preserved. Mark visual acceptance pending until the owner accepts this first benchmark; do not proceed on an automated self-score alone.
3. **Deliver one playable heroine.** Done means the accepted body/outfit, exported rig and expressions, representative motion checks and a controllable Godot test scene, plus measured target-Mac performance and a repeatable build from the licensed source. Only then expand to more heroines, procedural variants or larger environments.
