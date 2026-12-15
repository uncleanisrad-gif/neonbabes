#!/usr/bin/env python3
"""Download model files from ModelScope (fast from mainland China), resumable and SHA-256 checked.

Usage: fetch_modelscope.py REPO DEST [--include PREFIX ...]
  REPO     ModelScope id, e.g. Tongyi-MAI/Z-Image-Turbo
  DEST     local folder (keep under tools/local_ai/models/, which git ignores)
  PREFIX   only files whose path starts with one of these (default: all files)

Writes DEST/modelscope_manifest.json with repo, file revisions, sizes and hashes.
Standard library only. Files already present with the right hash are skipped.
"""
import argparse
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://www.modelscope.cn/api/v1/models/{repo}/repo/files?Recursive=true"
FILE = "https://www.modelscope.cn/models/{repo}/resolve/master/{path}"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def fetch(url, part, size, tries=5):
    for attempt in range(1, tries + 1):
        have = part.stat().st_size if part.exists() else 0
        if have >= size:
            return
        req = urllib.request.Request(url, headers={"Range": f"bytes={have}-", "User-Agent": "neonbabes-fetch"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if r.status == 206 else "wb") as out:
                while chunk := r.read(1 << 22):
                    out.write(chunk)
            return
        except OSError as exc:
            print(f"  retry {attempt}/{tries}: {exc}", flush=True)
            time.sleep(min(30, 2 ** attempt))
    raise RuntimeError(f"gave up on {url}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("repo")
    p.add_argument("dest")
    p.add_argument("--include", nargs="*", default=[])
    a = p.parse_args()
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(API.format(repo=a.repo), timeout=60) as r:
        files = [f for f in json.load(r)["Data"]["Files"] if f.get("Type") != "tree"]
    if a.include:
        files = [f for f in files if any(f["Path"].startswith(p) for p in a.include)]
    total = sum(f["Size"] for f in files)
    print(f"{a.repo}: {len(files)} files, {total / 1e9:.2f} GB", flush=True)
    started, done = time.monotonic(), 0
    for f in files:
        target = dest / f["Path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        want = f.get("Sha256") or ""
        if not (target.exists() and target.stat().st_size == f["Size"] and (not want or sha256(target) == want)):
            part = target.with_name(target.name + ".part")
            url = FILE.format(repo=a.repo, path=urllib.parse.quote(f["Path"]))
            fetch(url, part, f["Size"])
            got = sha256(part)
            if want and got != want:
                part.unlink()
                sys.exit(f"hash mismatch for {f['Path']}: {got} != {want}")
            part.replace(target)
        done += f["Size"]
        rate = done / max(1e-6, time.monotonic() - started) / 1e6
        print(f"  ok {f['Path']} ({done / 1e9:.2f}/{total / 1e9:.2f} GB, {rate:.1f} MB/s avg)", flush=True)
    manifest = {"source": "modelscope", "repo": a.repo, "include": a.include,
                "fetched_seconds": round(time.monotonic() - started, 1),
                "files": [{k: f.get(k) for k in ("Path", "Size", "Sha256", "Revision")} for f in files]}
    (dest / "modelscope_manifest.json").write_text(json.dumps(manifest, indent=2))
    print("done:", dest)


if __name__ == "__main__":
    main()
