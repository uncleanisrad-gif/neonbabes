# Neon Heroines: engine and visual-prototype handoff for Claude

Date: 16 December 2026.

This document captures brainstorming requested by the owner after the independent asset-pipeline review. Read it alongside `ASTRA_REVIEW.md` in this folder. It proposes a faster route to an attractive playable prototype; it does not report implementation or Mac benchmarks.

## Decision status

- **Already authorized by the owner:** use third-party character/asset templates, base meshes, topology and rigs to substantially shorten trial and error. This supersedes the earlier no-template restriction. Do not ask again whether templates are permitted. Preserve source/license/attribution records and existing cost constraints; purchases are not newly authorized.
- **Recommended, not a newly approved redesign:** keep Godot and test a fixed-camera hybrid visual presentation before expanding full-3D production.
- **Not yet decided:** changing the game to a pure 2D side-scroller, replacing the playable heroines with sprites, permanently restricting the camera, or migrating engines.
- Creating this handoff does not authorize a production migration. Preserve the existing playable project and treat visual comparisons as isolated experiments when prototype work is commissioned.

## Main recommendation

Keep Godot for the prototype. Use a licensed, rigged 3D character template adapted to an approved heroine, presented in a fixed or tightly constrained camera view against illustrated scenery and simple 3D traversal geometry.

The current bottleneck is consistent asset quality in motion: anatomy, silhouette, materials, skinning and animation. Engine migration would leave most of that work intact. No demonstrated engine limitation currently justifies moving the project.

Define visual fidelity through recognizable character design, clean shapes, coherent lighting, appealing motion and composed scenes. Do not use polygon count or a console-generation label as the acceptance criterion.

## Engine assessment

| Engine | Relevant strengths | Recommendation |
|---|---|---|
| Godot | Existing project investment; native 2D and 3D; hybrid scenes; scriptable production workflows. | Stay for the prototype. Godot explicitly documents fixed-camera scenes combining sprites and 3D backgrounds. |
| Unity | Viable sprite-production alternative; URP has dedicated 2D lighting. | Reconsider only if a specific proven tool/package removes substantial production work and justifies migration. |
| Unreal | Sophisticated environment rendering, including Lumen on supported Mac configurations. | More relevant to a predominantly 3D cinematic environment. It does not solve malformed meshes, bad skinning or inconsistent character textures. |

Sources: [Godot hybrid scenes](https://docs.godotengine.org/en/stable/tutorials/3d/introduction_to_3d.html), [Unity 2D lighting](https://docs.unity.com/en-us/engine/6000.6/manual/unity2d/2d-urp/2d-index/lights-2d-intro), [Unreal macOS requirements](https://dev.epicgames.com/documentation/en-us/unreal-engine/macos-development-requirements-for-unreal-engine).

Revisit the engine only after a small reproducible scene exposes a specific blocker: an essential rendering feature, performance target or production integration that cannot reasonably be achieved in the existing engine. Check documentation against the project's pinned engine version before implementation; linked stable/latest documentation may evolve.

## Visual-style options

“2.5D” is ambiguous. State explicitly whether it means 2D gameplay, sprites in a 3D world, a constrained camera, or layered illustrated scenery.

| Approach | Fit for the OVA aesthetic | Remaining difficulty | Gameplay impact |
|---|---|---|---|
| Pure 2D characters and painted backgrounds | Excellent match to attractive concept illustrations. | Consistent animation, pose coverage and readable interactions. | Side-view or top-down gameplay changes the original 3D corridor design. |
| 2D characters in simple 3D environments | Illustrated characters with depth and parallax. | Directional sprites, occlusion, contact shadows and lighting consistency. | Best with restricted views and movement directions. |
| Template-based 3D characters against layered painted scenery | Strong compromise; reusable rigging and animation with appealing backgrounds. | Template adaptation and face/hair shading. | Preserves more existing gameplay. Preferred initial route. |
| Offline-rendered 3D characters exported as sprite sheets | Consistent anatomy and controlled rendering across animation frames. | Still requires a good source model; every additional view expands production. | Best with fixed views. Useful comparison candidate. |
| Fully 3D with unrestricted camera | Maximum camera and movement freedom. | Assets must survive many angles, distances and lighting conditions. | Closest to the broad original ambition; hardest first visual prototype. |

Do not assume that a good generated standing illustration implies a working sprite-animation pipeline. Independently generated frames can change the face, proportions and clothing. Cutout animation reduces some inconsistency but can look like a paper puppet without strong poses and careful deformation. Compare animation during play rather than selecting a direction from still images.

## Proposed visual treatment

Build a rainy neon shopping street viewed side-on or from a shallow three-quarter angle, depending on the gameplay requirement selected for the experiment.

- Painted skyline and distant building layers.
- Illustrated shopfront surfaces on simple geometry.
- Actual 3D platforms, stairs, barriers and nearby interactive objects.
- Foreground railings, signs and awnings that frame the view without hiding landing zones.
- Animated signage, rain, steam and occasional background movement.
- A restrained palette, readable heroine silhouette and location-specific sound.

A distant painted layer only works within its intended camera range. Check parallax and disocclusion before approving a camera movement. Keep traversal surfaces and collisions coherent with their visible representation.

Spend effort on the heroine's face, silhouette and movement before texture resolution or background prop count. Fog, bloom and CRT effects must not conceal failures. Inspect the character both in neutral light and in the composed game scene.

## Proposed prototype: one playable OVA street scene

Target 30–60 seconds of playable content, not a production schedule estimate:

- One heroine adapted from a suitable licensed template.
- One fixed or tightly constrained camera.
- One short traversal route.
- Idle, run, jump and landing animations.
- One signature move.
- One environmental interaction.
- Finished lighting, sound and a small set of effects.

Keep movement and collision separate from the visual representation. Reuse the same controller, level, timing and interaction logic for the visual comparison where feasible. Avoid building two independent gameplay prototypes.

### Controlled comparison

1. **Candidate A: real-time 3D template character.** Preserve the source topology and rig where useful; adapt the approved design and tune face/hair shading.
2. **Candidate B: offline-rendered sprites from the same character.** Use the same animation, intended viewing direction and scale. Test whether controlled offline rendering improves the final presentation enough to justify view restrictions and sprite-management work.

Godot's `AnimatedSprite3D` supports animated 2D textures in a 3D world. It is a potential representation for Candidate B, not proof that sprites will look better. [Official documentation](https://docs.godotengine.org/en/stable/classes/class_animatedsprite3d.html).

This comparison intentionally does not eliminate source-character work. It isolates the presentation choice. A separate pure-2D animation experiment would answer a different question and should only be added if the owner is interested in the corresponding gameplay change.

### Evidence to record

- Source/template provenance and license; model and animation versions.
- Total preparation, adaptation, repair and export time—not just inference time.
- Matching neutral inspection views and gameplay captures.
- Target-machine frame time and memory measurements under the same test conditions.
- Sprite dimensions, frame count, direction count and texture-memory cost where applicable.
- Visible foot sliding, clipping, silhouette failures, shading inconsistencies and sprite-view artifacts.
- What gameplay or camera freedom each candidate requires giving up.

### Acceptance criteria

The prototype passes when it looks intentionally composed while moving, preserves the approved heroine's identity, has readable traversal and interactions, and contains no sustained obvious rigging or presentation defects in the agreed clips.

Do not declare victory from a hero screenshot, successful export or a numerical score without visual evidence. Define the target resolution and performance budget before comparing candidates; none has been established by this brainstorming document.

## Next three steps if prototype work is commissioned

1. **Freeze the comparison contract and preserve the current project.** Choose one approved heroine, a suitable licensed template, the camera range and a short representative route. Record the existing game version and experimental output locations. **Done:** both candidates can be evaluated against the same design, gameplay and viewing conditions without replacing production assets.
2. **Build the template character and the two presentation candidates.** Reuse source geometry, rig and animation; produce a real-time 3D version and a fixed-view sprite version. **Done:** both complete the same idle/run/jump/landing sequence and signature move with recorded defects, production time and runtime measurements.
3. **Compose the street and select a direction from gameplay evidence.** Add layered scenery, lighting, sound and restrained effects. **Done:** matching playable captures demonstrate the visual and production tradeoffs, and the owner can choose whether to retain 3D, adopt sprites, or explore a more substantial 2D redesign. Expand only after this choice.

The recommended starting point remains Godot, licensed character templates, a constrained camera and one polished illustrated street. Engine migration and a permanent gameplay redesign are separate decisions.
