# Playing the revised source on your Mac

This handoff contains source, not a new Mac application export. Install the standard
Godot 4.6 macOS build from https://godotengine.org/download/archive/4.6-stable/.
Extract the project, connect your controller, and run these commands from its root:

```sh
/Applications/Godot.app/Contents/MacOS/Godot --headless --editor --import
/Applications/Godot.app/Contents/MacOS/Godot --path .
```

The supplied export presets are retained for later use. A new export, signing,
notarization and controller/Mac performance test have not been performed in this
revision. See VERIFICATION.md. Do not assume earlier claimed exports are in this ZIP.

## Controls

| Controller (Xbox / PlayStation) | Keyboard | Action |
|---|---|---|
| Left stick | WASD / arrows | Run |
| A / ✕ | Space | Jump (hold for higher), again in the air: double jump |
| X / □ | J | Spin attack |
| B / ○ or RT / R2 | Shift or K | Crouch; while running: slide; in the air: body slam |
| Y / △ | L | Heroine special (Aiko glide, Rin air dash, Mei power slam) |
| LB / RB (L1 / R1) | Q / E | Swap heroine |
| Back / Share | C | CRT filter on/off |
| Start / Options | Esc | Pause |

