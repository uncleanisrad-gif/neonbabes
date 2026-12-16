# Neon Studio: local generator app

A small web app on this Mac for **2D images**: characters, enemies, backgrounds, props, edits and cut-outs, with the
models already installed. 3D, rigging and motion stay with Claude + Blender (owner decision, 16 Dec 2026). No Claude tokens, no internet, no account.

**Start:** double-click `Neon Studio.command` in the project folder (or run `python3 tools/studio/studio.py`).
It opens http://127.0.0.1:7860. Close the Terminal window to stop it.

| Tab | Model | Typical time (M5 Max) |
|---|---|---|
| Create | Z-Image Turbo (default) / Z-Image base / Qwen-Image 2512, plus any LoRA | Turbo: ~6 s load, then 12–19 s per image |
| Edit | Qwen-Image-Edit 2511 (change a picture with words) | ~9 min at 30 steps (try 15–20 steps) |
| Cut out | RMBG background removal (Hunyuan's remover) | ~20 s |

- Outputs: `reports/studio/<date>/` (git-ignored), each with a `.json` sidecar holding prompt, seed and settings.
  Gallery buttons: remix, same seed, edit, img2img, cut out, show in Finder, star.
- One GPU job at a time; it shares `tools/local_ai/runs/gpu.lock` with every other pipeline tool. The Z-Image
  model stays loaded between images with the same model + LoRA and unloads after 10 idle minutes.
- Presets (categories, styles, sizes, default recipe) live in `tools/studio/presets.json`; edit and reload the page.
- New LoRAs: put `.safetensors` in `tools/local_ai/models/loras/zimage/` (or `qwen/`), or download them to
  `~/Downloads` and press **Import LoRAs from Downloads**. `MANIFEST.json` in that folder records source and SHA-256.
  Civitai downloads need the owner's Civitai sign-in; Hugging Face ones do not.
- Two LoRAs can be stacked (e.g. a style plus an anatomy or character LoRA). Trigger words are looked up on Civitai
  by the file's SHA-256 (no account needed) and added to the prompt automatically; untick to write them yourself.
- "Keep it safe-for-work" is a toggle (on by default for game assets). "child, loli, underage" is always in the
  negative prompt and cannot be switched off.

## Owner's current style and model preferences (16 Dec 2026)

From 56 judged concepts (`reports/concepts/battery_20261216/PREFERENCES.md`):

- **Default recipe:** Z-Image Turbo, q8, 832×1248, 9 steps, **sk_anime LoRA at 0.7**, short 90s OVA style line.
- **Model tallies:** Turbo + LoRA 17 picks; plain Turbo 2; Z-Image base 2; Qwen-Image 0 (keep Qwen for text and edits).
- **Styles liked:** 90s OVA 10/24, late-90s anime film / neon night 3/9, marker concept 4/19.
- **Rarely or never picked:** clean cel 2/15, JRPG render 2/12, PS2 1/5; ink, synthwave and toon 0/16.
- **LoRA picks (16 Dec):** retro 90s sci-fi, 90s melancholy, 90s aesthetic, retro anime, Kawajiri-like retro OVA,
  retro neo-noir, retro neon cyberpunk, cyberpunk anime, retro dark-fantasy illustration, Omar Dogan-like
  fighting-game art, Technically-Color, 3D MMORPG; adult set: hentai studio quality, anime NSFW characters + style,
  anime flat style, anatomy fix. Taste reads as: **80s–90s painted anime, film grain, night neon, strong silhouettes**.
- **Working rules:** stay near 1 megapixel (512×768 gives blotchy faces); keep the style line short (long stacked
  style words caused crossed legs); front view on plain grey (then Cut out) for anything going to 3D with Claude + Blender.
- **Heroine target H-018:** adult, late twenties; short black bob; black high-collar long dress with a slit; boots.
- **3D:** Hunyuan clay shape approved; Hunyuan paint rejected for heroines; proportions still off.
