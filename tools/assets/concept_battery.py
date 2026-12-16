#!/usr/bin/env python3
"""2D concept battery: N concepts per category, mixed models and styles, numbered contact sheets.

python3 tools/assets/concept_battery.py [--per 100] [--only hero,npc] [--out reports/concepts/battery_<date>]

Images are made in waves of 25 per category (every category gets a sheet before any gets a second), so the
owner can start choosing early. Restartable: existing images are skipped. Every image is logged in
results.jsonl (id, category, engine, style, lora, prompt, seed, size, seconds, sha256). Sheets are 5x5 grids
labelled with the pick number (e.g. H-017) and a short engine/style tag. Holds the GPU lock per image.
"""
import argparse
import fcntl
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT / "tools/local_ai"
PY = AI / ".venvs/images/bin/python"

ENGINES = {  # name: (exe, model, base-model, steps, guidance)
    "turbo": (".venvs/images/bin/mflux-generate-z-image-turbo", "models/modelscope/Z-Image-Turbo", "z-image-turbo", 9, None),
    "zbase": (".venvs/images/bin/mflux-generate-z-image", "models/modelscope/Z-Image", "z-image", 30, 4.0),
    "qwen": (".venvs/images/bin/mflux-generate-qwen", "models/modelscope/Qwen-Image-2512", "qwen-image", 30, 4.0),
}
# Ten-slot cycle per category: 6 turbo (2 with the anime LoRA), 2 Z-Image base, 2 Qwen-Image (1 with LoRA).
MIX = [("turbo", "zlora")] * 9 + [("zbase", "zlora")]
# v3 mix (2026-12-16, owner picks on 67): Turbo+anime LoRA 11/26 starred (5/18 since v2), Turbo alone 2/24
# (0/6 since v2), Z-Image base 2/10, Qwen 0/7 -> LoRA on everything; one slot keeps testing it on Z-Image base.
# v1 mix: 6 Turbo (2 +LoRA) / 2 base / 2 Qwen (1 +LoRA). v2 mix: 7 of 10 with LoRA, no Qwen.
LORAS = {"zlora": ("models/loras/zimage/sk_anime_style_v1.0.safetensors", 0.7),
         "qlora": ("models/loras/qwen/qwen-anime.safetensors", 0.8)}

# v3 style cycle: OVA starred 7/15 (incl. ova2), marker 3/11, cel 2/8, jrpg 2/12 -> OVA on 3 of 5 slots.
STYLE_CYCLE = ["ova", "marker", "ova2", "cel", "ova"]
STYLES = {  # v2: owner picked ova 3/5, cel 2/4, marker 2/5, jrpg 2/6, ps2 1/5; ink/synth/toon 0/15 -> dropped
    "ova": "1990s anime OVA style, hand-painted cels, soft film grain",
    "cel": "cel-shaded anime game art, clean bold lineart, flat colour regions, crisp",
    "marker": "professional game concept art, marker and gouache rendering",
    "jrpg": "semi-realistic JRPG CG render, soft rim light, detailed materials",
    "ova2": "late-1990s anime film key art, painted cels, muted neon night palette",
}
NEG = "blurry, lowres, deformed hands, extra limbs, extra fingers, cropped, text, watermark, logo, child, nsfw"
CHAR_TAIL = "full body from head to feet, standing, front view, plain light grey background, single character"
OBJ_TAIL = "single object, centred, plain light grey background, no scenery"

CATS = {
    "hero": ("H", (832, 1248), CHAR_TAIL, "original adult anime heroine, mature feminine woman in her late twenties, playable action character, {x}", [
        "cyberpunk courier in cropped jacket and shorts", "katana-wielding ronin woman in long coat",
        "twin-pistol gunslinger in a qipao-inspired dress", "street brawler with taped fists and tank top",
        "hacker in an oversized hoodie and visor", "rain-soaked detective in a trench coat",
        "acrobatic thief in a bodysuit with a utility belt", "elegant heiress in a slit evening gown and boots",
        "biker woman in a leather racing suit", "shrine maiden turned cyborg with a glowing arm"]),
    "npc": ("N", (832, 1248), CHAR_TAIL, "original adult anime woman, mature feminine woman in her late twenties, friendly city NPC, {x}", [
        "noodle stall cook with an apron", "bartender in a vest and bow tie", "mechanic in overalls with a wrench",
        "street musician with a guitar", "nightclub host in a sequined dress", "nurse in a futuristic uniform",
        "shopkeeper in a cardigan with glasses", "fortune teller in layered scarves", "office worker with umbrella",
        "arcade attendant in a branded jacket"]),
    "mob": ("M", (832, 1248), CHAR_TAIL, "enemy grunt for an action game, {x}", [
        "punk gang member with a bat", "riot police with shield", "masked ninja assassin", "cyborg thug with a metal jaw",
        "corporate security guard with a stun baton", "street samurai with a short blade", "hulking brute with mechanical arms",
        "drone-controller hacker with a tablet", "biker gang member with chains", "android soldier in white armour"]),
    "boss": ("B", (832, 1248), CHAR_TAIL, "imposing boss character for an action game, {x}", [
        "yakuza boss in a white suit with a giant cyber arm", "towering mech-suited corporate enforcer",
        "dragon-tattooed crime queen with a whip", "ancient samurai android with glowing blade",
        "mutated scientist with tentacle cables", "masked general in heavy black armour",
        "neon oni demon with horns of light", "twin-sword dancer assassin queen", "giant spider tank with a pilot",
        "rogue AI in a holographic body"]),
    "street": ("S", (1248, 832), "", "side-scrolling game level view of a rain-soaked neon city street at night, {x}", [
        "narrow alley with hanging signs and steam vents", "market street with food stalls and lanterns",
        "elevated walkway between apartment towers", "subway station platform", "rooftop with water tanks and antennas",
        "harbour docks with cranes and containers", "back street with fire escapes and dumpsters",
        "shopping arcade with glowing shutters", "bridge over a canal", "temple gate squeezed between skyscrapers"]),
    "bg": ("G", (1248, 832), "", "distant background painting for a 2.5D game, no characters, {x}", [
        "megacity skyline at night with fog", "mountain of towers lit by neon billboards",
        "harbour at dawn with cargo ships", "highway interchange in the rain", "giant hologram over rooftops",
        "industrial district with smokestacks", "floating advertisement blimps over the city",
        "flooded lower city with reflections", "train line crossing the skyline", "storm clouds over a neon bay"]),
    "object": ("O", (1024, 1024), OBJ_TAIL, "game prop, {x}", [
        "wooden crate with metal corners", "vending machine with glowing panel", "street lamp", "traffic barrier",
        "neon shop sign", "rubbish bin", "air-conditioner unit", "phone booth", "fire hydrant", "newspaper stand",
        "motorbike", "compact hatchback car", "water tank on legs", "metro ticket gate", "food stall cart"]),
    "fx": ("F", (1024, 1024), OBJ_TAIL, "game pickup or effect icon, {x}", [
        "health canister glowing green", "energy cell with cyan glow", "golden coin with a neon rim",
        "key card", "ammo box", "shield power-up orb", "data chip", "explosive barrel", "treasure chest", "medkit"]),
}


def plan(per):
    """Deterministic list of (cat, n, engine, lora, style, subject, seed)."""
    out = {}
    for cat, (_, _, _, _, subjects) in CATS.items():
        rng = random.Random(f"battery-{cat}")
        styles = list(STYLES)
        rows = []
        for n in range(1, per + 1):
            eng, lora = MIX[(n - 1) % len(MIX)]
            style = STYLE_CYCLE[(n - 1 + (n - 1) // len(STYLE_CYCLE)) % len(STYLE_CYCLE)]
            subj = subjects[(n * 7 + (n - 1) // len(subjects)) % len(subjects)]
            rows.append((cat, n, eng, lora, style, subj, rng.randrange(1, 2**31)))
        out[cat] = rows
    return out


def generate(row, out):
    cat, n, eng, lora, style, subj, seed = row
    letter, (w, h), tail, tmpl, _ = CATS[cat]
    pid = f"{letter}-{n:03d}"
    png = out / cat / f"{pid}.png"
    if png.exists():
        return None
    png.parent.mkdir(parents=True, exist_ok=True)
    prompt = ", ".join(p for p in (tmpl.format(x=subj), STYLES[style], tail) if p)
    exe, model, base, steps, guidance = ENGINES[eng]
    argv = [str(AI / exe), "--model", str(AI / model), "--base-model", base, "--prompt", prompt,
            "--seed", str(seed), "--width", str(w), "--height", str(h), "--steps", str(steps),
            "--quantize", "8", "--output", str(png)]
    if guidance is not None:
        argv += ["--guidance", str(guidance), "--negative-prompt", NEG]
    if lora:
        argv += ["--lora", str(AI / LORAS[lora][0]), str(LORAS[lora][1])]
    env = {"HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "PATH": "/usr/bin:/bin:/opt/homebrew/bin"}
    with open(AI / "runs/gpu.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        t0 = time.monotonic()
        r = subprocess.run(argv, cwd=AI, env=env, capture_output=True, text=True, timeout=3600)
        secs = round(time.monotonic() - t0, 1)
    ok = r.returncode == 0 and png.exists()
    rec = {"id": pid, "category": cat, "engine": eng, "lora": lora, "style": style, "subject": subj,
           "prompt": prompt, "seed": seed, "size": [w, h], "seconds": secs, "ok": ok,
           "sha256": hashlib.sha256(png.read_bytes()).hexdigest() if ok else None,
           "error": None if ok else (r.stderr or r.stdout)[-600:]}
    with open(out / "results.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"[{pid}] {eng}{'+' + lora if lora else ''} {style} ok={ok} {secs}s", flush=True)
    return rec


def build(row, out):
    cat, n, eng, lora, style, subj, seed = row
    letter, (w, h), tail, tmpl, _ = CATS[cat]
    pid = f"{letter}-{n:03d}"
    prompt = ", ".join(p for p in (tmpl.format(x=subj), STYLES[style], tail) if p)
    return pid, out / cat / f"{pid}.png", prompt, w, h


def generate_batch(rows, out):
    """Generate rows sharing one (engine, lora) in a single persistent worker: one model load per batch."""
    cat0, _, eng, lora, *_ = rows[0]
    exe, model, base, steps, guidance = ENGINES[eng]
    argv = ["--model", str(AI / model), "--base-model", base, "--steps", str(steps), "--quantize", "8"]
    if guidance is not None:
        argv += ["--guidance", str(guidance), "--negative-prompt", NEG]
    if lora:
        argv += ["--lora", str(AI / LORAS[lora][0]), str(LORAS[lora][1])]
    jobs, meta = [], {}
    for row in rows:
        pid, png, prompt, w, h = build(row, out)
        png.parent.mkdir(parents=True, exist_ok=True)
        jobs.append({"prompt": prompt, "seed": row[6], "width": w, "height": h, "output": str(png)})
        meta[str(png)] = (row, pid, prompt, w, h)
    spec = out / f"_batch_{eng}_{lora}.json"
    spec.write_text(json.dumps({"engine": eng, "argv": argv, "jobs": jobs}))
    env = {"HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1", "PATH": "/usr/bin:/bin:/opt/homebrew/bin"}
    with open(AI / "runs/gpu.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        proc = subprocess.Popen([str(PY), "-I", str(ROOT / "tools/assets/zimage_worker.py"), str(spec)], cwd=AI,
                                env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        for line in proc.stdout:
            if not line.startswith("{"):
                continue
            r = json.loads(line)
            row, pid, prompt, w, h = meta[r["output"]]
            cat, n, eng, lora, style, subj, seed = row
            ok = r["ok"] and Path(r["output"]).exists()
            rec = {"id": pid, "category": cat, "engine": eng, "lora": lora, "style": style, "subject": subj,
                   "prompt": prompt, "seed": seed, "size": [w, h], "seconds": r["seconds"], "ok": ok,
                   "worker": True, "load_seconds": r.get("load_seconds"),
                   "sha256": hashlib.sha256(Path(r["output"]).read_bytes()).hexdigest() if ok else None,
                   "error": r.get("error")}
            with open(out / "results.jsonl", "a") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"[{pid}] {eng}{'+' + lora if lora else ''} {style} ok={ok} {r['seconds']}s"
                  + (f" (load {r['load_seconds']}s)" if r.get("load_seconds") else ""), flush=True)
        proc.wait()


SHEET = r'''
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
out, cat, first, last = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
recs = {}
for line in (out / "results.jsonl").read_text().splitlines():
    r = json.loads(line)
    if r["category"] == cat and r["ok"]:
        recs[r["id"]] = r
letter = next(iter(recs))[0] if recs else "?"
ids = [f"{letter}-{n:03d}" for n in range(first, last + 1)]
w, h = Image.open(out / cat / f"{next(iter(recs))}.png").size
tw = 360; th = round(tw * h / w); lab = 44; cols = 5
big = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 26)
small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 15)
rows = (len(ids) + cols - 1) // cols
sheet = Image.new("RGB", (cols * tw, rows * (th + lab)), (18, 18, 22)); d = ImageDraw.Draw(sheet)
for i, pid in enumerate(ids):
    x, y = (i % cols) * tw, (i // cols) * (th + lab)
    r = recs.get(pid)
    if r:
        im = Image.open(out / cat / f"{pid}.png").convert("RGB").resize((tw, th), Image.LANCZOS)
        sheet.paste(im, (x, y))
        tag = r["engine"] + ("+lora" if r["lora"] else "") + " / " + r["style"]
    else:
        tag = "missing"
    d.text((x + 8, y + th + 6), pid, fill=(255, 200, 90), font=big)
    d.text((x + 120, y + th + 14), tag, fill=(190, 190, 200), font=small)
sheet.save(out / f"sheet_{cat}_{first:03d}-{last:03d}.png")
print(out / f"sheet_{cat}_{first:03d}-{last:03d}.png")
'''


def sheet(out, cat, first, last):
    r = subprocess.run([str(PY), "-I", "-c", SHEET, str(out), cat, str(first), str(last)],
                       capture_output=True, text=True)
    print("sheet:", (r.stdout or r.stderr).strip()[-300:], flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per", type=int, default=100)
    ap.add_argument("--wave", type=int, default=25)
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default=str(ROOT / f"reports/concepts/battery_{time.strftime('%Y%m%d')}"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logged = {json.loads(l)["id"] for l in (out / "results.jsonl").read_text().splitlines()} \
        if (out / "results.jsonl").exists() else set()
    for png in out.glob("*/*.png"):
        if png.stem not in logged:
            png.unlink()  # orphan from an interrupted batch: no settings record, so regenerate it
    rows = plan(a.per)
    cats = [c for c in CATS if not a.only or c in a.only.split(",")]
    (out / "plan.json").write_text(json.dumps({"per": a.per, "wave": a.wave, "categories": cats,
                                               "mix": MIX, "loras": LORAS, "styles": STYLES}, indent=1))
    for start in range(0, a.per, a.wave):
        for cat in cats:
            todo = [r for r in rows[cat][start:start + a.wave] if not build(r, out)[1].exists()]
            groups = {}
            for r in todo:
                groups.setdefault((r[2], r[3]), []).append(r)
            for (eng, lora), grp in groups.items():
                if eng in ("turbo", "zbase"):
                    generate_batch(grp, out)
                else:
                    for r in grp:
                        generate(r, out)
            sheet(out, cat, start + 1, min(a.per, start + a.wave))
    print("done:", out)


if __name__ == "__main__":
    main()
