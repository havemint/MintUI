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

    def test_benchmark_lists_each_vulkan_gpu(self):
        sys.path.insert(0, str(ROOT / "cli"))
        import mint_bench
        sample = ("Devices:\n========\nGPU0:\n\tdeviceType = PHYSICAL_DEVICE_TYPE_DISCRETE_GPU\n\tdeviceName = GPU A\n"
                  "\tdriverName = NVIDIA\n\tdriverInfo = 580\nGPU1:\n\tdeviceType = PHYSICAL_DEVICE_TYPE_CPU\n\tdeviceName = llvmpipe\n"
                  "GPU2:\n\tdeviceType = PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU\n\tdeviceName = GPU B\n\tdriverName = radv\n")
        orig, mint_bench.run = mint_bench.run, lambda cmd: sample
        try:
            devs = mint_bench.vulkan_devices()
        finally:
            mint_bench.run = orig
        self.assertEqual([d["device"] for d in devs], ["GPU A", "GPU B"])
        self.assertEqual(devs[0]["driver"], "NVIDIA 580")

    def test_benchmark_large_suite(self):
        sys.path.insert(0, str(ROOT / "cli"))
        import mint_bench
        ids = [c[0] for c in mint_bench.ALL]
        self.assertEqual(len(ids), len(set(ids)))
        large = mint_bench.SUITES["large"]
        self.assertTrue(all(c[0] in ids for c in large))
        self.assertTrue(large[-1][3].startswith("4096"), "4K runs last: a card without the memory may lose its GPU there")
        sizes = {c[0]: c[3] for c in mint_bench.ALL}
        self.assertEqual(sizes["t2i-1024"], "1024x1024")   # the same case id means the same image in every suite

    def test_bench_table_merges_reports(self):
        import tempfile
        doc = {"tool": "mint-bench", "schema": 2, "engine": {"backend": "vulkan"}, "date": "2026-12-04T00:00:00+00:00",
               "system": {"gpus": [{"name": "Card", "vram_gib": 12.0}], "vulkan": {"device": "Card X"}, "ram_gib": 31.0, "os": "Ubuntu"},
               "results": [{"case": "t2i-1024", "median_s": 20.5, "gpu_mem_used_gib": 9.1, "ram_used_gib": 7.2}], "skipped": []}
        with tempfile.TemporaryDirectory() as d:
            (pathlib.Path(d) / "bench-1.json").write_text(json.dumps(doc))
            (pathlib.Path(d) / "bench-2.json").write_text(json.dumps({**doc, "engine": {"backend": "cpu"},
                                                                    "results": [{"case": "t2i-1024", "median_s": 400}]}))
            out = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/bench_table.py"), d], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        rows = [l for l in out.stdout.splitlines() if l.startswith("| ") and "GPU |" not in l]
        self.assertEqual(len(rows), 2)
        self.assertIn("Card X", rows[0]); self.assertIn("20.5 s", rows[0]); self.assertIn("7.2 GiB", rows[0])
        self.assertIn("CPU only", rows[1])


class ExportTest(unittest.TestCase):
    """webui/export.py: formats, sizes, details in the file, ZIP, favicon, grid and GIF to video."""
    @classmethod
    def setUpClass(cls):
        import tempfile
        sys.path.insert(0, str(ROOT / "webui"))
        import export, server
        cls.E, cls.server, cls.tmp = export, server, pathlib.Path(tempfile.mkdtemp())
        ff = lambda *a: subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True)
        cls.png, cls.gif = cls.tmp / "a.png", cls.tmp / "a.gif"
        ff("-f", "lavfi", "-i", "testsrc2=s=640x480", "-frames:v", "1", str(cls.png))
        cls.png.write_bytes(export.png_set_texts(cls.png.read_bytes(), {"parameters": "a fox\nSeed: 7"}))
        ff("-f", "lavfi", "-i", "testsrc2=s=320x240:r=5", "-t", "1", str(cls.gif))
        cls.rec = {"prompt": "a fox, \"quoted\"", "model": "flux2-klein-9b", "size": "640x480", "seed": 7, "steps": 4, "cfg": 1, "file": "gen/x.png"}

    @classmethod
    def tearDownClass(cls):
        import shutil
        shutil.rmtree(cls.tmp)

    def probe(self, data, ext):
        p = self.tmp / f"probe.{ext}"; p.write_bytes(data)
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,width,height",
                              "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True).stdout.strip()
        codec, w, h = out.split(",")
        return codec, int(w), int(h)

    def test_formats_and_sizes(self):
        for fmt, preset, want in [("png", "original", ("png", 640, 480)), ("webp", "web", ("webp", 640, 480)),
                                  ("jpg", "og", ("mjpeg", 1200, 630)), ("webp", "instagram", ("webp", 1080, 1350))]:
            name, data, ctype = self.E.export([(self.png, self.rec)], fmt, preset)
            self.assertEqual(self.probe(data, fmt), want, (fmt, preset))
            self.assertTrue(name.endswith("." + fmt)); self.assertEqual(ctype, self.E.FORMATS[fmt])

    def test_details_in_png(self):
        _, kept, _ = self.E.export([(self.png, self.rec)], "png", "original", "keep")
        texts = self.E.png_texts(kept)
        self.assertEqual(json.loads(texts["mintui"])["prompt"], 'a fox, "quoted"')
        self.assertIn("parameters", texts)
        _, gone, _ = self.E.export([(self.png, self.rec)], "png", "web", "remove")
        self.assertEqual(self.E.png_texts(gone), {})
        self.assertNotIn(b"tEXt", gone); self.assertNotIn(b"iTXt", gone)

    def test_zip_and_csv(self):
        import csv, io, zipfile
        name, data, ctype = self.E.export([(self.png, self.rec), (self.png, self.rec), (self.gif, None)], "webp", "web")
        self.assertEqual(ctype, "application/zip")
        z = zipfile.ZipFile(io.BytesIO(data))
        self.assertEqual(sorted(z.namelist()), ["a-web-2.webp", "a-web-3.webp", "a-web.webp", "prompts.csv"])   # same names get -2, -3
        rows = list(csv.DictReader(io.StringIO(z.read("prompts.csv").decode("utf-8-sig"))))
        self.assertEqual([r["prompt"] for r in rows], ['a fox, "quoted"'] * 2)

    def test_saved_settings_join_sdcpp_text(self):   # what generate() writes into each new PNG
        import json
        src = self.E.png_set_texts(self.png.read_bytes(), {"parameters": "a fox\nSteps: 4, Seed: 7"})
        out = self.E.png_set_texts(src, {"mintui": json.dumps(self.E.mintui_settings(self.rec))}, keep_others=True)
        t = self.E.png_texts(out)
        self.assertEqual(t["parameters"], "a fox\nSteps: 4, Seed: 7")
        self.assertEqual(json.loads(t["mintui"])["prompt"], self.rec["prompt"])

    def test_original_files_zip(self):
        import io, zipfile
        _, data, _ = self.E.export([(self.png, self.rec), (self.gif, None)], "original")
        z = zipfile.ZipFile(io.BytesIO(data))
        self.assertEqual(sorted(z.namelist()), ["a.gif", "a.png", "prompts.csv"])
        self.assertEqual(z.read("a.gif"), self.gif.read_bytes())   # GIFs as they are
        self.assertIn("mintui", self.E.png_texts(z.read("a.png")))

    def test_favicon(self):
        import io, zipfile
        _, data, _ = self.E.export([(self.png, None)], preset="favicon")
        z = zipfile.ZipFile(io.BytesIO(data))
        self.assertIn("favicon.ico", z.namelist()); self.assertIn("apple-touch-icon.png", z.namelist())
        ico = z.read("favicon.ico")
        self.assertEqual(ico[:6], b"\0\0\1\0\3\0")   # an icon with 3 images
        self.assertEqual(self.probe(z.read("icon-512.png"), "png"), ("png", 512, 512))

    def test_grid_and_video(self):
        _, data, _ = self.E.export([(self.png, {"label": "Qwen: 'x' 100%"}), (self.png, {"label": "b"}), (self.png, None)], preset="grid", grid_labels=True)
        self.assertEqual(self.probe(data, "png"), ("png", 1536, 512))
        _, mp4, _ = self.E.export([(self.gif, None)], "mp4")
        self.assertEqual(self.probe(mp4, "mp4"), ("h264", 320, 240))
        with self.assertRaises(self.E.ExportError): self.E.export([(self.png, None)], "mp4")

    def test_endpoint_refuses_paths_outside_gen(self):
        for bad in (["../models.json"], ["/etc/passwd"], ["gen/../webui/server.py"], []):
            with self.assertRaises(ValueError, msg=bad): self.server.export_request({"files": bad})


if __name__ == "__main__":
    unittest.main()
