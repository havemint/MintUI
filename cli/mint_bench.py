#!/usr/bin/env python3
"""mint-bench: time a fixed set of images on the running sd-server and save one shareable JSON file.

Every case uses the same prompt, seed 42 and the model's own steps and CFG, so results from different
machines can be compared. Each model's first image is timed on its own (it may include loading the
model), then every case runs --runs times and the median is reported.

The JSON holds the OS, kernel, CPU, RAM, GPU, engine commit and timings. It holds no hostname,
username, paths or IP addresses, so it can be shared as is.
Run it on the machine that runs sd-server, while nothing else is generating.
Normally called through the `mint-bench` shell function in mint.sh.
"""
import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from mint_gen import load_models, selection, strip_paths  # noqa: E402  same request as mint-gen

SCHEMA = 3   # 2: adds ram_used_gib per case, system.ram_used_start_gib and system.vulkan_devices; 3: server_rss_gib per case
SEED = 42
PROMPT = "a red fox standing at the edge of a still lake, perfect mirror reflection in the water, dawn, soft mist, photo"
EDIT = "Turn this photo into a watercolor painting on white paper, soft washes of color. Keep the composition identical."
KLEIN = "flux2-klein-9b"
# (case id, model, mode, size, size of the image it edits)
QUICK = [("t2i-768", KLEIN, "txt2img", "768x768", None), ("t2i-1024", KLEIN, "txt2img", "1024x1024", None),
         ("edit-768", KLEIN, "edit", "768x768", "t2i-768"), ("edit-1024", KLEIN, "edit", "1024x1024", "t2i-1024")]
FULL = QUICK + [("zimage-1024", "z-image-turbo", "txt2img", "1024x1024", None),
                ("qwen-1024x640", "qwen-image", "txt2img", "1024x640", None)]
# Large images: the 1024 cases again (to compare on the same machine), then 2K, then 4K last, since a card without the
# memory for 4K may lose its GPU there. Above 1 MP the VAE decodes in tiles (see generate).
LARGE = [("t2i-1024", KLEIN, "txt2img", "1024x1024", None), ("zimage-1024", "z-image-turbo", "txt2img", "1024x1024", None),
         ("t2i-2048", KLEIN, "txt2img", "2048x2048", None), ("zimage-2048", "z-image-turbo", "txt2img", "2048x2048", None),
         ("qwen-1024x640", "qwen-image", "txt2img", "1024x640", None), ("qwen-2048x1280", "qwen-image", "txt2img", "2048x1280", None),
         ("t2i-4096", KLEIN, "txt2img", "4096x4096", None), ("zimage-4096", "z-image-turbo", "txt2img", "4096x4096", None)]
SUITES = {"quick": QUICK, "full": FULL, "large": LARGE}
ALL = list({c[0]: c for c in FULL + LARGE}.values())
TILE_ABOVE = 1024 * 1024   # pixels; larger images decode in 512 px VAE tiles
LARGE_LIMIT_S = 900        # large suite: a run that takes longer is cancelled and recorded as too slow


# ---------------------------------------------------------------- system info (nothing personal)
def read(p):
    try: return pathlib.Path(p).read_text().strip()
    except OSError: return None


def gib(n): return round(n / 2**30, 1) if n else None


def run(cmd):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError): return ""


def gpus():
    out, seen = [], set()
    for dev in sorted(pathlib.Path("/sys/class/drm").glob("card[0-9]*/device")):
        if not re.fullmatch(r"card\d+", dev.parent.name): continue
        ven, did = read(dev / "vendor"), read(dev / "device")
        if not ven or (ven, did) in seen: continue
        seen.add((ven, did))
        vendor = {"0x1002": "AMD", "0x10de": "NVIDIA", "0x8086": "Intel"}.get(ven, ven)
        name = ""
        for line in run(["lspci", "-mm", "-d", f"{ven[2:]}:{did[2:]}"]).splitlines():
            parts = re.findall(r'"([^"]*)"', line)
            if len(parts) >= 3: name = parts[2]; break
        vram = read(dev / "mem_info_vram_total")
        out.append({"vendor": vendor, "name": name or None, "pci_id": f"{ven[2:]}:{did[2:]}",
                    "vram_gib": gib(int(vram)) if vram else None, "_sys": str(dev)})
    if shutil.which("nvidia-smi"):
        for line in run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"]).splitlines():
            name, mem, drv = [x.strip() for x in line.split(",")[:3]]
            g = next((g for g in out if g["vendor"] == "NVIDIA" and not g.get("driver")), None)
            if g is None: g = {"vendor": "NVIDIA", "pci_id": None}; out.append(g)
            g.update(name=name, vram_gib=round(int(mem) / 1024, 1), driver=f"NVIDIA {drv}")
    return out


def vulkan_devices():
    """Name and driver of each non-CPU Vulkan device this user can see, in Vulkan order.
    sd-server uses the first one unless GGML_VK_VISIBLE_DEVICES is set for it."""
    text = run(["vulkaninfo", "--summary"])
    devs = []
    for block in re.split(r"^GPU\d+:\s*$", text.split("Devices:", 1)[-1], flags=re.M)[1:]:
        f = dict(re.findall(r"^\s*(deviceName|deviceType|driverName|driverInfo)\s*=\s*(.+?)\s*$", block, re.M))
        if f.get("deviceType") != "PHYSICAL_DEVICE_TYPE_CPU" and f.get("deviceName"):
            devs.append({"device": f["deviceName"], "driver": f"{f.get('driverName', '')} {f.get('driverInfo', '')}".strip()})
    return devs


def server_env(name):
    """A variable from the running sd-server's environment (readable when it runs as this user), else None."""
    for proc in pathlib.Path("/proc").glob("[0-9]*"):
        if read(proc / "comm") != "sd-server": continue
        try: env = (proc / "environ").read_bytes().split(b"\0")
        except OSError: return None
        for kv in env:
            if kv.startswith(name.encode() + b"="): return kv.split(b"=", 1)[1].decode(errors="replace")
        return None
    return None


def server_rss():
    """Resident memory of the running sd-server process in bytes, or 0. Unlike ram_used() it is the
    server's own use, so it stays meaningful in containers, whose /proc/meminfo shows the whole host."""
    total = 0
    for proc in pathlib.Path("/proc").glob("[0-9]*"):
        if read(proc / "comm") != "sd-server": continue
        m = re.search(r"^VmRSS:\s+(\d+) kB", read(proc / "status") or "", re.M)
        total += int(m[1]) * 1024 if m else 0
    return total


def ram_used():
    """System RAM in use now, in bytes (MemTotal - MemAvailable), or 0 if unknown."""
    m = dict(re.findall(r"^(MemTotal|MemAvailable):\s+(\d+)", read("/proc/meminfo") or "", re.M))
    return (int(m["MemTotal"]) - int(m["MemAvailable"])) * 1024 if len(m) == 2 else 0


def system_info():
    osr = dict(re.findall(r'^(\w+)="?([^"\n]*)"?$', read("/etc/os-release") or "", re.M))
    cpu = next((l.split(":", 1)[1].strip() for l in (read("/proc/cpuinfo") or "").splitlines() if l.startswith("model name")), platform.processor())
    mem = re.search(r"MemTotal:\s+(\d+)", read("/proc/meminfo") or "")
    vk = vulkan_devices()
    return {"os": osr.get("PRETTY_NAME") or platform.system(), "kernel": platform.release(), "arch": platform.machine(),
            "cpu": cpu, "cpu_threads": os.cpu_count(), "ram_gib": gib(int(mem[1]) * 1024) if mem else None,
            "ram_used_start_gib": gib(ram_used()), "gpus": gpus(), "vulkan": vk[0] if vk else None, "vulkan_devices": vk,
            "vk_visible_devices": server_env("GGML_VK_VISIBLE_DEVICES")}


def engine_info():
    src = ROOT / "engine" / "stable-diffusion.cpp"
    commit = run(["git", "-C", str(src), "rev-parse", "--short", "HEAD"]).strip() or None
    cache = read(src / "build" / "CMakeCache.txt") or ""
    backends = [b for b, k in (("vulkan", "SD_VULKAN"), ("cuda", "SD_CUDA"), ("rocm", "SD_HIPBLAS"), ("metal", "SD_METAL"))
                if re.search(rf"^{k}:BOOL=ON$", cache, re.M)]
    pinned = json.loads((ROOT / "models.json").read_text())["engine"].get("commit", "")[:7] or None
    return {"sdcpp_commit": commit, "pinned_commit": pinned, "backend": "+".join(backends) or ("cpu" if cache else None)}


# ---------------------------------------------------------------- memory sampling during a job
# Device-wide peaks: they include every model sd-server keeps loaded (and, for RAM, every other program),
# not only the one being timed. RAM matters on small GPUs, where model weights spill into system memory.
class MemPeak:
    def __init__(self, gpu_list):
        self.paths = [(pathlib.Path(g["_sys"]) / "mem_info_vram_used", pathlib.Path(g["_sys"]) / "mem_info_gtt_used")
                      for g in gpu_list if g.get("_sys") and (pathlib.Path(g["_sys"]) / "mem_info_vram_used").exists()]
        self.nvidia = bool(shutil.which("nvidia-smi")) and any(g["vendor"] == "NVIDIA" for g in gpu_list)
        self.vram = self.gtt = self.ram = self.rss = 0; self._stop = threading.Event(); self._t = None

    def sample(self):
        v = g = 0
        for pv, pg in self.paths:
            v += int(read(pv) or 0); g += int(read(pg) or 0)
        if self.nvidia:
            for line in run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"]).splitlines():
                try: v += int(line.strip()) * 2**20
                except ValueError: pass
        self.vram, self.gtt, self.ram = max(self.vram, v), max(self.gtt, g), max(self.ram, ram_used())
        self.rss = max(self.rss, server_rss())

    def __enter__(self):
        self.sample()
        self._t = threading.Thread(target=self._loop, daemon=True); self._t.start()
        return self

    def _loop(self):
        while not self._stop.wait(0.5): self.sample()

    def __exit__(self, *_):
        self._stop.set()
        if self._t: self._t.join()
        self.sample()


# ---------------------------------------------------------------- one image through the native job API
def generate(base, d, mid, size, image=None, gpu_list=(), limit_s=None):
    m = d["models"][mid]
    w, h = (int(x) for x in size.split("x"))
    body = {"prompt": EDIT if image else PROMPT, "width": w, "height": h, "seed": SEED, "output_format": "png",
            "sample_params": {"sample_steps": m["recipe"]["steps"], "guidance": {"txt_cfg": m["recipe"]["cfg"]}},
            "model": selection(d, mid)}
    if image: body["ref_images"] = [base64.b64encode(image).decode()]
    if w * h > TILE_ABOVE: body["vae_tiling_params"] = {"enabled": True, "tile_size_w": 512, "tile_size_h": 512}

    def call(path, payload=None):
        req = urllib.request.Request(base + path, data=None if payload is None else json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"} if payload is not None else {})
        with urllib.request.urlopen(req, timeout=120) as r: return json.load(r)

    with MemPeak(gpu_list) as mem:
        t0 = time.perf_counter()
        job = call("/sdcpp/v1/img_gen", body)
        try:
            while True:
                j = call(job["poll_url"])
                if j["status"] in ("completed", "failed", "cancelled"): break
                if limit_s and time.perf_counter() - t0 > limit_s:
                    call(f"/sdcpp/v1/jobs/{job['id']}/cancel", {})
                    raise RuntimeError(f"took over {limit_s // 60} minutes, cancelled")
                time.sleep(0.1)
        except KeyboardInterrupt:
            try: call(f"/sdcpp/v1/jobs/{job['id']}/cancel", {})
            except Exception: pass
            raise
        secs = time.perf_counter() - t0
    if j["status"] != "completed":
        raise RuntimeError(f"{j['status']}: {(j.get('error') or {}).get('message', '')}")
    png = strip_paths(base64.b64decode(j["result"]["images"][0]["b64_json"]))
    return secs, png, mem


def engine_models(base):
    try:
        with urllib.request.urlopen(base + "/sdcpp/v1/model-files", timeout=10) as r:
            return {f["relative_path"] for f in json.load(r).get("files", [])}
    except (OSError, ValueError, KeyError): return set()


def available(d, mid, files):
    lay = d["layout"]
    return all((ROOT / "models" / lay["role_to_dir"][f["role"]] / os.path.basename(f["path"])).is_file()
               or f"{lay['role_to_dir'][f['role']]}/{os.path.basename(f['path'])}" in files for f in d["models"][mid]["files"])


def quant(d, mid):
    f = next((f for f in d["models"][mid]["files"] if f["role"] in ("diffusion", "diffusion_model", "unet")), d["models"][mid]["files"][0])
    q = re.search(r"(Q\d_[A-Z0-9_]+|Q\d_\d|BF16|F16|FP8|F32)", os.path.basename(f["path"]), re.I)
    return q[1].upper() if q else None


def fmt(s): return "-" if s is None else f"{s:.1f} s"


def main():
    ap = argparse.ArgumentParser(prog="mint-bench", formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Benchmark the running sd-server with a fixed set of images.",
        epilog="""suites:
  quick  FLUX.2 klein 9B: text to image and edit, 768x768 and 1024x1024 (about 4-5 min on the reference machine)
  full   quick + Z-Image Turbo 1024x1024 and Qwen Image 1024x640, if installed (Qwen loading alone can take minutes)
  large  klein 9B and Z-Image at 1024, 2048 and 4096, Qwen at 1024x640 and 2048x1280 (4K needs a big GPU and
         takes minutes per image; a case that fails is recorded and the rest go on)

Results go to gen/bench/bench-<date>.json (no hostname, username or paths) and a table is printed.""")
    ap.add_argument("--suite", choices=tuple(SUITES), default="quick")
    ap.add_argument("--runs", type=int, default=2, help="timed runs per case after the first (default: 2)")
    ap.add_argument("--only", nargs="*", metavar="CASE", help="run only these case ids (e.g. t2i-768)")
    ap.add_argument("-o", "--out", help="JSON file (default: gen/bench/bench-<date>.json)")
    ap.add_argument("--keep", action="store_true", help="also save the images next to the JSON")
    ap.add_argument("--note", default="", help="free text stored in the JSON, e.g. 'laptop on battery'")
    ap.add_argument("-H", "--host", default=os.environ.get("SD_HOST", "127.0.0.1"))
    ap.add_argument("-p", "--port", type=int, default=int(os.environ.get("SD_PORT", "8080")))
    a = ap.parse_args()
    if not 1 <= a.runs <= 10: sys.exit("--runs must be 1-10")

    d, _ = load_models()
    base = f"http://{a.host}:{a.port}"
    files = engine_models(base)
    if not files:
        try: urllib.request.urlopen(base + "/v1/models", timeout=5).close()
        except OSError as e: sys.exit(f"Cannot reach sd-server at {a.host}:{a.port} ({getattr(e, 'reason', e)})")
    local = a.host in ("127.0.0.1", "localhost", "::1")
    cases = SUITES[a.suite]
    if a.only:
        unknown = set(a.only) - {c[0] for c in ALL}
        if unknown: sys.exit(f"Unknown case(s): {', '.join(sorted(unknown))}. Cases: {', '.join(c[0] for c in ALL)}")
        need = set(a.only) | {c[4] for c in ALL if c[0] in a.only and c[4]}
        cases = [c for c in ALL if c[0] in need]
    skipped = [c[0] for c in cases if c[1] not in d["models"] or not available(d, c[1], files)]
    cases = [c for c in cases if c[0] not in skipped]
    if not cases: sys.exit("None of the benchmark models is installed")

    sysinfo = system_info() if local else None
    gpu_list = sysinfo["gpus"] if sysinfo else []
    stamp = dt.datetime.now(dt.timezone.utc)
    out = pathlib.Path(a.out) if a.out else ROOT / "gen" / "bench" / f"bench-{stamp:%Y%m%d-%H%M%S}.json"
    out.parent.mkdir(parents=True, exist_ok=True)

    print(f"mint-bench {a.suite}: {len(cases)} cases × {a.runs} runs (+ a first run per model) on {'this machine' if local else 'a remote engine'}",
          file=sys.stderr)
    if skipped: print(f"  skipped, model not installed: {', '.join(skipped)}", file=sys.stderr)
    results, images, warmed = [], {}, set()
    try:
        for cid, mid, mode, size, src in cases:
            m = d["models"][mid]
            image = images.get(src) if mode == "edit" else None
            if mode == "edit" and image is None: skipped.append(cid); continue
            r = {"case": cid, "model": mid, "quant": quant(d, mid), "mode": mode, "size": size,
                 "steps": m["recipe"]["steps"], "cfg": m["recipe"]["cfg"], "seed": SEED, "first_s": None}
            if mid not in warmed:
                print(f"  {cid}: first {mid} image (may include loading the model)…", file=sys.stderr, flush=True)
                secs, png, mem = generate(base, d, mid, size, image, gpu_list)
                r["first_s"] = round(secs, 2); warmed.add(mid)
            times, hashes, peak_v, peak_g, peak_r, peak_s = [], set(), 0, 0, 0, 0
            try:
                for k in range(a.runs):
                    print(f"  {cid}: run {k + 1}/{a.runs}…", file=sys.stderr, flush=True)
                    secs, png, mem = generate(base, d, mid, size, image, gpu_list,
                                              LARGE_LIMIT_S if a.suite == "large" else None)
                    times.append(round(secs, 2)); hashes.add(hashlib.sha256(png).hexdigest())
                    peak_v, peak_g, peak_r, peak_s = max(peak_v, mem.vram), max(peak_g, mem.gtt), max(peak_r, mem.ram), max(peak_s, mem.rss)
            except RuntimeError as e:
                if a.suite != "large": raise
                print(f"  {cid}: failed ({e}); going on", file=sys.stderr)   # e.g. not enough GPU memory for 4K
                results.append({**r, "failed": str(e)[:200]}); continue
            images[cid] = png
            r.update(times_s=times, median_s=round(statistics.median(times), 2), repeatable=len(hashes) == 1,
                     sha256=sorted(hashes)[0], gpu_mem_used_gib=gib(peak_v), gtt_used_gib=gib(peak_g),
                     ram_used_gib=gib(peak_r) if local else None,
                     server_rss_gib=gib(peak_s) if local and peak_s else None)
            results.append(r)
            if a.keep: out.with_name(f"{out.stem}-{cid}.png").write_bytes(png)
            print(f"  {cid}: median {fmt(r['median_s'])}" + (f", first {fmt(r['first_s'])}" if r["first_s"] else ""), file=sys.stderr)
    except KeyboardInterrupt:
        print("\nStopped; saving the cases that finished.", file=sys.stderr)
    except (OSError, RuntimeError) as e:
        print(f"\nStopped: {e}; saving the cases that finished.", file=sys.stderr)

    if sysinfo:
        for g in sysinfo["gpus"]: g.pop("_sys", None)
    doc = {"schema": SCHEMA, "tool": "mint-bench", "suite": a.suite, "runs": a.runs, "date": stamp.isoformat(timespec="seconds"),
           "engine": {**engine_info(), "server": "local" if local else "remote"}, "system": sysinfo,
           "prompt": PROMPT, "edit_prompt": EDIT, "results": results, "skipped": skipped, "note": a.note}
    if not local: doc["notes"] = "engine on another machine: system info omitted (run mint-bench there to include it)"
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")

    # table, ready to paste into an issue or the README
    s = sysinfo or {}
    g = next(iter(s.get("gpus") or []), {})
    print(f"\n{g.get('name') or 'GPU unknown'}{f', {g['vram_gib']} GiB VRAM' if g.get('vram_gib') else ''} · {s.get('cpu', '?')} · "
          f"{s.get('ram_gib', '?')} GiB RAM · {s.get('os', '?')} · {doc['engine']['backend'] or '?'} · sd.cpp {doc['engine']['sdcpp_commit'] or '?'}")
    print("\n| Case | Model | Size | Steps | Median | First run | GPU memory in use* | RAM in use* | sd-server RAM |\n|---|---|---|---|---|---|---|---|---|")
    for r in results:
        if r.get("failed"):
            print(f"| {r['case']} | {r['model']} {r['quant'] or ''} | {r['size']} | {r['steps']} | failed | - | - | - | - |"); continue
        print(f"| {r['case']} | {r['model']} {r['quant'] or ''} | {r['size']} | {r['steps']} | {fmt(r['median_s'])} | "
              f"{fmt(r['first_s'])} | {str(r['gpu_mem_used_gib']) + ' GiB' if r['gpu_mem_used_gib'] else '-'} | "
              f"{str(r['ram_used_gib']) + ' GiB' if r.get('ram_used_gib') else '-'} | "
              f"{str(r['server_rss_gib']) + ' GiB' if r.get('server_rss_gib') else '-'} |")
    print("\n* peak for the whole GPU / the whole machine while the case ran, including every model the server has loaded")
    if s.get("ram_used_start_gib"): print(f"  RAM in use before the benchmark started: {s['ram_used_start_gib']} GiB")
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
