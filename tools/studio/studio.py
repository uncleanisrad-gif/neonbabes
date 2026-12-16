#!/usr/bin/env python3
"""Neon Studio: a local web app for generating characters, backgrounds, props, edits, 3D shapes and motions with
the models already on this Mac, without going through Claude.

    python3 tools/studio/studio.py            (or double-click "Neon Studio.command" in the project folder)
    then open http://127.0.0.1:7860

Only listens on this computer (127.0.0.1). One GPU job at a time (shares tools/local_ai/runs/gpu.lock with every
other tool). The Z-Image model stays loaded between images of the same engine + LoRA, so only the first image of a
batch pays the load time; it is unloaded after 10 idle minutes. Every output lands in reports/studio/<date>/ with a
.json sidecar (prompt, seed, settings) so any image can be remixed or reproduced.
"""
import fcntl
import json
import mimetypes
import os
import queue
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.parse
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT / "tools/local_ai"
HERE = Path(__file__).resolve().parent
OUT = ROOT / "reports/studio"
OUT.mkdir(parents=True, exist_ok=True)
PY_IMAGES = AI / ".venvs/images/bin/python"
PY_HY = AI / "external/hunyuan3d-mlx/.venv/bin/python"
PY_MOTION = AI / ".venvs/motion/bin/python"
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
PORT = int(os.environ.get("STUDIO_PORT", "7860"))
IDLE_UNLOAD = 600

JOBS = {}          # id -> job dict
ORDER = []         # job ids, newest last
Q = queue.Queue()
LOCK = threading.Lock()


def presets():
    return json.loads((HERE / "presets.json").read_text())


def loras():
    """Every LoRA file under models/loras/<family>/, e.g. 'zimage/sk_anime_style_v1.0.safetensors'."""
    base = AI / "models/loras"
    return sorted(str(p.relative_to(base)) for p in base.glob("*/*.safetensors"))


def day_dir():
    d = OUT / datetime.now().strftime("%Y-%m-%d")
    d.mkdir(parents=True, exist_ok=True)
    return d


def new_name(kind, ext):
    return day_dir() / f"{datetime.now().strftime('%H%M%S')}_{kind}_{uuid.uuid4().hex[:5]}{ext}"


def env():
    e = os.environ.copy()
    e.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
             PYTORCH_ENABLE_MPS_FALLBACK="1", USE_HF_MODELS="0", HY3DGEN_MODELS=str(AI / "models/hy3dgen"),
             PYTHONPATH=str(AI / "external/hunyuan3d-mlx"))
    cores = str(os.cpu_count() or 8)
    for v in ("OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        e.setdefault(v, cores)
    return e


class GpuLock:
    def __enter__(self):
        (AI / "runs").mkdir(exist_ok=True)
        self.f = open(AI / "runs/gpu.lock", "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)

    def __exit__(self, *a):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()


# ---------------------------------------------------------------- persistent Z-Image worker
class ZWorker:
    def __init__(self):
        self.proc, self.key, self.last = None, None, 0

    def stop(self):
        if self.proc:
            try:
                self.proc.stdin.close()
                self.proc.wait(timeout=20)
            except Exception:
                self.proc.kill()
        self.proc, self.key = None, None

    def ensure(self, eng_name, eng, lora, scale, job):
        key = (eng_name, lora, round(float(scale), 2))
        if self.proc and self.proc.poll() is None and self.key == key:
            return
        self.stop()
        argv = ["--model", str(AI / eng["model"]), "--base-model", eng["base"], "--steps", str(eng["steps"]),
                "--quantize", "8"]
        if eng.get("guidance") is not None:
            argv += ["--guidance", str(eng["guidance"]), "--negative-prompt", ""]
        if lora:
            argv += ["--lora", str(AI / "models/loras" / lora), str(scale)]
        job["log"].append(f"loading {eng_name}{' + ' + lora if lora else ''} (first image is slower)")
        self.proc = subprocess.Popen([str(PY_IMAGES), "-I", str(HERE / "zimage_server.py"),
                                      json.dumps({"engine": eng["persistent"], "argv": argv})],
                                     cwd=AI, env=env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True)
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("image worker exited while loading the model")
            if line.startswith("{"):
                r = json.loads(line)
                if r.get("ready"):
                    job["log"].append(f"model loaded in {r['load_seconds']} s")
                    break
        self.key = key

    def run(self, payload):
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("image worker stopped")
            if line.startswith("{"):
                self.last = time.time()
                return json.loads(line)


ZW = ZWorker()


def idle_unloader():
    while True:
        time.sleep(30)
        if ZW.proc and Q.empty() and time.time() - ZW.last > IDLE_UNLOAD:
            with LOCK:
                ZW.stop()


# ---------------------------------------------------------------- prompt building
def build_prompt(p, s):
    cat = p["categories"].get(s.get("category", "free"), p["categories"]["free"])
    subject = s.get("subject", "").strip()
    parts = [cat["template"].format(x=subject).strip(" ,")]
    style = p["styles"].get(s.get("style", "none"), {}).get("text", "")
    extra = s.get("extra", "").strip()
    for x in (style, extra, cat.get("tail", "")):
        if x:
            parts.append(x)
    return ", ".join(x for x in parts if x)


def build_negative(p, s):
    neg = [s.get("negative", p["negative_base"]).strip(), p["negative_always"]]
    if s.get("keep_sfw", True):
        neg.append(p["negative_sfw"])
    return ", ".join(x for x in neg if x)


def sidecar(path, data):
    Path(str(path) + ".json").write_text(json.dumps(data, indent=1, ensure_ascii=False))


def run_cmd(job, argv, cwd, timeout=7200):
    job["log"].append("$ " + " ".join(Path(str(a)).name if i == 0 else str(a) for i, a in enumerate(argv))[:400])
    with GpuLock():
        r = subprocess.run([str(a) for a in argv], cwd=cwd, env=env(), capture_output=True, text=True,
                           timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout)[-1500:])
    return r.stdout


# ---------------------------------------------------------------- job kinds
def job_image(job):
    p, s = presets(), job["settings"]
    eng_name = s.get("engine", "turbo")
    eng = p["engines"][eng_name]
    lora = s.get("lora") or ""
    if lora and not lora.startswith(eng["lora_dir"] + "/"):
        job["log"].append(f"LoRA {lora} is for another model family; ignored")
        lora = ""
    scale = float(s.get("lora_scale", 0.7))
    w, h = (int(x) for x in s.get("size", p["sizes"][p["categories"].get(s.get("category"), {}).get("size", "portrait")]))
    prompt = s.get("prompt_override", "").strip() or build_prompt(p, s)
    neg = build_negative(p, s)
    steps = int(s.get("steps") or eng["steps"])
    count = max(1, min(int(s.get("count", 1)), 32))
    seed0 = int(s["seed"]) if str(s.get("seed", "")).strip().lstrip("-").isdigit() else random.randrange(1, 2**31)
    init = s.get("init_image")
    for i in range(count):
        if job.get("cancel"):
            job["log"].append("cancelled")
            break
        seed = seed0 + i
        out = new_name(s.get("category", "img"), ".png")
        t0 = time.time()
        if eng.get("persistent") and not init:
            with LOCK, GpuLock():
                ZW.ensure(eng_name, eng, lora, scale, job)
                r = ZW.run({"prompt": prompt, "seed": seed, "width": w, "height": h, "output": str(out),
                            "steps": steps, "negative": neg if eng.get("guidance") is not None else None})
            if not r.get("ok"):
                raise RuntimeError(r.get("error", "generation failed"))
        else:
            argv = [AI / eng["exe"], "--model", AI / eng["model"], "--base-model", eng["base"], "--quantize", "8",
                    "--steps", steps, "--prompt", prompt, "--seed", seed, "--width", w, "--height", h,
                    "--output", out]
            if eng.get("guidance") is not None:
                argv += ["--guidance", eng["guidance"], "--negative-prompt", neg]
            if lora:
                argv += ["--lora", AI / "models/loras" / lora, scale]
            if init:
                argv += ["--image-path", ROOT / init, "--image-strength", float(s.get("init_strength", 0.6))]
            with LOCK:
                ZW.stop()  # free memory for the one-off model
            run_cmd(job, argv, AI)
        meta = {"kind": "image", "prompt": prompt, "negative": neg, "seed": seed, "engine": eng_name, "lora": lora,
                "lora_scale": scale if lora else None, "size": [w, h], "steps": steps, "settings": s,
                "seconds": round(time.time() - t0, 1), "created": datetime.now().isoformat(timespec="seconds")}
        sidecar(out, meta)
        job["outputs"].append(str(out.relative_to(ROOT)))
        job["log"].append(f"image {i + 1}/{count} done in {meta['seconds']} s (seed {seed})")


def job_edit(job):
    s = job["settings"]
    src = ROOT / s["image"]
    out = new_name("edit", ".png")
    from PIL import Image  # noqa: only to read size; falls back to 1024
    try:
        w, h = Image.open(src).size
    except Exception:
        w, h = 1024, 1024
    scale = (1024 * 1024 / (w * h)) ** 0.5
    w, h = int(w * scale) // 16 * 16, int(h * scale) // 16 * 16
    with LOCK:
        ZW.stop()
    argv = [AI / ".venvs/images/bin/mflux-generate-qwen-edit", "--model", AI / "models/modelscope/Qwen-Image-Edit-2511",
            "--base-model", "qwen-image-edit", "--quantize", "8", "--steps", int(s.get("steps", 30)),
            "--guidance", float(s.get("guidance", 4.0)), "--image-paths", src, "--prompt", s["instruction"],
            "--seed", int(s.get("seed") or random.randrange(1, 2**31)), "--width", w, "--height", h, "--output", out]
    t0 = time.time()
    run_cmd(job, argv, AI)
    sidecar(out, {"kind": "edit", "source": s["image"], "instruction": s["instruction"], "settings": s,
                  "seconds": round(time.time() - t0, 1)})
    job["outputs"].append(str(out.relative_to(ROOT)))


def job_cutout(job):
    s = job["settings"]
    out = new_name("cutout", ".png")
    run_cmd(job, [PY_HY, ROOT / "tools/characters/rembg_cut.py", ROOT / s["image"], out], AI / "external/hunyuan3d-mlx")
    sidecar(out, {"kind": "cutout", "source": s["image"]})
    job["outputs"].append(str(out.relative_to(ROOT)))


def job_3d(job):
    s = job["settings"]
    src = ROOT / s["image"]
    with LOCK:
        ZW.stop()
    t0 = time.time()
    if s.get("engine3d") == "trellis2":
        work = new_name("trellis2", "")
        work.mkdir()
        argv = [sys.executable, ROOT / "tools/characters/trellis2_shape.py", work, src]
        job["log"].append("TRELLIS.2 shape (several minutes)")
        job["log"].append("$ trellis2_shape.py")
        r = subprocess.run([str(a) for a in argv], cwd=ROOT, env=env(), capture_output=True, text=True, timeout=7200)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-1500:])
        glbs = sorted(work.rglob("*.glb"))
        if not glbs:
            raise RuntimeError("TRELLIS.2 produced no mesh")
        out = glbs[0]
    else:
        out = new_name("hunyuan", ".glb")
        cut = new_name("cutout", ".png")
        run_cmd(job, [PY_HY, ROOT / "tools/characters/rembg_cut.py", src, cut], AI / "external/hunyuan3d-mlx")
        hy = AI / "external/hunyuan3d-mlx"
        seed = int(s.get("seed") or random.randrange(1, 2**31))
        shape = out if not s.get("paint") else new_name("hunyuan_shape", ".glb")
        run_cmd(job, [PY_HY, "main.py", "--seed", seed, "shape", "--image", cut, "--shape-preset",
                      s.get("preset", "mini-turbo"), "--output", shape], hy)
        if s.get("paint"):
            run_cmd(job, [PY_HY, "main.py", "--seed", seed, "paint", "--image", cut, "--mesh", shape,
                          "--paint-preset", "2.0-turbo", "--paint-diffusion-backend", "mlx",
                          "--paint-texture-size", 1024, "--output", out], hy)
    sidecar(out, {"kind": "3d", "source": s["image"], "settings": s, "seconds": round(time.time() - t0, 1)})
    job["outputs"].append(str(out.relative_to(ROOT)))
    # a quick turntable still so the gallery can show something
    prev = Path(str(out) + ".preview.png")
    try:
        subprocess.run([BLENDER, "-b", "--factory-startup", "--python", str(HERE / "glb_preview.py"), "--", str(out),
                        str(prev)], capture_output=True, timeout=300)
    except Exception:
        pass


def job_motion(job):
    s = job["settings"]
    frames = int(float(s.get("seconds", 4)) * 30)
    work = new_name("motion", "")
    (work / "prompts").mkdir(parents=True)
    text = re.sub(r"[#\n]", " ", s["text"]).strip()
    (work / "prompts/p.txt").write_text(f"{text}#{frames}#1\n")
    with LOCK:
        ZW.stop()
    hm = AI / "external/hy-motion"
    try:
        run_cmd(job, [PY_MOTION, "local_infer.py", "--model_path", "ckpts/tencent/HY-Motion-1.0", "--input_text_dir",
                      work / "prompts", "--output_dir", work, "--disable_rewrite", "--disable_duration_est",
                      "--num_seeds", int(s.get("takes", 2))], hm)
    except RuntimeError as e:
        if not list(work.glob("*.npz")):  # its HTML preview step can fail after the motion is saved
            raise e
    npz = sorted(work.glob("*.npz"))
    if not npz:
        raise RuntimeError("no motion was produced")
    for f in npz:
        sidecar(f, {"kind": "motion", "text": text, "frames": frames})
        job["outputs"].append(str(f.relative_to(ROOT)))
    job["log"].append("motion data saved (.npz, SMPL-X 52-joint). Retargeting onto a heroine is a Blender step.")


KINDS = {"image": job_image, "edit": job_edit, "cutout": job_cutout, "3d": job_3d, "motion": job_motion}


def worker():
    while True:
        jid = Q.get()
        job = JOBS[jid]
        if job.get("cancel"):
            job["status"] = "cancelled"
            continue
        job["status"], job["started"] = "running", time.time()
        try:
            KINDS[job["kind"]](job)
            job["status"] = "cancelled" if job.get("cancel") else "done"
        except Exception as e:
            job["status"], job["error"] = "failed", str(e)[-1500:]
            job["log"].append(traceback.format_exc()[-800:])
        job["finished"] = time.time()


# ---------------------------------------------------------------- gallery
def gallery(limit=400):
    items = []
    for f in sorted(OUT.rglob("*"), key=lambda p: p.stat().st_mtime, reverse=True):
        if f.suffix.lower() not in (".png", ".jpg", ".glb", ".npz") or f.name.endswith(".preview.png"):
            continue
        meta = {}
        side = Path(str(f) + ".json")
        if side.exists():
            try:
                meta = json.loads(side.read_text())
            except Exception:
                pass
        prev = Path(str(f) + ".preview.png")
        items.append({"path": str(f.relative_to(ROOT)), "kind": meta.get("kind", f.suffix[1:]), "meta": meta,
                      "preview": str(prev.relative_to(ROOT)) if prev.exists() else None,
                      "starred": (f.parent / ".stars").exists() and f.name in (f.parent / ".stars").read_text().split()})
        if len(items) >= limit:
            break
    return items


def toggle_star(rel):
    f = ROOT / rel
    st = f.parent / ".stars"
    names = set(st.read_text().split()) if st.exists() else set()
    names ^= {f.name}
    st.write_text("\n".join(sorted(names)))
    return f.name in names


def import_loras():
    """Move LoRA .safetensors from ~/Downloads (last 14 days, 5 MB-2 GB) into models/loras/<zimage|qwen>/ with a manifest entry."""
    import hashlib
    moved = []
    for f in sorted((Path.home() / "Downloads").glob("*.safetensors")):
        st = f.stat()
        if time.time() - st.st_mtime > 14 * 86400 or not 5e6 < st.st_size < 2e9:
            continue
        fam = "qwen" if "qwen" in f.name.lower() else "zimage"
        dest = AI / "models/loras" / fam / re.sub(r"[^\w.\-]", "_", f.name)
        if dest.exists():
            continue
        shutil.move(str(f), dest)
        man = dest.parent / "MANIFEST.json"
        rows = json.loads(man.read_text()) if man.exists() else []
        rows.append({"file": dest.name, "mb": round(st.st_size / 1e6, 1), "source": "owner download (~/Downloads)",
                     "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(), "imported": datetime.now().isoformat(timespec="seconds")})
        man.write_text(json.dumps(rows, indent=1, ensure_ascii=False))
        moved.append(f"{fam}/{dest.name}")
    return {"moved": moved}


def safe(rel):
    p = (ROOT / rel).resolve()
    if not str(p).startswith(str(ROOT.resolve()) + "/"):
        raise PermissionError(rel)
    return p


# ---------------------------------------------------------------- HTTP
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        try:
            if u.path == "/":
                return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path == "/api/config":
                p = presets()
                return self.send(200, {"presets": p, "loras": loras()})
            if u.path == "/api/jobs":
                return self.send(200, [dict(JOBS[j], log=JOBS[j]["log"][-12:]) for j in ORDER[-60:]][::-1])
            if u.path == "/api/gallery":
                return self.send(200, gallery())
            if u.path == "/api/prompt":
                s = json.loads(q.get("s", "{}"))
                p = presets()
                return self.send(200, {"prompt": build_prompt(p, s), "negative": build_negative(p, s)})
            if u.path == "/file":
                f = safe(q["p"])
                return self.send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "application/octet-stream")
            return self.send(404, {"error": "not found"})
        except Exception as e:
            return self.send(500, {"error": str(e)})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        try:
            if u.path == "/api/upload":
                name = re.sub(r"[^\w.\-]", "_", self.headers.get("X-Filename", "upload.png"))
                d = day_dir() / "uploads"
                d.mkdir(exist_ok=True)
                f = d / f"{uuid.uuid4().hex[:5]}_{name}"
                f.write_bytes(raw)
                return self.send(200, {"path": str(f.relative_to(ROOT))})
            body = json.loads(raw or b"{}")
            if u.path == "/api/submit":
                kind = body["kind"]
                if kind not in KINDS:
                    return self.send(400, {"error": "unknown kind"})
                jid = uuid.uuid4().hex[:8]
                JOBS[jid] = {"id": jid, "kind": kind, "settings": body.get("settings", {}), "status": "queued",
                             "outputs": [], "log": [], "created": time.time()}
                ORDER.append(jid)
                Q.put(jid)
                return self.send(200, {"id": jid})
            if u.path == "/api/cancel":
                JOBS[body["id"]]["cancel"] = True
                return self.send(200, {"ok": True})
            if u.path == "/api/star":
                return self.send(200, {"starred": toggle_star(body["path"])})
            if u.path == "/api/reveal":
                subprocess.run(["open", "-R", str(safe(body["path"]))])
                return self.send(200, {"ok": True})
            if u.path == "/api/open_folder":
                subprocess.run(["open", str(day_dir())])
                return self.send(200, {"ok": True})
            if u.path == "/api/import_loras":
                return self.send(200, import_loras())
            if u.path == "/api/unload":
                with LOCK:
                    ZW.stop()
                return self.send(200, {"ok": True})
            return self.send(404, {"error": "not found"})
        except Exception as e:
            return self.send(500, {"error": str(e)})


def main():
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=idle_unloader, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Neon Studio on http://127.0.0.1:{PORT}  (outputs: {OUT})", flush=True)
    if "--no-browser" not in sys.argv:
        subprocess.Popen(["open", f"http://127.0.0.1:{PORT}"])
    try:
        srv.serve_forever()
    finally:
        ZW.stop()


if __name__ == "__main__":
    main()
