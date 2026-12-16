"""Click-to-star HTML gallery of a concept battery (runs in the images venv for PIL).

tools/local_ai/.venvs/images/bin/python -I tools/assets/picks_gallery.py reports/concepts/battery_<date> \
    [--cats hero,npc,mob,boss] [--picked H-001,N-003,...]
Writes <battery>/picks.html: one self-contained file (JPEG thumbnails inline). Earlier picks start starred
and carry a "picked before" badge; stars persist in the browser and "Copy my picks" copies the list.
"""
import argparse
import base64
import io
import json
from pathlib import Path

from PIL import Image

LETTERS = {"hero": "H", "npc": "N", "mob": "M", "boss": "B", "street": "S", "bg": "G", "object": "O", "fx": "F"}
NAMES = {"H": "Hero babes", "N": "NPC babes", "M": "Mobs", "B": "Bosses", "S": "Streets", "G": "Backgrounds",
         "O": "Objects", "F": "Pickups / FX"}

ap = argparse.ArgumentParser()
ap.add_argument("battery")
ap.add_argument("--cats", default="hero,npc,mob,boss")
ap.add_argument("--picked", default="")
a = ap.parse_args()
out = Path(a.battery)
cats = a.cats.split(",")
order = "".join(LETTERS[c] for c in cats)
recs = {}
for line in (out / "results.jsonl").read_text().splitlines():
    r = json.loads(line)
    if r["ok"] and r["category"] in cats and (out / r["category"] / f"{r['id']}.png").exists():
        recs[r["id"]] = r
items = []
for pid in sorted(recs, key=lambda k: (order.index(k[0]), k)):
    r = recs[pid]
    im = Image.open(out / r["category"] / f"{pid}.png").convert("RGB")
    im.thumbnail((520, 780))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=82)
    items.append({"id": pid, "tag": f"{r['engine']}{'+lora' if r['lora'] else ''} / {r['style']}",
                  "subj": r["subject"], "src": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()})
picked = [p for p in a.picked.split(",") if p]
HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Concept picks</title><style>
body{background:#141418;color:#ddd;font:14px -apple-system,sans-serif;margin:0;padding:12px}
h2{color:#ffc85a;margin:18px 4px 8px}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px}
.c{position:relative;background:#1f1f26;border-radius:8px;overflow:hidden;cursor:pointer;border:3px solid transparent}
.c.on{border-color:#ffc85a}
.c img{width:100%;display:block}
.c .l{padding:6px 8px}.c b{color:#ffc85a;font-size:16px}.c small{display:block;color:#999}
.s{position:absolute;top:6px;right:8px;font-size:28px;color:#fff8;text-shadow:0 1px 3px #000}
.c.on .s{color:#ffc85a}
.pb{position:absolute;top:8px;left:8px;background:#ffc85a;color:#111;font-size:11px;font-weight:700;padding:2px 6px;border-radius:4px}
#bar{position:sticky;top:0;background:#141418ee;padding:8px 4px;z-index:2;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
button{background:#ffc85a;border:0;border-radius:6px;padding:8px 14px;font-weight:600;cursor:pointer}
#picks{flex:1;min-width:240px;height:38px;background:#1f1f26;color:#ffc85a;border:1px solid #444;border-radius:6px;font:13px monospace;padding:6px}
#ok{color:#8f8}
</style></head><body>
<div id="bar"><button onclick="copyPicks()">Copy my picks</button><span id="n"></span><textarea id="picks" readonly onclick="this.select()"></textarea><span id="ok"></span></div>
<div id="root"></div>
<script>
const items = ITEMS, names = NAMES, order = ORDER, before = new Set(PICKED);
const key = "picks_" + location.pathname + "_" + [...before].join("") + "_" + items.length;
const on = new Set(JSON.parse(localStorage.getItem(key) || "null") || [...before]);
const root = document.getElementById("root");
for (const k of order) {
  const its = items.filter(i => i.id[0] === k); if (!its.length) continue;
  root.insertAdjacentHTML("beforeend", `<h2>${names[k]} (${its.length})</h2><div class="g" id="g${k}"></div>`);
  const g = document.getElementById("g" + k);
  for (const i of its) {
    const c = document.createElement("div"); c.className = "c" + (on.has(i.id) ? " on" : "");
    c.innerHTML = `<img src="${i.src}" loading="lazy"><div class="s">★</div>` +
      (before.has(i.id) ? `<div class="pb">picked before</div>` : "") +
      `<div class="l"><b>${i.id}</b><small>${i.tag}</small><small>${i.subj}</small></div>`;
    c.onclick = () => { on.has(i.id) ? on.delete(i.id) : on.add(i.id); c.classList.toggle("on"); upd(); };
    g.appendChild(c);
  }
}
function upd() { const l = [...on].sort(); localStorage.setItem(key, JSON.stringify(l));
  document.getElementById("n").textContent = l.length + " starred"; document.getElementById("picks").value = l.join(", "); }
function copyPicks() {
  // Clipboard API is often blocked in sandboxed previews: fall back to selecting the box + execCommand.
  const t = document.getElementById("picks"), ok = document.getElementById("ok");
  t.focus(); t.select(); t.setSelectionRange(0, t.value.length);
  let done = false; try { done = document.execCommand("copy"); } catch (e) {}
  if (!done && navigator.clipboard) navigator.clipboard.writeText(t.value).then(() => ok.textContent = "copied", () => {});
  ok.textContent = done ? "copied" : "selected: press Cmd+C / long-press Copy";
}
upd();
</script></body></html>"""
html = (HTML.replace("ITEMS", json.dumps(items)).replace("NAMES", json.dumps(NAMES))
        .replace("ORDER", json.dumps(order)).replace("PICKED", json.dumps(picked)))
(out / "picks.html").write_text(html)
print(f"{out / 'picks.html'}: {len(items)} images, {len(html) / 1e6:.1f} MB")
