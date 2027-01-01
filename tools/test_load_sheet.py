"""Focused tests for the C1 load/carry estimate generator (temporary files only)."""
from __future__ import annotations

import importlib.util
import json
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "cad" / "suit" / "load_sheet.py"
SPEC = importlib.util.spec_from_file_location("load_sheet", MODULE_PATH)
load_sheet = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(load_sheet)


def write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


class LoadSheetTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix="load-sheet-test-")
        self.input_dir = Path(self.temp.name) / "input"
        self.input_dir.mkdir()
        self.parts = [
            {"id": "C-C01", "name": "Shared base", "mark": "Common", "region": "Chest", "side": "",
             "printable": True, "sha256": "common-hash", "volume": 1000},
            {"id": "43-C01", "name": "Mark 43 shell", "mark": "43", "region": "Chest", "side": "left",
             "printable": True, "sha256": "43-hash", "volume": 2000},
            {"id": "46-C01", "name": "Mark 46 shell", "mark": "46", "region": "Back", "side": "right",
             "printable": True, "sha256": "46-hash", "volume": 3000},
            {"id": "C-NP01", "name": "Textile reference", "mark": "Common", "region": "Carrier", "side": "",
             "printable": False},
        ]
        write_json(self.input_dir / "manifest.json", {"revision": "C1", "units": "mm", "parts": self.parts})
        plate_rows = [
            self.plate("common-chest-01", "Common", "Chest", "C-C01", 100.0),
            self.plate("mark43-chest-01", "43", "Chest", "43-C01", 25.0),
            self.plate("mark46-back-01", "46", "Back", "46-C01", 35.0),
        ]
        write_json(self.input_dir / "plates.json", {
            "manifestRevision": "C1", "plates": plate_rows,
            "extras": [{"verifiedPartCount": 1, "filamentGrams": 9.0}],
        })
        write_json(self.input_dir / "slicing.json", {
            "parts": [
                self.slice("C-C01", "common-hash", 101.0, 11.0),
                self.slice("43-C01", "43-hash", 26.0, 6.0),
            ],
        })

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def plate(plate_id, mark, region, part_id, grams):
        return {"id": plate_id, "mark": mark, "region": region, "verifiedPartCount": 1,
                "filamentGrams": grams, "estimatedSeconds": 3600, "status": "verified",
                "warnings": [], "parts": [{"id": part_id}]}

    @staticmethod
    def slice(part_id, source_hash, grams, support):
        return {"id": part_id, "status": "estimated", "stl_sha256": source_hash,
                "slice": {"filament_g": grams, "support_filament_g_estimate": support,
                          "estimated_seconds": 7200, "warnings": []}}

    def test_common_base_and_alternative_outer_kits_use_grouped_plate_mass(self):
        data = load_sheet.build_data(self.input_dir)
        self.assertEqual(data["groupedByManifestMark"]["Common"]["filamentGrams"], 100.0)
        self.assertEqual(data["variants"]["43"]["commonBaseGrams"], 100.0)
        self.assertEqual(data["variants"]["43"]["removableOuterKitGrams"], 25.0)
        self.assertEqual(data["variants"]["43"]["groupedFilamentGrams"], 125.0)
        self.assertEqual(data["variants"]["46"]["groupedFilamentGrams"], 135.0)
        self.assertEqual(data["sourceSummary"]["isolatedSliceCoverage"], "2/3")
        self.assertEqual(data["sourceSummary"]["nonWearableExtraFilamentGrams"], 9.0)
        self.assertIsNone(data["carryEstimate"]["softGoodsMassGrams"])
        self.assertIsNone(data["carryEstimate"]["lightingWiringPowerMassGrams"])
        self.assertIsNone(data["carryEstimate"]["hardPurchasedHardwareMassGrams"])
        self.assertEqual(data["carryEstimate"]["nominalPrintedMaterialRangeGramsAcrossAlternativeSuitVariants"], [125.0, 135.0])
        self.assertEqual(data["massInterpretation"]["noDock"], "No dock, stand, anchor, or ballast is modeled or included.")
        entry = data["standFreeEntryProjection"]
        self.assertEqual(entry["densityReference"]["gramsPerCm3"], 1.27)
        self.assertEqual(entry["wearablePickupVariants"]["43"]["openTorsoVolumeMm3"], 3000.0)
        self.assertAlmostEqual(entry["wearablePickupVariants"]["43"]["pickupSolidReferenceGrams"],
                               3.81 + 2 * load_sheet.solid_reference_grams(load_sheet.trimesh.load_mesh(
                                   load_sheet.G49_REFERENCE_STL, process=True).volume), delta=0.001)
        self.assertEqual(entry["wearablePickupVariants"]["43"]["g49GripCount"], 2)
        self.assertFalse(entry["g49InCurrentManifest"])
        self.assertIn("provisional", entry["g49Source"])
        self.assertNotEqual(entry["wearablePickupVariants"]["43"]["pickupSolidReferenceGrams"],
                            data["variants"]["43"]["groupedFilamentGrams"])

    def test_csv_pdf_json_previews_write_only_to_requested_temp_directory(self):
        data = load_sheet.build_data(self.input_dir)
        output = Path(self.temp.name) / "output"
        result = load_sheet.write_outputs(data, output)
        self.assertEqual(set(result), {"json", "csv", "pdf"})
        for path in result.values():
            self.assertTrue(path.is_file())
        self.assertEqual(result["pdf"].read_bytes()[:5], b"%PDF-")
        saved = json.loads(result["json"].read_text(encoding="utf-8"))
        self.assertEqual(saved["revision"], "C1")
        self.assertEqual(saved["sourceSummary"]["printableParts"], 3)
        csv_text = result["csv"].read_text(encoding="utf-8-sig")
        with result["csv"].open(encoding="utf-8-sig", newline="") as handle:
            csv_rows = list(csv.DictReader(handle))
        self.assertEqual(saved["csvRows"], len(csv_rows))
        pickup = next(row for row in csv_rows if row["scope"] == "stand-free entry pickup variant" and row["mark"] == "43")
        self.assertGreater(float(pickup["cad_volume_mm3"]), 0)
        self.assertGreater(float(pickup["solid_reference_g"]), 0)
        self.assertIn("removable outer kit", csv_text)
        self.assertIn("stand-free entry 100% solid reference", csv_text)
        self.assertIn("Entry · G49 pickup pair", csv_text)
        self.assertNotIn("dock", csv_text.lower())

    def test_revision_and_plate_membership_mismatches_fail_cleanly(self):
        plates = json.loads((self.input_dir / "plates.json").read_text(encoding="utf-8"))
        plates["manifestRevision"] = "B4"
        write_json(self.input_dir / "plates.json", plates)
        with self.assertRaisesRegex(ValueError, "revisions disagree"):
            load_sheet.build_data(self.input_dir)


if __name__ == "__main__":
    unittest.main()
