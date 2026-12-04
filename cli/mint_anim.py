#!/usr/bin/env python3
"""mint-anim: make an animated GIF from a base prompt and one change per frame.

Works like the web UI's Animated GIF mode: frame 1 comes from the base prompt (or edits -i IMAGE),
every later frame is made from its own prompt, and ffmpeg joins the frames into a looping GIF.
All frames share one seed. Each frame is made by mint-gen, so the server, models and output match.

Where a frame starts from (--from, or a "first:", "prev:" or "new:" prefix on one frame):
  first  edit frame 1 every time; frames don't drift (blinks, on/off, poses)   [default]
  prev   edit the frame before; changes build up (motion, flicker, gradual change)
  new    draw again from text with the same seed; the whole picture may shift
Edits need a model that can edit (FLUX.2 klein 9B); frame 1 may use any model.
Normally called through the `mint-anim` shell function in mint.sh.
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCES = ("first", "prev", "new")


def main():
    d = json.loads((ROOT / "models.json").read_text())
    editors = [k for k, v in d["models"].items() if v.get("capabilities", {}).get("edit")]
    ap = argparse.ArgumentParser(
        prog="mint-anim", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Make an animated GIF: a base prompt, then one prompt per extra frame.",
        epilog="""examples:
  mint-anim "a cat sitting on a windowsill, eyes open, photo" \\
    "Close the cat's eyes as if blinking. Change nothing else." -o blink.gif --fps 2
  mint-anim "a campfire at night in a pine forest, photo" --from prev --pingpong -o fire.gif \\
    "same campfire, flames leaning left, keep everything else identical" \\
    "same campfire, flames leaning right, keep everything else identical"
  mint-anim "a neon sign that reads OPEN, photo" "new:a neon sign that reads OPEN, switched off, photo" -o neon.gif

Frames are kept as PNGs in <out>_frames/ next to the GIF.""")
    ap.add_argument("base", help="prompt for frame 1 (an edit instruction when -i is given)")
    ap.add_argument("frames", nargs="+", metavar="frame", help='prompt for each further frame; prefix "first:", "prev:" or "new:" to set its source')
    ap.add_argument("-o", "--out", default="anim.gif", help="output GIF (default: anim.gif)")
    ap.add_argument("--from", dest="src", choices=SOURCES, default="first", help="where frames 2+ start from (default: first)")
    ap.add_argument("-i", "--image", help="input image: frame 1 edits it")
    ap.add_argument("-m", "--model", help="model for frame 1 and new: frames (default: mint-gen's default)")
    ap.add_argument("-r", "--size", default="768x768", help="WxH of every frame (default: 768x768)")
    ap.add_argument("-S", "--seed", type=int, default=-1, help="seed shared by all frames, -1 = pick one (default)")
    ap.add_argument("--fps", type=float, default=6, help="frames per second (default: 6; 2 for a blink)")
    ap.add_argument("--width", type=int, default=512, help="GIF width in px, 0 = frame size (default: 512)")
    ap.add_argument("--pingpong", action="store_true", help="play forward then back")
    a = ap.parse_args()

    out = pathlib.Path(a.out)
    if out.suffix.lower() != ".gif": sys.exit("Output must end in .gif")
    if not 0.5 <= a.fps <= 30: sys.exit("--fps must be 0.5-30")
    if a.width and not 64 <= a.width <= 2048: sys.exit("--width must be 64-2048 (or 0)")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg: sys.exit("ffmpeg is needed to build the GIF (sudo apt install ffmpeg)")
    seed = a.seed if a.seed >= 0 else int.from_bytes(os.urandom(4), "big") >> 1

    plan = []   # (source, prompt) for frames 2+
    for f in a.frames:
        head, sep, rest = f.partition(":")
        plan.append((head, rest.strip()) if sep and head in SOURCES else (a.src, f))
    if any(not p for _, p in plan): sys.exit("A frame prompt is empty")
    needs_edit = bool(a.image) or any(s != "new" for s, _ in plan)
    editor = a.model if a.model in editors else (editors[0] if editors else None)
    if needs_edit and not editor:
        sys.exit("These frames edit an image, which needs a model that can edit (flux2-klein-9b)")
    if a.image and a.model and a.model not in editors:
        sys.exit(f"{a.model} cannot edit images; frame 1 edits -i, so use -m {' or '.join(editors)}")

    fdir = out.with_name(out.stem + "_frames")
    fdir.mkdir(parents=True, exist_ok=True)
    paths = [fdir / f"f{k:02d}.png" for k in range(1, len(plan) + 2)]
    common = ["-r", a.size, "-S", str(seed)]

    def gen(n, prompt, model, src_img):
        cmd = [sys.executable, "-I", str(HERE / "mint_gen.py"), prompt, str(paths[n]), *common]
        if model: cmd += ["-m", model]
        if src_img: cmd += ["-i", str(src_img)]
        print(f"frame {n + 1}/{len(paths)}", file=sys.stderr)
        if subprocess.run(cmd).returncode: sys.exit(f"frame {n + 1} failed; frames so far are in {fdir}/")

    gen(0, a.base, editor if a.image else a.model, a.image)
    for k, (s, p) in enumerate(plan, start=1):
        if s == "new": gen(k, p, a.model, None)
        else: gen(k, p, editor, paths[0] if s == "first" else paths[k - 1])

    seq = paths + (paths[-2:0:-1] if a.pingpong else [])
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(seq): os.symlink(f.resolve(), os.path.join(tmp, f"f{i:04d}.png"))
        vf = (f"scale={a.width}:-2:flags=lanczos," if a.width else "") + "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse"
        r = subprocess.run([ffmpeg, "-y", "-v", "error", "-framerate", str(a.fps), "-i", os.path.join(tmp, "f%04d.png"),
                            "-vf", vf, "-loop", "0", str(out)], capture_output=True, text=True)
    if r.returncode: sys.exit(f"GIF assembly failed: {r.stderr[-400:]}")
    print(f"Saved to {out} ({len(paths)} frames{' + ping-pong' if a.pingpong else ''}, {a.fps:g} fps, "
          f"{out.stat().st_size // 1024} KB, seed {seed}); frames in {fdir}/")


if __name__ == "__main__":
    main()
