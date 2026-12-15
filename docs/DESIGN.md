# Design doc (working title: Untitled Heroines Platformer)

A hobby 3D platformer in the style of the late-90s PlayStation corridor platformers:
tight controls, a fixed-track camera and crate-breaking levels, with modern cel-shaded
graphics and three swappable heroines. Played on a controller. PC only. Made in Godot 4.6.

The intended character/world designs are original; the current placeholder body and road barrier are third-party assets credited in CREDITS.md. The classics inspire the *genre* and *feel*; we don't
copy their characters, crate designs, hub, sounds or level layouts.

## Pillars

1. **Controls first.** If running and jumping on a grey box isn't fun, nothing else matters.
2. **Readable 3D.** Fixed camera, blob shadow under the player, clear silhouettes.
3. **Three heroines, one moveset.** Swap any time; each adds one special move.
4. **Cel-shaded style.** Flat color bands, outlines, rim light.

## Controls (Xbox names; PlayStation pads map to the same buttons)

| Input | Action |
|---|---|
| Left stick / D-pad | Run (analog, relative to the camera) |
| A | Jump. Hold for full height. Press again in the air for a double jump. |
| X | Spin attack. Breaks crates, defeats enemies. Once per jump it gives a small hover. |
| B or RT (on the ground, running) | Slide. Press A during the slide for a **long jump**. |
| B or RT (held, standing) | Crouch. Press A for a **high jump**. |
| B or RT (in the air) | Body slam. Breaks crates where you land. |
| Y (in the air) | The current heroine's special move (see below). |
| LB / RB | Swap heroine |
| Start | Pause |

Keyboard for testing: WASD/arrows, Space jump, J spin, Shift/K crouch, L special, Q/E swap, Esc pause.

**Modern fixes (invisible to the player):** a coyote time of 0.1 s (jump just after leaving a ledge),
a jump buffer of 0.12 s (a jump pressed just before landing still counts), a variable jump height, and
fast acceleration and stopping.

## Heroines

They share the full moveset. Each adds one special move, so swapping becomes a puzzle tool, not just a costume.

| Name (placeholder) | Special | Use in levels |
|---|---|---|
| Aiko | **Glide**: hold Y while falling | Long gaps, slow controlled landings |
| Rin | **Air dash**: Y in the air, once per jump | Fast horizontal gaps |
| Mei | **Power slam**: Y in the air | Breaks steel crates and seals |

Character designs: see "Character concepts" below. They're original characters, inspired by the
mood of the reference images: confident, athletic adult fighters with bold outfits.

## Measured numbers (from `tests/jump_metrics.gd`)

| Move | Result | Level rule |
|---|---|---|
| Jump (held) | 2.07 high | Basic obstacles stay under 2 |
| Jump + double jump | 3.59 high, 8.1 far | Gaps under 8 need no tricks |
| High jump + double jump | 5.03 high | "High jump" ledges are 4–5 high |
| Long jump + double jump | 13.2 far | "Long jump" gaps are 9–12 |
| Glide / air dash | 13.7 / 16.6 reach, 2.1 higher | Bonus routes need a special |

## Level objects (placeholders, to be redesigned)

- **Basic crate**: spin, stomp or slam it; it gives shards.
- **Bounce crate (^)**: springs you high (higher if you hold A); breaks after 5 bounces, or when spun.
- **Checkpoint crate (C)**: sets the respawn point.
- **Explosive crate (!)**: stomp it to start a 3 s fuse; spinning or slamming it makes it explode at once and hurts you.
- **Steel crate**: only Mei's power slam breaks it.
- **Shards**: 100 shards give an extra life.
- **Relic**: one optional secret per level, usually behind a heroine's special.
- **Enemy**: spin it, slam it or land on it. Touching it otherwise costs a life (one-hit deaths, as in the genre).

## Camera

The camera rides a `Path3D` rail, staying at the point nearest the player. It follows the player sideways a little and follows height
only while she is on the ground, so jumps don't bob the view. Planned: chase sections (camera in front, the player runs toward it)
and side-on 2.5D sections, made by switching the camera offset per section.

## Art pipeline

Current pipeline, limitations and verification: [ASSET_PIPELINE.md](ASSET_PIPELINE.md).

- **Characters:** a licensed VRM anime base model (placeholder: Seed-san, see CREDITS.md), customised by script
  (gear, hair colour), animated by script (`tools/blender/animate_humanoid.py`). The fully code-built style was rejected.
  The three final heroines need original designs built from suitably licensed rigged templates and customized by Blender scripts. Owner decision: scripts only, no on-screen app control, so VRoid Studio is out. Route: licensed rigged anime base models (e.g. VRoid Hub models whose terms allow modification and use in games), downloaded once, then recoloured, re-outfitted, given gear and animated by Blender scripts.
- **Shading:** custom toon shader with ramp, rim light and outlines (`shaders/`), plus a screen filter with grain,
  vignette and colour fringing, and an optional CRT mode.
- **Environments and props:** Blender scripts (`tools/blender/generators/`) for city pieces; CC0 Poly Haven models for
  organic props, cached separately before timed offline jobs. New neural assets remain experimental. Every candidate goes through `tools/assets/run_pipeline.py`: generate, validate, retry, fallback, engine check.

## Roadmap

1. ✅ Rough prototype: moveset, swapping, rail camera, crates, enemies, checkpoints, HUD, pause, rumble, tests.
2. Toon shader, outlines and screen filter exist. Historical asset benchmark results are archived; see VERIFICATION.md for this revision’s measured results.
3. Prototype source includes an animated placeholder heroine and rainy neon street. Earlier exports were reported by the previous LLM; this archive does not contain those application builds.
4. Playtest on a real controller and tune the feel. ← **you are here**
5. The three real heroine models, then a finished vertical-slice level: art, sound, music, menus.
6. More levels, a hub or level select, bosses, saving.

## Art direction (picked from the contact sheet)

**"90s cyber-anime OVA, rebuilt as a modern urban action game."**

| Pick | What we take from it |
|---|---|
| 2: Urban action anime | Crisp cel shading, thick colored outlines, street fashion, punchy accent colors |
| 7: Dark sci-fi gacha | Metallic gear and armor on cel characters, strong rim light, dark palettes |
| 14: 90s cyber-anime OVA | Mature proportions, hard shadows with airbrushed highlights, film grain and color bleed |
| 19: Mecha anime | Hard-surface gear (Mei's gauntlet), pilot bodysuits as alternate outfits |
| 31: Late-PS2 polish | Medium-poly, smooth, well-textured models. (Open question: its soft, outline-free shading conflicts with picks 2 and 14.) |
| 34: CRT/VHS layer | Optional filter, plus VHS-style menus and screen transitions |

### Update 2026-12-15: target aesthetic (pending a look test)

Owner's favourites from style study 2 (`tools/characters/concepts/style_study2.json`, entries 03 and 07):
**a 1990s anime OVA cel painting with modern key-visual crispness**: clean lineart, hard cel shadows,
soft airbrushed highlights on skin, leather and hair, mature proportions with an hourglass figure.
The owner wants the whole game in this look if real-time 3D can reach it.

Real-time recipe (Godot): hard 2–3 tone toon ramp, airbrush-style gradient highlight band, outlines with
varying weight (vertex colour) plus inner lines in textures, cleaned face normals or a face shadow map,
texture-based hair highlight, colour bleed in the film filter, optional stepped animation.
Characters need flat-colour textures (no lighting baked in) and extra work on faces.
Next step: a look test on the placeholder heroine before new characters are made.

## World (first direction, from the environment references)

A rain-soaked neon megacity at night. The mood comes from late-80s and 90s sci-fi noir,
but the city, its brands and its vehicles are our own.

- **Palette:** deep navy and black, lit by magenta, cyan and amber neon. The heroines' toon shading takes colored rim light from signs.
- **Corridor levels fit the city naturally:** alleys and wet streets (into the screen), rooftops and billboards
  (long-jump gaps), maintenance tunnels (chase sections), elevated rail lines (side-scrolling sections).
- **Atmosphere:** rain particles, puddle reflections, steam vents, layered fog with skyline silhouettes far away,
  and giant animated billboards.
- **Level objects can become city props:** shipping crates, vending-machine "bounce crates", unstable power-cell
  "explosive crates", and armored security lockers as "steel crates".

## Open questions

- Final names, personalities and how much story.
- What replaces the shard collectible.

## Character concepts (first pass, from the references)

These blend the *traits* of the references into new characters. None of them is a copy of an existing character.

**Mei: the brawler (power slam)**
- Long dark hair in a low tied tail, red-brown eyes.
- A cropped tank top with suspenders, a short pleated skirt, thigh-highs, chunky combat boots.
- One oversized mechanical gauntlet that powers the slam. Palette: cream, charcoal, crimson.

**Aiko: the duelist (glide)**
- A silver-lavender asymmetric bob.
- A dark violet bodysuit with gold armor plates on one arm and shoulder, plus thigh-high boots.
- A segmented ribbon blade that she spins overhead like a rotor to glide. Palette: violet, gold, black.

**Rin: the street racer (air dash)**
- Long bright pink hair under a cap with a chain band.
- A cropped off-shoulder top, denim hot pants, and a cuff and chain on her belt.
- Jet heels that fire for the dash. Palette: hot pink, denim blue, white.

**Proposed expansion, awaiting owner confirmation — unlockable outfits:** pilot bodysuits (navy with orange trim) and a swimwear set, unlocked by collecting relics.
