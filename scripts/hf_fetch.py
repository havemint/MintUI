#!/usr/bin/env python3
"""Download one file from a public Hugging Face repo, resuming if interrupted (up to 8 attempts), and verify its sha256.

usage: hf_fetch.py <owner/repo> <path-in-repo> <dest-dir> [--revision REV]

- The file must be listed by https://huggingface.co/api/models/<repo> (no guessed filenames).
- Gated repos are refused: the user must accept those licences and download them deliberately.
- Writes <dest-dir>/<basename>.part while downloading, renames it only after the hash matches.
- No token is read or sent.
"""
import argparse
import hashlib
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"
RESOLVE = "https://huggingface.co/{repo}/resolve/{rev}/{path}"
CHUNK = 8 * 1024 * 1024
UA = "MintUI-hf-fetch/0.1"
ATTEMPTS = 8


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("path")
    ap.add_argument("dest")
    ap.add_argument("--revision", default="main")
    ap.add_argument("--expect-sha256", help="refuse unless the API reports this sha256 (pins the exact file)")
    a = ap.parse_args()

    meta = get_json(API.format(repo=a.repo, rev=urllib.parse.quote(a.revision, safe="")))
    if meta.get("gated"):
        sys.exit(f"refusing: {a.repo} is gated ({meta['gated']}); accept its licence and download it yourself")
    entry = next((s for s in meta.get("siblings", []) if s["rfilename"] == a.path), None)
    if entry is None:
        close = [s["rfilename"] for s in meta.get("siblings", []) if os.path.basename(a.path).split(".")[0].lower() in s["rfilename"].lower()]
        sys.exit(f"not found in {a.repo}: {a.path}\nsimilar: {close[:10]}")
    lfs = entry.get("lfs") or {}
    size, want = lfs.get("size") or entry.get("size"), lfs.get("sha256")
    if not want:
        sys.exit(f"no sha256 published for {a.path}; refusing to download unverified")
    if a.expect_sha256 and want != a.expect_sha256:
        sys.exit(f"pinned sha256 differs from the repo's for {a.path}\n pinned {a.expect_sha256}\n repo   {want}")

    os.makedirs(a.dest, exist_ok=True)
    final = os.path.join(a.dest, os.path.basename(a.path))
    part = final + ".part"
    commit = meta.get("sha", a.revision)
    print(f"{a.repo}@{commit[:10]} {a.path} ({size / 2**30:.2f} GiB) -> {final}", flush=True)

    if os.path.exists(final):
        if os.path.getsize(final) == size and sha256_of(final) == want:
            print("already present, sha256 OK")
            return
        sys.exit(f"{final} exists but does not match; move it away first (not deleting it)")

    url = RESOLVE.format(repo=a.repo, rev=commit, path=urllib.parse.quote(a.path))
    last = -1
    for attempt in range(1, ATTEMPTS + 1):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if have >= size:
            break
        if attempt > 1:
            wait = min(60, 5 * 2 ** (attempt - 2))
            print(f"  connection ended at {have / 2**30:.2f} GiB; resuming in {wait} s (attempt {attempt}/{ATTEMPTS})", flush=True)
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": f"bytes={have}-"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r, open(part, "ab" if have else "wb") as out:
                if have and r.status != 206:
                    sys.exit("server ignored the resume request; delete the .part file and retry")
                done = have
                for block in iter(lambda: r.read(CHUNK), b""):
                    out.write(block)
                    done += len(block)
                    pct = done * 100 // size
                    if pct // 10 != last:
                        last = pct // 10
                        print(f"  {pct:3d}%  {done / 2**30:.2f}/{size / 2**30:.2f} GiB", flush=True)
        except (OSError, http.client.HTTPException) as e:   # URLError, timeouts, resets, IncompleteRead
            print(f"  download interrupted: {e}", flush=True)
    have = os.path.getsize(part) if os.path.exists(part) else 0
    if have < size:
        sys.exit(f"download incomplete after {ATTEMPTS} attempts ({have / 2**30:.2f} of {size / 2**30:.2f} GiB); "
                 "run the installer again to resume")
    if have > size:
        sys.exit(f"{part} is larger than the published size; delete it and retry")

    got = sha256_of(part)
    if got != want:
        sys.exit(f"sha256 MISMATCH for {part}\n want {want}\n got  {got}\n(file kept for inspection)")
    os.replace(part, final)
    print(f"OK sha256 {want}")


if __name__ == "__main__":
    main()
