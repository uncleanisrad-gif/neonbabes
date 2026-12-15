# Playing on your Mac

1. Download `NeonHeroines.zip` and double-click it. You get **Neon Heroines.app**.
2. Drag it into your **Applications** folder.
3. Connect your controller (Bluetooth or USB) *before* starting the game.
4. Double-click the app. The first time, macOS blocks it because it isn't from a registered developer
   (that costs $99/year; not needed for a hobby project):
   - Open **System Settings → Privacy & Security**, scroll down, and click **Open Anyway** next to "Neon Heroines".
   - Confirm with your password. After that it opens normally.

   If that button doesn't appear, open **Terminal** and paste this, then double-click the app again:

   ```bash
   xattr -dr com.apple.quarantine "/Applications/Neon Heroines.app"
   ```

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

Window/fullscreen: Cmd+Ctrl+F (standard macOS full screen).
