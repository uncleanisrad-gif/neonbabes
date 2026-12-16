"""Make a single-file copy of a lora_gallery page (previews embedded, clipboard fallback) and a numbered contact sheet.
images-venv python -I tools/studio/lora_standalone.py DIR"""
import base64, json, re, sys
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
D = Path(sys.argv[1]); s = (D / "index.html").read_text()
def emb(m):
    im = Image.open(D / m.group(1)).convert("RGB"); im.thumbnail((420, 640)); b = BytesIO(); im.save(b, "JPEG", quality=82)
    return 'src="data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode() + '"'
s = re.sub(r'src="(img/[^"]+)"', emb, s)
s = re.sub(r"function copyPicks\(\)\{.*?\}draw\(\)", lambda m: (
    "function pickText(){const c=[...document.querySelectorAll('.card')];return 'LoRA picks: '+c.map((e,i)=>s.has(e.dataset.key)?(i+1)+' '+e.querySelector('b').textContent.replace(/^\\d+\\. /,''):null).filter(Boolean).join('; ')}"
    "function copyPicks(){const t=pickText(),box=document.getElementById('out');box.style.display='block';box.value=t;box.focus();box.select();"
    "let ok=false;try{ok=document.execCommand('copy')}catch(e){}"
    "document.getElementById('msg').textContent=ok?'Copied. Paste it to Claude.':'Select the text below and copy it (Cmd+C).'}draw()"), s, flags=re.S)
s = s.replace('<span id=n></span></div>', '<span id=n></span> <span id=msg style="color:#ffc94d"></span><textarea id=out readonly style="display:none;width:100%;height:60px;margin-top:6px;background:#22222b;color:#fff;border:1px solid #555"></textarea></div>')
s = s.replace("const K='lora_picks'", "const K='lora_picks_" + D.name + "'")
(D / "picks_standalone.html").write_text(s)
rows = json.loads((D / "candidates.json").read_text()); W, H = 300, 400; n = (len(rows) + 4) // 5
S = Image.new("RGB", (W * 5, (H + 34) * n), (22, 22, 28)); d = ImageDraw.Draw(S)
for k, r in enumerate(rows):
    x, y = (k % 5) * W, (k // 5) * (H + 34)
    if r["pics"]:
        im = Image.open(D / r["pics"][0]).convert("RGB"); im.thumbnail((W - 6, H - 6)); S.paste(im, (x + 3 + (W - 6 - im.width) // 2, y + 3))
    d.text((x + 6, y + H + 2), f"{k + 1}. {r['name'][:38]}", fill=(255, 215, 110)); d.text((x + 6, y + H + 16), r["why"][:44], fill=(190, 190, 200))
S.save(D / "sheet.png"); print(D, len(s) // 1024, "KB")
