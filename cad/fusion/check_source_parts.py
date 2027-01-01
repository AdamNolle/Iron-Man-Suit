"""Check local Fusion precision exports against the source STL parts.

This is a file-only validation pass. It does not import Autodesk modules, start
Fusion, or connect to a service. Bounds compare the sorted axis extents so a
legitimate export rotation does not count as a geometry change.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
EXPORT_DIR = ROOT / "cad" / "fusion" / "C1"
PARTS = ROOT / "cad" / "hand" / "parts"
GAUGES = ROOT / "cad" / "hand" / "gauges"

# Each Fusion solid has a matching source mesh. The calibration gauge refers to
# both files because the hand-tool definition and the fit-test coupon share it.
SOURCES = {
    "D12": ("cad/hand/parts/palm-disc.stl",),
    "G31-32": ("cad/hand/parts/pin.stl",),
    "G53": ("cad/hand/parts/peel-50.stl",),
    "G54-P17": ("cad/hand/parts/peel-25.stl",),
    "H33": ("cad/hand/gauges/brow-pin.stl",),
    "journal-test": ("cad/hand/gauges/three-bores.stl", "cad/hand/parts/pin-gauge.stl"),
    "P16": ("cad/hand/parts/peel-12.stl",),
    "R03": ("cad/hand/parts/disc.stl",),
}

BOUND_TOL_MM = 0.05
VOLUME_TOL_PERCENT = 0.25


def mesh_info(path: Path) -> dict:
    loaded = trimesh.load(path, force="mesh", process=True)
    if isinstance(loaded, trimesh.Scene):
        raise ValueError("file resolved to a scene, expected one mesh")
    mesh = loaded
    if len(mesh.faces) == 0 or len(mesh.vertices) == 0:
        raise ValueError("mesh has no triangles")
    extents = np.asarray(mesh.extents, dtype=float)
    volume = float(mesh.volume)
    if not np.isfinite(extents).all() or not math.isfinite(volume):
        raise ValueError("mesh contains non-finite bounds or volume")
    return {
        "boundsMm": np.sort(extents).tolist(),
        "rawBoundsMm": np.asarray(mesh.bounds, dtype=float).tolist(),
        "volumeMm3": volume,
        "watertight": bool(mesh.is_watertight),
        "windingConsistent": bool(mesh.is_winding_consistent),
        "positiveVolume": bool(mesh.is_volume and volume > 0),
        "vertices": int(len(mesh.vertices)),
        "triangles": int(len(mesh.faces)),
    }


def parse_step(path: Path, expected_code: str) -> dict:
    text = path.read_text(encoding="ascii", errors="replace")
    checks = {
        "header": text.startswith("ISO-10303-21;") and "END-ISO-10303-21;" in text,
        "schema214": bool(re.search(r"FILE_SCHEMA\s*\(\s*\(\s*'[^']*10303\s+214", text, re.I)),
        "advancedBrep": "ADVANCED_BREP_SHAPE_REPRESENTATION" in text,
        "manifoldSolid": bool(re.search(r"MANIFOLD_SOLID_BREP\s*\(", text)),
        "expectedName": bool(re.search(r"MANIFOLD_SOLID_BREP\s*\(\s*'[^']*" + re.escape(expected_code), text, re.I)),
        "fileNameMatches": bool(re.search(r"FILE_NAME\s*\(\s*/\*\s*name\s*\*/\s*'" + re.escape(path.name) + r"'", text, re.I)),
    }
    solid_names = re.findall(r"MANIFOLD_SOLID_BREP\s*\(\s*'([^']*)'", text, re.I)
    entity_count = len(re.findall(r"^#\d+\s*=", text, re.M))
    checks["oneSolid"] = len(solid_names) == 1
    return {"checks": checks, "solidNames": solid_names, "entityCount": entity_count,
            "representation": "STEP AP214 advanced B-rep" if checks["schema214"] and checks["advancedBrep"] else "unrecognized"}


def check_f3d(path: Path) -> dict:
    """Inspect the ZIP directory. Fusion's ZIP method 93 is Zstandard and
    Python's stdlib can list it, but cannot decompress or CRC-check those blobs.
    Stored entries are CRC checked; compressed entries get metadata checks.
    """
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        names = [item.filename for item in entries]
        prefix = "FusionAssetName[Active]/"
        required = [
            "Manifest.dat",
            prefix + "Manifest.dat",
            prefix + "FusionDesignSegmentType1/BulkStream.dat",
            prefix + "FusionDesignSegmentType1/MetaStream.dat",
            prefix + "FusionBrowserSegmentType1/BulkStream.dat",
            prefix + "FusionACTSegmentType1/BulkStream.dat",
            prefix + "Previews/small.png",
        ]
        brep = [n for n in names if n.startswith(prefix + "Breps.BlobParts/") and n.lower().endswith((".smb", ".smbh"))]
        checks = {
            "activeFusionAsset": any(n.startswith(prefix) for n in names),
            "requiredEntries": all(n in names for n in required),
            "brepPayloads": len(brep) >= 2,
            "noDuplicateNames": len(names) == len(set(names)),
            "supportedFusionCompression": all(e.compress_type in (0, 93) for e in entries),
            "nonEmptyRequiredPayloads": all(archive.getinfo(n).file_size > 0 for n in required if n in names and not n.endswith("/")),
        }
        stored_crc_ok = True
        for entry in entries:
            if entry.compress_type == 0 and not entry.is_dir():
                archive.read(entry.filename)  # zipfile verifies CRC on read.
        return {
            "checks": checks,
            "entryCount": len(entries),
            "compressionMethods": sorted({e.compress_type for e in entries}),
            "brepPayloadCount": len(brep),
            "storedEntryCrcChecked": stored_crc_ok,
            "zstdPayloadsDecoded": False,
            "note": "Fusion ZIP directory and required records checked; method 93 payload contents cannot be decoded by Python zipfile.",
        }


def compare_bounds(a: list[float], b: list[float]) -> list[float]:
    return [abs(float(x) - float(y)) for x, y in zip(a, b)]


def validate_one(code: str, source_paths: tuple[str, ...]) -> dict:
    stem = "C1-" + code
    files = {ext: EXPORT_DIR / f"{stem}.{ext}" for ext in ("f3d", "step", "stl")}
    missing = [str(path.relative_to(ROOT)) for path in files.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing export(s): " + ", ".join(missing))
    canonical = []
    for relative in source_paths:
        source = ROOT / relative
        if not source.is_file():
            raise FileNotFoundError("missing canonical source: " + relative)
        canonical.append({"path": relative, **mesh_info(source)})

    exported = mesh_info(files["stl"])
    stl_checks = {
        "watertight": exported["watertight"],
        "windingConsistent": exported["windingConsistent"],
        "positiveVolume": exported["positiveVolume"],
    }
    comparisons = []
    for source in canonical:
        bound_delta = compare_bounds(exported["boundsMm"], source["boundsMm"])
        volume_delta = abs(exported["volumeMm3"] - source["volumeMm3"])
        volume_percent = volume_delta / source["volumeMm3"] * 100 if source["volumeMm3"] else math.inf
        comparisons.append({
            "source": source["path"],
            "sourceBoundsMmSorted": source["boundsMm"],
            "exportBoundsMmSorted": exported["boundsMm"],
            "absoluteBoundsDeltaMm": bound_delta,
            "boundsPass": max(bound_delta) <= BOUND_TOL_MM,
            "sourceVolumeMm3": source["volumeMm3"],
            "exportVolumeMm3": exported["volumeMm3"],
            "absoluteVolumeDeltaMm3": volume_delta,
            "volumeDeltaPercent": volume_percent,
            "volumePass": volume_percent <= VOLUME_TOL_PERCENT,
        })
    # If multiple equivalent references are listed, at least one must match.
    comparison_pass = any(c["boundsPass"] and c["volumePass"] for c in comparisons)
    step = parse_step(files["step"], code)
    f3d = check_f3d(files["f3d"])
    all_checks = {
        **{f"stl.{name}": ok for name, ok in stl_checks.items()},
        "stl.matchesCanonical": comparison_pass,
        **{f"step.{name}": ok for name, ok in step["checks"].items()},
        **{f"f3d.{name}": ok for name, ok in f3d["checks"].items()},
    }
    return {
        "id": code,
        "status": "PASS" if all(all_checks.values()) else "FAIL",
        "thresholds": {"boundsMmPerAxis": BOUND_TOL_MM, "volumePercent": VOLUME_TOL_PERCENT},
        "stl": exported,
        "canonicalComparisons": comparisons,
        "step": step,
        "f3d": f3d,
        "checks": all_checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", type=Path, help="Optional machine-readable report path")
    args = parser.parse_args()
    results = []
    errors = []
    for code, sources in SOURCES.items():
        try:
            results.append(validate_one(code, sources))
        except Exception as exc:
            errors.append({"id": code, "status": "FAIL", "error": f"{type(exc).__name__}: {exc}"})
    payload = {
        "status": "PASS" if not errors and all(row["status"] == "PASS" for row in results) else "FAIL",
        "exportCount": len(SOURCES),
        "thresholds": {"boundsMmPerAxis": BOUND_TOL_MM, "volumePercent": VOLUME_TOL_PERCENT},
        "results": results + errors,
        "limitations": [
            "Bounds use sorted extents, allowing a rigid export rotation.",
            "The STEP file is structurally checked for one named manifold B-rep; its numerical geometry is compared through the paired STL export.",
            "Fusion F3D ZIP directory, required records, and stored-entry CRCs are checked. Zstandard method-93 payloads are not decoded or CRC-verified by this local helper.",
        ],
    }
    for row in payload["results"]:
        print(f"{row['status']:4} {row['id']}")
        if "error" in row:
            print("     " + row["error"])
            continue
        print("     STL bounds(sorted) mm: " + ", ".join(f"{x:.4f}" for x in row["stl"]["boundsMm"]) +
              f" | volume {row['stl']['volumeMm3']:.3f} mm^3 | watertight={row['stl']['watertight']}")
        for item in row["canonicalComparisons"]:
            print(f"       {item['source']}: max bounds delta {max(item['absoluteBoundsDeltaMm']):.5f} mm, "
                  f"volume delta {item['volumeDeltaPercent']:.5f}%")
        print(f"     STEP: {row['step']['representation']}; solids={len(row['step']['solidNames'])}; entities={row['step']['entityCount']}")
        print(f"     F3D: {row['f3d']['entryCount']} entries; B-rep payloads={row['f3d']['brepPayloadCount']}; "
              f"compression={row['f3d']['compressionMethods']}")
        failed = [name for name, ok in row["checks"].items() if not ok]
        if failed:
            print("     Failed checks: " + ", ".join(failed))
    print(f"Overall: {payload['status']} ({len(results)} inspected, {len(errors)} input errors).")
    if args.json_out:
        target = args.json_out if args.json_out.is_absolute() else ROOT / args.json_out
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print("JSON report: " + str(target))
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
