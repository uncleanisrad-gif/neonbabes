# Project handoff: Neon Heroines (working title)

A briefing for anyone, human or AI, picking up this project. It covers what the owner wants, what was decided, what
exists and works, what was measured, and what's open. Status as of 2026-12-15, prototype 0.1.

## 1. The owner and the goal

- A hobbyist with no art or coding background and **no budget for artists**. They want the AI to do the work;
  they will install software on their Mac but don't want to operate creative tools themselves.
- Their preferences: ask when something is unclear, be direct and honest, and push back when a different choice
  is better for them.
- **Goal:** a 3D platformer that plays like PS1-era *Crash Bandicoot 3: Warped*, with modern cel-shaded
  graphics, three swappable attractive anime heroines, played on a controller.
- **Hardware:** MacBook with an M5 Max chip (RAM not stated yet).
- **Quality bar for art:** close to *Genshin Impact* / *Zenless Zone Zero*; at minimum, polished late-PS2.
  They explicitly **rejected** a simplified, blocky, code-built character style.
- Asset workflow target set by the owner: at least well-made PS2 quality, **under 10 minutes per model**
  from request to engine-ready, with no human input. Automatic validation, limited retries, fallback.
  Don't call an asset usable just because a preview looks good.
- Permission rules from the owner: routine work proceeds autonomously. Ask before spending money, publishing
  publicly, destructive changes, or anything needing new authorization. Keep credentials out of the repo.

## 2. Decisions made

| Topic | Decision |
|---|---|
| Engine | Godot 4.6 (GDScript). Reason: text-based scenes and scripts, headless import/test/export, free, AI agents work well with it. |
| Gameplay | Crash 3 moveset, fixed-track (rail) camera, analog movement, modern fixes (coyote time, jump buffer, blob shadow). |
| Heroines | 3, swappable mid-level, each with one special move. |
| Level objects | Generic placeholders first; themed replacements later. |
| World | Rainy neon night city in the spirit of *Blade Runner* (owner's references), original designs only. |
| Art direction | Picked from a 50-style contact sheet: Urban action anime (ZZZ), Dark sci-fi gacha (Punishing: Gray Raven), 90s cyber-anime OVA (Ghost in the Shell 1995, Akira, Bubblegum Crisis), Mecha anime (Evangelion, Gundam), Late PS2 polish (FFX-2 era; read as a detail target, not soft shading; unconfirmed), CRT/VHS post-processing layer. |
| Character references | Owner supplied images of well-known characters for inspiration only. Designs must be original. |
| Characters (pipeline) | Licensed VRM anime base models, customised and animated by script. Pure code-built characters were rejected on quality. |
| Large files | Plain git for now (history is ~19 MB). Switch to Git LFS (10 GiB free) when art passes a few hundred MB. |

## 3. Heroine concepts (first pass, not yet modelled)

- **Mei**: brawler. Heavy gauntlets. Special: *power slam*, the only thing that breaks steel crates.
- **Aiko**: duelist. Pale lavender hair. Special: *glide* (hold the button in the air).
- **Rin**: street racer. Pink hair. Special: *air dash*.

The in-game model is currently one placeholder body for all three (see section 5); only hair colour differs.

## 4. What works now (prototype 0.1)

- **Moves:**
  - run, variable-height jump, double jump;
  - spin attack (also a short air hover once per jump);
  - slide; long jump (slide + jump); crouch high-jump; body slam.
- **Level objects:**
  - Crates: basic, bounce, checkpoint, explosive (3 s fuse), steel.
  - Patrolling enemies; shards (100 = extra life).
  - A bonus platform with a relic sealed in steel (needs Mei).
  - A goal.
- **Game systems:** lives, respawn, game over, a pause menu, controller rumble, the HUD.
- **Look:**
  - Custom toon shader (ramp, rim light, inverted-hull outlines).
  - Rainy neon street lined with generated buildings, vending machines and barriers.
  - Neon point lights, fog, glow, wet reflective asphalt.
  - Film grain, vignette and colour fringing, with an optional CRT filter.
- **Character:** an animated placeholder heroine with idle, run, jump, fall and spin animations, made by script.
- **Builds:** macOS (universal, ad-hoc signed, not notarized), Windows and Linux exports. The Linux export was run and loads all assets. **The Mac build hasn't been run on a Mac yet.**
- **Automated tests (headless):** `tests/jump_metrics.gd` (measures every jump) and `tests/interactions.gd`
  (7 rule checks, all pass).
- **CI:** `.github/workflows/ci.yml` runs the tests and exports all three platforms. Written and syntax-checked, but **never run**, because the repo isn't on GitHub yet.

### Measured jump numbers (level is designed around these)

| Move | Result |
|---|---|
| Jump height | 2.07 m |
| Jump + double jump | 3.59 m |
| High jump + double | 5.03 m (the ledge is 4.4 m) |
| Running jump + double | 8.13 m (the pit is 11 m, so it needs the long jump) |
| Long jump + double | 13.21 m |
| Aiko glide reach | 13.72 m (the bonus platform needs 12.5 m) |
| Rin dash reach | 16.59 m |
| Slide-jump only | 11.26 m (can't reach the bonus, by design) |

## 5. Asset pipeline: what was measured

Full detail: `docs/ASSET_PIPELINE.md`. Each step was timed in a Linux cloud container.

Pipeline: generate → validate in Blender (size, triangle count, UVs, materials, rig) → up to 3 retries →
fallback → Godot import → engine check (loads, collision, skeleton, animations, thumbnail render).

| Asset | Source | Time | Triangles | Verdict |
|---|---|---|---|---|
| Vending machine (prop) | Blender script | 7.0 s | 312 | usable |
| Building facade (environment) | Blender script | 7.1 s | 744 | usable |
| Road barrier (prop) | Poly Haven CC0 scan, auto-decimated | 8.2 s | 60,928 → 7,600 | usable, but photoreal style |
| Fire hydrant (prop) | Poly Haven CC0 scan, auto-decimated | 12.5 s | 86,316 → 2,844 | **passed validation but NOT usable**: decimation cracked it, and the file contains two hydrants. A validator gap. |
| Heroine base (character) | Licensed VRM (Seed-san) + scripted gauntlet | 11.2 s | 45,246, 132 bones | usable as placeholder |
| Animations (5 clips) | Script | 2.6 s | – | renders confirmed |
| Old code-built "Mei" | Script | – | – | correctly rejected (no skeleton); style also rejected by the owner |

Takeaways:
- Script-generated hard-surface props and environment pieces easily meet the 10-minute target.
- Characters at the owner's quality bar **can't be generated from scratch** reliably. The workable route is a
  licensed anime base model (VRoid-made) plus script customisation and animation.

### Researched but not benchmarked (estimates, not measurements)

- **Meshy** (AI image/text-to-3D):
  - Pro plan $20/month, 1,000 credits; the API requires Pro.
  - About 30 credits per textured model, about 2 minutes each per their docs.
  - Auto-rigging costs +5 credits and works for bipeds only.
  - Not tested: needs the owner's payment approval plus a network allowance.
- **Tripo**: rigging 20–25 credits; API licensing is a separate agreement.
- **Rodin**: about $0.40 per generation via fal.ai.
- **TRELLIS.2**: MIT licence, can run locally.
- **Hunyuan3D 2.1**: community Mac ports exist; its licence excludes the EU, UK and South Korea.
- **Mixamo**: free animations, allowed in games, but it has no API and the raw files can't be redistributed.
- Vendor claims about AI 3D quality are marketing until measured. AI meshes typically need retopology,
  re-UVing and rigging, and anime faces are their weakest area.

## 6. Constraints discovered

- **GitHub:**
  - The account is linked, but the AI session can't create repositories. The owner must create an empty
    private repo; the session can then attach it and push.
  - Attaching third-party repos (e.g. the Blender VRM add-on) was blocked by the session's safety settings.
- **Network:** the cloud session can reach GitHub, package registries, Poly Haven and ambientCG. Meshy, Kenney,
  Quaternius, Poly Pizza and Hugging Face are blocked unless the owner allows them.
- **macOS:** builds are unsigned (an Apple developer account costs $99/year), so the first launch needs
  *System Settings → Privacy & Security → Open Anyway*.
- **The owner's Mac is not connected.** Connecting it via Claude's Remote Control would allow driving VRoid Studio
  and running local AI models on the M5 Max.

## 7. Open questions for the owner

1. Create an empty private GitHub repo (suggested name `neon-heroines`) so the work can be pushed and CI enabled.
2. Pay for Meshy Pro ($20/month)? Recommendation: not yet. It only helps organic props.
3. How much RAM does the Mac have? This decides whether local AI 3D models are practical.
4. Connect the Mac so the AI can operate VRoid Studio to build the three real heroines?
5. Confirm that "Late PS2 polish" means a detail target, not soft shading.

## 8. Recommended next steps (in order)

1. **Owner playtests** the Mac build on a controller and reports how jumps, camera and speed feel.
2. **Push to GitHub** and confirm CI goes green.
3. **Make the three real heroines:**
   - Build them in VRoid Studio, driven on the owner's Mac (or start from licensed VRoid Hub models).
   - Then run them through the existing customise, animate and validate pipeline.
4. **Fix the validator gap:** detect decimation damage (more open edges) and multiple disconnected copies.
5. **Vertical slice:**
   - Themed crates and enemies in the neon style.
   - Sound effects and music.
   - Title and level-select menus.
   - One finished level.
6. **More animation:** slide, crouch, slam, specials, death. Consider licensed mocap.

## 9. Repository map

```
project.godot, export_presets.cfg   engine and export settings
scenes/main.tscn                    entry scene (level is built in code by scripts/main.gd)
scripts/player.gd                   moveset, heroine swapping, model + animation hookup
scripts/camera_rail.gd              fixed-track camera
scripts/crate.gd, enemy.gd, pickup.gd   level objects
scripts/city_dressing.gd            places generated city pieces, neon lights, rain
scripts/toon_materials.gd           applies the toon shader to imported models
scripts/input_setup.gd              controller and keyboard bindings
shaders/                            toon, outline, film-look shaders
tools/blender/                      Blender (bpy) scripts: generators, VRM customiser, animation
tools/assets/                       pipeline runner, validator, benchmark requests
tests/                              headless gameplay tests, render and engine-check scripts
assets/                             models and textures (see CREDITS.md for licences)
docs/                               DESIGN.md, ASSET_PIPELINE.md, PLAY_ON_MAC.md, this file
.github/workflows/ci.yml            CI: tests + builds
```

## 10. How to run things

```bash
godot --headless --import                                   # import assets
godot --headless -s res://tests/interactions.gd             # rule checks
godot --headless -s res://tests/jump_metrics.gd             # jump measurements
pip install bpy                                             # Blender as a Python module (Python 3.13)
python tools/assets/run_pipeline.py tools/assets/requests.json assets/generated   # regenerate + validate assets
godot --headless --export-release "macOS" export/macos/NeonHeroines.zip
```
