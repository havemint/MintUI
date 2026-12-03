#!/usr/bin/env python3
"""Build static/examples.json from ../docs/SD-GEN-PROMPTS.md.

Each "---"-separated section of the prompts file is run through a *restricted*
bash (`bash -r`) where `sd-gen` and `ffmpeg` are stubs that only print their
arguments. Loops, $STYLE variables and filename expressions expand exactly as
they would for real, but nothing is generated, nothing touches the network,
and commands given by path (e.g. ~/sd-cpp/build/bin/sd-cli) are refused.
PATH only contains a few text tools (tr, cut, seq, …).

`ffmpeg … -i f%02d.png … out.gif` lines become animation examples made of the
frames generated earlier in the same section.
"""
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
PROMPTS = ROOT / "docs" / "SD-GEN-PROMPTS.md"
GEN = ROOT / "gen"
OUT = HERE / "static" / "examples.json"
BASH = shutil.which("bash") or "/bin/bash"
SAFE_TOOLS = ["tr", "cut", "seq", "sed", "head", "tail", "printf", "basename", "expr"]

STUBS = r'''
sd-gen() { printf '\x1eCMD'; printf '\x1f%s' "$@"; printf '\n'; }
ffmpeg() { printf '\x1eFFMPEG'; printf '\x1f%s' "$@"; printf '\n'; }
mkdir() { :; }
ssh() { :; }
echo() { if [ "$1" = "==" ]; then :; else builtin echo "$@"; fi; }
__title() { printf '\x1eTITLE\x1f%s\n' "$1"; }
'''


def parse_args(argv):
    o = {"prompt": "", "file": "", "size": "768x768", "steps": 4, "cfg": 1.0,
         "seed": -1, "input": None}
    pos = []
    it = iter(argv)
    for a in it:
        if a in ("-i", "--image"): o["input"] = next(it)
        elif a in ("-o", "--out"): o["file"] = next(it)
        elif a in ("-r", "--size"): o["size"] = next(it)
        elif a in ("-s", "--steps"): o["steps"] = int(next(it))
        elif a in ("-c", "--cfg"): o["cfg"] = float(next(it))
        elif a in ("-S", "--seed"): o["seed"] = int(next(it))
        elif a in ("-H", "--host"): next(it)
        else: pos.append(a)
    o["prompt"] = pos[0] if pos else ""
    if len(pos) > 1 and not o["file"]: o["file"] = pos[1]
    return o


def parse_ffmpeg(argv):
    o = {"fps": 10, "pattern": None, "out": argv[-1] if argv else ""}
    it = iter(argv)
    for a in it:
        if a in ("-framerate", "-r"): o["fps"] = float(next(it))
        elif a == "-i": o["pattern"] = next(it)
    return o


class Finder:
    """Map an output filename to its image in gen/. The first example that
    names a file claims it, so a later section reusing "s1.png" doesn't
    borrow the earlier section's image."""
    def __init__(self):
        self.index = {}
        for p in sorted(GEN.rglob("*")):
            if p.is_file() and p.suffix.lower() in (".png", ".gif", ".jpg", ".webp"):
                self.index.setdefault(p.name, str(p.relative_to(ROOT)))
        self.claimed = set()

    def claim(self, name):
        base = pathlib.PurePath(name).name
        if base in self.claimed: return None
        self.claimed.add(base)
        return self.index.get(base)

    def lookup(self, name):  # for inputs: no claiming
        return self.index.get(pathlib.PurePath(name).name) if name else None


def web_ui_images():
    """prompt -> newest image made in the web UI (gen/web-ui/history.jsonl), so
    examples that were never saved under their CLI filename still get a picture."""
    hist, out = GEN / "web-ui" / "history.jsonl", {}
    if hist.exists():
        for ln in hist.read_text().splitlines():
            try: r = json.loads(ln)
            except ValueError: continue
            if r.get("kind") == "animation" or r.get("frame_of"): continue
            if (ROOT / r.get("file", "")).exists(): out[(r.get("prompt") or "").strip()] = r["file"]
    return out


def run_section(script, safebin):
    env = {"PATH": str(safebin), "HOME": "/nonexistent", "LANG": "C.UTF-8"}
    res = subprocess.run([BASH, "--norc", "--noprofile", "-r", "-c", script],
                         capture_output=True, text=True, timeout=30, env=env, cwd=safebin)
    return res.stdout


def main():
    text = PROMPTS.read_text()
    sections = [s for s in re.split(r"^---\s*$", text, flags=re.M) if s.strip()]
    finder = Finder()
    from_ui = web_ui_images()
    examples, prev_prompt = [], ""
    with tempfile.TemporaryDirectory() as tmp:
        safebin = pathlib.Path(tmp)
        for t in SAFE_TOOLS:
            if shutil.which(t): os.symlink(shutil.which(t), safebin / t)
        for si, sec in enumerate(sections):
            lines = []
            for ln in sec.splitlines():
                m = re.match(r"^#\s*(.+)$", ln)
                lines.append("__title " + shlex.quote(m.group(1).strip().strip("-").strip()) if m else ln)
            out = run_section(STUBS + "\n".join(lines), safebin)
            title, section_items = None, []
            for rec in out.split("\x1e"):
                if not rec.strip(): continue
                parts = rec.split("\n", 1)[0].split("\x1f")   # one record per line; ignore other output (echo etc.)
                kind = parts[0]
                if kind == "TITLE":
                    title = parts[1]; continue
                if kind == "CMD":
                    o = parse_args(parts[1:])
                    if o["prompt"].startswith("<same prompt"):
                        o["prompt"] = prev_prompt
                        o["note"] = "Same prompt as the previous example, with --steps 8"
                    prev_prompt = o["prompt"]
                    img = finder.claim(o["file"])
                    if not img and o["prompt"].strip() in from_ui:
                        img = from_ui[o["prompt"].strip()]; o["note"] = "Made in the web UI"
                    o.update(kind="image", image=img, section=si,
                             category=pathlib.PurePath(img).parent.name if img else "not-generated",
                             input_image=finder.lookup(o["input"]) if o["input"] else None,
                             title=title or pathlib.PurePath(o["file"]).stem,
                             id=f"{si}-{pathlib.PurePath(o['file']).stem}")
                    examples.append(o); section_items.append(o)
                elif kind == "FFMPEG":
                    f = parse_ffmpeg(parts[1:])
                    if not f["pattern"]: continue
                    rx = re.compile("^" + re.sub(r"%0?(\d*)d", lambda m: r"\d{%s}" % m[1] if m[1] else r"\d+",
                                                 re.escape(f["pattern"]).replace(r"\%", "%")) + "$")
                    frames = [e for e in section_items if rx.match(pathlib.PurePath(e["file"]).name)]
                    if not frames: continue
                    frames.sort(key=lambda e: pathlib.PurePath(e["file"]).name)
                    gif = finder.claim(f["out"])
                    first = frames[0]["file"]
                    spec = []
                    for k, e in enumerate(frames):
                        inp = pathlib.PurePath(e["input"]).name if e["input"] else None
                        prev = pathlib.PurePath(frames[k - 1]["file"]).name if k else None
                        mode = "input" if k == 0 and inp else "new" if not inp else \
                               "prev" if inp == prev else "first" if inp == pathlib.PurePath(first).name else "new"
                        spec.append({"prompt": e["prompt"], "mode": mode})
                    seed = next((e["seed"] for e in frames if e["seed"] != -1), -1)
                    # list the GIF before its frames
                    examples.insert(examples.index(frames[0]), {
                        "kind": "animation", "id": f"{si}-{pathlib.PurePath(f['out']).stem}",
                        "file": f["out"], "image": gif, "section": si,
                        "category": pathlib.PurePath(gif).parent.name if gif else "not-generated",
                        "title": title or f"Animated GIF: {pathlib.PurePath(f['out']).stem}",
                        "prompt": " → ".join(e["prompt"] for e in frames),
                        "size": frames[0]["size"], "steps": frames[0]["steps"], "cfg": frames[0]["cfg"],
                        "seed": seed, "fps": f["fps"], "frames": spec,
                        "frame_images": [e["image"] for e in frames],
                        "frame_files": [e["file"] for e in frames],
                        "ffmpeg": "ffmpeg " + " ".join(shlex.quote(a) for a in parts[1:]),
                        "input": None, "input_image": None,
                    })
                    title = None
                    continue
                title = None
    OUT.write_text(json.dumps(examples, indent=1, ensure_ascii=False))
    n_anim = sum(e["kind"] == "animation" for e in examples)
    missing = [e["file"] for e in examples if not e["image"]]
    print(f"{len(examples)} examples ({n_anim} animations) -> {OUT}")
    if missing: print(f"not generated yet ({len(missing)}):", ", ".join(missing))


if __name__ == "__main__":
    main()
