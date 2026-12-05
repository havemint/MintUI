"""Export generated images: other formats, sizes for where they go, GIF to video, a favicon set, a grid of several images,
and ZIPs with a prompts.csv. Plain functions on bytes and paths, using ffmpeg; no web server code, so MintUI Cloud can use
them as they are.

Settings travel inside PNGs as text chunks: sd.cpp's "parameters" and MintUI's own "mintui" (JSON). details="remove"
leaves no text chunk; JPG, WebP and video never carry them.
"""
import csv
import io
import json
import pathlib
import shutil
import struct
import subprocess
import tempfile
import zipfile
import zlib

PNG_SIG = b"\x89PNG\r\n\x1a\n"
TEXT_KINDS = (b"tEXt", b"iTXt", b"zTXt")
FORMATS = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp", "mp4": "video/mp4", "webm": "video/webm"}
# preset -> (width, height) of a centre crop that covers the box, or None for the image's own shape
PRESETS = {"original": None, "web": None, "og": (1200, 630), "instagram": (1080, 1350)}
FAVICON_PNGS = (16, 32, 48, 180, 192, 512)
FAVICON_ICO = (16, 32, 48)
MAX_FILES = 100


class ExportError(ValueError):
    pass


# ------------------------------------------------------------------ PNG text chunks
def png_chunks(png):
    """Yield (kind, data, raw chunk bytes) for each chunk of a PNG."""
    if png[:8] != PNG_SIG: raise ExportError("not a PNG")
    i = 8
    while i + 12 <= len(png):
        n = struct.unpack(">I", png[i:i + 4])[0]
        yield png[i + 4:i + 8], png[i + 8:i + 8 + n], png[i:i + 12 + n]
        i += 12 + n


def png_texts(png):
    """{key: text} from a PNG's tEXt and uncompressed iTXt chunks."""
    out = {}
    for kind, data, _ in png_chunks(png):
        try:
            if kind == b"tEXt":
                k, v = data.split(b"\0", 1); out[k.decode("latin-1")] = v.decode("latin-1")
            elif kind == b"iTXt":
                k, rest = data.split(b"\0", 1)
                if rest[0] == 0:   # not compressed: flag, method, language tag, translated keyword, text
                    out[k.decode("latin-1")] = rest[2:].split(b"\0", 2)[2].decode("utf-8")
        except (ValueError, IndexError):
            continue
    return out


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def png_set_texts(png, texts, keep_others=False):
    """The PNG with its text chunks replaced by texts ({key: str}, as uncompressed UTF-8 iTXt before IDAT)."""
    out, added = [PNG_SIG], False
    for kind, data, raw in png_chunks(png):
        if kind in TEXT_KINDS:
            key = data.split(b"\0", 1)[0].decode("latin-1", "replace")
            if not keep_others or key in texts: continue
        if kind == b"IDAT" and not added:
            out += [_chunk(b"iTXt", k.encode("latin-1") + b"\0\0\0\0\0" + v.encode("utf-8")) for k, v in texts.items()]
            added = True
        out.append(raw)
    return b"".join(out)


def mintui_settings(rec):
    """The settings worth carrying in a file, from a history record: no paths, nothing about this machine."""
    w, _, h = str(rec.get("size") or "").partition("x")
    d = {"v": 1, "prompt": rec.get("prompt") or "", "model": rec.get("model"), "seed": rec.get("seed"),
         "steps": rec.get("steps"), "cfg": rec.get("cfg"), "w": int(w) if w.isdigit() else None, "h": int(h) if h.isdigit() else None}
    return {k: v for k, v in d.items() if v not in (None, "")}


# ------------------------------------------------------------------ ffmpeg
def ff(*args, timeout=180):
    exe = shutil.which("ffmpeg")
    if not exe: raise ExportError("ffmpeg is needed to export")
    r = subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], capture_output=True, text=True, timeout=timeout)
    if r.returncode: raise RuntimeError("ffmpeg: " + (r.stderr.strip().splitlines() or ["failed"])[-1])


def _size_filter(preset):
    box = PRESETS[preset]
    if box: return f"scale={box[0]}:{box[1]}:force_original_aspect_ratio=increase:flags=lanczos,crop={box[0]}:{box[1]}"
    if preset == "web": return "scale='min(1024,iw)':'min(1024,ih)':force_original_aspect_ratio=decrease:flags=lanczos"
    return None


def convert_image(src, fmt, preset, tmp, details="keep", texts=None):
    """One still image in fmt (png, jpg, webp) at preset's size. A GIF gives its first frame. Returns bytes."""
    if fmt not in ("png", "jpg", "webp"): raise ExportError(f"unknown image format: {fmt}")
    if preset not in PRESETS: raise ExportError(f"unknown size: {preset}")
    src = pathlib.Path(src)
    if fmt == "png" and preset == "original" and src.suffix.lower() == ".png":
        png = src.read_bytes()
    else:
        out, vf = pathlib.Path(tmp) / f"out.{fmt}", [_size_filter(preset)]
        if fmt == "jpg": vf.append("format=yuvj420p")
        enc = {"png": ["-c:v", "png"], "jpg": ["-c:v", "mjpeg", "-q:v", "2"],
               "webp": ["-c:v", "libwebp", "-quality", "90" if preset == "original" else "82", "-compression_level", "6"]}[fmt]
        ff("-i", src, "-frames:v", "1", *(["-vf", ",".join(f for f in vf if f)] if any(vf) else []), *enc, out)
        png = out.read_bytes()
        if fmt != "png": return png
    if details == "remove": return png_set_texts(png, {})
    return png_set_texts(png, texts or {}, keep_others=True) if texts else png


def gif_to_video(src, fmt, tmp, loops=2):
    """A GIF as MP4 (H.264) or WebM (VP9), played loops times, sized to even pixels. Returns bytes."""
    if fmt not in ("mp4", "webm"): raise ExportError(f"unknown video format: {fmt}")
    out = pathlib.Path(tmp) / f"out.{fmt}"
    vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2:flags=lanczos,format=yuv420p"
    enc = ["-c:v", "libx264", "-preset", "slow", "-crf", "20", "-movflags", "+faststart"] if fmt == "mp4" \
        else ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "32", "-row-mt", "1"]
    ff("-stream_loop", max(0, loops - 1), "-i", src, "-vf", vf, "-an", *enc, out)
    return out.read_bytes()


def ico(pngs):
    """A .ico holding the given PNGs ({size: bytes}), largest last as browsers expect nothing in particular."""
    sizes = sorted(pngs)
    head, body, offset = struct.pack("<HHH", 0, 1, len(sizes)), b"", 6 + 16 * len(sizes)
    for s in sizes:
        data = pngs[s]
        head += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset + len(body))
        body += data
    return head + body


FAVICON_HTML = """<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon-32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
"""


def favicon_set(src, tmp):
    """{name: bytes} for a site's icons, made from the image's centre square."""
    pngs = {}
    for s in FAVICON_PNGS:
        out = pathlib.Path(tmp) / f"fav{s}.png"
        ff("-i", src, "-frames:v", "1", "-vf", f"crop='min(iw,ih)':'min(iw,ih)',scale={s}:{s}:flags=lanczos", "-c:v", "png", out)
        pngs[s] = png_set_texts(out.read_bytes(), {})
    files = {f"favicon-{s}.png": pngs[s] for s in (16, 32, 48)}
    files.update({"favicon.ico": ico({s: pngs[s] for s in FAVICON_ICO}), "apple-touch-icon.png": pngs[180],
                  "icon-192.png": pngs[192], "icon-512.png": pngs[512], "favicon.html": FAVICON_HTML.encode(),
                  "site.webmanifest": json.dumps({"icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                                                            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"}]}, indent=2).encode()})
    return files


def grid(items, tmp, tile=512, fmt="png"):
    """One image of several (path, label) side by side, label drawn on each tile. Returns bytes."""
    if not 2 <= len(items) <= 12: raise ExportError("a grid needs 2 to 12 images")
    cols = len(items) if len(items) <= 4 else 3 if len(items) in (5, 6, 9) else 4
    rows = -(-len(items) // cols)
    ins, parts = [], []
    for i, (p, label) in enumerate(items):
        ins += ["-i", p]
        lf = pathlib.Path(tmp) / f"label{i}.txt"   # read from a file: no escaping of quotes, colons or % in the graph
        if label: lf.write_text(str(label)[:60])
        txt = f",drawtext=textfile='{lf}':expansion=none:x=12:y=h-th-14:fontsize={tile // 22}:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=8" if label else ""
        parts.append(f"[{i}:v]scale={tile}:{tile}:force_original_aspect_ratio=decrease:flags=lanczos,"
                     f"pad={tile}:{tile}:(ow-iw)/2:(oh-ih)/2:color=white,format=rgb24{txt}[v{i}]")
    n = len(items)
    for i in range(n, rows * cols): parts.append(f"color=c=white:s={tile}x{tile}:d=1,format=rgb24[v{i}]")
    layout = "|".join(f"{(i % cols) * tile}_{(i // cols) * tile}" for i in range(rows * cols))
    graph = ";".join(parts) + ";" + "".join(f"[v{i}]" for i in range(rows * cols)) + f"xstack=inputs={rows * cols}:layout={layout}"
    out = pathlib.Path(tmp) / f"grid.{fmt}"
    ff(*ins, "-filter_complex", graph, "-frames:v", "1", *(["-c:v", "libwebp", "-quality", "85"] if fmt == "webp" else []), out)
    return out.read_bytes()


# ------------------------------------------------------------------ ZIP
CSV_FIELDS = ("file", "prompt", "model", "size", "seed", "steps", "cfg", "created")


def prompts_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in rows: w.writerow({k: r.get(k, "") if r.get(k) is not None else "" for k in CSV_FIELDS})
    return buf.getvalue().encode("utf-8-sig")   # BOM: Excel reads the prompts as UTF-8


def zip_files(files):
    """{name: bytes} -> ZIP bytes. Images are stored (already compressed); text is deflated."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            text = name.endswith((".csv", ".html", ".webmanifest", ".json"))
            z.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED if text else zipfile.ZIP_STORED)
    return buf.getvalue()


# ------------------------------------------------------------------ one call for a request
def _unique(name, used):
    stem, dot, ext = name.rpartition(".")
    n, out = 2, name
    while out in used: out = f"{stem}-{n}.{ext}"; n += 1
    used.add(out); return out


def export(items, fmt="png", preset="original", details="keep", grid_labels=False):
    """items: [(path, history record or None)]. Returns (filename, bytes, content type).
    One image gives the file itself; several, or the favicon set, give a ZIP with prompts.csv."""
    if not items: raise ExportError("Nothing to export")
    if len(items) > MAX_FILES: raise ExportError(f"At most {MAX_FILES} images at a time")
    if details not in ("keep", "remove"): raise ExportError("details must be keep or remove")
    with tempfile.TemporaryDirectory() as tmp:
        if preset == "grid":
            data = grid([(p, (r or {}).get("label", "") if grid_labels else "") for p, r in items], tmp, fmt="webp" if fmt == "webp" else "png")
            return f"compare-{pathlib.Path(items[0][0]).stem}.{'webp' if fmt == 'webp' else 'png'}", data, FORMATS["webp" if fmt == "webp" else "png"]
        if preset == "favicon":
            if len(items) != 1: raise ExportError("Make a favicon set from one image")
            p = pathlib.Path(items[0][0])
            return f"{p.stem}-favicon.zip", zip_files(favicon_set(p, tmp)), "application/zip"
        if fmt not in FORMATS and fmt != "original": raise ExportError(f"unknown format: {fmt}")
        files, used, rows = {}, set(), []
        for p, rec in items:
            p = pathlib.Path(p)
            ext = p.suffix.lower().lstrip(".") if fmt == "original" else fmt
            if fmt == "original" and ext != "png":   # GIFs and others as they are
                data = p.read_bytes()
            elif fmt in ("mp4", "webm"):
                if p.suffix.lower() != ".gif": raise ExportError("Only GIFs can be saved as video")
                data = gif_to_video(p, fmt, tmp)
            else:
                texts = {"mintui": json.dumps(mintui_settings(rec), ensure_ascii=False)} if rec and ext == "png" else None
                data = convert_image(p, ext, preset, tmp, details, texts)
            name = _unique(p.stem + ("" if preset == "original" else f"-{preset}") + f".{ext}", used)
            files[name] = data
            if rec: rows.append({**rec, "file": name})
        if len(files) == 1:
            (name, data), = files.items()
            return name, data, FORMATS.get(name.rsplit(".", 1)[-1], "application/octet-stream")
        if details == "keep" and rows: files["prompts.csv"] = prompts_csv(rows)
        return f"mintui-{len(items)}-images.zip", zip_files(files), "application/zip"
