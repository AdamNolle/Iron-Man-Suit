"""Regression tests for the C1 color-map generator; all output uses temp files."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "cad" / "suit" / "finish_map.py"
SPEC = importlib.util.spec_from_file_location("finish_map", MODULE_PATH)
finish_map = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(finish_map)


class FinishMapTests(unittest.TestCase):
    def test_current_c1_manifest_all_printables_have_one_of_five_print_colors(self):
        manifest, printable = finish_map.load_manifest(ROOT / "private" / "C1-trial" / "manifest.json")
        summary = finish_map.summarize(manifest, printable)
        self.assertEqual(set(summary["colors"]), set(finish_map.COLOR_ORDER))
        self.assertEqual(sum(row["count"] for row in summary["colors"].values()), len(printable))
        for color, row in summary["colors"].items():
            self.assertEqual(row["manifestFilament"], finish_map.FILAMENTS[color]["manifest"])
            self.assertEqual(sum(row["marks"].values()), row["count"])
        self.assertEqual(summary["colors"]["Clear"]["manifestFilament"], "Translucent")
        self.assertFalse(summary["coverageForecast"])
        self.assertFalse(summary["plateDataUsed"])

    def test_pdf_generation_uses_only_manifest_and_writes_to_requested_scratch_path(self):
        manifest, printable = finish_map.load_manifest(ROOT / "private" / "C1-trial" / "manifest.json")
        summary = finish_map.summarize(manifest, printable)
        with TemporaryDirectory(prefix="finish-map-test-") as temp:
            out = Path(temp) / "preview.pdf"
            finish_map.write_pdf(summary, out)
            self.assertTrue(out.is_file())
            self.assertGreater(out.stat().st_size, 4000)
            self.assertEqual(out.read_bytes()[:5], b"%PDF-")

    def test_unknown_color_assignment_fails_instead_of_silently_guessing(self):
        manifest = {"units": "mm", "revision": "fixture", "parts": [{
            "id": "C-T01", "printable": True, "filament": "Purple", "finish": "Unmapped",
        }]}
        with TemporaryDirectory(prefix="finish-map-test-") as temp:
            source = Path(temp) / "manifest.json"
            source.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unexpected printed color"):
                finish_map.load_manifest(source)


if __name__ == "__main__":
    unittest.main()
