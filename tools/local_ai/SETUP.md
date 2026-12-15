> Embedded research toolkit: the repository-root CLAUDE.md and docs/LOCAL_WORKFLOW.md take precedence. Generic examples are not instructions to replace or expand Neon Heroines. STATUS below describes toolkit verification separately from the main project.

# Target-Mac setup and verification

This package was authored on Windows. Execute the following on the actual Mac using local Claude Code or another agent with shell/file access. Read `sources.lock.json`: source commits are recorded, but a complete tested environment lock must be produced on the Mac.

## 1. Inspect and establish the deterministic path

```sh
python3 scripts/doctor.py
python3 -m unittest discover -s tests -v
bash scripts/setup_mac.sh base
python3 scripts/run_asset.py specs/crate.json
```

`base` uses an existing Homebrew installation to install missing `uv`, Blender and Godot packages. If Blender/Godot already exist outside Homebrew, skip their installation and set their executable paths in `config.local.json` (copy `config.example.json`). Do not overwrite a customized application installation just to match a path. If Homebrew or Xcode Command Line Tools are missing, use their official installation procedure first; initial OS installation/authentication may require the owner. This is a one-time setup dependency, not a per-asset operation.

The current Homebrew versions are candidate versions. Record `blender --version` and `godot --version`; after successful smoke tests, preserve these exact versions and a dependency lock. The package does not assert that any untested future latest version is compatible.

## 2. Image environment

```sh
bash scripts/setup_mac.sh images
.venvs/images/bin/mflux-generate-z-image-turbo --help
```

This installs the researched MFLUX source commit into its own Python 3.13 environment. It does not install models into Blender. Use the default quantized checkpoint first; record its actual Hugging Face revision after download. For reproducibility, download an explicit revision to a local directory and set `image_model` to that directory after verifying all required encoder/tokenizer files are local.

Warm one image outside the production deadline:

```sh
mkdir -p runs/warmup
.venvs/images/bin/mflux-generate-z-image-turbo \
  --model filipstrand/Z-Image-Turbo-mflux-4bit \
  --prompt "A single squat stone owl statue, centered, whole object, plain white background, soft even lighting" \
  --seed 42 --steps 9 --width 512 --height 512 --output runs/warmup/reference.png
```

Model loading may fetch tens of gigabytes across a complete setup. Inspect actual download sizes and free storage before downloading multiple backends. No fixed total storage requirement has been measured here.

## 3. Experimental Hunyuan environment

Check the upstream model and converted-weight licenses in `RESEARCH.md`. Then:

```sh
bash scripts/setup_mac.sh hunyuan
```

This checks out the researched commit in `external/hunyuan3d-mlx` and runs its frozen uv installation. The upstream project requests Python 3.14 and Xcode tools; uv manages its environment separately. If the frozen lock or native build fails, save the diagnostic, inspect upstream instructions, make a narrow documented repair and record a new lock. Do not silently upgrade every ML environment or claim a successful installation from a successful clone.

Warm shape and texture separately using absolute paths:

```sh
project_dir="$PWD"
cd external/hunyuan3d-mlx
.venv/bin/python main.py --seed 42 shape \
  --shape-preset mini-turbo --image "$project_dir/runs/warmup/reference.png" \
  --output "$project_dir/runs/warmup/shape.glb"
.venv/bin/python main.py --seed 42 paint \
  --paint-preset 2.0-turbo --paint-diffusion-backend mlx \
  --image "$project_dir/runs/warmup/reference.png" \
  --mesh "$project_dir/runs/warmup/shape.glb" \
  --output "$project_dir/runs/warmup/textured.glb"
cd "$project_dir"
python3 scripts/run_asset.py specs/statue.json
```

Cache segmentation/rembg models as well as shape, paint, encoders and tokenizers. Check CPU fallback logs and actual device use. MPS unsupported-operation fallback is a compatibility mechanism, not proof that all computation runs on the GPU.

The wrapper's `--allow-downloads` is a convenience for initial warm-up, not a way to count downloads as production speed. It retains the time limit; for a slow first download use the explicit warm-up commands above. A timed-out download may leave reusable partial cache files.

## 4. Alternative: official SF3D

Clone the official repository at the revision in `sources.lock.json` into `external/stable-fast-3d`. Follow its own current Mac/OpenMP/build instructions in a separate `.venv`; verify `texture_baker` and `uv_unwrapper` imports. Accept/request gated weight access through the account owner if required, then authenticate with the current Hugging Face CLI. The upstream README's old PyTorch version is historical test evidence, not a recommendation to downgrade the Mac globally.

Once a direct `run.py` image test succeeds, duplicate the statue spec with `"backend": "sf3d"`. The runner uses the documented `--device mps`, `--pretrained-model`, `--texture-resolution` and `--output-dir` arguments, expecting `0/mesh.glb`. Confirm these against the pinned CLI. This environment is intentionally not auto-installed because its experimental native dependencies must be verified on the target system.

## 5. Autonomous Claude operation

Open this folder in Claude Code and give it `START_HERE.md`. Pre-authorize project file editing and the specific commands it needs. Example for an already configured unattended asset run:

```sh
claude -p "Read CLAUDE.md. Run the crate job and summarize its JSON reports." \
  --allowedTools 'Read,Bash(python3 scripts/run_asset.py *)' \
  --output-format json
```

That example only authorizes the existing job command; installation/development needs additional explicit tool permissions. Use Claude's supported project settings for persistent approvals. A global bypass is not needed to run these known commands. Keep GitHub credentials out of jobs and logs; a connected account in another application does not automatically authenticate this Mac.

## 6. If every inference must stay local

Ollama's [documented integration](https://docs.ollama.com/integrations/claude-code) can power Claude Code with a local model. Select an installed, tool-capable coding model sized for this Mac; confirm it is not a cloud tag. Do not pick a model based only on parameter count: context/KV memory and tool reliability matter.

```sh
# With Ollama already running and a local model already downloaded:
export ANTHROPIC_BASE_URL=http://localhost:11434
export ANTHROPIC_AUTH_TOKEN=ollama
export ANTHROPIC_API_KEY=""
claude --model YOUR_INSTALLED_LOCAL_MODEL
```

Replace the placeholder with an actual verified local model name; none is preselected or downloaded by this package. Set suitable context via Ollama's documented configuration and measure memory. Consider unloading the local LLM while a heavy asset subprocess runs, then reloading it; its context can otherwise compete with image/3D jobs. Verify the agent's connection/status and run a shell-tool smoke test before unattended use.

For strict offline acceptance, disable optional cloud features using the installed Ollama version's documented controls, cache all model files, stop update/download jobs, and test with external networking unavailable. `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` are included by default in asset jobs, but they do not constrain every dependency's networking. Software initialization may still attempt access; audit the actual process behavior. Hosted Claude cannot be used in a fully disconnected session.

## 7. Completion criteria for the receiving LLM

- Procedural crate passes Blender and Godot on this Mac.
- At least one locally generated image and locally reconstructed/textured mesh completes the same path.
- Repeat runs succeed from cached files without external network access.
- Record exact source, package, model revisions and downloaded model licenses.
- Benchmark nine prop jobs; distinguish technical passes, art passes, fallbacks and failures.
- Add a character-specific template pipeline and animation checks before claiming character support.
- Produce a tiny playable Godot scene; no game design assumption is required to prove the pipeline.
