#!/usr/bin/env python3
"""Merge mint-bench JSON files from many machines into one Markdown table, fastest GPU first.

usage: scripts/bench_table.py reports/                 # every *.json below the folder (report .tar.gz too)
       scripts/bench_table.py a.json b.json --csv      # CSV instead of Markdown

Times are the median of the timed runs; "first" (model loading) is left out. RAM and GPU memory are the
peaks during the 1024x1024 image case (whole machine / whole GPU, so other programs count too).
"""
import argparse
import csv
import io
import json
import pathlib
import sys
import tarfile

CASES = [("t2i-768", "klein 768"), ("t2i-1024", "klein 1024"), ("edit-1024", "edit 1024"),
         ("zimage-1024", "Z-Image 1024"), ("qwen-1024x640", "Qwen 1024x640")]


def load(paths):
    for p in paths:
        p = pathlib.Path(p)
        files = sorted(p.rglob("*")) if p.is_dir() else [p]
        for f in files:
            if f.name.endswith(".json") and f.name.startswith("bench-"):
                yield str(f), f.read_text()
            elif f.name.endswith(".tar.gz"):
                with tarfile.open(f) as t:
                    for m in t.getmembers():
                        if m.isfile() and pathlib.PurePath(m.name).name.startswith("bench-") and m.name.endswith(".json"):
                            yield f"{f}:{m.name}", t.extractfile(m).read().decode()


def row(src, doc):
    s = doc.get("system") or {}
    gpus = s.get("gpus") or []
    vk = (s.get("vulkan") or {}).get("device")
    backend = (doc.get("engine") or {}).get("backend") or "?"
    gpu = vk if backend != "cpu" and vk else ("CPU only" if backend == "cpu" else (gpus[0].get("name") if gpus else "?"))
    vram = next((g.get("vram_gib") for g in gpus if g.get("vram_gib")), None)
    res = {r["case"]: r for r in doc.get("results", [])}
    big = res.get("t2i-1024") or next(iter(res.values()), {})
    out = {"gpu": gpu, "vram_gib": vram, "ram_gib": s.get("ram_gib"), "cpu": s.get("cpu"), "os": s.get("os"),
           "backend": backend, "sdcpp": (doc.get("engine") or {}).get("sdcpp_commit"),
           "peak_gpu_gib": big.get("gpu_mem_used_gib"), "peak_ram_gib": big.get("server_rss_gib") or big.get("ram_used_gib"),
           "note": doc.get("note", ""), "date": (doc.get("date") or "")[:10], "source": src}
    for cid, _ in CASES:
        out[cid] = (res.get(cid) or {}).get("median_s")
    out["incomplete"] = bool(doc.get("skipped")) and not res.get("t2i-1024")
    return out


def fmt(v, unit=""):
    return "-" if v in (None, "") else f"{v:g}{unit}" if isinstance(v, (int, float)) else str(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--csv", action="store_true")
    a = ap.parse_args()
    rows = []
    for src, text in load(a.paths):
        try:
            doc = json.loads(text)
        except ValueError:
            print(f"skipped, not JSON: {src}", file=sys.stderr); continue
        if doc.get("tool") not in ("mint-bench", "sd-bench"):   # sd-bench: the old name
            continue
        rows.append(row(src, doc))
    if not rows:
        sys.exit("no mint-bench JSON found")
    rows.sort(key=lambda r: (r["t2i-1024"] is None, r["t2i-1024"] or 0))

    if a.csv:
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
        print(buf.getvalue(), end="")
        return
    head = ["GPU", "VRAM", "RAM", "Backend"] + [n for _, n in CASES] + ["Peak GPU mem", "Peak RAM", "OS", "Note"]
    print("| " + " | ".join(head) + " |\n|" + "---|" * len(head))
    for r in rows:
        cells = [r["gpu"], fmt(r["vram_gib"], " GiB"), fmt(r["ram_gib"], " GiB"), r["backend"]]
        cells += [fmt(r[c], " s") for c, _ in CASES]
        cells += [fmt(r["peak_gpu_gib"], " GiB"), fmt(r["peak_ram_gib"], " GiB"), r["os"] or "?", (r["note"] or "").replace("|", "/")]
        print("| " + " | ".join(str(c) for c in cells) + " |")
    print(f"\n{len(rows)} result(s). Times: median through sd-server, model already loaded. Peaks: during klein 1024x1024; Peak RAM is sd-server's own memory where measured (mint-bench schema 3+), else the whole machine's (meaningless in containers).")


if __name__ == "__main__":
    main()
