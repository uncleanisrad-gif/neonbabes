#!/bin/zsh
# Second overnight wave (owner 2026-12-16: "add everything from your latest research list").
# ModelScope where available; Hugging Face otherwise. Logs in runs/setup/.
set -u
cd "${0:A:h}/.."
L=runs/setup
ms() { python3 -I scripts/fetch_modelscope.py "$@"; }
hf() {  # repo file dest
  mkdir -p "$(dirname "$3")"
  curl -sL -C - --retry 8 --retry-delay 20 -m 36000 -o "$3" "https://huggingface.co/$1/resolve/main/$2"
  echo "$3 $(du -h "$3" | cut -f1) $(date +%T)"
}

# TRELLIS.2 (Mac port: shivampkumar/trellis-mac, PyTorch MPS) + its DINOv3 and RMBG-2.0 dependencies.
[[ -d external/trellis-mac ]] || git clone -q --depth 1 https://github.com/shivampkumar/trellis-mac.git external/trellis-mac
echo "trellis-mac code $(cd external/trellis-mac && git log --oneline -1)"
ms microsoft/TRELLIS.2-4B models/modelscope/TRELLIS.2-4B > $L/trellis2_fetch.log 2>&1; echo "TRELLIS.2-4B exit=$? $(date +%T)"
ms facebook/dinov3-vitl16-pretrain-lvd1689m models/modelscope/dinov3-vitl16 > $L/dinov3_fetch.log 2>&1; echo "DINOv3 exit=$? $(date +%T)"
for r in AI-ModelScope/RMBG-2.0 briaai/RMBG-2.0; do
  ms $r models/modelscope/RMBG-2.0 > $L/rmbg2_fetch.log 2>&1 && { echo "RMBG-2.0 from $r $(date +%T)"; break; }
done

# AutoRemesher 1.0 (MIT): macOS DMG; check for a command-line mode before using it (no GUI driving).
mkdir -p external/autoremesher
curl -s -m 60 https://api.github.com/repos/huxingyi/autoremesher/releases/latest > external/autoremesher/release.json
python3 - <<'E'
import json, subprocess
rel = json.load(open("external/autoremesher/release.json"))
for a in rel.get("assets", []):
    print("asset", a["name"], a["size"])
    if a["name"].lower().endswith(".dmg"):
        subprocess.run(["curl", "-sL", "-C", "-", "--retry", "5", "-o", "external/autoremesher/" + a["name"], a["browser_download_url"]])
E
[[ -d external/autoremesher/src ]] || git clone -q --depth 1 https://github.com/huxingyi/autoremesher.git external/autoremesher/src

# LoRA for Qwen-Image-Edit-2511 (anime cel) + full anime fine-tunes of Z-Image (Hugging Face, slow).
curl -s -m 30 "https://huggingface.co/api/models/mario-d-robot/Qwen-Image-Edit-2511-Anime/tree/main" > $L/edit_anime_tree.json
python3 -c "
import json; t=json.load(open('$L/edit_anime_tree.json'))
print('\n'.join(f['path'] for f in t if isinstance(f, dict) and f['path'].endswith('.safetensors')))" > $L/edit_anime_files.txt
while read f; do hf mario-d-robot/Qwen-Image-Edit-2511-Anime "$f" "models/loras/qwen-edit/$f"; done < $L/edit_anime_files.txt
hf alfredplpl/z-image-modern-anime modern_anime_z_image.safetensors models/finetunes/z-image-modern-anime/modern_anime_z_image.safetensors
hf alfredplpl/z-image-modern-anime README.md models/finetunes/z-image-modern-anime/README.md
hf Zuntan/Flat_colour_anime_style_image_showing-v34-8step Flat_colour_anime_style_image_showing-v34-x08-8step.safetensors \
   models/finetunes/flat-colour-anime-v34/Flat_colour_anime_style_image_showing-v34-x08-8step.safetensors
hf Zuntan/Flat_colour_anime_style_image_showing-v34-8step README.md models/finetunes/flat-colour-anime-v34/README.md
shasum -a 256 models/loras/*/*.safetensors models/finetunes/*/*.safetensors > models/LORAS_FINETUNES.sha256 2>/dev/null
echo "wave b done; free: $(df -g ~ | awk 'NR==2{print $4}') GB $(date +%T)"
