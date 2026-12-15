# Mac setup (M5 Max)

Install in this order. Steps 1–6 are needed now. Step 7 waits until we decide to test local AI generation.

## 1. Apple developer tools (includes git)

Open **Terminal** (Cmd+Space, type "Terminal") and paste:

```bash
xcode-select --install
```

Click **Install** in the pop-up. About 5 minutes. You don't need the full Xcode app.

## 2. Homebrew (installs the rest from Terminal)

Follow the one-line command on https://brew.sh. At the end it prints two "Next steps" commands. Paste those too.

## 3. Command-line tools

```bash
brew install gh python@3.13 uv git-lfs
```

Then sign in to GitHub (choose GitHub.com → HTTPS → log in with a web browser):

```bash
gh auth login
```

## 4. Godot 4.6 (the game engine), pinned to this exact version

1. Download **Godot 4.6 stable, macOS, Standard** (not .NET) from https://godotengine.org/download/archive/4.6-stable/
2. Unzip it and drag **Godot.app** into **Applications**.
3. Open it once. If macOS blocks it, use System Settings → Privacy & Security → **Open Anyway**.
4. To build the Mac app yourself later: in Godot, **Editor → Manage Export Templates → Download and Install**.

Don't install Godot through Homebrew: it would give you a newer version than the project is pinned to.

## 5. Blender 4.5 LTS (the asset pipeline runs it in the background)

1. Download **Blender 4.5 LTS, macOS Apple Silicon** from https://www.blender.org/download/lts/4-5/
2. Drag **Blender.app** into **Applications** and open it once.

You never have to use Blender yourself; the scripts drive it.

## 6. Claude Code (so Claude works directly on your Mac)

Install the **Claude desktop app** from https://claude.ai/download and sign in. Claude Code is in its **Code** tab;
point it at the project folder. Either way works:

- **Local:** start a Claude Code session in the desktop app on the `neonbabes` folder.
- **From the cloud session:** turn on **Settings → Claude Code → Remote Control** and add the project folder.
  A cloud session can then run commands on your Mac.

## Get the project and check everything works

```bash
cd ~ && gh repo clone uncleanisrad-gif/neonbabes && cd neonbabes
export GODOT="/Applications/Godot.app/Contents/MacOS/Godot"
export BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
"$GODOT" --headless --editor --import
"$GODOT" --headless -s tests/interactions.gd
python3 -m unittest discover -s tests/python
"$GODOT" --path .
```

The last command starts the game. Connect your controller first.

## Controller

Nothing to install. Pair an Xbox or PlayStation controller in **System Settings → Bluetooth**
(hold the pair button until the light flashes), or plug it in with USB.

## 7. Later, NOT now: local AI generation (experimental)

Only after we choose to benchmark it. These downloads are tens of gigabytes and the Mac ports are unverified.

- MFLUX (image generation) and the Hunyuan3D Mac port: set up by `tools/local_ai/scripts/setup_mac.sh images|hunyuan`.
- Ollama, only if you want Claude replaced by a fully offline local model (that model would not be Claude).
- VRoid Studio (free, Mac App Store/Steam): only if we decide Claude may operate it on screen.

Have about **100 GB free disk** before step 7. Steps 1–6 need about 10 GB.
