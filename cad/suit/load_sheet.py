"""Build private revision-aware mass and balance planning sheets.

Mass classes remain distinct: grouped plate totals are batch values, per-part
slice values are isolated-print estimates, and mesh volume is a solid-material
calculation. Real assembled masses are intentionally blank until weighed.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paper import Book, W, H, INK, RED, SOFT, RULE, MIST, COOL, GOLD, WHITE, BOOK, BOLD, TITLE  # noqa: E402

PRIVATE = ROOT / "private" / "Workshop"
BUILD = ROOT / "build" / "weighing"
PDF = PRIVATE / "Weighing.pdf"
CSV = PRIVATE / "Weighing.csv"
JSON = PRIVATE / "Weighing.json"
PETG_DENSITY_G_CM3 = 1.27
TORSO_REGIONS = {"Chest", "Entry", "Back", "Abdomen", "Reactor"}
DOCK_EXCLUDED_IDS = {"C-R04", "C-R05", "C-R06", "C-R07", "C-R71", "C-R72", "C-R73"}
REGION_ORDER = ["Chest", "Entry", "Back", "Abdomen", "Reactor", "Helmet", "Pelvis", "Thighs", "Knees", "Shins", "Boots", "Shoulders", "Upper arms", "Elbows", "Forearms", "Hands"]


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def roundn(x, nd=3):
    return round(float(x), nd)


def centroid_from_glb(scene, part):
    try:
        transform, geom_name = scene.graph.get(part["id"])
        mesh = scene.geometry[geom_name].copy().apply_transform(transform)
        # armor.glb is in metres; exported shop dimensions and manifest are mm.
        center = np.asarray(mesh.center_mass if mesh.is_watertight else mesh.centroid) * 1000.0
        if not np.isfinite(center).all():
            raise ValueError("non-finite mesh centroid")
        return center, "closed-mesh volume centroid" if mesh.is_watertight else "mesh centroid (not watertight)"
    except Exception:
        lo, hi = np.asarray(part["bounds"], dtype=float)
        # Manifest coordinate order is X, depth, height. The model frame is X,
        # height, front-depth, matching the GLB conversion in assembly.py.
        return np.array([(lo[0]+hi[0])/2, (lo[2]+hi[2])/2, -(lo[1]+hi[1])/2]), "manifest bounding-box center fallback"


def pose_point(point_mm, matrix):
    matrix = np.asarray(matrix, dtype=float).copy()
    # manifest pose matrices use metre translations; point is in mm.
    out = matrix @ np.array([point_mm[0]/1000, point_mm[1]/1000, point_mm[2]/1000, 1.0])
    return out[:3] * 1000.0


def weighted_center(rows, weight_key="remainingGrams", key="centerMm"):
    masses = [float(r[weight_key]) for r in rows]
    total = sum(masses)
    if total <= 0:
        return None
    return np.average(np.asarray([r[key] for r in rows], dtype=float), axis=0, weights=masses)


def center_summary(rows, weight_key="remainingGrams"):
    c = weighted_center(rows, weight_key)
    if c is None:
        return {"xMm": None, "heightMm": None, "frontMm": None}
    return {"xMm": roundn(c[0]), "heightMm": roundn(c[1]), "frontMm": roundn(c[2])}


def balance(rows, mass_key="remainingGrams"):
    left = sum(r[mass_key] for r in rows if r["side"] == "left")
    right = sum(r[mass_key] for r in rows if r["side"] == "right")
    center = sum(r[mass_key] for r in rows if r["side"] not in ("left", "right"))
    return {"manifestLeftSideGrams": roundn(left), "manifestRightSideGrams": roundn(right),
            "centerlineGrams": roundn(center), "leftMinusRightGrams": roundn(left-right),
            "leftRightAbsoluteDifferencePctOfPair": roundn(100*abs(left-right)/(left+right), 2) if left+right else None}


def build_data():
    manifest = read_json(PRIVATE / "manifest.json")
    plates = read_json(PRIVATE / "plates.json")
    slices = read_json(PRIVATE / "slicing.json")
    revision = str(manifest.get("revision", "unknown"))
    if revision != plates.get("manifestRevision"):
        raise ValueError("Manifest and grouped plate revisions disagree")
    if any(x.get("status") != "verified" or x.get("warnings") for x in plates.get("plates", [])):
        raise ValueError("Grouped plate source contains a non-verified plate or warning")
    if not slices.get("parts"):
        raise ValueError("Per-part slicing source has no records")
    if any(x.get("status") != "estimated" or x.get("slice", {}).get("warnings") for x in slices.get("parts", [])):
        raise ValueError("Per-piece slice source contains a failed or warned job")
    slice_by_id = {x["id"]: x for x in slices["parts"]}
    scene = trimesh.load(PRIVATE / "armor.glb", force="scene", process=False)
    plate_by_part = {}
    plate_region_totals = defaultdict(float)
    plate_seconds = defaultdict(int)
    for plate in plates["plates"]:
        plate_region_totals[(plate["mark"], plate["region"])] += float(plate["filamentGrams"])
        plate_seconds[(plate["mark"], plate["region"])] += int(plate["estimatedSeconds"])
        for item in plate["parts"]:
            plate_by_part.setdefault(item["id"], []).append(plate["id"])

    parts = []
    missing = []
    for p in manifest["parts"]:
        if not p.get("printable"):
            continue
        sl = slice_by_id.get(p["id"])
        if not sl or sl.get("status") != "estimated":
            missing.append(p["id"])
            continue
        if sl.get("stl_sha256") and p.get("sha256") and sl["stl_sha256"] != p["sha256"]:
            raise ValueError(f"Slice hash differs from fitted printable: {p['id']}")
        sliced_g = float(sl["slice"]["filament_g"])
        support_g = float(sl["slice"].get("support_filament_g_estimate", 0.0))
        if support_g > sliced_g + 0.001:
            raise ValueError(f"Support estimate exceeds isolated print mass for {p['id']}")
        center, center_source = centroid_from_glb(scene, p)
        volume = float(p.get("volume") or 0.0)
        parts.append({
            "id": p["id"], "name": p["name"], "mark": p["mark"], "region": p["region"],
            "side": p.get("side", ""), "movement": p.get("movement", ""),
            "sliceGrams": sliced_g,
            "supportFilamentGramsEstimate": support_g,
            "remainingGrams": sliced_g - support_g,
            "sliceSeconds": int(sl["slice"]["estimated_seconds"]),
            "groupedPlateIds": plate_by_part.get(p["id"], []),
            "modelVolumeMm3": volume,
            "solidMaterialMassGrams": volume * PETG_DENSITY_G_CM3 / 1000.0,
            "centerMm": center,
            "centerSource": center_source,
        })
    if missing:
        raise ValueError(f"Missing {len(missing)} printable per-part slice records; first: {missing[:5]}")
    if len(parts) != int(manifest.get("counts", {}).get("Common", 0)) + int(manifest.get("counts", {}).get("43", 0)) + int(manifest.get("counts", {}).get("46", 0)):
        raise ValueError(f"Manifest/sliced printable count mismatch ({len(parts)})")
    printable_ids = {p["id"] for p in parts}
    if set(plate_by_part) != printable_ids or any(len(ids) != 1 for ids in plate_by_part.values()):
        raise ValueError("Every printable must map to exactly one verified grouped plate")
    if sum(int(x.get("verifiedPartCount", 0)) for x in plates["plates"]) != len(parts):
        raise ValueError("Grouped plate verified part count does not match fitted manifest")

    groups = {}
    all_printed = []
    for variant in ("43", "46"):
        selected = [p for p in parts if p["mark"] in ("Common", variant)]
        all_printed.extend(selected)
        region_names = list(dict.fromkeys(REGION_ORDER + sorted({p["region"] for p in selected})))
        region_rows = []
        for region in region_names:
            items = [p for p in selected if p["region"] == region]
            if not items:
                continue
            region_rows.append({
                "region": region, "partCount": len(items),
                "isolatedSliceEstimateGrams": roundn(sum(p["sliceGrams"] for p in items)),
                "supportFilamentGramsEstimate": roundn(sum(p["supportFilamentGramsEstimate"] for p in items)),
                "supportAdjustedRemainingPrintMassGrams": roundn(sum(p["remainingGrams"] for p in items)),
                "groupedPlateGrams": roundn(sum(plate_region_totals.get((mark, region), 0) for mark in ("Common", variant))),
                "modelVolumeMm3": roundn(sum(p["modelVolumeMm3"] for p in items)),
                "solidMaterialMassAtProfileDensityGrams": roundn(sum(p["solidMaterialMassGrams"] for p in items)),
                "leftSideSliceGrams": roundn(sum(p["sliceGrams"] for p in items if p["side"] == "left")),
                "rightSideSliceGrams": roundn(sum(p["sliceGrams"] for p in items if p["side"] == "right")),
            })
        torso_closed = [p for p in selected if p["region"] in TORSO_REGIONS and p["id"] not in DOCK_EXCLUDED_IDS]
        torso_open = []
        for p in torso_closed:
            q = dict(p)
            if p["movement"] == "wing" and p["side"] in ("left", "right"):
                q["centerMm"] = pose_point(p["centerMm"], manifest["poses"][f"wing-{p['side']}"])
            torso_open.append(q)
        all_stats = {
            "partCount": len(selected),
            "isolatedSliceEstimateGrams": roundn(sum(p["sliceGrams"] for p in selected)),
            "supportFilamentGramsEstimate": roundn(sum(p["supportFilamentGramsEstimate"] for p in selected)),
            "supportAdjustedRemainingPrintMassGrams": roundn(sum(p["remainingGrams"] for p in selected)),
            "groupedPlateGrams": roundn(sum(plate_region_totals.get((mark, region), 0) for mark in ("Common", variant) for region in {p["region"] for p in selected})),
            "modelVolumeMm3": roundn(sum(p["modelVolumeMm3"] for p in selected)),
            "solidMaterialMassAtProfileDensityGrams": roundn(sum(p["solidMaterialMassGrams"] for p in selected)),
            "estimatedMeshCentroidMm": center_summary(selected),
            "printedOnlySideBalance": balance(selected),
            "supportIncludedCentroidMm": center_summary(selected, "sliceGrams"),
            "supportIncludedSideBalance": balance(selected, "sliceGrams"),
        }
        torso_stats = {
            "scopeRegions": sorted(TORSO_REGIONS),
            "excludedPartIdsFromDockMass": sorted(DOCK_EXCLUDED_IDS),
            "partCount": len(torso_closed),
                "isolatedSliceEstimateGrams": roundn(sum(p["sliceGrams"] for p in torso_closed)),
            "supportFilamentGramsEstimate": roundn(sum(p["supportFilamentGramsEstimate"] for p in torso_closed)),
            "supportAdjustedRemainingPrintMassGrams": roundn(sum(p["remainingGrams"] for p in torso_closed)),
            "modelVolumeMm3": roundn(sum(p["modelVolumeMm3"] for p in torso_closed)),
            "solidMaterialMassAtProfileDensityGrams": roundn(sum(p["solidMaterialMassGrams"] for p in torso_closed)),
            "closed": {"remainingPrintMassGrams": roundn(sum(p["remainingGrams"] for p in torso_closed)),
                       "estimatedMeshCentroidMm": center_summary(torso_closed), "printedOnlySideBalance": balance(torso_closed),
                       "supportIncludedCentroidMm": center_summary(torso_closed, "sliceGrams"), "supportIncludedSideBalance": balance(torso_closed, "sliceGrams")},
            "open": {"remainingPrintMassGrams": roundn(sum(p["remainingGrams"] for p in torso_open)),
                     "estimatedMeshCentroidMm": center_summary(torso_open), "printedOnlySideBalance": balance(torso_open),
                     "supportIncludedCentroidMm": center_summary(torso_open, "sliceGrams"), "supportIncludedSideBalance": balance(torso_open, "sliceGrams")},
            "lampAndReactorElectronicsMass": None,
        }
        groups[variant] = {"regions": region_rows, "completeVariantPrintOnly": all_stats, "dockedTorsoPrintOnly": torso_stats}
        if sum(r["isolatedSliceEstimateGrams"] for r in region_rows) != roundn(all_stats["isolatedSliceEstimateGrams"]):
            raise ValueError(f"{variant} region per-piece estimates do not add to its complete-variant total")
        if torso_stats["closed"]["estimatedMeshCentroidMm"] == torso_stats["open"]["estimatedMeshCentroidMm"]:
            raise ValueError(f"{variant} open and closed torso centroids unexpectedly match")
        if torso_stats["isolatedSliceEstimateGrams"] != roundn(sum(p["sliceGrams"] for p in torso_closed)):
            raise ValueError(f"{variant} torso estimate does not match its included parts")

    # Grouped plate batch totals are retained separately from isolated per-part jobs.
    grouped = defaultdict(lambda: {"plateCount": 0, "partCount": 0, "filamentGrams": 0.0, "estimatedSeconds": 0})
    for plate in plates["plates"]:
        k = (plate["mark"], plate["region"])
        grouped[k]["plateCount"] += 1
        grouped[k]["partCount"] += int(plate["verifiedPartCount"])
        grouped[k]["filamentGrams"] += float(plate["filamentGrams"])
        grouped[k]["estimatedSeconds"] += int(plate["estimatedSeconds"])
    batch = []
    for (mark, region), x in sorted(grouped.items()):
        batch.append({**x, "mark": mark, "region": region, "filamentGrams": roundn(x["filamentGrams"]), "printHours": roundn(x["estimatedSeconds"] / 3600, 3)})
    source_sums = {
        "groupedWearablePlateMassGrams": roundn(sum(x["filamentGrams"] for x in plates["plates"])),
        "groupedWearablePrintHours": roundn(sum(x["estimatedSeconds"] for x in plates["plates"]) / 3600, 3),
        "groupedExtrasMassGrams": roundn(sum(x["filamentGrams"] for x in plates.get("extras", []))),
        "groupedExtrasPrintHours": roundn(sum(x["estimatedSeconds"] for x in plates.get("extras", [])) / 3600, 3),
        "isolatedPerPieceMassGrams": roundn(sum(p["sliceGrams"] for p in parts)),
        "isolatedSupportFilamentEstimateGrams": roundn(sum(p["supportFilamentGramsEstimate"] for p in parts)),
        "supportAdjustedRemainingPrintMassGrams": roundn(sum(p["remainingGrams"] for p in parts)),
        "isolatedPerPiecePrintHours": roundn(sum(p["sliceSeconds"] for p in parts) / 3600, 3),
        "perPartMinusGroupedMassGrams": roundn(sum(p["sliceGrams"] for p in parts) - sum(x["filamentGrams"] for x in plates["plates"])),
    }
    data = {
        "schemaVersion": 1, "revision": revision, "units": {"mass": "g", "length": "mm", "volume": "mm3", "time": "hours"},
        "classification": {"groupedPlateTotals": "Calculated from verified grouped PrusaSlicer plate summaries; exact at batch level.",
                           "perPieceSlice": "Estimated isolated per-piece PrusaSlicer jobs; includes each job's support and brim estimate; not additive to grouped plate totals.",
                           "solidGeometry": "Calculated full-solid mass = manifest mesh volume × installed PrusaSlicer Generic PETG profile density. It is a material-density comparison, not predicted printed mass.",
                           "balance": "Primary centers and side splits use per-piece slice mass minus that job's estimated support filament, retaining brim and other printed polymer. This can overstate retained material; measured values remain blank. Support-included centers are stored for comparison."},
        "sources": {"manifest": "private/Workshop/manifest.json", "groupedSlices": "private/Workshop/plates.json",
                    "perPieceSlices": "private/Workshop/slicing.json", "geometry": "private/Workshop/armor.glb",
                    "materialDensityProfile": "Installed PrusaSlicer resources/profiles/PrusaResearch.ini [filament:Generic PETG], filament_density=1.27 g/cm3."},
        "assumptions": {"petgDensityGramsPerCm3": PETG_DENSITY_G_CM3, "modelFrame": "+X is wearer left per cad/suit/fitting.py SIDES; -X wearer right; +Y vertical; +Z forward/front. In a front view, wearer left is on the viewer's right.",
                        "centerOfMassMethod": "mesh volume centroid when watertight; otherwise mesh centroid; transforms from armor.glb; closed door pose from model; open doors use manifest 94 degree wing matrices.",
                        "dockTorsoExcludedIds": sorted(DOCK_EXCLUDED_IDS),
                        "openVsClosedMass": "same support-adjusted remaining print estimate; only wing panel centers and resulting centroid change."},
        "plateSource": {"plateCount": len(plates["plates"]), "manifestPieceCount": len(manifest["parts"]),
                        "printableCount": len(parts), "nonPrintableCatalogItemCount": len(manifest["parts"]) - len(parts),
                        "wearableParts": manifest.get("counts", {}), "warningCount": sum(len(x.get("warnings", [])) for x in plates["plates"]), **source_sums},
        "variants": groups,
        "groupedPlateRegions": batch,
        "perPart": [{k: (roundn(v) if isinstance(v, (int, float, np.floating)) else v.tolist() if isinstance(v, np.ndarray) else v)
                     for k, v in p.items() if k not in ("centerSource",)} for p in parts],
        "unweighedPhysical": {"hardwareAndJoining": None, "electronicsAndWiring": None, "undersuitAndSoftGoods": None,
                              "primerPaintAndClear": None, "temporaryLamp": None, "dockStand": None, "ballast": None,
                              "note": "No modeled mass is substituted for physical scale readings."},
    }
    return data, parts


def write_csv(data, parts):
    rows = []
    for mark in ("43", "46"):
        for row in data["variants"][mark]["regions"]:
            rows.append({"revision": data["revision"], "scenario": f"Mark {mark}", "configuration": "all wearable print regions",
                         "region": row["region"], "side": "both / centerline", "part_id": "", "part_name": "", "part_count": row["partCount"],
                         "isolated_slice_estimate_g": row["isolatedSliceEstimateGrams"], "support_slice_estimate_g": row["supportFilamentGramsEstimate"], "support_adjusted_remaining_g": row["supportAdjustedRemainingPrintMassGrams"], "grouped_plate_mass_g": row["groupedPlateGrams"],
                         "model_volume_mm3": row["modelVolumeMm3"], "solid_mass_at_profile_density_g": row["solidMaterialMassAtProfileDensityGrams"],
                         "measured_printed_after_supports_g": "", "removed_supports_g": "", "hardware_joining_g": "", "electronics_wiring_g": "", "undersuit_softgoods_g": "",
                         "primer_filler_g": "", "color_clear_finish_g": "", "temporary_lamp_g": "", "ballast_g": "", "actual_combined_g": "", "notes": ""})
        for pose in ("closed", "open"):
            t = data["variants"][mark]["dockedTorsoPrintOnly"]
            stats = t[pose]
            rows.append({"revision": data["revision"], "scenario": f"Mark {mark} docked torso", "configuration": f"rear panels {pose}",
                         "region": "Chest + Entry + Back + Abdomen + Reactor (lamp excluded)", "side": "both / centerline", "part_id": "", "part_name": "", "part_count": t["partCount"],
                         "isolated_slice_estimate_g": t["isolatedSliceEstimateGrams"], "support_slice_estimate_g": t["supportFilamentGramsEstimate"], "support_adjusted_remaining_g": t["supportAdjustedRemainingPrintMassGrams"], "grouped_plate_mass_g": "",
                         "model_volume_mm3": t["modelVolumeMm3"], "solid_mass_at_profile_density_g": t["solidMaterialMassAtProfileDensityGrams"],
                         "measured_printed_after_supports_g": "", "removed_supports_g": "", "hardware_joining_g": "", "electronics_wiring_g": "", "undersuit_softgoods_g": "",
                         "primer_filler_g": "", "color_clear_finish_g": "", "temporary_lamp_g": "", "ballast_g": "", "actual_combined_g": "",
                         "notes": f"model centroid X {stats['estimatedMeshCentroidMm']['xMm']} mm; Y {stats['estimatedMeshCentroidMm']['heightMm']} mm; Z {stats['estimatedMeshCentroidMm']['frontMm']} mm; printed-only"})
        for side, mass_key in (("manifest left / +X", "manifestLeftSideGrams"), ("manifest right / -X", "manifestRightSideGrams")):
            bal = data["variants"][mark]["dockedTorsoPrintOnly"]["closed"]["printedOnlySideBalance"]
            rows.append({"revision": data["revision"], "scenario": f"Mark {mark} docked torso side check", "configuration": "rear panels closed",
                         "region": "torso printed subset", "side": side, "part_id": "", "part_name": "", "part_count": "", "isolated_slice_estimate_g": "", "support_slice_estimate_g": "", "support_adjusted_remaining_g": bal[mass_key],
                         "grouped_plate_mass_g": "", "model_volume_mm3": "", "solid_mass_at_profile_density_g": "", "measured_printed_after_supports_g": "", "removed_supports_g": "",
                         "hardware_joining_g": "", "electronics_wiring_g": "", "undersuit_softgoods_g": "", "primer_filler_g": "", "color_clear_finish_g": "",
                         "temporary_lamp_g": "", "ballast_g": "", "actual_combined_g": "", "notes": "Confirm model left/right orientation against wearer before hanging weights."})
    rows.extend([
        {"revision": data["revision"], "scenario": "Shared fit/finish extras", "configuration": "generic non-wearable test prints", "region": "Extras", "side": "", "part_id": "", "part_name": "", "part_count": sum(int(x.get("verifiedPartCount", 0)) for x in read_json(PRIVATE / "plates.json").get("extras", [])), "isolated_slice_estimate_g": "", "support_slice_estimate_g": "", "support_adjusted_remaining_g": "", "grouped_plate_mass_g": roundn(sum(x["filamentGrams"] for x in read_json(PRIVATE / "plates.json").get("extras", []))), "model_volume_mm3": "", "solid_mass_at_profile_density_g": "", "measured_printed_after_supports_g": "", "removed_supports_g": "", "hardware_joining_g": "", "electronics_wiring_g": "", "undersuit_softgoods_g": "", "primer_filler_g": "", "color_clear_finish_g": "", "temporary_lamp_g": "", "ballast_g": "", "actual_combined_g": "", "notes": "Not included in either wearable suit."},
        {"revision": data["revision"], "scenario": "Custom weighed assembly", "configuration": "", "region": "", "side": "", "part_id": "", "part_name": "", "part_count": "", "isolated_slice_estimate_g": "", "support_slice_estimate_g": "", "support_adjusted_remaining_g": "", "grouped_plate_mass_g": "", "model_volume_mm3": "", "solid_mass_at_profile_density_g": "", "measured_printed_after_supports_g": "", "removed_supports_g": "", "hardware_joining_g": "", "electronics_wiring_g": "", "undersuit_softgoods_g": "", "primer_filler_g": "", "color_clear_finish_g": "", "temporary_lamp_g": "", "ballast_g": "", "actual_combined_g": "", "notes": "Log actual scale measurements only; use one row per configuration."},
        {"revision": data["revision"], "scenario": "Dock trial", "configuration": "empty stand", "region": "dock/stand", "side": "left/right support", "part_id": "", "part_name": "", "part_count": "", "isolated_slice_estimate_g": "", "support_slice_estimate_g": "", "support_adjusted_remaining_g": "", "grouped_plate_mass_g": "", "model_volume_mm3": "", "solid_mass_at_profile_density_g": "", "measured_printed_after_supports_g": "", "removed_supports_g": "", "hardware_joining_g": "", "electronics_wiring_g": "", "undersuit_softgoods_g": "", "primer_filler_g": "", "color_clear_finish_g": "", "temporary_lamp_g": "", "ballast_g": "", "actual_combined_g": "", "notes": "Record stand mass, ballast, support readings, placement and observed motion."},
    ])
    for part in parts:
        rows.append({"revision": data["revision"], "scenario": f"Mark {part['mark']}", "configuration": "isolated per-piece slice estimate",
                     "region": part["region"], "side": part["side"], "part_id": part["id"], "part_name": part["name"], "part_count": 1,
                     "isolated_slice_estimate_g": roundn(part["sliceGrams"]), "support_slice_estimate_g": roundn(part["supportFilamentGramsEstimate"]), "support_adjusted_remaining_g": roundn(part["remainingGrams"]), "grouped_plate_mass_g": "", "model_volume_mm3": roundn(part["modelVolumeMm3"]),
                     "solid_mass_at_profile_density_g": roundn(part["solidMaterialMassGrams"]), "measured_printed_after_supports_g": "", "removed_supports_g": "",
                     "hardware_joining_g": "", "electronics_wiring_g": "", "undersuit_softgoods_g": "", "primer_filler_g": "", "color_clear_finish_g": "",
                     "temporary_lamp_g": "", "ballast_g": "", "actual_combined_g": "", "notes": f"Centroid source: {part['centerSource']}; grouped plate(s): {';'.join(part['groupedPlateIds'])}."})
    fields = list(rows[0].keys())
    with CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)
    return rows


def table(book, x, y, widths, headers, rows, row_h=6.3, font=8, aligns=None, header_fill=INK):
    total = sum(widths)
    book.rect(x, y, total, row_h, header_fill)
    cx = x
    for i, h in enumerate(headers):
        book.txt(cx + (widths[i]/2 if aligns and aligns[i] == "center" else 2), y+4.4, h, font, BOLD, WHITE,
                 "center" if aligns and aligns[i] == "center" else "left", maxw=widths[i]-3)
        cx += widths[i]
    for ri, row in enumerate(rows):
        cy = y + row_h * (ri+1)
        book.rect(x, cy, total, row_h, MIST if ri % 2 == 0 else WHITE)
        cx = x
        for i, val in enumerate(row):
            align = aligns[i] if aligns else "left"
            book.txt(cx + (widths[i]-1.4 if align == "right" else widths[i]/2 if align == "center" else 2), cy+4.35,
                     val, font, BOOK, INK, "right" if align == "right" else "center" if align == "center" else "left", maxw=widths[i]-2.5)
            cx += widths[i]
    return y + row_h*(len(rows)+1)


def fmt_g(x):
    return f"{x:,.1f}"


def draw_pdf(data):
    b = Book(PDF, "Private suit mass and balance worksheet", "Workshop / weighing")
    b.start("01 / Overview", "Mass before ballast", f"Private {data['revision']} model worksheet · designed for scale readings during assembly and dock trials")
    b.note(48, "Keep three mass types apart", "Grouped plate totals are the batch's PrusaSlicer estimate. Per-piece rows are isolated print estimates. Solid-material values assume a completely filled PETG mesh. None is an assembled or dock-tested scale reading.", 27)
    b.txt(14, 86, "Wearable print-only comparison", 14, BOLD, INK)
    variants=[]
    for mark in ("43","46"):
        x=data["variants"][mark]["completeVariantPrintOnly"]
        variants.append([f"Mark {mark}",fmt_g(x["isolatedSliceEstimateGrams"]),fmt_g(x["supportFilamentGramsEstimate"]),fmt_g(x["supportAdjustedRemainingPrintMassGrams"]),fmt_g(x["groupedPlateGrams"]),fmt_g(x["solidMaterialMassAtProfileDensityGrams"])])
    table(b,14,92,[25,30,29,30,31,31],["Set","Order g","Support g","Remainder g","Grouped g","Solid g"],variants,7.5,8.0,["left","right","right","right","right","right"])
    b.para(14,126,f"Order mass is each isolated PrusaSlicer job. Remainder mass subtracts that job's estimated support filament, but keeps brim and any other non-support plastic. The {data['plateSource']['isolatedSupportFilamentEstimateGrams']:,.1f} g support estimate is not a measured removal amount. This remainder can overstate polymer retained on some pieces. Grouped packed-plate mass remains separate.",178,9.1,4.7,SOFT)
    b.txt(14, 157, "Start with the printed shell", 14, BOLD, INK)
    steps=[("01", "Print subset", "Use the region and mark totals for a first mass plan."),
           ("02", "Weigh real parts", "Capture actual as-printed mass after support removal, then log hardware and joining separately."),
           ("03", "Add systems", "Weigh lighting, wiring, power, textiles, base layers, primer and every cured finish separately."),
           ("04", "Test the dock", "Measure stand and ballast independently. Record each support reading and observed movement.")]
    for i,(n,t,desc) in enumerate(steps):
        y=165+i*18
        b.rect(14,y,10,10,RED)
        b.txt(19,y+6.7,n,8.3,BOLD,WHITE,"center")
        b.txt(28,y+4.5,t,10.5,BOLD,INK)
        b.txt(61,y+4.5,desc,9.2,BOOK,SOFT,maxw=130)
    b.note(229,"Scope",f"Revision {data['revision']} · {data['plateSource']['plateCount']} verified grouped wearable plates · {data['plateSource']['warningCount']} warnings · per-piece source has {len(data['perPart'])} slice records. No physical weight or load test is represented.",27)

    b.start("02 / Regions", "Section mass and model volume", "Common base is repeated in both variant totals; overlay rows remain Mark-specific.")
    rows=[]
    commonregions={r["region"]:r for r in data["variants"]["43"]["regions"]}
    regnames=list(dict.fromkeys([r["region"] for r in data["variants"]["43"]["regions"]]+[r["region"] for r in data["variants"]["46"]["regions"]]))
    d43={r["region"]:r for r in data["variants"]["43"]["regions"]}; d46={r["region"]:r for r in data["variants"]["46"]["regions"]}
    for region in regnames:
        a=d43.get(region); c=d46.get(region)
        av=a["isolatedSliceEstimateGrams"] if a else 0; cv=c["isolatedSliceEstimateGrams"] if c else 0
        ar=a["supportAdjustedRemainingPrintMassGrams"] if a else 0; cr=c["supportAdjustedRemainingPrintMassGrams"] if c else 0
        ag=a["groupedPlateGrams"] if a else 0; cg=c["groupedPlateGrams"] if c else 0
        avol=a["modelVolumeMm3"] if a else 0; cvol=c["modelVolumeMm3"] if c else 0
        rows.append([region,fmt_g(av),fmt_g(ar),fmt_g(cv),fmt_g(cr),fmt_g(ag),fmt_g(cg),f"{avol/1000:,.0f}",f"{cvol/1000:,.0f}"])
    table(b,10,51,[22,21,21,21,21,21,21,21,21],["Region","43 order","43 rem","46 order","46 rem","43 group","46 group","43 cm3","46 cm3"],rows,6.2,7.2,["left","right","right","right","right","right","right","right","right"])
    b.para(14,223,"Region columns include common printed pieces plus the matching variant overlay. For the two face variants, geometry is intended to be a shared base with alternate panels; compare per-mark values as separate configurations, not as additive inventory.",178,8.8,4.4,SOFT)

    b.start("03 / Torso", "Docked torso: open and closed", "Chest + Entry + Back + Abdomen + Reactor · excludes listed lamp/reactor insert items")
    torsorows=[]
    shift_by_mark={}
    for mark in ("43","46"):
        t=data["variants"][mark]["dockedTorsoPrintOnly"]
        shift_by_mark[mark]=t["open"]["estimatedMeshCentroidMm"]["frontMm"]-t["closed"]["estimatedMeshCentroidMm"]["frontMm"]
        for pose in ("closed","open"):
            x=t[pose]
            torsorows.append([mark,pose.title(),fmt_g(t["isolatedSliceEstimateGrams"]),fmt_g(t["supportAdjustedRemainingPrintMassGrams"]),f"{x['estimatedMeshCentroidMm']['xMm']:.1f}",f"{x['estimatedMeshCentroidMm']['heightMm']:.1f}",f"{x['estimatedMeshCentroidMm']['frontMm']:.1f}",f"{shift_by_mark[mark]:+.1f}",fmt_g(x["printedOnlySideBalance"]["manifestLeftSideGrams"]),fmt_g(x["printedOnlySideBalance"]["manifestRightSideGrams"])])
    table(b,10,55,[13,16,21,23,18,18,18,20,22,22],["Mk","Rear","Order g","Remain g","CG X","CG Y","CG Z","Delta Z","+X g","-X g"],torsorows,8,7.2,["left","left","right","right","right","right","right","right","right","right"])
    b.txt(13,108,"Whole suit print remainder / left-right check",11,BOLD,INK)
    whole_rows=[]
    for mk in ("43","46"):
        bal=data["variants"][mk]["completeVariantPrintOnly"]["printedOnlySideBalance"]
        whole_rows.append([f"Mark {mk}",fmt_g(bal["manifestLeftSideGrams"]),fmt_g(bal["manifestRightSideGrams"]),fmt_g(bal["centerlineGrams"]),f"{bal['leftMinusRightGrams']:+.1f}",f"{bal['leftRightAbsoluteDifferencePctOfPair']:.2f}%"])
    table(b,13,113,[30,28,28,28,35,40],["Set","+X left g","-X right g","Center g","Left - right","Diff / pair"],whole_rows,7,7.3,["left","right","right","right","right","right"])
    b.para(13,141,"Remainder = isolated job mass minus its estimated supports; it keeps brim and may still overstate polymer retained. Centers and side masses use that remainder as weight at fitted mesh centroids. The open pose moves rear wings through the fitted 94° transform; mass remains constant while the centroid shifts. +X is wearer left (on the viewer's right from a front view); +Y is height; +Z is forward. Confirm on the actual wearer.",178,8.6,4.3,INK)
    b.note(175,"Excluded from the dock torso",", ".join(sorted(DOCK_EXCLUDED_IDS))+". These are lamp, reactor tray/guard/window and associated stock fasteners when present. The fabric-mounted lamp assembly is a separate unknown; weigh and enter it at its real location.",29)
    b.txt(14,211,"Printed-only whole-suit centers are not wearing-balance predictions",12,BOLD,RED)
    b.para(14,220,"Helmet, arms, legs, shoes, clothing, electronics, fasteners, harness and coating are absent from these centroid numbers. Balance the actual staged load with the specified undersuit and hardware installed, and compare left/right support readings with a helper.",178,9.2,4.7,INK)

    b.start("04 / Scale log", "Torso assembly weighing worksheet", "Write scale readings in grams. Record tare and the exact fitted configuration on each row.")
    b.txt(14,50,"Variant and torso sections",12,BOLD,INK)
    headers=["Assembly / section","Print","Support","Join","Elect.","Layers","Primer","Coat","Lamp","Ballast","Total"]
    widths=[38,15,14,15,16,15,13,13,12,13,14]
    rowlist=[]
    for mk in ("43","46"):
        rowlist.append([f"Mk {mk} torso total","","","","","","",""])
        for region in ["Chest","Entry","Back","Abdomen","Reactor"]:
            if region in {r["region"] for r in data["variants"][mk]["regions"]}:
                rowlist.append([f"Mk {mk} {region}","","","","","","",""])
    table(b,12,56,widths,headers,rowlist,9.5,7.3,["left"]+["center"]*10)
    b.para(13,186,"Print = part after support removal; Removed = support/brim mass saved separately; Joining = rails, hinges, screws and buckles; Electronics = battery, PCBs, wire and switchgear; Layers = undersuit, textiles, foam and straps; Primer = filler and primer; Coat = color and clear. Lamp and ballast stay separate. Do not count an item in two rows.",178,8.5,4.2,SOFT)
    b.txt(13,232,"Scale tare / resolution: ____________________     Date: ______________     Configuration note: ______________________________",8.4,BOLD,INK,maxw=181)

    b.start("05 / Dock trial", "Dock and ballast log", "Unweighed physical stand and costume items must be entered before interpreting a trial.")
    b.note(49,"Trial sequence", "Weigh the empty dock. Then weigh the actual base layers and torso with joining hardware, electronics and finishes installed. Add ballast only as a separately weighed, securely retained trial item. Log its location and repeat support readings in closed and open rear-panel positions.",29)
    rows=[]
    for i in range(1,7):
        rows.append([str(i),"Mk __ torso __","","","","","","","","",""," "])
    table(b,12,89,[11,23,14,14,14,14,14,14,14,14,13,30],["#","Load state","Dock g","Torso g","Lamp g","Ballast g","+X g","-X g","Front g","Rear g","Open?","Observed movement"],rows,14,7.3,["center","left"]+ ["right"]*8+["center","left"])
    b.para(13,194,"Use consistent support points for each reading. Record ballast mass and placement; do not infer allowable loads from the printed-only model or a successful static display.",179,9.2,4.5,INK)
    b.line(13,219,198,219,.25,RULE)
    b.txt(13,229,"Notes / movement / cable or textile interference:",9.2,BOLD,INK)
    for y in (238,246,254): b.line(13,y,198,y,.25,RULE)

    b.start("06 / Method", "What these numbers can say", "Planning values are model-derived; the physical mass register is the useful result.")
    notes=[
        ("Batch print mass", f"Exact at grouped-plate level for this {data['revision']} slice snapshot. It includes model, supports and brim as reported in the plates file. Generic calibration/finish extras are not assigned to suit regions."),
        ("Per-piece print mass", "PrusaSlicer isolated jobs provide an order-mass region and per-part comparison. The support estimate is separate; remaining mass subtracts it but retains brim and other plastic. These jobs differ from packed plates, so never add them to grouped totals."),
        ("Solid geometry", "Manifest mesh volume multiplied by 1.27 g/cm3, matching the installed Generic PETG profile. A fully solid part is not how the suit prints; this is a volume/density reference only."),
        ("Centroid and balance", "Primary centroids and left/right splits are weighted by isolated order mass minus estimated support at fitted GLB mesh centroids. This can overstate retained polymer. Open-door centroids use the manifest pose transform; hardware and all unmodeled mass are omitted."),
        ("Physical trial", "Measure the actual dry assembly, joining hardware, electronics, textile, coating and ballast. Keep empty dock and installed load as separate readings; include scale location, tare, resolution and configuration."),
        ("Limits", "No structural load rating, fit result, wearer balance or physical dock test is implied. This is a measuring aid. Keep tests controlled and review any hardware, textile and stand assumptions against the real parts."),
    ]
    y=53
    for title,desc in notes:
        b.txt(14,y,title,11,BOLD,RED)
        y=b.para(53,y,desc,143,9.1,4.5,INK)+5
    b.note(233,"Rebuild", "Run `build/engineering/venv/Scripts/python.exe cad/suit/load_sheet.py` from the repository root. Outputs stay in ignored private/Workshop and build/weighing; no measurements are read.",20)
    b.save()


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    data, parts = build_data()
    CSV.parent.mkdir(parents=True, exist_ok=True)
    data["csvRows"] = len(write_csv(data, parts))
    JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    draw_pdf(data)
    print(json.dumps({"revision": data["revision"], "pdf": str(PDF), "csv": str(CSV), "json": str(JSON),
                      "wearableParts": len(parts), "groupedMassG": data["plateSource"]["groupedWearablePlateMassGrams"],
                      "individualMassG": data["plateSource"]["isolatedPerPieceMassGrams"],
                      "torso43G": data["variants"]["43"]["dockedTorsoPrintOnly"]["isolatedSliceEstimateGrams"],
                      "torso46G": data["variants"]["46"]["dockedTorsoPrintOnly"]["isolatedSliceEstimateGrams"]}, indent=2))


if __name__ == "__main__":
    main()
