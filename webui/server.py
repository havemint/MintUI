#!/usr/bin/env python3
"""MintUI web UI: a small, dependency-free server.

- Serves the UI from ./static
- Serves images from ../gen (read-only, path-checked)
- Sends generate / edit jobs to the stable-diffusion.cpp sd-server through its native
  job API (/sdcpp/v1/img_gen), selecting the model per request from ../models.json,
  so switching models needs no restart
- Saves results to ../gen/web-ui/ with a history.jsonl log

Usage:  python3 server.py [--port 7860] [--bind 127.0.0.1] [--sd-host 127.0.0.1] [--sd-port 8080]

Security: this server is meant for the local machine. It only answers requests whose
Host header names it (blocks DNS rebinding), only accepts JSON POSTs from its own origin
(blocks cross-site requests), and only talks to an sd-server on a loopback address
unless started with --allow-remote-sd.
"""
import argparse
import base64
import datetime as dt
import ipaddress
import json
import mimetypes
import os
import pathlib
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))   # python -I leaves the script's folder out
import cloud   # noqa: E402  (webui/cloud.py: MintUI Cloud)
import export  # noqa: E402  (webui/export.py)

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
STATIC = HERE / "static"
GEN = ROOT / "gen"
OUT_DIR = GEN / "web-ui"
HISTORY = OUT_DIR / "history.jsonl"
MODELS_JSON = ROOT / "models.json"
MODELS_DIR = ROOT / "models"
STATE_FILE = ROOT / "state" / "webui.json"
CLOUD = cloud.Store(ROOT / "state" / "cloud.json")
SETUP_MD = ROOT / "README.md"
PROMPTS_MD = ROOT / "docs" / "PROMPTS.md"

mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("text/markdown", ".md")

CFG = {"sd_host": "127.0.0.1", "sd_port": 8080}
SEC = {"hosts": set(), "allow_remote_sd": False}   # filled in main()
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
}


def is_loopback(host):
    host = host.strip().strip("[]")
    if host == "localhost": return True
    try: return ipaddress.ip_address(host).is_loopback
    except ValueError: return False
LOCK = threading.Lock()          # sd-server handles one job at a time
STATE = {"busy": False, "started": None, "prompt": None, "job": None, "model": None}
SIZE_RE = re.compile(r"^(\d{2,4})x(\d{2,4})$")
NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sd_url(path):
    return f"http://{CFG['sd_host']}:{CFG['sd_port']}{path}"


_ENGINE_FILES = {"at": 0.0, "key": None, "files": frozenset()}


def engine_files():
    """Model files sd-server reports in its --model-dir (cached 30 s). Lets a web UI on another machine,
    reaching sd-server through an SSH tunnel, offer the models that are installed where the engine runs."""
    key = (CFG["sd_host"], CFG["sd_port"])
    if _ENGINE_FILES["key"] != key or time.time() - _ENGINE_FILES["at"] > 30:
        try:
            with urllib.request.urlopen(sd_url("/sdcpp/v1/model-files"), timeout=3) as r:
                files = frozenset(f["relative_path"] for f in json.load(r).get("files", []))
        except (OSError, ValueError, KeyError, TypeError):
            files = frozenset()
        _ENGINE_FILES.update(at=time.time(), key=key, files=files)
    return _ENGINE_FILES["files"]


def catalog():
    """Models from ../models.json, with their sd-server catalog paths and whether all files are present,
    either in ../models or in the model folder of the sd-server this UI talks to."""
    d = json.loads(MODELS_JSON.read_text())
    to_dir, to_slot = d["layout"]["role_to_dir"], d["layout"]["role_to_slot"]
    out = []
    for mid, m in d["models"].items():
        files, installed = {}, True
        for f in m["files"]:
            rel = f"{to_dir[f['role']]}/{os.path.basename(f['path'])}"
            files[to_slot[f["role"]]] = rel
            installed = installed and ((MODELS_DIR / rel).is_file() or rel in engine_files())
        r, meas = m.get("recipe", {}), m.get("measured", {})
        timings = [{"size": t["size"], "steps": t["steps"], "s": t["wall_s"]} for t in meas.get("timings", [])
                   if t.get("wall_s") and t.get("steps") and "edit" not in t.get("mode", "")]
        out.append({"id": mid, "title": m["title"], "recipe": m["sdcpp_recipe"], "files": files, "installed": installed,
                    "default": bool(m.get("default")), "edit": bool(m.get("capabilities", {}).get("edit")),
                    "steps": r.get("steps", 4), "cfg": r.get("cfg", 1.0), "negative": bool(r.get("negative_prompt_works")),
                    "notes": r.get("notes", ""), "timings": timings, "license": m.get("license")})
    return out + cloud.models(CLOUD.key())


def model_by_id(mid):
    return next((m for m in catalog() if m["id"] == mid), None)


def selected_model():
    """The model chosen in the UI (saved in ../state/webui.json), else the default one."""
    try: mid = json.loads(STATE_FILE.read_text()).get("model")
    except (OSError, ValueError): mid = None
    models = [m for m in catalog() if m["installed"]]
    return next((m for m in models if m["id"] == mid), None) or next((m for m in models if m["default"]), None) \
        or (models[0] if models else None)


def select_model(mid):
    m = model_by_id(mid)
    if not m or not m["installed"]: raise ValueError(f"Model not installed: {mid}")
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps({"model": m["id"]}))
    return m


def sd_json(path, body=None, timeout=30):
    data = None if body is None else json.dumps(body).encode()
    r = urllib.request.Request(sd_url(path), data=data, headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        return json.loads(resp.read())


_GPU = {"t": 0, "ok": None}
def gpu_ok():
    """True if the local sd-server process can use the GPU (member of the render node's group),
    False if it cannot (it then silently runs on the CPU), None if unknown. Cached for 30 s."""
    if time.time() - _GPU["t"] < 30: return _GPU["ok"]
    ok = None
    try:
        gid = os.stat("/dev/dri/renderD128").st_gid
        for pid in filter(str.isdigit, os.listdir("/proc")):
            try:
                cmd = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
                if not cmd[0].endswith(b"sd-server") or str(CFG["sd_port"]).encode() not in cmd: continue
                groups = next(l for l in open(f"/proc/{pid}/status") if l.startswith("Groups:")).split()[1:]
                ok = str(gid) in groups or os.stat(f"/proc/{pid}").st_gid == gid
                break
            except (OSError, StopIteration):
                continue
    except OSError:
        pass
    _GPU.update(t=time.time(), ok=ok)
    return ok


def png_clean(png):
    """Drop the 'dgl' iTXt chunk (it holds absolute model paths, i.e. your username) and return
    (png, seed) with the seed read from the 'parameters' chunk, which keeps only file basenames."""
    out, seed, i = [png[:8]], None, 8
    while i < len(png):
        n = struct.unpack(">I", png[i:i + 4])[0]
        chunk, kind = png[i:i + 12 + n], png[i + 4:i + 8]
        i += 12 + n
        if kind == b"iTXt":
            key, rest = png[i - n - 4:i - 4].split(b"\0", 1)
            if key == b"dgl": continue
            if key == b"parameters":
                m = re.search(rb"Seed: (-?\d+)", rest)
                if m: seed = int(m[1])
        out.append(chunk)
    return b"".join(out), seed


def safe_gen_path(rel):
    """Resolve an image path under gen/ ('gen/..' or bare) or the shipped examples
    ('examples/..', in static/examples/), or None."""
    rel = unquote(rel).lstrip("/")
    base = GEN
    if rel.startswith("examples/"): base, rel = STATIC / "examples", rel[9:]
    elif rel.startswith("gen/"): rel = rel[4:]
    p = (base / rel).resolve()
    return p if p.is_file() and base.resolve() in p.parents else None


def out_folder(folder):
    """A subfolder of gen/web-ui/ (one level, sanitized) or web-ui itself."""
    folder = NAME_RE.sub("-", folder or "").strip("-.")
    d = OUT_DIR / folder if folder else OUT_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def unique_name(name, folder=None, ext=".png"):
    name = NAME_RE.sub("-", name).strip("-.") or "image"
    if not name.lower().endswith(ext): name += ext
    d = out_folder(folder)
    p = d / name
    stem, n = p.stem, 2
    while p.exists():
        p = d / f"{stem}-{n}{ext}"; n += 1
    return p


def make_gif(req):
    """Assemble frames (paths under gen/) into an animated GIF with ffmpeg
    (palettegen/paletteuse, as in the prompts file) or ImageMagick as fallback."""
    frames = [safe_gen_path(f) for f in req.get("frames") or []]
    if len(frames) < 2 or not all(frames): raise ValueError("Need at least two existing frames")
    fps = max(0.5, min(30.0, float(req.get("fps", 6))))
    seq = frames + (frames[-2:0:-1] if req.get("pingpong") else [])
    width = int(req.get("width") or 0)
    if width and not 64 <= width <= 2048: raise ValueError("GIF width must be 64-2048 px")
    out = None
    if req.get("out"):  # rebuild: overwrite a GIF we made before
        p = (ROOT / req["out"]).resolve()
        if p.suffix == ".gif" and OUT_DIR.resolve() in p.parents: out = p
    if not out:
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        out = unique_name(req.get("name") or f"anim-{stamp}", req.get("folder"), ".gif")
    ffmpeg, magick = shutil.which("ffmpeg"), shutil.which("magick") or shutil.which("convert")
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(seq): os.symlink(f, os.path.join(tmp, f"f{i:04d}.png"))
        if ffmpeg:
            cmd = [ffmpeg, "-y", "-v", "error", "-framerate", str(fps), "-i", os.path.join(tmp, "f%04d.png"),
                   "-vf", (f"scale={width}:-2:flags=lanczos," if width else "") + "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse", "-loop", "0", str(out)]
        elif magick:
            cmd = [magick, "-delay", str(round(100 / fps)), "-loop", "0", *sorted(
                os.path.join(tmp, n) for n in os.listdir(tmp)), *(["-resize", f"{width}x"] if width else []), "-layers", "Optimize", str(out)]
        else:
            raise RuntimeError("Install ffmpeg (or ImageMagick) to build GIFs")
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if r.returncode: raise RuntimeError(f"GIF assembly failed: {r.stderr[-400:]}")
    rec = {"kind": "animation", "file": str(out.relative_to(ROOT)), "frames": [str(f.relative_to(ROOT)) for f in frames],
           "fps": fps, "pingpong": bool(req.get("pingpong")), "width": width or None, "spec": req.get("spec"),
           "prompt": req.get("prompt") or "", "size": req.get("size"), "seed": req.get("seed"),
           "steps": req.get("steps", 4), "cfg": req.get("cfg", 1), "seconds": req.get("seconds"),
           "model": str(req["model"])[:40] if req.get("model") else None,
           "kb": round(out.stat().st_size / 1024), "created": dt.datetime.now().isoformat(timespec="seconds")}
    with HISTORY.open("a") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


# Image size limit: no side longer than 1024 px (1024x1024 at most). Larger sizes are not tested well enough yet.
# Larger sizes are not tested well enough yet; keep this in step with cli/mint_gen.py and webui/static/index.html.
MAX_PIXELS = 1024 * 1024
MAX_SIDE = 1024
SIZE_RULE = "Width and height must be multiples of 16, from 256 to 1024 px (1024x1024 at most)"


def generate(req):
    prompt = (req.get("prompt") or "").strip()
    if not prompt: raise ValueError("Prompt is empty")
    size = req.get("size") or "768x768"
    m = SIZE_RE.match(size)
    if not m: raise ValueError("Size must look like 1024x1024")
    w, h = int(m[1]), int(m[2])
    if w % 16 or h % 16 or w < 256 or h < 256 or max(w, h) > MAX_SIDE or w * h > MAX_PIXELS:
        raise ValueError(SIZE_RULE)
    steps = int(req.get("steps", 4)); cfg = float(req.get("cfg", 1)); seed = int(req.get("seed", -1))
    if seed < 0: seed = int.from_bytes(os.urandom(4), "big") >> 1   # pick it here so it stays exact in JS
    model = model_by_id(req["model"]) if req.get("model") else selected_model()
    if not model or not model["installed"]: raise ValueError("No installed model selected")

    input_bytes, input_label = None, None
    if req.get("input_b64"):
        input_bytes = base64.b64decode(req["input_b64"].split(",", 1)[-1])
        input_label = req.get("input_name") or "upload.png"
    elif req.get("input_path"):
        p = safe_gen_path(req["input_path"])
        if not p: raise ValueError(f"Input image not found: {req['input_path']}")
        input_bytes, input_label = p.read_bytes(), str(p.relative_to(ROOT))
    if input_bytes and not model["edit"]:
        editors = [m["title"].split(",")[0] for m in catalog() if m["edit"] and m["installed"]]
        raise ValueError(f"{model['title']} can't edit images. " + (f"Switch to {editors[0]}." if editors else "No installed model can edit."))

    if model.get("cloud"):
        t0 = time.time()
        try:
            png, seed, credits, left = cloud.generate(CLOUD.key(), model, prompt, w, h, seed, steps, cfg, input_bytes)
        except cloud.CloudError as e:
            raise (ValueError if e.user else RuntimeError)(str(e))
        return save_result(req, png, model, prompt, size, seed, steps, cfg, input_label, round(time.time() - t0, 1),
                           {"cloud": True, "credits": credits}, {"balance": left})

    # Native job API: the prompt goes in exactly as typed, so results match `mint-gen` (OpenAI API) pixel for pixel.
    body = {"prompt": prompt, "width": w, "height": h, "seed": seed, "output_format": "png",
            "sample_params": {"sample_steps": steps, "guidance": {"txt_cfg": cfg}},
            "model": {"recipe": model["recipe"], "models": model["files"]}}
    if input_bytes: body["ref_images"] = [base64.b64encode(input_bytes).decode()]

    if not LOCK.acquire(blocking=False):
        raise Busy("Another image is being generated. Wait for it to finish.")
    STATE.update(busy=True, started=time.time(), prompt=prompt, model=model["id"])
    t0 = time.time()
    try:
        job = sd_json("/sdcpp/v1/img_gen", body)
        STATE["job"] = job["id"]
        while True:
            j = sd_json(job["poll_url"])
            if j["status"] in ("completed", "failed", "cancelled"): break
            if time.time() - t0 > 1800: raise RuntimeError("Gave up after 30 minutes")
            time.sleep(0.4)
        if j["status"] == "cancelled": raise Cancelled("Cancelled")
        if j["status"] != "completed": raise RuntimeError(f"sd-server: {(j.get('error') or {}).get('message', j['status'])}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"sd-server returned {e.code}: {e.read()[:500].decode(errors='replace')}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"Cannot reach sd-server at {CFG['sd_host']}:{CFG['sd_port']} ({e.reason})")
    finally:
        STATE.update(busy=False, started=None, prompt=None, job=None)
        LOCK.release()
    elapsed = round(time.time() - t0, 1)

    png, used_seed = png_clean(base64.b64decode(j["result"]["images"][0]["b64_json"]))
    if used_seed is not None: seed = used_seed
    return save_result(req, png, model, prompt, size, seed, steps, cfg, input_label, elapsed)


def save_result(req, png, model, prompt, size, seed, steps, cfg, input_label, elapsed, extra=None, reply=None):
    """Save a finished image to gen/web-ui/, log it in history.jsonl and return its record (plus `reply` for the page only)."""
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = unique_name(req.get("filename") or f"img-{stamp}", req.get("folder"))
    # the settings, so dropping the file back on the page restores them (no paths in it)
    png = export.png_set_texts(png, {"mintui": json.dumps(export.mintui_settings(
        {"prompt": prompt, "model": model["id"], "size": size, "seed": seed, "steps": steps, "cfg": cfg}), ensure_ascii=False)}, keep_others=True)
    out.write_bytes(png)
    rec = {"file": str(out.relative_to(ROOT)), "model": model["id"], "prompt": prompt, "size": size, "steps": steps,
           "cfg": cfg, "seed": seed, "input": input_label, "seconds": elapsed,
           "created": dt.datetime.now().isoformat(timespec="seconds"), **(extra or {})}
    if req.get("frame_of"): rec["frame_of"] = str(req["frame_of"])[:80]
    if req.get("compare"): rec["compare"] = NAME_RE.sub("", str(req["compare"]))[:40]   # one "compare all models" run
    with HISTORY.open("a") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {**rec, **(reply or {})}


def cloud_status():
    """For the page: is a key kept, and what is left of the credits. The key itself never leaves this server."""
    key = CLOUD.key()
    if not key: return {"connected": False, "url": cloud.BASE}
    try: return {"connected": True, "balance": cloud.balance(key), "url": cloud.BASE}
    except cloud.CloudError as e:
        return {"connected": True, "balance": None, "error": str(e), "bad_key": e.status == 401, "url": cloud.BASE}


def export_request(req):
    """POST /api/export -> (filename, bytes, content type). files: paths as history lists them (gen/...)."""
    files = req.get("files")
    if not isinstance(files, list) or not files: raise ValueError("Choose at least one image")
    if len(files) > export.MAX_FILES: raise ValueError(f"At most {export.MAX_FILES} images at a time")
    recs = {r["file"]: r for r in _history_records()}
    names = {m["id"]: m["title"] for m in catalog()}
    items = []
    for f in files:
        p = safe_gen_path(str(f))
        if not p or p.suffix.lower() not in (".png", ".gif", ".jpg", ".jpeg", ".webp"): raise ValueError(f"No such image: {str(f)[:80]}")
        rec = recs.get(str(f).lstrip("/"))
        if rec: rec = {**rec, "label": names.get(rec.get("model"), rec.get("model") or "")}
        items.append((p, rec))
    return export.export(items, str(req.get("format") or "png"), str(req.get("preset") or "original"),
                         str(req.get("details") or "keep"), grid_labels=True)


def _history_records():
    recs = []
    if HISTORY.exists():
        for ln in HISTORY.read_text().splitlines():
            try:
                r = json.loads(ln)
                if isinstance(r, dict) and r.get("file"): recs.append(r)
            except ValueError:
                pass
    return recs


def _remove_files(rels):
    """Delete these ROOT-relative files, but only inside gen/web-ui/; then drop empty subfolders."""
    out, n = OUT_DIR.resolve(), 0
    for rel in rels:
        p = (ROOT / rel).resolve()
        if out not in p.parents or p == HISTORY.resolve(): continue
        if p.is_file(): p.unlink(); n += 1
        d = p.parent
        if d != out and d.is_dir() and not any(d.iterdir()): d.rmdir()
    return n


def _not_busy():
    if STATE["busy"]: raise Busy("Wait until the current image is done, then delete.")


def delete_item(req):
    """Delete one history item: its file, and for a GIF its frames. Removes its lines from history.jsonl."""
    _not_busy()
    rel = str(req.get("file") or "")
    recs = _history_records()
    mine = [r for r in recs if r["file"] == rel]
    if not mine: raise ValueError("Not in History")
    files = {rel} | {f for r in mine for f in (r.get("frames") or [])}
    keep = [r for r in recs if r["file"] not in files]
    n = _remove_files(files)
    HISTORY.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep))
    return {"deleted": n}


def clear_history():
    """Delete every file History lists (images, GIFs, frames) and empty history.jsonl. Other files stay."""
    _not_busy()
    recs = _history_records()
    n = _remove_files({f for r in recs for f in [r["file"], *(r.get("frames") or [])]})
    if HISTORY.exists(): HISTORY.write_text("")
    return {"deleted": n}


def history():
    """Newest first, one entry per file (a rebuilt GIF replaces its older entry).
    Animation frames are listed inside their GIF, not on their own."""
    if not HISTORY.exists(): return []
    latest = {}
    for ln in HISTORY.read_text().splitlines():
        try:
            rec = json.loads(ln)
            if rec.get("frame_of") or not (ROOT / rec["file"]).exists(): continue
            latest.pop(rec["file"], None); latest[rec["file"]] = rec
        except (ValueError, KeyError):
            pass
    return list(latest.values())[::-1]


def server_status():
    m = selected_model()
    extra = {"selected": m["id"] if m else None, "gpu": gpu_ok() if is_loopback(CFG["sd_host"]) else None}
    try:
        with urllib.request.urlopen(sd_url("/v1/models"), timeout=3) as r:
            ok = r.status == 200
    except Exception as e:
        return {"online": False, "error": str(getattr(e, "reason", e)), **CFG, **STATE, **extra}
    return {"online": ok, **CFG, **STATE, **extra}


def cancel():
    if not STATE.get("job"): return {"cancelled": False}
    sd_json(f"/sdcpp/v1/jobs/{STATE['job']}/cancel", {})
    return {"cancelled": True}


class Busy(Exception):
    pass


class Cancelled(Exception):
    pass


class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        if "/api/status" not in (a[0] if a else ""): super().log_message(fmt, *a)

    def send(self, code, body, ctype="application/json", extra=None):
        if isinstance(body, (dict, list)): body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str): body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in {**SECURITY_HEADERS, **(extra or {})}.items(): self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def host_ok(self):
        """Reject requests for other host names (DNS rebinding)."""
        if (self.headers.get("Host") or "").lower() in SEC["hosts"]: return True
        self.send(421, {"error": "Misdirected request: unknown Host header"})
        return False

    def same_origin_json(self):
        """POSTs must be JSON (forces a CORS preflight, which we never grant) and, when the
        browser says where they come from, come from this server's own origin."""
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        origin = self.headers.get("Origin")
        if ctype != "application/json":
            self.send(415, {"error": "Content-Type must be application/json"}); return False
        if origin and urlparse(origin).netloc.lower() not in SEC["hosts"]:
            self.send(403, {"error": "Cross-origin request refused"}); return False
        return True

    def do_GET(self):
        if not self.host_ok(): return
        u = urlparse(self.path); path = u.path
        if path == "/api/status": return self.send(200, server_status())
        if path == "/api/history": return self.send(200, history())
        if path == "/api/cloud": return self.send(200, cloud_status())
        if path == "/api/models":
            m = selected_model()
            return self.send(200, {"models": catalog(), "selected": m["id"] if m else None})
        if path == "/api/doc":
            which = parse_qs(u.query).get("name", ["setup"])[0]
            f = {"setup": SETUP_MD, "prompts": PROMPTS_MD}.get(which)
            return self.send(200, f.read_text(), "text/markdown; charset=utf-8") if f and f.exists() \
                else self.send(404, {"error": "not found"})
        if path.startswith("/gen/"):
            p = safe_gen_path(path)
            if not p: return self.send(404, {"error": "not found"})
            return self.send(200, p.read_bytes(), mimetypes.guess_type(p.name)[0] or "application/octet-stream",
                             {"Cache-Control": "max-age=300"})
        if path == "/": path = "/index.html"
        p = (STATIC / path.lstrip("/")).resolve()
        if STATIC.resolve() in p.parents and p.is_file():
            ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or p.suffix in (".js", ".json"): ctype += "; charset=utf-8"
            return self.send(200, p.read_bytes(), ctype, {"Cache-Control": "no-cache"})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.host_ok() or not self.same_origin_json(): return
        path = urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 40 * 1024 * 1024: return self.send(413, {"error": "Request too large"})
            req = json.loads(self.rfile.read(n) or b"{}")
            if path == "/api/generate": return self.send(200, generate(req))
            if path == "/api/gif": return self.send(200, make_gif(req))
            if path == "/api/model": return self.send(200, select_model(str(req.get("id") or "")))
            if path == "/api/cancel": return self.send(200, cancel())
            if path == "/api/cloud/connect":
                try: cloud.connect(CLOUD, str(req.get("key") or ""))
                except cloud.CloudError as e: raise ValueError(str(e))
                return self.send(200, cloud_status())
            if path == "/api/cloud/disconnect":
                CLOUD.clear()
                return self.send(200, cloud_status())
            if path == "/api/delete": return self.send(200, delete_item(req))
            if path == "/api/clear": return self.send(200, clear_history())
            if path == "/api/export":
                name, data, ctype = export_request(req)
                return self.send(200, data, ctype, {"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})
            if path == "/api/config":
                host = str(req.get("sd_host") or CFG["sd_host"]).strip()
                if not SEC["allow_remote_sd"] and not is_loopback(host):
                    raise ValueError("Only a local sd-server (127.0.0.1 / localhost) is allowed. Start with --allow-remote-sd to change that.")
                CFG["sd_host"] = host
                if req.get("sd_port"): CFG["sd_port"] = int(req["sd_port"])
                return self.send(200, server_status())
            self.send(404, {"error": "not found"})
        except ValueError as e:
            self.send(400, {"error": str(e)})
        except Busy as e:
            self.send(409, {"error": str(e), "busy": True})
        except Cancelled as e:
            self.send(409, {"error": str(e), "cancelled": True})
        except Exception as e:
            self.send(502, {"error": str(e)})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=7860)
    ap.add_argument("--bind", default="127.0.0.1", help="address to listen on (default: this machine only)")
    ap.add_argument("--allow-remote-sd", action="store_true", help="allow an sd-server that is not on this machine")
    ap.add_argument("--sd-host", default=CFG["sd_host"])
    ap.add_argument("--sd-port", type=int, default=CFG["sd_port"])
    a = ap.parse_args()
    SEC["allow_remote_sd"] = a.allow_remote_sd
    if not a.allow_remote_sd and not is_loopback(a.sd_host):
        ap.error("--sd-host must be a loopback address unless --allow-remote-sd is given")
    CFG.update(sd_host=a.sd_host, sd_port=a.sd_port)
    names = {"127.0.0.1", "localhost", "[::1]"} | ({a.bind} if a.bind not in ("0.0.0.0", "::") else set())
    SEC["hosts"] = {f"{n}:{a.port}" for n in names} | ({n for n in names} if a.port == 80 else set())
    print(f"MintUI web UI on http://{a.bind}:{a.port}  ->  sd-server {a.sd_host}:{a.sd_port}")
    ThreadingHTTPServer((a.bind, a.port), H).serve_forever()


if __name__ == "__main__":
    main()
