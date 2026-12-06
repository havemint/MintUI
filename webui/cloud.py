"""MintUI Cloud from inside the free app: the same models on rented GPUs, paid with credits.

You paste an API key (made on the Cloud's Account page); it is kept in state/cloud.json (readable by you only) and
sent only to the Cloud, by this server: the browser never sees it again. Cloud models then appear in the model
picker as "<name> (Cloud)". Nothing is sent to the Cloud unless you connect a key and pick one of its models.
Plain functions, standard library only.
"""
import base64
import json
import os
import pathlib
import re
import time
import urllib.error
import urllib.request

BASE = os.environ.get("MINTUI_CLOUD_URL", "https://cloud.havemint.com").rstrip("/")
PREFIX = "cloud:"
KEY_RE = re.compile(r"^mint_[A-Za-z0-9_-]{8,200}$")
GIVE_UP_S = 900
_MODELS = {"at": 0.0, "key": None, "list": []}


class CloudError(Exception):
    """The Cloud said no (or could not be reached). `user` is True when the message is for the person (bad key, no credits)."""
    def __init__(self, message, status=0):
        super().__init__(message)
        self.status = status
        self.user = 400 <= status < 500


def _call(method, path, key=None, body=None, timeout=30, raw=False):
    data = None if body is None else json.dumps(body).encode()
    headers = {"User-Agent": "MintUI-free-app"}
    if data: headers["Content-Type"] = "application/json"
    if key: headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = r.read()
    except urllib.error.HTTPError as e:
        try: msg = json.loads(e.read()).get("error") or f"HTTP {e.code}"
        except ValueError: msg = f"HTTP {e.code}"
        finally: e.close()
        if e.code == 401: msg = "The Cloud does not accept this API key. Make a new one on the Cloud's Account page."
        raise CloudError(str(msg), e.code) from None
    except (urllib.error.URLError, OSError) as e:
        raise CloudError(f"Cannot reach MintUI Cloud ({getattr(e, 'reason', e)})") from None
    if raw: return payload
    try: return json.loads(payload)
    except ValueError: raise CloudError("The Cloud sent an unreadable answer") from None


# ---- the key: state/cloud.json, owner-only
class Store:
    def __init__(self, path):
        self.path = pathlib.Path(path)

    def key(self):
        try: k = json.loads(self.path.read_text()).get("key")
        except (OSError, ValueError): return None
        return k if isinstance(k, str) and KEY_RE.match(k) else None

    def save(self, key):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: json.dump({"key": key}, f)
        os.chmod(self.path, 0o600)
        _MODELS["at"] = 0.0

    def clear(self):
        try: self.path.unlink()
        except FileNotFoundError: pass
        _MODELS["at"] = 0.0


def balance(key):
    return int(_call("GET", "/api/v1/balance", key)["balance"])


def connect(store, key):
    """Check the key against the Cloud and keep it. Returns the balance."""
    key = (key or "").strip()
    if not KEY_RE.match(key): raise ValueError("That does not look like an API key (it starts with mint_). Make one on the Cloud's Account page.")
    n = balance(key)
    store.save(key)
    return n


# ---- models, shaped like the local catalog so the picker, edit switch and defaults work unchanged
def models(key):
    """The Cloud's models as catalog entries (cached 5 minutes); [] when not connected or offline."""
    if not key: return []
    if _MODELS["key"] != key or time.time() - _MODELS["at"] > 300:
        try: lst = _call("GET", "/api/v1/models", timeout=8)["models"]
        except (CloudError, KeyError, TypeError): lst = _MODELS["list"] if _MODELS["key"] == key else []
        _MODELS.update(at=time.time(), key=key, list=lst)
    out = []
    for m in _MODELS["list"]:
        c = m.get("credits") or {}
        out.append({"id": PREFIX + m["id"], "title": f"{m['title']} (Cloud)", "recipe": None, "files": {}, "installed": True,
                    "default": False, "edit": bool(m.get("edit")), "steps": m.get("steps", 4), "cfg": m.get("cfg", 1.0),
                    "negative": False, "timings": [], "license": None, "cloud": True, "credits": c,
                    "notes": f"Runs on MintUI Cloud GPUs. {c.get('generate', '?')} credits per image"
                             + (f", {c['edit']} to edit." if c.get("edit") else ".")})
    return out


# ---- one image
def generate(key, model, prompt, w, h, seed, steps, cfg, input_bytes=None):
    """Make one image on the Cloud. Returns (png bytes, seed, credits charged, balance now)."""
    body = {"model": model["id"][len(PREFIX):], "prompt": prompt, "size": f"{w}x{h}", "seed": seed, "format": "png"}
    if steps != model["steps"]: body["steps"] = steps
    if abs(cfg - model["cfg"]) > 1e-9: body["cfg"] = cfg
    if input_bytes: body["ref_image"] = base64.b64encode(input_bytes).decode()
    job = _call("POST", "/api/v1/generate", key, body, timeout=60)
    t0 = time.time()
    while job.get("status") == "queued":
        if time.time() - t0 > GIVE_UP_S: raise CloudError("Gave up waiting for the Cloud after 15 minutes. Credits are refunded if the image fails.")
        time.sleep(1.0)
        job = _call("GET", f"/api/v1/jobs/{job['id']}", key)
    if job.get("status") == "blocked":
        raise CloudError("The Cloud's safety check refused this prompt. The credits were refunded.", 422)
    if job.get("status") != "done":
        raise CloudError("The Cloud could not make this image. The credits were refunded.")
    png = _call("GET", f"/api/v1/jobs/{job['id']}/image", key, timeout=60, raw=True)
    if png[:8] != b"\x89PNG\r\n\x1a\n": raise CloudError("The Cloud sent something that is not a PNG image")
    try: left = balance(key)
    except CloudError: left = None
    return png, int(job.get("seed", seed)), int(job.get("credits") or 0), left
