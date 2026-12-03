#!/usr/bin/env python3
"""Render the images of the web UI's Examples page from docs/SD-GEN-PROMPTS.md.

Re-reads the prompts into webui/static/examples.json (webui/build_examples.py), renders every
example that has no image yet with cli/sd_gen.py against the running sd-server, and
writes compressed copies to webui/static/examples/<category>/<name>.webp (animations:
<name>.gif). Full-size PNGs are kept in gen/examples-src/ (not in git) so edit examples
can use them as input. Rebuilds examples.json at the end.

usage: scripts/render_examples.py [--only NAME ...] [--category SLUG] [--model ID] [--redo] [--dry-run]
"""
import argparse
import json
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATIC = ROOT / "webui" / "static"
OUT = STATIC / "examples"
SRC = ROOT / "gen" / "examples-src"
SD_GEN = ROOT / "cli" / "sd_gen.py"


def webp(png, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(png),
                    "-c:v", "libwebp", "-quality", "82", "-compression_level", "6", str(dest)], check=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", help="output names (e.g. basics-lake.png) to render")
    ap.add_argument("--category", help="only this category slug, e.g. 01-basics")
    ap.add_argument("--model", help="only examples made with this model id")
    ap.add_argument("--redo", action="store_true", help="render again even if an image exists")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not shutil.which("ffmpeg"): sys.exit("ffmpeg is required")
    # Rebuild first, so edited prompts and seeds are what gets rendered
    subprocess.run([sys.executable, "-I", str(ROOT / "webui" / "build_examples.py")], check=True, stdout=subprocess.DEVNULL)
    examples = json.loads((STATIC / "examples.json").read_text())
    SRC.mkdir(parents=True, exist_ok=True)

    def wanted(e):
        if a.only and e["file"] not in a.only: return False
        if a.category and e["category"] != a.category: return False
        if a.model and e.get("model") != a.model: return False
        return a.redo or not e.get("image")

    todo = [e for e in examples if wanted(e)]
    # images before animations: a GIF is assembled from frames rendered as image examples
    todo.sort(key=lambda e: e["kind"] == "animation")
    print(f"{len(todo)} to render")
    t_all, failed = time.time(), []
    for n, e in enumerate(todo, 1):
        stem = pathlib.PurePath(e["file"]).stem
        dest_dir = OUT / e["category"]
        if e["kind"] == "animation":
            frames = [SRC / pathlib.PurePath(f).name for f in e["frame_files"]]
            missing = [f.name for f in frames if not f.exists()]
            if missing: print(f"[{n}/{len(todo)}] {e['file']}: frames missing {missing}"); failed.append(e["file"]); continue
            args = shlex.split(e["ffmpeg"])[1:]
            args[-1] = str(dest_dir / f"{stem}.gif")
            print(f"[{n}/{len(todo)}] {e['file']} <- {len(frames)} frames")
            if not a.dry_run:
                dest_dir.mkdir(parents=True, exist_ok=True)
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], cwd=SRC, check=True)
            continue
        png = SRC / f"{stem}.png"
        cmd = [sys.executable, "-I", str(SD_GEN), e["prompt"], str(png), "-m", e["model"], "-r", e["size"],
               "-s", str(e["steps"]), "-c", str(e["cfg"]), "-S", str(e["seed"])]
        if e.get("input"):
            inp = SRC / f"{pathlib.PurePath(e['input']).stem}.png"
            if not inp.exists() and e.get("input_image"):   # rebuild a PNG input from its shipped WebP
                subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i",
                                str(STATIC / e["input_image"]), str(inp)], check=True)
            if not inp.exists() and not a.dry_run:
                print(f"[{n}/{len(todo)}] {e['file']}: input {inp.name} not rendered"); failed.append(e["file"]); continue
            cmd += ["-i", str(inp)]
        print(f"[{n}/{len(todo)}] {e['category']}/{e['file']} ({e['model']}, {e['size']})", flush=True)
        if a.dry_run: continue
        t = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print("    failed:", (r.stderr or r.stdout).strip().splitlines()[-1:]); failed.append(e["file"]); continue
        webp(png, dest_dir / f"{stem}.webp")
        print(f"    {time.time() - t:.0f}s, {(dest_dir / f'{stem}.webp').stat().st_size // 1024} KB", flush=True)
    print(f"done in {(time.time() - t_all) / 60:.1f} min" + (f", failed: {failed}" if failed else ""))
    if not a.dry_run:
        subprocess.run([sys.executable, "-I", str(ROOT / "webui" / "build_examples.py")], check=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
