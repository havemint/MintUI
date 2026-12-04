#!/usr/bin/env python3
"""MintUI desktop app: the web UI in its own window.

Uses the web UI that is already running (the mintui-webui service) if there is one. If not, and the
project folder is readable, it starts webui/server.py for as long as the window is open.
The window is pywebview (on Linux: WebKitGTK; sudo apt install python3-webview). Without pywebview
it opens the web UI in the default browser instead.

usage: mintui [--port 7860] [--browser]
Environment: MINTUI_ROOT  project folder (set by scripts/install-desktop.sh)
"""
import argparse
import json
import os
import pathlib
import signal
import socket
import subprocess
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get("MINTUI_ROOT") or HERE.parent)
DATA = pathlib.Path(os.environ.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local/share") / "mintui"
CACHE = pathlib.Path(os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache") / "mintui"


def web_ui_at(port):
    """True if a MintUI web UI answers on 127.0.0.1:port."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=1.5) as r:
            return isinstance(json.load(r), dict)
    except (OSError, ValueError):
        return False


def free_port(start):
    for p in range(start, start + 40):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p)); return p
            except OSError:
                continue
    sys.exit("no free port for the web UI")


def _die_with_parent():
    """In the child: get SIGTERM when the app exits, even if it is killed (Linux)."""
    try:
        import ctypes
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)   # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        pass


def start_web_ui(port):
    """Start webui/server.py from the project folder; returns (process, port) or (None, None)."""
    server = ROOT / "webui" / "server.py"
    if not os.access(server, os.R_OK):
        return None, None
    port = free_port(port)
    CACHE.mkdir(parents=True, exist_ok=True)
    log = open(CACHE / "webui.log", "ab")
    proc = subprocess.Popen([sys.executable, "-I", str(server), "--bind", "127.0.0.1", "--port", str(port)],
                            cwd=server.parent, stdout=log, stderr=subprocess.STDOUT,
                            preexec_fn=_die_with_parent if sys.platform.startswith("linux") else None)
    for _ in range(60):
        if proc.poll() is not None: return None, None
        if web_ui_at(port): return proc, port
        time.sleep(0.25)
    proc.terminate()
    return None, None


NOT_RUNNING = """<!doctype html><meta charset="utf-8"><body style="font:15px/1.5 system-ui;margin:40px;color:#12201c;background:#f3f7f5">
<h2 style="margin-top:0">The MintUI web UI is not running</h2>
<p>Start the service, then open MintUI again:</p>
<pre style="background:#12201c;color:#eef6f2;padding:12px 14px;border-radius:8px">sudo systemctl start mintui-webui</pre>
<p>Or run <code>./install.sh --services</code> in the MintUI folder once so it starts at boot.</p></body>"""


def main():
    ap = argparse.ArgumentParser(prog="mintui", description="Open MintUI in its own window.")
    ap.add_argument("--port", type=int, default=int(os.environ.get("MINTUI_PORT", "7860")), help="web UI port (default: 7860)")
    ap.add_argument("--browser", action="store_true", help="open in the default browser instead of a window")
    a = ap.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))   # run the cleanup below on logout / kill too

    proc, port = (None, a.port) if web_ui_at(a.port) else start_web_ui(a.port)
    url = f"http://127.0.0.1:{port}/" if port else None
    try:
        try:
            if a.browser: raise ImportError
            import webview
        except ImportError:
            if not url: sys.exit(NOT_RUNNING.split("<p>")[0].split(">")[-1] + " (sudo systemctl start mintui-webui)")
            if not a.browser: print("pywebview is not installed (sudo apt install python3-webview): opening the browser", file=sys.stderr)
            subprocess.run(["xdg-open", url], check=False)
            if proc:
                print("The web UI runs until you press Ctrl+C here.", file=sys.stderr)
                proc.wait()
            return
        try:   # one name for the window, the dock and the .desktop file (app id "mintui")
            from gi.repository import GLib
            GLib.set_prgname("mintui"); GLib.set_application_name("MintUI")
        except Exception:
            pass
        webview.settings["ALLOW_DOWNLOADS"] = True
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        DATA.mkdir(parents=True, exist_ok=True)
        webview.create_window("MintUI", url=url, html=None if url else NOT_RUNNING, width=1400, height=920,
                              min_size=(820, 560), text_select=True, background_color="#f3f7f5")
        icon = next((str(p) for p in (DATA / "mintui.png", ROOT / "webui/static/brand/icon-512.png") if p.is_file()), None)
        webview.start(private_mode=False, storage_path=str(DATA / "webview"), icon=icon)
    finally:
        if proc:
            proc.terminate()
            try: proc.wait(5)
            except subprocess.TimeoutExpired: proc.kill()


if __name__ == "__main__":
    main()
