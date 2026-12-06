"""MintUI Cloud inside the free app, against a fake Cloud on this machine (no network, no engine, no credits).

Run: python3 -m unittest discover -s tests -v
"""
import json
import os
import pathlib
import struct
import sys
import tempfile
import threading
import unittest
import unittest.mock
import zlib
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEY = "mint_" + "a" * 24


def tiny_png():
    def chunk(k, d): return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00")) + chunk(b"IEND", b"")


class FakeCloud(BaseHTTPRequestHandler):
    seen = []   # (method, path, auth, body)
    polls = 0
    outcome = "done"

    def log_message(self, *a): pass

    def reply(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data))); self.end_headers()
        self.wfile.write(data)

    def handle_any(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n)) if n else None
        auth = self.headers.get("Authorization")
        FakeCloud.seen.append((self.command, self.path, auth, body))
        if self.path == "/api/v1/models":
            return self.reply(200, {"models": [
                {"id": "z-image-turbo", "title": "Z-Image Turbo", "credits": {"generate": 2}, "edit": False, "steps": 8, "cfg": 1.0},
                {"id": "flux2-klein-4b", "title": "FLUX.2 klein 4B", "credits": {"generate": 2, "edit": 3}, "edit": True, "steps": 4, "cfg": 1.0}]})
        if auth != f"Bearer {KEY}": return self.reply(401, {"error": "invalid or revoked API key", "code": "bad_key"})
        if self.path == "/api/v1/balance": return self.reply(200, {"balance": 17})
        if self.path == "/api/v1/generate":
            if body["prompt"] == "no credits": return self.reply(402, {"error": "not enough credits: this needs 2", "code": "no_credits"})
            FakeCloud.polls = 0
            return self.reply(201, {"id": "j1", "status": "queued", "seed": body.get("seed", 5), "credits": 2})
        if self.path == "/api/v1/jobs/j1":
            FakeCloud.polls += 1
            st = "queued" if FakeCloud.polls < 2 else FakeCloud.outcome
            return self.reply(200, {"id": "j1", "status": st, "seed": 123, "credits": 2})
        if self.path == "/api/v1/jobs/j1/image": return self.reply(200, tiny_png(), "image/png")
        self.reply(404, {"error": "not found"})
    do_GET = do_POST = handle_any


class CloudTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = HTTPServer(("127.0.0.1", 0), FakeCloud)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        os.environ["MINTUI_CLOUD_URL"] = f"http://127.0.0.1:{cls.httpd.server_port}"
        sys.path.insert(0, str(ROOT / "webui"))
        global cloud, server
        import cloud, server   # noqa: E401  (after the env var: cloud reads it on import)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown(); cls.httpd.server_close()

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.patches = {k: getattr(server, k) for k in ("ROOT", "GEN", "OUT_DIR", "HISTORY", "CLOUD")}
        server.ROOT, server.GEN = self.tmp, self.tmp / "gen"
        server.OUT_DIR, server.HISTORY = server.GEN / "web-ui", server.GEN / "web-ui" / "history.jsonl"
        server.CLOUD = cloud.Store(self.tmp / "state" / "cloud.json")
        FakeCloud.seen.clear(); FakeCloud.outcome = "done"
        cloud._MODELS.update(at=0.0, key=None, list=[])
        patch = unittest.mock.patch.object(cloud.time, "sleep", lambda s: None)   # no waiting between polls
        patch.start(); self.addCleanup(patch.stop)

    def tearDown(self):
        for k, v in self.patches.items(): setattr(server, k, v)

    def test_not_connected_offers_no_cloud_models(self):
        self.assertEqual(server.cloud_status(), {"connected": False, "url": cloud.BASE})
        self.assertFalse(any(m.get("cloud") for m in server.catalog()))

    def test_connect_keeps_key_private_and_lists_models(self):
        with self.assertRaises(ValueError): cloud.connect(server.CLOUD, "not a key")
        with self.assertRaises(cloud.CloudError): cloud.connect(server.CLOUD, "mint_" + "b" * 24)
        self.assertIsNone(server.CLOUD.key())
        self.assertEqual(cloud.connect(server.CLOUD, KEY), 17)
        self.assertEqual(oct(server.CLOUD.path.stat().st_mode & 0o777), "0o600")
        st = server.cloud_status()
        self.assertEqual((st["connected"], st["balance"]), (True, 17))
        self.assertNotIn(KEY, json.dumps(st))
        ms = {m["id"]: m for m in server.catalog() if m.get("cloud")}
        self.assertEqual(set(ms), {"cloud:z-image-turbo", "cloud:flux2-klein-4b"})
        self.assertTrue(ms["cloud:flux2-klein-4b"]["edit"] and ms["cloud:z-image-turbo"]["installed"])
        self.assertEqual(ms["cloud:z-image-turbo"]["title"], "Z-Image Turbo (Cloud)")
        server.CLOUD.clear()
        self.assertEqual(server.cloud_status()["connected"], False)
        self.assertFalse(any(m.get("cloud") for m in server.catalog()))

    def test_generate_saves_png_history_and_reports_balance(self):
        cloud.connect(server.CLOUD, KEY)
        rec = server.generate({"prompt": "a mint leaf", "size": "512x512", "model": "cloud:z-image-turbo", "steps": 8, "seed": 5})
        self.assertEqual((rec["cloud"], rec["credits"], rec["balance"], rec["seed"], rec["model"]), (True, 2, 17, 123, "cloud:z-image-turbo"))
        self.assertTrue((server.ROOT / rec["file"]).read_bytes().startswith(b"\x89PNG"))
        body = next(b for m, p, a, b in FakeCloud.seen if p == "/api/v1/generate")
        self.assertEqual((body["model"], body["size"], body["format"]), ("z-image-turbo", "512x512", "png"))
        self.assertNotIn("steps", body)   # the model's own default is not sent, so the price stays the listed one
        logged = json.loads(server.HISTORY.read_text().splitlines()[-1])
        self.assertNotIn("balance", logged)
        self.assertTrue(logged["cloud"])

    def test_edit_sends_the_input_image_and_text_only_model_refuses(self):
        import base64
        cloud.connect(server.CLOUD, KEY)
        server.generate({"prompt": "make it red", "size": "512x512", "model": "cloud:flux2-klein-4b",
                         "input_b64": base64.b64encode(b"img").decode()})
        body = next(b for m, p, a, b in FakeCloud.seen if p == "/api/v1/generate")
        self.assertEqual(base64.b64decode(body["ref_image"]), b"img")
        with self.assertRaises(ValueError):
            server.generate({"prompt": "x", "size": "512x512", "model": "cloud:z-image-turbo", "input_b64": "aW1n"})

    def test_cloud_refusals_become_clear_errors(self):
        cloud.connect(server.CLOUD, KEY)
        with self.assertRaisesRegex(ValueError, "not enough credits"):
            server.generate({"prompt": "no credits", "size": "512x512", "model": "cloud:z-image-turbo"})
        FakeCloud.outcome = "blocked"
        with self.assertRaisesRegex(ValueError, "safety check"):
            server.generate({"prompt": "x", "size": "512x512", "model": "cloud:z-image-turbo"})
        FakeCloud.outcome = "failed"
        with self.assertRaisesRegex(RuntimeError, "refunded"):
            server.generate({"prompt": "x", "size": "512x512", "model": "cloud:z-image-turbo"})
        self.assertFalse(server.HISTORY.exists())   # nothing saved for a refused image


if __name__ == "__main__":
    unittest.main()
