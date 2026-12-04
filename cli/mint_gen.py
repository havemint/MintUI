#!/usr/bin/env python3
"""mint-gen: generate or edit one image with a running sd-server (stable-diffusion.cpp).

Uses the server's native job API (/sdcpp/v1/img_gen), which takes the model per request,
so every call says which model it wants and never depends on what another client ran last.
Normally called through the `mint-gen` shell function in mint.sh.
"""
import argparse
import base64
import json
import os
import pathlib
import struct
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


def installed(d, mid):
    lay = d["layout"]
    return all((ROOT / "models" / lay["role_to_dir"][f["role"]] / os.path.basename(f["path"])).is_file()
               for f in d["models"][mid]["files"])


def load_models():
    """The default is the model marked default if it is installed, else the first installed one."""
    d = json.loads((ROOT / "models.json").read_text())
    order = sorted(d["models"], key=lambda k: not d["models"][k].get("default"))
    return d, next((k for k in order if installed(d, k)), order[0])


def selection(d, mid):
    m, lay = d["models"][mid], d["layout"]
    files = {lay["role_to_slot"][f["role"]]: f"{lay['role_to_dir'][f['role']]}/{os.path.basename(f['path'])}" for f in m["files"]}
    return {"recipe": m["sdcpp_recipe"], "models": files}


def strip_paths(png):
    """Drop the 'dgl' iTXt chunk: it holds absolute model paths (your username). 'parameters' keeps basenames only."""
    out, i = [png[:8]], 8
    while i < len(png):
        n = struct.unpack(">I", png[i:i + 4])[0]
        if not (png[i + 4:i + 8] == b"iTXt" and png[i + 8:i + 12] == b"dgl\0"):
            out.append(png[i:i + 12 + n])
        i += 12 + n
    return b"".join(out)


def main():
    d, default = load_models()
    ap = argparse.ArgumentParser(prog="mint-gen", description="Generate an image, or edit one with -i.",
                                 epilog="Image editing (-i) needs a model that can edit: flux2-klein-9b.")
    ap.add_argument("prompt")
    ap.add_argument("out", nargs="?", default=None, help="output file (default: output.png)")
    ap.add_argument("-o", "--out", dest="out_opt", help="output file")
    ap.add_argument("-i", "--image", help="input image to edit")
    ap.add_argument("-m", "--model", default=default, choices=list(d["models"]), help=f"model (default: {default})")
    ap.add_argument("-r", "--size", default="768x768", help="WxH, multiples of 16, up to 1 megapixel, e.g. 1024x1024 or 1344x768 (default: 768x768)")
    ap.add_argument("-s", "--steps", type=int, help="diffusion steps (default: the model's)")
    ap.add_argument("-c", "--cfg", type=float, help="CFG scale (default: the model's)")
    ap.add_argument("-S", "--seed", type=int, default=-1, help="seed, -1 = random (default)")
    ap.add_argument("-H", "--host", default=os.environ.get("SD_HOST", "127.0.0.1"), help="server host (default: $SD_HOST or 127.0.0.1)")
    ap.add_argument("-p", "--port", type=int, default=int(os.environ.get("SD_PORT", "8080")), help="server port (default: 8080)")
    a = ap.parse_args()

    out = a.out_opt or a.out or "output.png"
    m = d["models"][a.model]
    if a.image and not m.get("capabilities", {}).get("edit"):
        editors = [k for k, v in d["models"].items() if v.get("capabilities", {}).get("edit")]
        sys.exit(f"{a.model} cannot edit images; use -m {' or '.join(editors) or '(none installed)'}")
    try:
        w, h = (int(x) for x in a.size.lower().split("x"))
    except ValueError:
        sys.exit(f"Bad size: {a.size} (use WxH, e.g. 1024x1024)")
    # 1 megapixel at most (1024x1024 or the same pixel count in another shape, up to 1536 px per side): the tested range.
    if w % 16 or h % 16 or min(w, h) < 256 or max(w, h) > 1536 or w * h > 1024 * 1024:
        sys.exit(f"Size {w}x{h} is outside the tested range: multiples of 16, from 256 px, up to 1 megapixel "
                 "(1024x1024, 1344x768, 832x1216 ...) and 1536 px per side")
    steps = a.steps or m["recipe"]["steps"]
    cfg = a.cfg if a.cfg is not None else m["recipe"]["cfg"]
    seed = a.seed if a.seed >= 0 else int.from_bytes(os.urandom(4), "big") >> 1

    body = {"prompt": a.prompt, "width": w, "height": h, "seed": seed, "output_format": "png",
            "sample_params": {"sample_steps": steps, "guidance": {"txt_cfg": cfg}},
            "model": selection(d, a.model)}
    if a.image:
        try:
            body["ref_images"] = [base64.b64encode(pathlib.Path(a.image).read_bytes()).decode()]
        except OSError as e:
            sys.exit(f"Input image not found: {a.image} ({e.strerror})")

    base = f"http://{a.host}:{a.port}"
    def call(path, payload=None):
        req = urllib.request.Request(base + path, data=None if payload is None else json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"} if payload is not None else {})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)

    t0, i, job = time.time(), 0, None
    try:
        job = call("/sdcpp/v1/img_gen", body)
        while True:
            j = call(job["poll_url"])
            if j["status"] in ("completed", "failed", "cancelled"):
                break
            print(f"\r{SPIN[i % 10]} {'Editing' if a.image else 'Generating'} [{a.model}, {a.size}, {steps} steps, cfg {cfg:g}]"
                  f" on {a.host}... ({time.time() - t0:.0f}s)", end="", file=sys.stderr, flush=True)
            i += 1
            time.sleep(0.25)
    except KeyboardInterrupt:
        if job:
            try: call(f"/sdcpp/v1/jobs/{job['id']}/cancel", {})
            except Exception: pass
        sys.exit("\r\033[KCancelled")
    except urllib.error.HTTPError as e:
        sys.exit(f"\r\033[Ksd-server returned {e.code}: {e.read()[:400].decode(errors='replace')}")
    except urllib.error.URLError as e:
        sys.exit(f"\r\033[KCannot reach sd-server at {a.host}:{a.port} ({e.reason})")
    print("\r\033[K", end="", file=sys.stderr)
    if j["status"] != "completed":
        sys.exit(f"{j['status']}: {(j.get('error') or {}).get('message', '')}")
    pathlib.Path(out).write_bytes(strip_paths(base64.b64decode(j["result"]["images"][0]["b64_json"])))
    print(f"Saved to {out} ({time.time() - t0:.0f}s, {a.model}, {steps} steps, cfg {cfg:g}, seed {seed})")


if __name__ == "__main__":
    main()
