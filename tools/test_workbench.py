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
from unittest.mock import patch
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

    def test_two_piece_helmet_checks_and_views_are_atomic(self):
        path = self.workshop / "manifest.json"
        manifest = dict(json.loads(path.read_bytes()), shapeId="same")
        path.write_text(json.dumps(manifest))
        rear, front = (0,180,84), (0,-280,334)
        def shift(d, n):
            return [0,round(d[2]*n/1000,7),round(-d[1]*n/1000,7)] if n is not None else None
        frames = [dict(nape=shift(rear,a),cap=shift(front,b)) for a,b in
                  [(0,0),(.32,0),(1,0),(None,.18),(None,.56),(None,1)]]
        tests = [dict(mark=m,visor=v,stage=stage,probe=i,passed=True,collision=False,
                      contacts=[],minimum=4.,beyond=23,triangles=200,delta=delta)
                 for m in ("43","46") for v in (0,102)
                 for stage,delta in (("cap",front),("nape",rear)) for i in range(3)]
        record = dict(revision="TEST",shapeId="same",method="separate-nape",passed=True,
                      units="mm",synthetic=False,bodyTested=True,physicalTrial="hold",visorStop=102,
                      tests=tests,views=dict(rear=["C-H01-L","C-H01-R"],frames=frames))

        def check(clear=False, **changes):
            (self.workshop/"Helmet-entry.json").write_text(json.dumps(dict(record,**changes)))
            payload = workshop_api.public_view(manifest,{})
            row = next(p for p in payload["evidence"]["rows"] if "Putting the helmet" in p["title"])
            self.assertEqual(row["state"]=="clear", clear)
            self.assertEqual("helmet" in payload, clear)
        check(True)
        check(synthetic=True)
        check(coarse=True)
        check(tests=tests[:-1])
        check(tests=[tests[1],*tests[1:]])
        check(tests=[dict(tests[0],minimum=0.5),*tests[1:]])
        check(tests=[dict(tests[0],collision=True),*tests[1:]])
        check(shapeId="other")
        check(method="unchecked")
        check(views=dict(record["views"],frames=frames[::-1]))
        front_frames = [dict(nape=shift(rear,a),cap=shift(front,b)) for a,b in
                        [(0,0),(0,.18),(0,.56),(0,1),(.32,None),(1,None)]]
        book = dict(record["views"],order="front-first",frames=front_frames)
        check(True, method="front-first", views=book)
        check(views=book)
        check(method="front-first")
        check(method="front-first", views=dict(book,frames=frames))
        check(method="front-first", views=dict(book,frames=front_frames[:5]))

    def test_review_evidence_follows_the_checked_shape(self):
        import os
        from unittest.mock import patch
        path = self.workshop / "manifest.json"
        manifest = dict(json.loads(path.read_bytes()), shapeId="current")
        path.write_text(json.dumps(manifest))

        def chart(name, shapeId="current", **items):
            output = self.workshop / (name + ".json")
            output.write_text(json.dumps(dict(shapeId=shapeId, **items)))
            return output

        def view():
            return workshop_api.public_view(manifest, {})

        def check(title):
            return next(d for d in view()["evidence"]["rows"] if d["title"] == title)

        with patch.object(workshop_api, "REVIEW", True):
            chart("assembly-check", "different", parts={"C-C01": {}})
            self.assertEqual(check("Whole suit")["state"], "pending")
            chart("belt", removal={"apron": dict(samples=[0], first={"tab / C-C01": dict(at=3)})},
                  passed=False, thigh=dict(passed=True, stations=[0]))
            result = check("Belt and apron")
            self.assertEqual(result["state"], "review")
            self.assertIn("tab / C-C01", result["result"])
            self.assertEqual(result["part"], "C-C01")
            # A completed standing removal must not clear a separate seated hold.
            phases = {k:dict(samples=list(range(0,n+1,step)),passed=True,first={})
                      for k,n,step in (("apron",260,2),("bridge",260,2),
                                       ("splay",28,1),("lower",12,1),("withdraw",360,2))}
            hold = dict(passed=False, removal=phases, bodyTested=True, coarse=False,
                        views=dict(frames=[{}]*6), revision=manifest["revision"],
                        thigh=dict(passed=True,stations=list(range(91))),
                        seated=dict(states=dict(beltOff={"43":dict(first=dict(a="C-C01",b="C-KF03"))})))
            chart("belt",**hold)
            self.assertTrue(view()["belt"]["seatedHold"])
            self.assertEqual(check("Belt and apron")["state"],"review")
            self.assertIn("C-KF03",check("Belt and apron")["result"])
            phases["withdraw"]["samples"].pop()
            chart("belt",**hold)
            self.assertNotIn("belt",view())
            chart("Helmet-entry", passed=True, method="vertical", tests=[
                {"mark": "43", "samples": [{"collision": False}], "sample_count": 1}])
            self.assertEqual(check("Putting the helmet on and taking it off")["state"], "review")

            trials = {m+"-"+side: dict(passed=True, views=[{}]*7, links=[1], samples=10, closest=1.05)
                      for m in ("43", "46") for side in ("left", "right")}
            old = chart("Cap-reach", passed=True, trials=trials, revision="TEST")
            os.utime(old, (1_700_000_000, 1_700_000_000))
            chart("Cap-links", passed=True)
            self.assertNotIn("grips", view())
            chart("review-visor", group="visor", passed=True, state="finished")
            self.assertEqual(set(view()["grips"]), set(trials))
            self.assertEqual(check("Visor grip")["state"], "clear")
            chart("Cap-links", "other", passed=True)
            self.assertNotIn("grips", view())
            self.assertEqual(check("Visor grip")["state"], "pending")

    def test_shoes_are_optional_paired_and_private(self):
        from shoe_view import REFERENCE, SHOES, PAPER, MESH, KIT
        root = self.workshop
        folder = root / "Footwear"
        folder.mkdir()
        path = root / "manifest.json"
        manifest = dict(json.loads(path.read_bytes()), shapeId="current")
        manifest["parts"].extend(dict(manifest["parts"][0], id=i) for i in REFERENCE)
        path.write_text(json.dumps(manifest))
        (root / "armor.glb").write_bytes(b"base")
        (root / MESH).write_bytes(b"optional")
        (root / PAPER).write_bytes(b"paper")
        (root / KIT).write_bytes(b"trial")
        source = dict(revision="TEST", shapeId="current", manifestSha256=fingerprint(path),
                      armorSha256=fingerprint(root / "armor.glb"))
        rows = [dict(id=i, name=i, side="left" if i.endswith("L") else "right", mark="Common",
                     region="Boots", printable=True, optional=True, sha256=i, sourceFile="omitted",
                     bounds=[[0, 0, 0], [20, 20, 20]]) for i in SHOES]
        metadata = dict(source=source, variant="roomier", physicalWearHold=True)
        view = dict(metadata, schema="iron-suit-footwear-view-v1", sceneUnits="m", axis="x,z,-y",
                    assembly="Footwear.glb", artifacts={"Footwear.glb": {"sha256": fingerprint(root / MESH)}},
                    excludedPartIds=sorted(REFERENCE), addedParts=rows)
        inventory = dict(metadata, parts=rows, fittingPacket={"sha256": fingerprint(root / PAPER)})
        (folder / "Footwear-view.json").write_text(json.dumps(view))
        (folder / "Footwear-manifest.json").write_text(json.dumps(inventory))
        with patch.object(workshop_api, "REVIEW", True):
            current = json.loads(self.request(path="/api/assembly")[2])
            self.assertEqual(len(current["parts"]), 5)
            self.assertEqual(len(current["footwear"]["addedParts"]), 20)
            self.assertFalse({"bounds", "sha256", "sourceFile"} & current["footwear"]["addedParts"][0].keys())
            self.assertEqual(self.request(path="/workshop/"+MESH)[2], b"optional")
            self.assertEqual(self.request(path="/workshop/"+PAPER)[2], b"paper")
            for invalid in (KIT, "Footwear/Footwear-view.json", "Footwear/../armor.glb"):
                self.assertEqual(self.request(path="/workshop/"+invalid)[0], 404)
            log = dict(id="C-WF10-R", revision=0, state="made")
            self.assertEqual(self.post_progress(log)[0], 200)
            (root / "armor.glb").write_bytes(b"changed")
            self.assertNotIn("footwear", json.loads(self.request(path="/api/assembly")[2]))
            self.assertEqual(self.request(path="/workshop/"+MESH)[0], 404)
            self.assertEqual(self.post_progress(dict(log,revision=1))[0], 400)
            self.assertEqual(self.request(path="/workshop/armor.glb")[2], b"changed")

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


class WorkbenchCadEvidenceTests(unittest.TestCase):
    def _reports(self, root):
        proofs = {
            "status": "PASS", "exportCount": 2,
            "results": [
                {"id": "D12", "status": "PASS", "checks": {"step.name": True}},
                {"id": "H33", "status": "PASS", "checks": {"f3d.records": True}},
            ],
        }
        precision = {
            "success": True, "version": "2707.1.38",
            "items": {"D12": {"ok": True}, "H33": {"ok": True}},
        }
        workshop = root / "private" / "Workshop"
        workshop.mkdir(parents=True)
        manifest_parts = [
            {"id": f"C-P{index}", "printable": True, "sha256": f"sha-{index}"}
            for index in range(17)
        ]
        manifest_bytes = json.dumps({"revision": "C1", "parts": manifest_parts}).encode("utf-8")
        (workshop / "manifest.json").write_bytes(manifest_bytes)
        archive = workshop / "SuitAssembly.f3d"
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(b"C1 mesh archive fixture" * 100)
        imported = [{"id": part["id"], "sourceStlSha256": part["sha256"]} for part in manifest_parts]
        assembly = {
            "success": True, "manifestRevision": "C1",
            "expectedPrintableParts": len(manifest_parts), "importedParts": len(imported),
            "items": imported, "errors": [],
            "archive": str(archive), "archiveBytes": archive.stat().st_size,
            "manifestSha256": hashlib.sha256(manifest_bytes).hexdigest(),
        }
        build = root / "build" / "workbench"
        build.mkdir(parents=True)
        executable = root / "Fusion360.exe"
        executable.write_bytes(b"test executable marker")
        (build / "fusion.json").write_text(json.dumps({
            "success": True, "version": "2707.1.38", "executable": str(executable),
        }), encoding="utf-8")
        return executable, precision, proofs, assembly

    def test_fusion_requires_dynamic_c1_source_and_archive_evidence(self):
        with TemporaryDirectory(prefix="workbench-cad-evidence-") as temporary:
            root = Path(temporary)
            executable, precision, proofs, assembly = self._reports(root)
            with patch.object(workbench, "ROOT", root):
                verified, detail = workbench.fusion_c1_status(executable, precision, proofs, assembly)
            self.assertTrue(verified, detail)

    def test_fusion_rejects_proof_count_mismatch(self):
        with TemporaryDirectory(prefix="workbench-cad-evidence-") as temporary:
            root = Path(temporary)
            executable, precision, proofs, assembly = self._reports(root)
            proofs["exportCount"] = 3
            with patch.object(workbench, "ROOT", root):
                verified, detail = workbench.fusion_c1_status(executable, precision, proofs, assembly)
            self.assertFalse(verified)
            self.assertIn("source export proofs", detail)

    def test_fusion_rejects_full_mesh_inventory_mismatch(self):
        with TemporaryDirectory(prefix="workbench-cad-evidence-") as temporary:
            root = Path(temporary)
            executable, precision, proofs, assembly = self._reports(root)
            assembly["importedParts"] -= 1
            with patch.object(workbench, "ROOT", root):
                verified, detail = workbench.fusion_c1_status(executable, precision, proofs, assembly)
            self.assertFalse(verified)
            self.assertIn("inventory", detail)

    def test_fusion_rejects_archive_built_from_an_older_manifest(self):
        with TemporaryDirectory(prefix="workbench-cad-evidence-") as temporary:
            root = Path(temporary)
            executable, precision, proofs, assembly = self._reports(root)
            manifest = root / "private" / "Workshop" / "manifest.json"
            manifest.write_text(json.dumps({"revision": "C1", "parts": []}), encoding="utf-8")
            with patch.object(workbench, "ROOT", root):
                verified, detail = workbench.fusion_c1_status(executable, precision, proofs, assembly)
            self.assertFalse(verified)
            self.assertIn("current manifest", detail)

    def test_a1_rail_evidence_does_not_verify_c1(self):
        with TemporaryDirectory(prefix="workbench-cad-evidence-") as temporary:
            root = Path(temporary)
            executable = root / "Fusion360.exe"
            executable.write_bytes(b"test executable marker")
            (root / "build" / "workbench").mkdir(parents=True)
            (root / "build" / "workbench" / "fusion-rail.json").write_text(
                json.dumps({"success": True, "fusion": "2707.1.38"}), encoding="utf-8")
            with patch.object(workbench, "ROOT", root):
                verified, _ = workbench.fusion_c1_status(executable, {}, {}, {})
            self.assertFalse(verified)

    def test_open_scad_part_inventory_is_read_from_production_source(self):
        codes = workbench.hand_part_codes()
        self.assertTrue(codes)
        self.assertEqual(len(codes), len(set(codes)))
        self.assertTrue(all(isinstance(code, str) and code for code in codes))


if __name__ == "__main__":
    unittest.main()
