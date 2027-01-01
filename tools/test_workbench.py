"""Offline contract tests for the localhost Workshop API.

Run with ``python -m unittest discover -s tools -p test_workbench.py``.
The HTTP server binds an ephemeral loopback port and all workshop writes use a
temporary directory; the project's real progress file is only fingerprinted.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import workshop_api  # noqa: E402
import workbench  # noqa: E402


class QuietWorkbenchHandler(workbench.WorkbenchHandler):
    def log_message(self, format, *args):
        pass


def fingerprint(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


class WorkbenchContractTests(unittest.TestCase):
    def setUp(self):
        self.real_workshop = workshop_api.WORKSHOP
        self.real_progress = ROOT / "private" / "Workshop" / "progress.json"
        self.progress_before = fingerprint(self.real_progress)
        self.temp = TemporaryDirectory(prefix="workbench-api-")
        self.workshop = Path(self.temp.name) / "Workshop"
        self.workshop.mkdir()
        self._write_fixture()
        workshop_api.WORKSHOP = self.workshop
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), QuietWorkbenchHandler)
        self.server.daemon_threads = True
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        workshop_api.WORKSHOP = self.real_workshop
        self.temp.cleanup()
        self.assertEqual(fingerprint(self.real_progress), self.progress_before,
                         "the real workshop progress file must remain byte-for-byte unchanged")

    def _write_fixture(self):
        part = {
            "id": "C-C01", "name": "Temporary test part", "mark": "Common",
            "region": "Chest", "printable": True, "finish": "Garnet",
            "file": "Print/Common/C-C01.stl", "sha256": "test-only-hash",
            "bounds": [[-1, -2, -3], [1, 2, 3]], "volume": 12,
            "printPose": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
        }
        manifest = {
            "version": 1, "revision": "TEST", "parts": [part],
            "colors": {}, "installation": {}, "poses": {}, "opening": {}, "visor": {},
        }
        (self.workshop / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        existing = {
            "version": 1,
            "parts": {"46-H10": {"state": "checked", "note": "keep this record",
                                   "finish": "primed", "revision": 7,
                                   "updated": "2026-12-31T12:00:00+00:00"}},
        }
        (self.workshop / "progress.json").write_text(json.dumps(existing), encoding="utf-8")
        (self.workshop / "forms.glb").write_bytes(b"temporary fixture asset")
        for name in ("Parts.zip", "Plates.zip", "Print-plan.pdf", "Print-register.csv", "Plate-queue.csv"):
            (self.workshop / name).write_bytes(b"not a real downloadable build artifact")

    def request(self, method="GET", path="/", payload=None, headers=None):
        request_headers = dict(headers or {})
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json")
        request = Request(self.base + path, data=data, headers=request_headers, method=method)
        try:
            with urlopen(request, timeout=5) as response:
                headers = {key.lower(): value for key, value in response.headers.items()}
                return response.status, headers, response.read()
        except HTTPError as response:
            with response:
                headers = {key.lower(): value for key, value in response.headers.items()}
                return response.code, headers, response.read()

    def post_progress(self, payload):
        return self.request("POST", "/api/progress", payload, {
            "Origin": self.base,
            "X-Workshop": "1",
        })

    def test_progress_update_conflict_and_record_preservation(self):
        payload = {
            "id": "C-C01", "revision": 0, "state": "made", "finish": "smoothed",
            "note": "Temporary test update", "updated": "not accepted from the client",
        }
        status, headers, body = self.post_progress(payload)
        self.assertEqual(status, 200)
        saved = json.loads(body)
        self.assertEqual(saved["revision"], 1)
        self.assertEqual(saved["state"], "made")
        self.assertEqual(saved["finish"], "smoothed")
        self.assertEqual(saved["note"], payload["note"])
        updated = datetime.fromisoformat(saved["updated"])
        self.assertIsNotNone(updated.tzinfo)
        self.assertEqual(updated.utcoffset(), timezone.utc.utcoffset(updated))
        self.assertNotEqual(saved["updated"], payload["updated"], "server owns the update timestamp")
        self.assertIn("application/json", headers.get("content-type", ""))

        current = json.loads((self.workshop / "progress.json").read_text(encoding="utf-8"))
        self.assertEqual(current["parts"]["46-H10"], {
            "state": "checked", "note": "keep this record", "finish": "primed",
            "revision": 7, "updated": "2026-12-31T12:00:00+00:00",
        }, "saving one part must preserve other progress records")
        status, _, body = self.request("GET", "/api/progress")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["parts"]["C-C01"], saved,
                         "the progress API should return the saved record")

        status, _, body = self.post_progress(payload)
        self.assertEqual(status, 409)
        self.assertIn("changed in another window", json.loads(body)["error"])
        current = json.loads((self.workshop / "progress.json").read_text(encoding="utf-8"))
        self.assertEqual(current["parts"]["C-C01"]["revision"], 1,
                         "stale revisions must not overwrite the saved record")

    def test_validation_boundaries(self):
        base = {"id": "C-C01", "revision": 0, "state": "made", "finish": "raw", "note": "x" * 800}
        status, _, body = self.post_progress(base)
        self.assertEqual(status, 200, json.loads(body).get("error"))

        cases = [
            (dict(base, note="x" * 801), "overlong note"),
            (dict(base, state="unknown"), "unknown progress state"),
            (dict(base, finish="wet-paint"), "unknown finish state"),
            (dict(base, revision=True), "boolean is not an integer revision"),
            (dict(base, id="not-a-part"), "unknown component ID"),
        ]
        for payload, label in cases:
            with self.subTest(label=label):
                status, _, body = self.post_progress(payload)
                self.assertEqual(status, 400, json.loads(body).get("error"))

    def test_public_assembly_filters_private_geometry_and_withholds_bundles(self):
        manifest = json.loads((self.workshop / "manifest.json").read_text(encoding="utf-8"))
        payload = workshop_api.public_view(manifest, {"parts": []})
        self.assertEqual(payload["revision"], "TEST")
        self.assertEqual(payload["assets"], ["forms.glb"])
        public_part = payload["parts"][0]
        for private_key in ("file", "sha256", "bounds", "printPose", "volume"):
            self.assertNotIn(private_key, public_part)
        self.assertNotIn("Parts.zip", payload["assets"])
        self.assertNotIn("Plates.zip", payload["assets"])
        self.assertNotIn("Print-plan.pdf", payload["assets"])
        self.assertNotIn("Print-register.csv", payload["assets"])
        self.assertNotIn("Plate-queue.csv", payload["assets"])

    def test_http_get_head_and_static_catalog_contract(self):
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Suit Workbench", body)
        self.assertIn("text/html", headers.get("content-type", ""))

        status, headers, body = self.request("GET", "/workshop/forms.glb")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"temporary fixture asset")
        get_length = headers.get("content-length")
        head_status, head_headers, head_body = self.request("HEAD", "/workshop/forms.glb")
        self.assertEqual(head_status, status)
        self.assertEqual(head_body, b"")
        self.assertEqual(head_headers.get("content-length"), get_length)

        status, _, body = self.request("GET", "/api/assembly")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["assets"], ["forms.glb"])
        status, _, body = self.request("GET", "/api/progress")
        self.assertEqual(status, 200)
        self.assertIn("46-H10", json.loads(body)["parts"])

        static = json.loads((ROOT / "dashboard" / "reference" / "catalog.json").read_text(encoding="utf-8"))
        self.assertTrue(static.get("demo"), "static catalog should remain a browser-only demo")
        self.assertEqual(static.get("assets"), [], "private workshop assets must not be released by default")
        for part in static["parts"]:
            for private_key in ("file", "sha256", "bounds", "printPose", "volume"):
                self.assertNotIn(private_key, part)

    def test_progress_is_json_api_not_server_csv_export(self):
        status, headers, body = self.request("GET", "/api/progress")
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers.get("content-type", ""))
        self.assertIsInstance(json.loads(body).get("parts"), dict)
        status, _, _ = self.request("GET", "/api/progress.csv")
        self.assertEqual(status, 404, "CSV is a client-side dashboard export, not a server write route")


if __name__ == "__main__":
    unittest.main()
