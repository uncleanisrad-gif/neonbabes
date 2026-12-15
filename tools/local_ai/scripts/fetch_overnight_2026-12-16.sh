#!/bin/zsh
# Overnight model fetch (owner OK 2026-12-16: no size cap). ModelScope first (fast from Shanghai),
# Hugging Face only for repos not on ModelScope. Each line logs to runs/setup/<name>_fetch.log.
set -u
cd "${0:A:h}/.."
L=runs/setup
ms() { python3 -I scripts/fetch_modelscope.py "$@"; }

ms Tencent-Hunyuan/HY-Motion-1.0 models/modelscope/HY-Motion-1.0 > $L/hymotion_fetch.log 2>&1; echo "HY-Motion exit=$? $(date +%T)"
ms AI-ModelScope/clip-vit-large-patch14 models/modelscope/clip-vit-large-patch14 --include model.safetensors config.json \
   tokenizer.json tokenizer_config.json vocab.json merges.txt special_tokens_map.json preprocessor_config.json > $L/clip_fetch.log 2>&1
echo "CLIP-L exit=$? $(date +%T)"
ms Qwen/Qwen3-8B models/modelscope/Qwen3-8B > $L/qwen3_8b_fetch.log 2>&1; echo "Qwen3-8B exit=$? $(date +%T)"

# UniRig (MIT): skeleton + skin checkpoints, Hugging Face only.
mkdir -p models/hf/UniRig
for f in skeleton/articulation-xl_quantization_256/model.ckpt skin/articulation-xl/model.ckpt; do
  mkdir -p models/hf/UniRig/$(dirname $f)
  curl -sL -C - --retry 8 --retry-delay 20 -m 14400 -o models/hf/UniRig/$f "https://huggingface.co/VAST-AI/UniRig/resolve/main/$f"
done
(cd models/hf/UniRig && shasum -a 256 */*/*.ckpt > ../UniRig.sha256); echo "UniRig done $(du -sh models/hf/UniRig | cut -f1) $(date +%T)"
[[ -d external/unirig ]] || git clone -q --depth 1 https://github.com/VAST-AI-Research/UniRig.git external/unirig
echo "free: $(df -g ~ | awk 'NR==2{print $4}') GB"

# Bigger Hunyuan shape models (owner: no cap). Keep each folder's earlier manifest.
M=models/hy3dgen/tencent
cp -n $M/Hunyuan3D-2/modelscope_manifest.json $M/Hunyuan3D-2/modelscope_manifest.paint.json 2>/dev/null
ms Tencent-Hunyuan/Hunyuan3D-2 $M/Hunyuan3D-2 --include hunyuan3d-dit-v2-0/config.yaml hunyuan3d-dit-v2-0/model.fp16.safetensors > $L/hy20_fetch.log 2>&1; echo "Hunyuan3D-2.0 exit=$? $(date +%T)"
cp $M/Hunyuan3D-2/modelscope_manifest.json $M/Hunyuan3D-2/modelscope_manifest.dit20.json
ms Tencent-Hunyuan/Hunyuan3D-2.1 $M/Hunyuan3D-2.1 --include hunyuan3d-dit-v2-1/ hunyuan3d-vae-v2-1/ > $L/hy21_fetch.log 2>&1; echo "Hunyuan3D-2.1 exit=$? $(date +%T)"
until [[ -f $M/Hunyuan3D-2mv/modelscope_manifest.json ]]; do sleep 60; done  # mv-turbo comes from the earlier queue
cp $M/Hunyuan3D-2mv/modelscope_manifest.json $M/Hunyuan3D-2mv/modelscope_manifest.mvturbo.json
ms Tencent-Hunyuan/Hunyuan3D-2mv $M/Hunyuan3D-2mv --include hunyuan3d-dit-v2-mv/config.yaml hunyuan3d-dit-v2-mv/model.fp16.safetensors > $L/hymv_fetch.log 2>&1; echo "Hunyuan3D-2mv full exit=$? $(date +%T)"
echo "free: $(df -g ~ | awk 'NR==2{print $4}') GB"
