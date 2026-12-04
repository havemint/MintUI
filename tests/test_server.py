"""Web UI server tests: pages, assets and the security rules. No engine or models needed.

Run: python3 -m unittest discover -s tests -v
The server is started on a free port with the engine port pointing at nothing (127.0.0.1:9).
Only GET requests and refused POSTs are sent, so nothing in gen/ or state/ changes.
"""
import http.client
import json
import pathlib
import re
import socket
import subprocess
import sys
import time
import unittest
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.proc = subprocess.Popen([sys.executable, "-I", str(ROOT / "webui" / "server.py"), "--port", str(cls.port), "--sd-port", "9"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{cls.port}/", timeout=1).close(); return
            except OSError:
                time.sleep(0.1)
        cls.proc.kill(); raise RuntimeError("web UI did not start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait(5)

    def req(self, method, path, body=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": host or f"127.0.0.1:{self.port}", **(headers or {})}
        c.request(method, path, body=body, headers=h)
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, dict(r.getheaders()), data

    def post_json(self, path, obj, origin=None, ctype="application/json"):
        h = {"Content-Type": ctype, "Origin": origin or f"http://127.0.0.1:{self.port}"}
        return self.req("POST", path, json.dumps(obj).encode(), h)

    # ---- pages and assets
    def test_pages_and_their_assets_load(self):
        pages = ["/", "/index.html", "/examples.html", "/setup.html", "/help.html"]
        assets = set()
        for p in pages:
            status, headers, body = self.req("GET", p)
            self.assertEqual(status, 200, p)
            self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff", p)
            html = body.decode()
            self.assertIn("MintUI", html, p)
            assets |= {u for u in re.findall(r'(?:src|href)="([^"#?:]+)"', html)
                       if not u.startswith("//") and "${" not in u and " " not in u}   # skip URLs built in JS
        assets |= {"/manifest.webmanifest", "/brand/mark.svg", "/brand/icon-512.png", "/brand/icon-maskable-512.png",
                   "/examples.json", "/prompt-kit.json", "/setup.md", "/webui-howto.md"}
        for a in sorted(assets):
            status, _, _ = self.req("GET", "/" + a.lstrip("/"))
            self.assertEqual(status, 200, a)

    def test_manifest_icons_exist(self):
        _, _, body = self.req("GET", "/manifest.webmanifest")
        for icon in json.loads(body)["icons"]:
            self.assertEqual(self.req("GET", "/" + icon["src"])[0], 200, icon["src"])

    def test_every_example_image_is_served(self):
        _, _, body = self.req("GET", "/examples.json")
        data = json.loads(body)
        items = data if isinstance(data, list) else data.get("examples", [])
        self.assertGreater(len(items), 100)
        missing = [e["image"] for e in items if e.get("image") and self.req("GET", "/" + e["image"].lstrip("/"))[0] != 200]
        self.assertEqual(missing, [])

    def test_api_without_engine(self):
        status, _, body = self.req("GET", "/api/status")
        self.assertEqual(status, 200); self.assertIsInstance(json.loads(body), dict)
        status, _, body = self.req("GET", "/api/models")
        self.assertEqual(status, 200); self.assertIsInstance(json.loads(body)["models"], list)

    # ---- security rules
    def test_unknown_host_is_refused(self):   # DNS rebinding
        self.assertEqual(self.req("GET", "/api/status", host="evil.example")[0], 421)
        self.assertEqual(self.req("GET", "/", host=f"evil.example:{self.port}")[0], 421)

    def test_post_must_be_json(self):
        status, _, _ = self.post_json("/api/model", {"id": "x"}, ctype="text/plain")
        self.assertEqual(status, 415)

    def test_cross_origin_post_is_refused(self):
        status, _, _ = self.post_json("/api/clear", {}, origin="http://evil.example")
        self.assertEqual(status, 403)

    def test_paths_outside_the_static_folder_are_not_served(self):
        for p in ["/../README.md", "/%2e%2e/README.md", "/..%2fREADME.md", "/../../etc/passwd", "/../webui/server.py"]:
            status, _, body = self.req("GET", p)
            self.assertNotEqual(status, 200, p)
            self.assertNotIn(b"MintUI", body if status == 200 else b"", p)

    def test_delete_only_touches_history_files(self):
        before = (ROOT / "README.md").read_bytes()
        for f in ["../README.md", "README.md", "/etc/passwd", "gen/web-ui/history.jsonl", "gen/web-ui/../../README.md"]:
            status, _, _ = self.post_json("/api/delete", {"file": f})
            self.assertGreaterEqual(status, 400, f)
        self.assertEqual((ROOT / "README.md").read_bytes(), before)


class FilesTest(unittest.TestCase):
    def test_json_files_parse(self):
        for f in ["models.json", "webui/static/examples.json", "webui/static/prompt-kit.json", "webui/static/manifest.webmanifest"]:
            json.loads((ROOT / f).read_text())

    def test_commands_start(self):
        for script, prog in [("cli/mint_gen.py", "mint-gen"), ("cli/mint_anim.py", "mint-anim"), ("cli/mint_bench.py", "mint-bench"), ("app/mintui.py", "mintui")]:
            out = subprocess.run([sys.executable, "-I", str(ROOT / script), "--help"], capture_output=True, text=True, timeout=30)
            self.assertEqual(out.returncode, 0, script + out.stderr)
            self.assertIn(f"usage: {prog}", out.stdout)

    def test_benchmark_system_info_is_anonymous(self):
        sys.path.insert(0, str(ROOT / "cli"))
        import mint_bench
        text = json.dumps(mint_bench.system_info())
        self.assertNotIn(socket.gethostname(), text)
        self.assertNotIn(str(pathlib.Path.home()), text)


if __name__ == "__main__":
    unittest.main()
