"""Build a local, revision-aware C1 printed-mass and carry planning sheet."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

import trimesh
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import BaseDocTemplate, Frame, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = ROOT / "private" / "Workshop"
DEFAULT_OUTPUT = ROOT / "build" / "engineering"
PETG_DENSITY_G_CM3 = 1.27
ENTRY_SHELL_REGIONS = ("Chest", "Reactor", "Entry", "Back")
ENTRY_WORN_IDS = ("C-R04", "C-R05", "C-R06", "C-R08", "C-Q01", "C-Q02", "C-Q05", "C-Q09")
G49_IDS = ("C-G49-L", "C-G49-R")
G49_REFERENCE_STL = ROOT / "cad" / "hand" / "parts" / "carry.stl"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def roundn(value, digits=2):
    return round(float(value), digits)


def g49_reference(manifest_parts):
    """Use manifest volumes when available; otherwise report a two-piece STL reference."""
    ids = {part.get("id"): part for part in manifest_parts}
    found = [ids.get(part_id) for part_id in G49_IDS]
    if all(found):
        if any(row.get("volume") is None for row in found):
            raise ValueError("Both G49 manifest parts exist but one has no volume")
        return [{"id": part_id, "volumeMm3": float(row["volume"]), "source": "C1 manifest CAD volume"}
                for part_id, row in zip(G49_IDS, found)]
    if any(found):
        raise ValueError("Only one G49 grip is present in the current manifest")
    if not G49_REFERENCE_STL.is_file():
        raise ValueError("Neither G49 manifest volumes nor the documented carry.stl reference is available")
    # STL exports may store coincident triangle vertices independently. Let
    # trimesh weld those vertices before judging closure/volume.
    mesh = trimesh.load_mesh(G49_REFERENCE_STL, process=True)
    if not isinstance(mesh, trimesh.Trimesh) or not mesh.is_watertight or not mesh.is_volume:
        raise ValueError("G49 reference carry.stl must be a closed mesh to calculate volume")
    volume = abs(float(mesh.volume))
    if volume <= 0:
        raise ValueError("G49 reference carry.stl has no positive volume")
    return [{"id": part_id, "volumeMm3": volume, "source": "provisional 1x cad/hand/parts/carry.stl volume"}
            for part_id in G49_IDS]


def solid_reference_grams(volume_mm3):
    return float(volume_mm3) * PETG_DENSITY_G_CM3 / 1000.0


def load_inputs(input_dir: Path):
    manifest = read_json(input_dir / "manifest.json")
    plates = read_json(input_dir / "plates.json")
    slicing = read_json(input_dir / "slicing.json")
    if manifest.get("units") != "mm":
        raise ValueError("C1 manifest must use millimeters")
    revision = manifest.get("revision")
    if revision != plates.get("manifestRevision"):
        raise ValueError("Manifest and grouped plate revisions disagree")
    if not isinstance(manifest.get("parts"), list):
        raise ValueError("Manifest has no parts list")
    printable = [part for part in manifest["parts"] if part.get("printable") is True]
    ids = [part.get("id") for part in printable]
    if not printable or len(ids) != len(set(ids)):
        raise ValueError("Printable manifest rows must have unique IDs")
    if not plates.get("plates"):
        raise ValueError("No grouped plate estimates are available")

    manifest_by_id = {part["id"]: part for part in printable}
    plate_by_id = defaultdict(list)
    grouped = defaultdict(lambda: {"plateCount": 0, "partCount": 0, "filamentGrams": 0.0, "estimatedSeconds": 0})
    by_filament = defaultdict(lambda: {"plateCount": 0, "partCount": 0, "filamentGrams": 0.0, "estimatedSeconds": 0})
    for plate in plates["plates"]:
        if plate.get("status") != "verified" or plate.get("warnings"):
            raise ValueError(f"Grouped plate is not verified or has warnings: {plate.get('id')}")
        mark = plate.get("mark")
        region = plate.get("region")
        if mark not in {"Common", "43", "46"}:
            raise ValueError(f"Unexpected wearable plate mark: {mark!r}")
        group = grouped[(mark, region)]
        group["plateCount"] += 1
        group["partCount"] += int(plate.get("verifiedPartCount", 0))
        group["filamentGrams"] += float(plate["filamentGrams"])
        group["estimatedSeconds"] += int(plate["estimatedSeconds"])
        color_group = by_filament[(mark, str(plate.get("filament", "Unspecified")))]
        color_group["plateCount"] += 1
        color_group["partCount"] += int(plate.get("verifiedPartCount", 0))
        color_group["filamentGrams"] += float(plate["filamentGrams"])
        color_group["estimatedSeconds"] += int(plate["estimatedSeconds"])
        for item in plate.get("parts", []):
            part_id = item.get("id")
            part = manifest_by_id.get(part_id)
            if part is None or part.get("mark") != mark or part.get("region") != region:
                raise ValueError(f"Plate membership disagrees with C1 manifest: {part_id}")
            if plate.get("filament") != part.get("filament"):
                raise ValueError(f"Plate filament disagrees with C1 manifest: {part_id}")
            plate_by_id[part_id].append(plate["id"])
    if set(plate_by_id) != set(manifest_by_id) or any(len(values) != 1 for values in plate_by_id.values()):
        raise ValueError("Each printable C1 part must appear on exactly one verified grouped plate")
    if sum(group["partCount"] for group in grouped.values()) != len(printable):
        raise ValueError("Grouped plate part counts do not add to the C1 printable count")
    declared_counts = manifest.get("counts", {})
    for mark in ("Common", "43", "46"):
        actual = sum(group["partCount"] for (row_mark, _), group in grouped.items() if row_mark == mark)
        if mark in declared_counts and int(declared_counts[mark]) != actual:
            raise ValueError(f"Manifest count and grouped plate count disagree for {mark}")

    slice_by_id = {}
    slice_statuses = Counter()
    for row in slicing.get("parts", []):
        part_id = row.get("id")
        if part_id not in manifest_by_id:
            # A slice report may contain extras; these do not belong in wearable mass.
            continue
        if part_id in slice_by_id:
            raise ValueError(f"Duplicate isolated slice record: {part_id}")
        slice_statuses[row.get("status", "missing-status")] += 1
        if row.get("status") != "estimated":
            continue
        if row.get("slice", {}).get("warnings"):
            raise ValueError(f"Per-piece slice has warnings: {part_id}")
        source_hash = row.get("stl_sha256")
        manifest_hash = manifest_by_id[part_id].get("sha256")
        if source_hash and manifest_hash and source_hash != manifest_hash:
            raise ValueError(f"Slice source hash differs from manifest: {part_id}")
        slice_by_id[part_id] = row

    per_part = []
    by_region_slices = defaultdict(lambda: {"partCount": 0, "filamentGrams": 0.0, "supportGrams": 0.0, "seconds": 0})
    for part_id, row in slice_by_id.items():
        part = manifest_by_id[part_id]
        grams = float(row["slice"]["filament_g"])
        support = float(row["slice"].get("support_filament_g_estimate", 0.0))
        if grams < 0 or support < 0 or support > grams + 0.001:
            raise ValueError(f"Invalid per-piece slice mass values: {part_id}")
        seconds = int(row["slice"]["estimated_seconds"])
        item = {"id": part_id, "name": part.get("name", ""), "mark": part["mark"],
                "region": part["region"], "side": part.get("side", ""),
                "filamentGrams": grams, "supportGramsEstimate": support, "seconds": seconds,
                "plateIds": plate_by_id[part_id],
                "sourceHashMatched": bool(source_hash and manifest_hash and source_hash == manifest_hash)}
        per_part.append(item)
        aggregate = by_region_slices[(part["mark"], part["region"])]
        aggregate["partCount"] += 1
        aggregate["filamentGrams"] += grams
        aggregate["supportGrams"] += support
        aggregate["seconds"] += seconds

    return manifest, plates, slicing, printable, grouped, by_region_slices, by_filament, per_part, slice_statuses


def build_data(input_dir: Path):
    manifest, plates, slicing, printable, grouped, slice_regions, by_filament, per_part, slice_statuses = load_inputs(input_dir)
    marks = ("Common", "43", "46")
    grouped_by_mark = {}
    for mark in marks:
        rows = [group for (row_mark, _), group in grouped.items() if row_mark == mark]
        grouped_by_mark[mark] = {
            "partCount": sum(row["partCount"] for row in rows),
            "plateCount": sum(row["plateCount"] for row in rows),
            "filamentGrams": roundn(sum(row["filamentGrams"] for row in rows)),
            "printHours": roundn(sum(row["estimatedSeconds"] for row in rows) / 3600, 2),
        }
    common_grams = grouped_by_mark["Common"]["filamentGrams"]
    variants = {}
    for mark in ("43", "46"):
        variants[mark] = {
            "partCount": grouped_by_mark["Common"]["partCount"] + grouped_by_mark[mark]["partCount"],
            "plateCount": grouped_by_mark["Common"]["plateCount"] + grouped_by_mark[mark]["plateCount"],
            "groupedFilamentGrams": roundn(common_grams + grouped_by_mark[mark]["filamentGrams"]),
            "groupedPrintHours": roundn(grouped_by_mark["Common"]["printHours"] + grouped_by_mark[mark]["printHours"], 2),
            "commonBaseGrams": common_grams,
            "removableOuterKitGrams": grouped_by_mark[mark]["filamentGrams"],
            "commonBaseParts": grouped_by_mark["Common"]["partCount"],
            "removableOuterKitParts": grouped_by_mark[mark]["partCount"],
        }
    material_by_color = {}
    for filament in sorted({filament for _, filament in by_filament}):
        base = by_filament.get(("Common", filament), {})
        material_by_color[filament] = {
            "commonBaseGrams": roundn(base.get("filamentGrams", 0.0)),
            "mark43OuterKitGrams": roundn(by_filament.get(("43", filament), {}).get("filamentGrams", 0.0)),
            "mark46OuterKitGrams": roundn(by_filament.get(("46", filament), {}).get("filamentGrams", 0.0)),
            "mark43CompleteGrams": roundn(base.get("filamentGrams", 0.0) + by_filament.get(("43", filament), {}).get("filamentGrams", 0.0)),
            "mark46CompleteGrams": roundn(base.get("filamentGrams", 0.0) + by_filament.get(("46", filament), {}).get("filamentGrams", 0.0)),
        }
    for mark in marks:
        color_sum = roundn(sum(value["filamentGrams"] for (row_mark, _), value in by_filament.items() if row_mark == mark))
        if abs(color_sum - grouped_by_mark[mark]["filamentGrams"]) > 0.01:
            raise ValueError(f"By-color and by-mark grouped mass totals disagree for {mark}")
    for mark, variant in variants.items():
        color_sum = roundn(sum(value[f"mark{mark}CompleteGrams"] for value in material_by_color.values()))
        if abs(color_sum - variant["groupedFilamentGrams"]) > 0.01:
            raise ValueError(f"By-color and complete Mark {mark} mass totals disagree")

    # Follow cad/suit/entry.py open_torso() for stationary shell selection,
    # then add both G49 grips separately as pickup load (not static torso).
    open_torso_parts = [part for part in printable
                        if part.get("region") in ENTRY_SHELL_REGIONS
                        and part.get("id") not in ENTRY_WORN_IDS
                        and part.get("mount") != "carry"]
    for part in open_torso_parts:
        if part.get("volume") is None or float(part["volume"]) < 0:
            raise ValueError(f"Open-torso part has no valid CAD volume: {part.get('id')}")
    g49_pair = g49_reference(manifest["parts"])
    g49_volume = sum(row["volumeMm3"] for row in g49_pair)
    g49_grams = solid_reference_grams(g49_volume)
    entry_region_groups = defaultdict(lambda: {"partCount": 0, "volumeMm3": 0.0})
    for part in open_torso_parts:
        group = entry_region_groups[(part["mark"], part["region"])]
        group["partCount"] += 1
        group["volumeMm3"] += float(part["volume"])
    entry_by_mark = {}
    for mark in marks:
        mark_parts = [part for part in open_torso_parts if part["mark"] == mark]
        volume = sum(float(part["volume"]) for part in mark_parts)
        entry_by_mark[mark] = {"partCount": len(mark_parts), "openTorsoVolumeMm3": roundn(volume, 3),
                               "openTorsoSolidReferenceGrams": roundn(solid_reference_grams(volume), 3)}
    entry_variants = {}
    for mark in ("43", "46"):
        torso_parts = [part for part in open_torso_parts if part["mark"] in ("Common", mark)]
        torso_volume = sum(float(part["volume"]) for part in torso_parts)
        entry_variants[mark] = {
            "openTorsoPartCount": len(torso_parts),
            "openTorsoVolumeMm3": roundn(torso_volume, 3),
            "openTorsoSolidReferenceGrams": roundn(solid_reference_grams(torso_volume), 3),
            "g49GripCount": 2,
            "g49GripPairVolumeMm3": roundn(g49_volume, 3),
            "g49GripPairSolidReferenceGrams": roundn(g49_grams, 3),
            "pickupSolidReferenceVolumeMm3": roundn(torso_volume + g49_volume, 3),
            "pickupSolidReferenceGrams": roundn(solid_reference_grams(torso_volume + g49_volume), 3),
        }
    entry_region_rows = [{"mark": mark, "region": region, "partCount": value["partCount"],
                          "volumeMm3": roundn(value["volumeMm3"], 3),
                          "solidReferenceGrams": roundn(solid_reference_grams(value["volumeMm3"]), 3)}
                         for (mark, region), value in sorted(entry_region_groups.items(), key=lambda row: (marks.index(row[0][0]), row[0][1]))]
    entry_region_rows.append({"mark": "Common", "region": "Entry · G49 pickup pair", "partCount": 2,
                              "volumeMm3": roundn(g49_volume, 3), "solidReferenceGrams": roundn(g49_grams, 3),
                              "source": g49_pair[0]["source"]})

    regions = []
    for (mark, region), plate in sorted(grouped.items(), key=lambda x: (marks.index(x[0][0]), x[0][1])):
        sliced = slice_regions.get((mark, region), {"partCount": 0, "filamentGrams": 0.0, "supportGrams": 0.0, "seconds": 0})
        regions.append({
            "mark": mark, "region": region, "partCount": plate["partCount"], "plateCount": plate["plateCount"],
            "groupedFilamentGrams": roundn(plate["filamentGrams"]),
            "groupedPrintHours": roundn(plate["estimatedSeconds"] / 3600, 2),
            "isolatedSlicePartCount": sliced["partCount"],
            "isolatedSliceFilamentGrams": roundn(sliced["filamentGrams"]),
            "isolatedSupportEstimateGrams": roundn(sliced["supportGrams"]),
        })

    wearable_ids = {part["id"] for part in printable}
    slice_ids = {part["id"] for part in per_part}
    extras = plates.get("extras", [])
    extra_grams = sum(float(row.get("filamentGrams", 0)) for row in extras)
    full_grouped = roundn(sum(row["filamentGrams"] for row in grouped.values()))
    data = {
        "schemaVersion": 2,
        "revision": manifest.get("revision"),
        "units": {"mass": "g", "length": "mm", "volume": "mm3", "time": "hours"},
        "sources": {"manifest": "manifest.json", "groupedPlates": "plates.json", "isolatedSlices": "slicing.json"},
        "sourceSummary": {
            "catalogParts": len(manifest["parts"]), "printableParts": len(printable),
            "groupedPlateCount": sum(row["plateCount"] for row in grouped.values()),
            "groupedWearablePartCount": len(wearable_ids), "groupedWearableFilamentGrams": full_grouped,
            "nonWearableExtraFilamentGrams": roundn(extra_grams),
            "isolatedSliceRecords": len(per_part), "isolatedSliceCoverage": f"{len(slice_ids)}/{len(wearable_ids)}",
            "isolatedSliceMissingPartCount": len(wearable_ids - slice_ids),
            "isolatedSliceStatusCounts": dict(slice_statuses),
            "isolatedSliceMatchingSourceHashCount": sum(bool(row["sourceHashMatched"]) for row in per_part),
            "isolatedSliceMissingSourceHashCount": sum(not row["sourceHashMatched"] for row in per_part),
            "isolatedSliceFilamentGramsForCoveredParts": roundn(sum(row["filamentGrams"] for row in per_part)),
            "isolatedSupportEstimateGramsForCoveredParts": roundn(sum(row["supportGramsEstimate"] for row in per_part)),
            "platesRevision": plates.get("manifestRevision"),
            "slicingRevision": slicing.get("manifestRevision") or slicing.get("manifest_revision"),
        },
        "groupedByManifestMark": grouped_by_mark,
        "groupedByFilament": material_by_color,
        "standFreeEntryProjection": {
            "definition": "Matches cad/suit/entry.py open_torso(): Chest, Reactor, Entry, Back; excludes listed WORN IDs and mount=carry, then adds both G49 carry grips as a separate pickup contribution. Flexible abdominal/lumbar band is donned after pickup and is not included in this lift projection.",
            "regions": list(ENTRY_SHELL_REGIONS), "excludedWornIds": list(ENTRY_WORN_IDS),
            "densityReference": {"gramsPerCm3": PETG_DENSITY_G_CM3,
                                 "source": "PrusaSlicer Generic PETG [filament:Generic PETG], filament_density=1.27 in PrusaResearch.ini."},
            "massKind": "Full CAD solid volume × reference PETG density; a 100% solid geometric reference, separate from sliced consumption, not a printed-mass, carried-mass, strength, or load-rating claim.",
            "markTotals": entry_by_mark, "regionsByMark": entry_region_rows,
            "g49Source": g49_pair[0]["source"], "g49Pair": g49_pair,
            "wearablePickupVariants": entry_variants,
            "g49InCurrentManifest": all(part_id in {part.get("id") for part in manifest["parts"]} for part_id in G49_IDS),
        },
        "variants": variants,
        "regions": regions,
        "perPartIsolatedSlices": per_part,
        "carryEstimate": {
            "nominalPrintedMaterialRangeGramsAcrossAlternativeSuitVariants": [
                min(row["groupedFilamentGrams"] for row in variants.values()),
                max(row["groupedFilamentGrams"] for row in variants.values())],
            "rangeMeaning": "Range across Mark 43 and Mark 46 alternatives, not an uncertainty interval. These are grouped PETG material load estimates and include support/brim as reported by PrusaSlicer.",
            "estimatedWornMassGrams": None,
            "actualAssembledMassGrams": None,
            "softGoodsMassGrams": None,
            "lightingWiringPowerMassGrams": None,
            "hardPurchasedHardwareMassGrams": None,
            "finishMassGrams": None,
            "unknownsNote": "No unverified clip, battery, anchor, fastener, textile, lighting, or joining mass is assumed. Weigh selected components and completed printed parts before claiming a worn-mass range.",
        },
        "massInterpretation": {
            "groupedPlateEstimate": "Current verified grouped PrusaSlicer project sums. Counts each wearable printable exactly once and includes support and brim filament as reported by the plate G-code. It is a material plan, not retained or worn mass.",
            "isolatedPerPartEstimate": "Partial per-piece slicer jobs, reported only for current matching hashes. These are not additive to the grouped plate total; do not extrapolate to missing pieces.",
            "physicalCarry": "Unknown until the assembled and selected removable kits are weighed. Support/brim cleanup, optional finish, textile and hardware change the scale reading.",
            "extras": "Grouped fit and finish extras are excluded from both wearable variant totals.",
            "noDock": "No dock, stand, anchor, or ballast is modeled or included.",
        },
    }
    return data


def write_csv(data: dict, path: Path):
    columns = ("revision", "scope", "mark", "region", "part_count", "plate_count",
               "grouped_filament_estimate_g", "grouped_print_hours", "isolated_slice_part_count",
               "isolated_slice_filament_g", "isolated_support_estimate_g", "cad_volume_mm3",
               "solid_reference_g", "notes")
    rows = []
    for mark in ("Common", "43", "46"):
        item = data["groupedByManifestMark"][mark]
        rows.append({"revision": data["revision"], "scope": "manifest mark group", "mark": mark,
                     "part_count": item["partCount"], "plate_count": item["plateCount"],
                     "grouped_filament_estimate_g": item["filamentGrams"], "grouped_print_hours": item["printHours"],
                     "notes": "Grouped print material estimate; includes supports/brim."})
    for mark, item in data["variants"].items():
        rows.append({"revision": data["revision"], "scope": "wearable alternative: common base + removable outer kit", "mark": mark,
                     "part_count": item["partCount"], "plate_count": item["plateCount"],
                     "grouped_filament_estimate_g": item["groupedFilamentGrams"], "grouped_print_hours": item["groupedPrintHours"],
                     "notes": f"Common base {item['commonBaseGrams']} g + Mark {mark} outer kit {item['removableOuterKitGrams']} g; alternative, do not combine 43 and 46."})
    for filament, item in data["groupedByFilament"].items():
        rows.append({"revision": data["revision"], "scope": "grouped filament color cost basis", "region": filament,
                     "grouped_filament_estimate_g": item["commonBaseGrams"],
                     "notes": f"Common base; Mark 43 outer {item['mark43OuterKitGrams']} g; Mark 46 outer {item['mark46OuterKitGrams']} g. Apply actual color-specific price per kg separately."})
    for item in data["regions"]:
        rows.append({"revision": data["revision"], "scope": "mark and region", "mark": item["mark"], "region": item["region"],
                     "part_count": item["partCount"], "plate_count": item["plateCount"],
                     "grouped_filament_estimate_g": item["groupedFilamentGrams"], "grouped_print_hours": item["groupedPrintHours"],
                     "isolated_slice_part_count": item["isolatedSlicePartCount"],
                     "isolated_slice_filament_g": item["isolatedSliceFilamentGrams"],
                     "isolated_support_estimate_g": item["isolatedSupportEstimateGrams"],
                     "notes": "Isolated slice rows are partial and not additive to grouped plates."})
    projection = data["standFreeEntryProjection"]
    for item in projection["regionsByMark"]:
        rows.append({"revision": data["revision"], "scope": "stand-free entry 100% solid reference",
                     "mark": item["mark"], "region": item["region"], "part_count": item["partCount"],
                     "cad_volume_mm3": item["volumeMm3"], "solid_reference_g": item["solidReferenceGrams"],
                     "notes": item.get("source", "CAD volume × PETG reference density; separate from slicing.")})
    for mark, item in projection["wearablePickupVariants"].items():
        rows.append({"revision": data["revision"], "scope": "stand-free entry pickup variant",
                     "mark": mark, "region": "open torso + two G49 grips",
                     "part_count": item["openTorsoPartCount"] + item["g49GripCount"],
                     "cad_volume_mm3": item["pickupSolidReferenceVolumeMm3"],
                     "solid_reference_g": item["pickupSolidReferenceGrams"],
                     "notes": "100% solid geometric reference only; no printed mass, strength, or load rating."})
    rows.extend([
        {"revision": data["revision"], "scope": "physical scale record", "region": "printed shell after support/brim cleanup", "notes": "Blank until selected physical parts are weighed."},
        {"revision": data["revision"], "scope": "physical scale record", "region": "soft goods and textiles", "notes": "Blank until actual selected items are weighed."},
        {"revision": data["revision"], "scope": "physical scale record", "region": "lighting, wiring and power", "notes": "Blank until actual selected items are weighed."},
        {"revision": data["revision"], "scope": "physical scale record", "region": "hard purchased hardware and joining", "notes": "Blank; no hardware mass is assumed."},
        {"revision": data["revision"], "scope": "physical scale record", "region": "optional finish", "notes": "Blank until finish coupon and actual scale readings."},
    ])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def make_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("load-title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=21,
                                leading=24, textColor=colors.HexColor("#142536"), spaceAfter=4),
        "subtitle": ParagraphStyle("load-subtitle", parent=base["Normal"], fontSize=9, leading=12,
                                   textColor=colors.HexColor("#3f5668"), spaceAfter=6),
        "body": ParagraphStyle("load-body", parent=base["BodyText"], fontSize=8.4, leading=11,
                               textColor=colors.HexColor("#1d2b36"), spaceAfter=5),
        "small": ParagraphStyle("load-small", parent=base["BodyText"], fontSize=7.2, leading=9.1,
                                textColor=colors.HexColor("#253542"), spaceAfter=3),
        "h": ParagraphStyle("load-h", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=11.5,
                            leading=14, textColor=colors.HexColor("#142536"), spaceBefore=6, spaceAfter=5),
        "header": ParagraphStyle("load-header", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=7,
                                 leading=8.5, textColor=colors.white),
        "cell": ParagraphStyle("load-cell", parent=base["BodyText"], fontSize=7, leading=8.5,
                               textColor=colors.HexColor("#1d2b36")),
        "center": ParagraphStyle("load-center", parent=base["BodyText"], fontSize=7, leading=8.5,
                                 alignment=TA_CENTER, textColor=colors.HexColor("#1d2b36")),
    }


S = make_styles()


def P(text: str, style="body"):
    return Paragraph(text, S[style])


def grouped_table(rows, widths, headers):
    data = [[P(header, "header") for header in headers]]
    data.extend([[P(str(value), "center" if index else "cell") for index, value in enumerate(row)] for row in rows])
    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#254458")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f8")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#c8d2d9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def draw_pdf(data: dict, output: Path):
    output.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(str(output), pagesize=letter, leftMargin=28, rightMargin=28,
                          topMargin=26, bottomMargin=36,
                          title=f"C1 load and carry worksheet {data['revision']}", author="Iron Man Suit workshop")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main",
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#b7c4ce")); canvas.line(28, 28, 584, 28)
        canvas.setFont("Helvetica", 7); canvas.setFillColor(colors.HexColor("#536878"))
        canvas.drawString(30, 16, f"C1 load/carry planning - print estimates are not carried-mass readings - {data['revision']}")
        canvas.drawRightString(582, 16, str(document.page))
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(id="load", frames=frame, onPage=footer)])
    story = [P(f"{data['revision']} printed load + carry sheet", "title"),
             P(f"Manifest {data['revision']} · units: grams, millimeters, hours · no dock or anchor scenario", "subtitle"),
             P("Common printed base is shared by either suit. Mark 43 and Mark 46 outer kits are alternatives. The table sums current verified grouped PETG plate estimates; supports and brim are included as the slicer reports them. The value is a material-order estimate, not the cleaned shell's carried weight.", "body")]
    variant_rows = []
    for mark in ("43", "46"):
        item = data["variants"][mark]
        variant_rows.append([f"Common base + Mark {mark}", item["partCount"], item["plateCount"],
                             f"{item['commonBaseGrams']:,.1f} g", f"{item['removableOuterKitGrams']:,.1f} g",
                             f"{item['groupedFilamentGrams']:,.1f} g", f"{item['groupedPrintHours']:,.2f} h"])
    story.append(grouped_table(variant_rows, [138, 45, 45, 70, 79, 81, 70],
                               ["Wearable alternative", "Parts", "Plates", "Common base", "Outer kit", "Grouped PETG", "Print h"]))
    grouped = data["groupedByManifestMark"]
    story.extend([Spacer(1, 8), P("Removable printed kit split", "h")])
    kit_rows = [[mark, row["partCount"], row["plateCount"], f"{row['filamentGrams']:,.1f} g", f"{row['printHours']:,.2f} h"]
                 for mark, row in grouped.items()]
    story.append(grouped_table(kit_rows, [150, 75, 75, 105, 110], ["Manifest group", "Parts", "Plates", "PETG estimate", "Grouped print h"]))
    story.extend([Spacer(1, 7), P("Color-specific filament cost basis", "h")])
    color_rows = [[filament, f"{item['commonBaseGrams']:,.1f} g", f"{item['mark43OuterKitGrams']:,.1f} g",
                   f"{item['mark46OuterKitGrams']:,.1f} g", f"{item['mark43CompleteGrams']:,.1f} g",
                   f"{item['mark46CompleteGrams']:,.1f} g"]
                  for filament, item in data["groupedByFilament"].items()]
    story.append(grouped_table(color_rows, [86, 84, 84, 84, 90, 90],
                               ["Filament", "Common", "43 outer", "46 outer", "43 total", "46 total"]))
    story.append(P("No verified price per color/roll is attached to this C1 snapshot. Material-only cost = grouped grams ÷ 1000 × the actual color's price/kg. This excludes shipping, tax, failed prints, finishing and unselected components.", "small"))
    story.extend([Spacer(1, 8), P("Current source coverage", "h")])
    source = data["sourceSummary"]
    story.append(P(f"Grouped plate projects cover all {source['groupedWearablePartCount']} wearable printable parts. "
                   f"The isolated per-piece slicer currently has {source['isolatedSliceCoverage']} matching records. Its current mass is reported only for those pieces and is not scaled to the missing set. "
                   f"Known support estimate on that subset is {source['isolatedSupportEstimateGramsForCoveredParts']:,.1f} g. Isolated jobs and packed plates have different brim/support context; do not add their totals.", "small"))
    story.append(P(f"The printed-material range across the two alternative grouped suit configurations is "
                   f"{min(row['groupedFilamentGrams'] for row in data['variants'].values()):,.1f}–"
                   f"{max(row['groupedFilamentGrams'] for row in data['variants'].values()):,.1f} g. This range compares Mark 43 with Mark 46; it is not a print-accuracy or worn-mass uncertainty interval.", "small"))
    story.extend([PageBreak(), P("Stand-free entry lift projection", "title"),
              P("CAD volume multiplied by reference density, expressed as a 100% solid PETG planning reference. This is separate from slicer consumption and does not describe printed or carried mass.", "subtitle")])
    projection = data["standFreeEntryProjection"]
    entry_rows = [[f"{row['mark']} / {row['region'].replace(' · ', ' / ')}", row["partCount"],
                   f"{row['volumeMm3']:,.0f}", f"{row['solidReferenceGrams']:,.1f} g"]
                  for row in projection["regionsByMark"]]
    story.append(grouped_table(entry_rows, [205, 65, 135, 105],
                           ["Open-torso / pickup group", "Parts", "CAD volume mm3", "Solid ref"]))
    variant_rows = [[f"Mark {mark}", values["openTorsoPartCount"],
                     f"{values['openTorsoSolidReferenceGrams']:,.1f} g",
                     f"{values['g49GripPairSolidReferenceGrams']:,.1f} g",
                     f"{values['pickupSolidReferenceGrams']:,.1f} g"]
                    for mark, values in projection["wearablePickupVariants"].items()]
    if projection["g49InCurrentManifest"]:
        g49_note = "Both G49 grips use their current C1 manifest CAD volumes."
    else:
        g49_note = ("G49 is absent from this manifest; the pair uses two copies of "
                    "cad/hand/parts/carry.stl as a provisional geometric reference.")
    story.extend([Spacer(1, 7), P("Pickup set totals", "h"),
                  grouped_table(variant_rows, [90, 70, 105, 105, 110],
                                ["Variant", "Torso parts", "Torso ref", "G49 pair", "Pickup ref"]),
              Spacer(1, 7), P(f"Reference density: {projection['densityReference']['gramsPerCm3']:.2f} g/cm3 ({projection['densityReference']['source']}). The pickup shell selection follows cad/suit/entry.py open_torso(): regions Chest, Reactor, Entry, Back, excluding the documented WORN IDs and mount=carry. Abdomen is excluded from the reverse-entry lift projection. Both G49 grips are added only to the pickup set. Fit the flexible abdominal/lumbar band after pickup; remove it before reversing the entry sequence.", "small"),
              P(f"G49 source: {projection['g49Source']}. {g49_note} No strength, balance, or safe-lift rating is implied.", "small"),
                  PageBreak(), P("Carry mass: unknowns and scale log", "title"),
                  P("Weigh the selected, cleaned printed kit and each real addition separately. Keep tare, date, and scale resolution with every reading.", "subtitle"),
                  P("Tare checklist: carrier fabric and straps; lighting modules; wiring and power source; fasteners and joining materials actually selected; finish after cure; any removable accessory actually carried. No dock, stand, anchor, ballast, old clip, or battery is included by assumption.", "small"),
                  Spacer(1, 8), P("Unknown physical mass fields", "h")])
    fields = [
        ["Cleaned printed shell pieces", "Unknown", "________ / ________"],
        ["Soft goods / textiles", "Unknown", "________ / ________"],
        ["Lighting / wiring / power", "Unknown", "________ / ________"],
        ["Hard purchased hardware / joining", "No mass assumed", "________ / ________"],
        ["Optional finish", "Unknown", "________ / ________"],
        ["Complete Mark 43 carry set", "Not measured", "________ / ________"],
        ["Complete Mark 46 carry set", "Not measured", "________ / ________"],
    ]
    story.append(grouped_table(fields, [166, 96, 283], ["Scale item", "Current value", "Measured grams / date"]))
    story.extend([Spacer(1, 8), P("Scale readings", "h")])
    scale = [["Date", "Configuration", "Tare", "Resolution", "Mass (g)", "Notes"]]
    scale.extend([["__________", "____________________________", "________", "________", "________", "________________________"] for _ in range(5)])
    table = Table([[P(str(cell), "header" if row == 0 else "cell") for cell in values]
                   for row, values in enumerate(scale)], colWidths=[63, 153, 62, 67, 65, 135], rowHeights=[24] + [34] * 5)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#254458")),
                               ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#c8d2d9")),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
    story.extend([table, Spacer(1, 8), P("No dock, stand, anchor, or ballast is included. The sheet assigns no structural load rating, wearer balance claim, or safe carry limit. It reports current slicer input and leaves all physical additions as scale fields.", "small")])
    doc.build(story)


def write_outputs(data: dict, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    tag = str(data["revision"])
    json_path = output_dir / f"load-carry-{tag}-preview.json"
    csv_path = output_dir / f"load-carry-{tag}-preview.csv"
    pdf_path = output_dir / f"load-carry-{tag}-preview.pdf"
    data["csvRows"] = (len(data["regions"]) + len(data["groupedByManifestMark"])
                       + len(data["variants"]) + len(data["groupedByFilament"])
                       + len(data["standFreeEntryProjection"]["regionsByMark"])
                       + len(data["standFreeEntryProjection"]["wearablePickupVariants"]) + 5)
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_csv(data, csv_path)
    draw_pdf(data, pdf_path)
    return {"json": json_path, "csv": csv_path, "pdf": pdf_path}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workshop", "--input-dir", dest="workshop", type=Path, default=DEFAULT_INPUT,
                        help="read-only folder containing manifest.json, plates.json, and slicing.json")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT,
                        help="ignored review-output folder; defaults to build/engineering")
    args = parser.parse_args(argv)
    try:
        data = build_data(args.workshop)
        outputs = write_outputs(data, args.output_dir)
        summary = {"revision": data["revision"], "inputs": data["sourceSummary"],
                   "variantGroupedGrams": {mark: row["groupedFilamentGrams"] for mark, row in data["variants"].items()},
                   "outputs": {name: str(path) for name, path in outputs.items()}}
        print(json.dumps(summary, indent=2))
        return 0
    except Exception as error:
        print(f"load/carry sheet failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
