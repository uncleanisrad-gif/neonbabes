#!/usr/bin/env python3
"""Fetch preview images for candidate Z-Image Turbo style LoRAs and build a star-picker page + contact sheet.

python3 tools/studio/lora_gallery.py OUT_DIR [CANDIDATES.json]  (list of [source, id, why])
Civitai candidates use the public API (no login); for each, the two least explicit sample images (lowest nsfwLevel)
are fetched at 512 px. Hugging Face candidates use the repo's README images. Nothing is downloaded but previews.
Writes OUT_DIR/index.html (click to star; "Copy picks"), OUT_DIR/candidates.json and OUT_DIR/sheet_*.png.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

OUT = Path(sys.argv[1])
(OUT / "img").mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "neon-studio-preview/1.0"}

# (source, id, why it fits the owner's picks)
CANDIDATES = [
    ("civitai", 912942, "retro sci-fi 90s anime: OVA look, your strongest style"),
    ("civitai", 1738546, "90s anime melancholy: muted painted cels"),
    ("civitai", 1357076, "90s anime aesthetic"),
    ("civitai", 1108959, "dark fantasy 90s anime: boss/villain mood"),
    ("civitai", 1891642, "retro anime style"),
    ("civitai", 1066579, "modern-retro anime: OVA with cleaner lines"),
    ("civitai", 1812687, "Kawajiri-like late-80s/90s action OVA"),
    ("civitai", 1316906, "Yasuhiko-like painted 80s anime"),
    ("civitai", 1892822, "Japanese VHS retro grain"),
    ("civitai", 1836542, "retro neo-noir: rainy night city"),
    ("civitai", 1517871, "retro neon cyberpunk (anime)"),
    ("civitai", 1491680, "retro cyberpunk fusion"),
    ("civitai", 128568, "cyberpunk anime style (most downloaded)"),
    ("civitai", 1041229, "retro dark-fantasy illustration"),
    ("civitai", 180891, "flat colour anime: closest to the toon shader"),
    ("civitai", 2766303, "bold cel-shaded anime"),
    ("civitai", 2631707, "vector cel style"),
    ("civitai", 2230912, "impasto 2.5D anime: painterly game art"),
    ("civitai", 832858, "anime art (general)"),
    ("civitai", 871757, "Niji-like modern anime"),
    ("civitai", 1628887, "new anime core"),
    ("civitai", 213206, "D-ART stylised illustration"),
    ("civitai", 16137, "Omar Dogan-like fighting-game art"),
    ("civitai", 2570886, "textured painterly concept"),
    ("civitai", 2249420, "Z concept art: marker/concept sheets"),
    ("civitai", 2553515, "V67 concept art"),
    ("civitai", 2227157, "mecha style: bosses, enforcers"),
    ("hf", "renderartist/Technically-Color-Z-Image-Turbo", "Technicolor film palette"),
    ("hf", "Haruka041/z-image-anime-lora", "anime LoRA (we hold its README only)"),
    ("hf", "DK9/3D_MMORPG_style_z-image-turbo_lora", "3D MMORPG / JRPG render look"),
]

if len(sys.argv) > 2:
    CANDIDATES = json.loads(Path(sys.argv[2]).read_text())


def get(url, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def save(url, name):
    p = OUT / "img" / name
    if not p.exists():
        p.write_bytes(get(url, 120))
    return f"img/{name}"


rows = []
for src, mid, why in CANDIDATES:
    try:
        if src == "civitai":
            m = json.loads(get(f"https://civitai.com/api/v1/models/{mid}"))
            v = m["modelVersions"][0]
            imgs = sorted((i for ver in m["modelVersions"][:3] for i in ver.get("images", [])
                           if i.get("type", "image") == "image"), key=lambda i: i.get("nsfwLevel", 1))
            pics = []
            for k, i in enumerate(imgs[:2]):
                url = re.sub(r"/width=\d+/", "/width=512/", i["url"])
                if "/width=" not in url:
                    url = url.rsplit("/", 1)[0] + "/width=512/" + url.rsplit("/", 1)[1]
                pics.append(save(url, f"cv{mid}_{k}.jpg"))
            files = v.get("files", [])
            size = round(sum(f.get("sizeKB", 0) for f in files if f.get("type") == "Model") / 1024, 1)
            rows.append({"key": f"civitai:{mid}", "name": m["name"], "why": why, "url": f"https://civitai.com/models/{mid}",
                         "nsfw_tagged": bool(m.get("nsfw")), "trigger": v.get("trainedWords", [])[:4],
                         "base": v.get("baseModel"), "size_mb": size, "downloads": m["stats"]["downloadCount"],
                         "pics": pics})
        else:
            info = json.loads(get(f"https://huggingface.co/api/models/{mid}"))
            files = [s["rfilename"] for s in info.get("siblings", [])]
            imgs = [f for f in files if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))][:2]
            pics = [save(f"https://huggingface.co/{mid}/resolve/main/{f}", f"hf_{mid.replace('/', '_')}_{k}"
                         + Path(f).suffix.lower()) for k, f in enumerate(imgs)]
            rows.append({"key": f"hf:{mid}", "name": mid.split("/")[1], "why": why, "url": f"https://huggingface.co/{mid}",
                         "nsfw_tagged": "not-for-all-audiences" in info.get("tags", []), "trigger": [],
                         "base": "Z-Image-Turbo", "size_mb": None, "downloads": info.get("downloads"), "pics": pics})
        print("ok", src, mid, len(rows[-1]["pics"]), flush=True)
    except Exception as e:
        print("FAIL", src, mid, repr(e)[:160], flush=True)

(OUT / "candidates.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
cards = "\n".join(
    f'''<div class="card" data-key="{r["key"]}"><div class="pics">{"".join(f'<img src="{p}" loading="lazy">' for p in r["pics"]) or "<i>no preview</i>"}</div>
<div class="meta"><b>{i + 1}. {r["name"]}</b> {"<span class=tag>NSFW-tagged</span>" if r["nsfw_tagged"] else ""}<br>
<small>{r["why"]}<br>trigger: {", ".join(r["trigger"]) or "-"} · {r["size_mb"] or "?"} MB · {r["downloads"]} downloads ·
<a href="{r["url"]}" target="_blank">page</a></small></div><button class="star">☆ star</button></div>'''
    for i, r in enumerate(rows))
(OUT / "index.html").write_text(f"""<!doctype html><meta charset=utf-8><title>LoRA style picks</title>
<style>body{{font:14px system-ui;background:#16161c;color:#ddd;margin:20px}}.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(520px,1fr));gap:14px}}
.card{{background:#22222b;border-radius:10px;padding:10px;border:2px solid transparent}}.card.on{{border-color:#ffc94d}}
.pics{{display:flex;gap:6px}}.pics img{{width:50%;height:auto;max-height:640px;object-fit:contain;background:#111;border-radius:6px;align-self:flex-start}}a{{color:#8cf}}
.tag{{background:#a33;color:#fff;border-radius:4px;padding:0 5px;font-size:11px}}.star{{margin-top:6px;font-size:15px;padding:4px 12px;border-radius:6px;border:0;cursor:pointer}}
.on .star{{background:#ffc94d}}#bar{{position:sticky;top:0;background:#16161c;padding:8px 0;z-index:2}}</style>
<div id=bar><b>Star the LoRAs to download</b> — picks are remembered in this browser.
<button onclick="copyPicks()">Copy my picks</button> <span id=n></span></div><div class=grid>{cards}</div>
<script>const K='lora_picks';let s=new Set(JSON.parse(localStorage[K]||'[]'));
function draw(){{document.querySelectorAll('.card').forEach(c=>{{c.classList.toggle('on',s.has(c.dataset.key));c.querySelector('.star').textContent=s.has(c.dataset.key)?'★ starred':'☆ star'}});n.textContent=s.size+' starred';localStorage[K]=JSON.stringify([...s])}}
document.querySelectorAll('.card').forEach(c=>c.querySelector('.star').onclick=()=>{{s.has(c.dataset.key)?s.delete(c.dataset.key):s.add(c.dataset.key);draw()}});
function copyPicks(){{navigator.clipboard.writeText('LoRA picks: '+[...s].join(', '));alert('Copied: paste it to Claude, or the Studio reads it too.')}}draw()</script>""")
print("PAGE", OUT / "index.html", len(rows))
