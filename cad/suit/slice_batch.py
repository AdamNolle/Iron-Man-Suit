"""Resume-safe, local PrusaSlicer estimates for all private suit STL files."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any

import trimesh

try:
    from printing import check_preoriented, orient_for_print
except ImportError:  # package import
    from .printing import check_preoriented, orient_for_print

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DEFAULT = ROOT / "private" / "Workshop" / "Print"
OUTPUT_DEFAULT = ROOT / "private" / "Workshop" / "slicing.json"
SCRATCH = ROOT / "build" / "printing"
PRINTER_PROFILE = "Original Prusa i3 MK3S & MK3S+"
PRINT_PROFILE = "0.20mm QUALITY @MK3"
MATERIAL_PROFILE = "Generic PETG"
SUPPORT_STYLE = "snug"
SLICER_EXE = Path(r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe")
ORIENTATION_REV = "mk3s-margin7-face-v2"
PREORIENTED_REV = "mk3s-finish-paths-v2"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def discover_slicer(explicit: str | None = None) -> Path:
    choices = [explicit] if explicit else []
    choices.extend([str(SLICER_EXE), shutil.which("prusa-slicer-console"), shutil.which("prusa-slicer")])
    for choice in choices:
        if choice and Path(choice).is_file():
            return Path(choice).resolve()
    raise FileNotFoundError("PrusaSlicer console executable not found; pass --slicer PATH.")


def slicer_version(executable: Path) -> str:
    # PrusaSlicer 2.9.8 console prints its version at the top of --help; the
    # GUI executable's --version may open a window instead of returning text.
    result = subprocess.run([str(executable), "--help"], text=True, capture_output=True,
                            timeout=30, check=False)
    line = next((line.strip() for line in (result.stdout + "\n" + result.stderr).splitlines()
                 if "PrusaSlicer-" in line), "")
    if result.returncode or not line:
        raise RuntimeError(f"Could not identify PrusaSlicer at {executable}: {result.stderr.strip()}")
    return line


def profile_fingerprint(executable: Path, version: str, margin: float,
                        supports: bool, support_style: str, brim: float,
                        preoriented: bool = False, support_blocker_hash: str = "") -> str:
    profile_files = [
        Path(os.environ.get("APPDATA", "")) / "PrusaSlicer" / "cache" / "PrusaResearch.ini",
        executable.parent / "resources" / "profiles" / "PrusaResearch.ini",
    ]
    sources = []
    for path in profile_files:
        if path.is_file():
            sources.append({"path": str(path), "sha256": sha256_file(path)})
    data = {
        "slicer": version, "printer": PRINTER_PROFILE, "print": PRINT_PROFILE,
        "material": MATERIAL_PROFILE, "supports": supports,
        "support_style": support_style, "brim_mm": brim,
        "orientation": PREORIENTED_REV if preoriented else ORIENTATION_REV,
        "support_blocker_revision": "c1-lace-support-blockers-v1" if support_blocker_hash else "disabled",
        "support_blocker_input_sha256": support_blocker_hash,
        "preoriented": preoriented, "margin_mm_each_side": margin,
        "profile_sources": sources,
    }
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _seconds(value: str) -> int | None:
    fields = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    matches = re.findall(r"(\d+)\s*([dhms])", value.lower())
    if not matches:
        return None
    return sum(int(number) * fields[unit] for number, unit in matches)


def parse_gcode(path: Path, slicer_log: str = "") -> dict[str, Any]:
    # PrusaSlicer writes the time and filament totals in its end-of-file
    # metadata. Read bounded windows so even very large toolpaths stay cheap.
    with path.open("rb") as stream:
        head = stream.read(1024 * 1024).decode("utf-8", errors="replace")
        size = stream.seek(0, os.SEEK_END)
        stream.seek(max(0, size - 1024 * 1024))
        tail = stream.read().decode("utf-8", errors="replace")
    header = head + "\n" + tail
    time_rows = re.findall(r"^;\s*estimated printing time(?:\s*\(([^)]*)\))?\s*=\s*(.+?)\s*$",
                           header, flags=re.I | re.M)
    gram_values = re.findall(r"^;\s*(?:total\s+)?filament used\s*\[g\]\s*=\s*([\d.]+)",
                             header, flags=re.I | re.M)
    mm_values = re.findall(r"^;\s*filament used\s*\[mm\]\s*=\s*([\d.]+)",
                           header, flags=re.I | re.M)
    warnings = []
    candidates = (line for line in (header + "\n" + slicer_log).splitlines())
    for line in candidates:
        if re.search(r"\bwarning\b", line, flags=re.I):
            clean = line.strip().lstrip("; ")
            if clean and clean not in warnings:
                warnings.append(clean[:600])
    # Scan the body too: warnings emitted by a modifier can occur after the header.
    support_filament_mm = 0.0
    in_support = False
    # PrusaSlicer also emits E.037 on short moves. Skip stationary reprimes.
    extrusion_re = re.compile(rb"(?:^|\s)E([+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)")
    with path.open("rb") as stream:
        for raw_line in stream:
            upper_line = raw_line.upper()
            if upper_line.startswith(b";TYPE:"):
                in_support = b"SUPPORT MATERIAL" in upper_line
            elif in_support and (upper_line.startswith(b"G1 ") or upper_line.startswith(b"G0 ")):
                match = extrusion_re.search(raw_line) if b" X" in raw_line or b" Y" in raw_line else None
                if match:
                    support_filament_mm += max(0.0, float(match.group(1)))
            if b"warning" in raw_line.lower():
                clean = raw_line.decode("utf-8", errors="replace").strip().lstrip("; ")
                if clean and clean not in warnings:
                    warnings.append(clean[:600])
                if len(warnings) >= 100:
                    break
    normal_time = next((value for mode, value in time_rows if (mode or "").lower() == "normal mode"), None)
    time_value = normal_time or (time_rows[0][1] if time_rows else None)
    duration = _seconds(time_value) if time_value else None
    grams = float(gram_values[-1]) if gram_values else None
    total_mm = float(mm_values[-1]) if mm_values else None
    return {"estimated_time": time_value.strip() if time_value else None,
            "estimated_seconds": duration, "filament_g": grams,
            "filament_mm": total_mm,
            "support_filament_mm": round(support_filament_mm, 2),
            "support_filament_g_estimate": round(grams * support_filament_mm / total_mm, 3)
            if grams is not None and total_mm else None,
            "warnings": warnings}


def _load_mesh(path: Path) -> trimesh.Trimesh:
    loaded = trimesh.load(path, force="scene", process=False)
    if isinstance(loaded, trimesh.Scene):
        pieces = [geometry for geometry in loaded.geometry.values()
                  if isinstance(geometry, trimesh.Trimesh) and len(geometry.faces)]
        if not pieces:
            raise ValueError("STL contains no triangle mesh.")
        mesh = trimesh.util.concatenate(pieces)
    elif isinstance(loaded, trimesh.Trimesh):
        mesh = loaded
    else:
        raise ValueError("STL did not load as a triangle mesh.")
    if not len(mesh.vertices) or not len(mesh.faces):
        raise ValueError("STL is empty.")
    return mesh


def _slice_one(path: Path, relative: str, digest: str, executable: Path, version: str,
               profile_hash: str, margin: float, supports: bool, support_style: str, brim: float,
               threads: int, preoriented: bool = False,
               keep_orientation: bool = False, support_context=None,
               project_profile: bytes | None = None) -> dict[str, Any]:
    item: dict[str, Any] = {"id": path.stem, "path": relative, "stl_sha256": digest,
                            "profile_fingerprint": profile_hash, "status": "failed"}
    try:
        mesh = _load_mesh(path)
        oriented, orientation = (check_preoriented(mesh, margin=margin) if preoriented
                                 else orient_for_print(mesh, margin=margin))
        item["orientation"] = orientation
        with tempfile.TemporaryDirectory(prefix="slice-", dir=SCRATCH) as temp:
            temp_dir = Path(temp)
            oriented_path = temp_dir / "oriented.stl"
            gcode_path = temp_dir / "estimate.gcode"
            oriented.export(oriented_path, file_type="stl")
            slice_input = oriented_path
            eye_records = []
            blocker_record = None
            if support_context and supports:
                if not preoriented:
                    raise ValueError("Registered eye blockers require the production --preoriented STL path")
                try:
                    from . import plates as plate_tools
                    from . import support_blockers as blocker_tools
                except ImportError:
                    import plates as plate_tools
                    import support_blockers as blocker_tools
                manifest_row = next((row for row in support_context.manifest["parts"]
                                     if row.get("id") == path.stem), None)
                if manifest_row is None or manifest_row.get("sha256") != digest:
                    raise ValueError("Per-part slice source does not match the support manifest: " + path.stem)
                eyes = blocker_tools.port_rows(support_context, path.stem)
                if eyes:
                    part = plate_tools.read_part(path.stem, manifest_row["mark"], manifest_row["region"],
                                                 path, expected=digest, filament=manifest_row["filament"])
                    pose = next((row for row in part.poses if row.angle == 0), None)
                    if pose is None:
                        raise ValueError("Eye-blocked part has no zero-yaw preoriented pose: " + path.stem)
                    placement = plate_tools.Position(part, pose, 125. - pose.width / 2.,
                                                     105. - pose.depth / 2.)
                    fixture = plate_tools.Plate(path.stem + "-eye-estimate", part.mark, part.region, 1,
                                                True, part.filament, items=[placement])
                    fixture.validate()
                    source_project = temp_dir / "stock.3mf"
                    slice_input = temp_dir / "eye-blocked.3mf"
                    plate_tools.make_project(source_project, fixture, project_profile)
                    blocker_record = blocker_tools.add_blockers(source_project, slice_input,
                                                                 fixture, support_context)
                    eye_records = blocker_tools.placed_eyes(fixture, support_context)
                else:
                    blocker_record = {"revision": "c1-lace-support-blockers-v1",
                                      "inputSha256": support_context.support_sha256,
                                      "blockedPartCount": 0, "eyeletCount": 0,
                                      "blockerRadialAllowanceMm": .30,
                                      "blockerEndExtensionMm": 2.0}
            command = [str(executable), "--printer-profile", PRINTER_PROFILE,
                       "--print-profile", PRINT_PROFILE, "--material-profile", MATERIAL_PROFILE,
                       f"--support-material={1 if supports else 0}", f"--brim-width={brim:g}",
                       f"--support-material-style={support_style}",
                       "--threads", str(threads), "--export-gcode", "--output", str(gcode_path),
                       str(slice_input)]
            completed = subprocess.run(command, text=True, capture_output=True, timeout=900,
                                       check=False, cwd=ROOT)
            log = (completed.stdout + "\n" + completed.stderr).strip()
            if completed.returncode != 0 or not gcode_path.is_file():
                item["error"] = f"PrusaSlicer exited {completed.returncode}. No output from this attempt was accepted."
                item["slicer_log"] = log[-12000:]
            else:
                metrics = parse_gcode(gcode_path, log)
                if eye_records:
                    clearance = blocker_tools.verify_support_clearance(gcode_path, eye_records)
                    blocker_record.update(clearance)
                    item["support_blockers"] = blocker_record
                    if not clearance["passed"]:
                        raise ValueError("Support extrusion crosses registered lace probes: " + path.stem)
                if blocker_record is not None:
                    item["support_blockers"] = blocker_record
                if preoriented:
                    from toolpath import analyze
                    metrics["paths"]=analyze(gcode_path,digest)
                item["slice"] = metrics
                item["status"] = ("manual_review_required" if not supports else
                                  "estimated" if orientation["bed_fit"] else "out_of_bed")
                if keep_orientation:
                    scratch_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", path.parent.name + "_" + path.stem)
                    scratch_mesh = SCRATCH / "oriented" / (scratch_name + ".stl")
                    scratch_mesh.parent.mkdir(parents=True, exist_ok=True)
                    oriented.export(scratch_mesh, file_type="stl")
                    item["scratch_oriented_stl"] = str(scratch_mesh.relative_to(ROOT))
                if not metrics["estimated_time"] or metrics["filament_g"] is None:
                    item.setdefault("warnings", []).append("Slicer completed but one or more metrics were absent from G-code header.")
            item["slicer_version"] = version
            item["slicer_log_tail"] = log[-4000:] if item["status"] == "failed" else ""
    except subprocess.TimeoutExpired as exc:
        item["error"] = f"PrusaSlicer timed out after {exc.timeout} seconds."
    except Exception as exc:
        item["error"] = f"{type(exc).__name__}: {exc}"
    if item["status"] == "failed":
        log_dir = SCRATCH / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", path.parent.name + "_" + path.stem)
        (log_dir / f"{safe}.log").write_text(
            item.get("slicer_log_tail", "") + "\n" + item.get("error", "Unknown failure") + "\n",
            encoding="utf-8")
    return item


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temp, path)


def run_batch(source: Path = SOURCE_DEFAULT, output: Path = OUTPUT_DEFAULT, *,
              slicer: str | None = None, jobs: int = 1, threads: int = 2,
              margin: float = 7, supports: bool = True, support_style: str = SUPPORT_STYLE,
              brim: float = 3, preoriented: bool = False,
              limit: int | None = None, force: bool = False,
              keep_orientation: bool = False, dry_run: bool = False,
              manifest: Path | None = None, stitches: Path | None = None,
              eye_blockers: bool = True) -> dict[str, Any]:
    source, output = source.resolve(), output.resolve()
    if not source.is_dir():
        raise FileNotFoundError(f"STL folder not found: {source}")
    if not 1 <= jobs <= 2 or not 1 <= threads <= 4 or jobs * threads > 4:
        raise ValueError("Use 1–2 jobs and 1–4 slicer threads per job (at most 4 total).")
    if margin < 0 or brim < 0:
        raise ValueError("margin and brim must be nonnegative millimeters.")
    if support_style not in {"grid", "snug", "organic"}:
        raise ValueError("support_style must be grid, snug, or organic.")
    manifest = Path(manifest) if manifest is not None else source.parent / "manifest.json"
    stitches = Path(stitches) if stitches is not None else source.parent / "Stitches.json"
    support_context = None
    if supports and eye_blockers:
        try:
            from .support_blockers import load_context
        except ImportError:
            from support_blockers import load_context
        support_context = load_context(manifest, stitches)
    paths = [path for group in ("Common", "43", "46")
             for path in sorted((source / group).glob("*.stl")) if path.is_file()]
    if limit is not None:
        paths = paths[: max(0, limit)]
    old: dict[str, dict[str, Any]] = {}
    try:
        prior = json.loads(output.read_text(encoding="utf-8-sig"))
        old = {row.get("path"): row for row in prior.get("parts", [])}
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    if not dry_run and paths:
        executable = discover_slicer(slicer)
        version = slicer_version(executable)
        project_profile = None
        if support_context:
            try:
                from .plates import slicer_profile
            except ImportError:
                from plates import slicer_profile
            project_profile = slicer_profile(executable)
    else:
        executable, version = Path(slicer or ""), "dry-run" if dry_run else "not-run"
        project_profile = None
    profile_hash = profile_fingerprint(executable, version, margin, supports,
                                       support_style, brim, preoriented,
                                       support_context.support_sha256 if support_context else "")
    pending, results = [], []
    for path in paths:
        relative = path.relative_to(source).as_posix()
        digest = sha256_file(path)
        cached = old.get(relative)
        if (not force and cached and cached.get("stl_sha256") == digest and
                cached.get("profile_fingerprint") == profile_hash and
                cached.get("status") in {"estimated", "out_of_bed", "manual_review_required"}):
            results.append(cached | {"cached": True})
        else:
            pending.append((path, relative, digest))
    if dry_run:
        for path, relative, digest in pending:
            mesh = _load_mesh(path)
            oriented, info = (check_preoriented(mesh, margin=margin) if preoriented
                              else orient_for_print(mesh, margin=margin))
            results.append({"id": path.stem, "path": relative, "stl_sha256": digest,
                            "profile_fingerprint": profile_hash, "orientation": info,
                            "status": "dry_run_fit" if info["bed_fit"] else "dry_run_out_of_bed"})
    elif pending:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        def work(entry, count=threads):
            return _slice_one(*entry, executable, version, profile_hash, margin, supports,
                              support_style, brim, count, preoriented, keep_orientation,
                              support_context, project_profile)
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = {pool.submit(work, entry): entry[1] for entry in pending}
            for future in as_completed(futures):
                results.append(future.result())
        completed = {row["path"] for row in results}
        done = sorted(results, key=lambda row: row["path"])
        if support_context and (sha256_file(manifest) != support_context.manifest_sha256 or
                                sha256_file(stitches) != support_context.stitches_sha256):
            raise RuntimeError("The manifest or Stitches.json changed during per-part slicing; discard this run.")
        _atomic_json(output, _report(done, source, executable, version, profile_hash,
                                     margin, supports, brim, threads, jobs,
                                     support_style, preoriented,
                                     support_context.support_sha256 if support_context else ""))
        for row in results:
            print(f"[{len(completed)}/{len(paths)}] {row['path']}: {row['status']}", flush=True)
        # PrusaSlicer 2.9.8 can terminate abnormally on Windows after writing a file.
        # Never accept that file. Start one fresh, serial run in a new directory.
        if jobs > 1 or threads > 1:
            index = {entry[1]: entry for entry in pending}
            for pos, row in enumerate(results):
                if row["status"] == "failed" and row.get("error", "").startswith("PrusaSlicer exited"):
                    second = work(index[row["path"]], 1)
                    results[pos] = dict(second, serialRetry=True)
                    print(f"Serial retry {row['path']}: {second['status']}", flush=True)
    results.sort(key=lambda row: row["path"])
    report = _report(results, source, executable, version, profile_hash,
                         margin, supports, brim, threads, jobs, support_style, preoriented,
                         support_context.support_sha256 if support_context else "")
    _atomic_json(output, report)
    return report


def _report(parts: list[dict[str, Any]], source: Path, executable: Path, version: str,
            profile_hash: str, margin: float, supports: bool, brim: float,
            threads: int, jobs: int, support_style: str = SUPPORT_STYLE,
            preoriented: bool = False, support_blocker_hash: str = "") -> dict[str, Any]:
    summary = {
        "parts": len(parts), "estimated": sum(row.get("status") == "estimated" for row in parts),
        "out_of_bed": sum(row.get("status") == "out_of_bed" for row in parts),
        "manual_review_required": sum(row.get("status") == "manual_review_required" for row in parts),
        "failed": sum(row.get("status") == "failed" for row in parts),
        "dry_run": sum(str(row.get("status", "")).startswith("dry_run") for row in parts),
        "cached": sum(bool(row.get("cached")) for row in parts),
        "bed_fit_failures": sum("orientation" in row and not row["orientation"].get("bed_fit", False)
                                 for row in parts),
        "total_filament_g": round(sum(row.get("slice", {}).get("filament_g") or 0 for row in parts), 3),
        "support_filament_g_estimate": round(sum(
            row.get("slice", {}).get("support_filament_g_estimate") or 0 for row in parts), 3),
        "total_estimated_seconds": sum(row.get("slice", {}).get("estimated_seconds") or 0 for row in parts),
        "support_blocked_parts": sum(bool(row.get("support_blockers", {}).get("eyeletCount"))
                                      for row in parts),
        "support_blocker_eyelets": sum(row.get("support_blockers", {}).get("eyeletCount", 0)
                                        for row in parts),
        "support_clearance_failures": sum(row.get("support_blockers", {}).get("passed") is False
                                           for row in parts),
    }
    return {"schema": "mark46-slicing-estimates-v1",
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "source_directory": str(source), "slicer": str(executable), "slicer_version": version,
            "profiles": {"printer": PRINTER_PROFILE, "print": PRINT_PROFILE,
                         "material": MATERIAL_PROFILE, "supports": supports,
                     "support_style": support_style, "brim_mm": brim,
                     "eye_blockers": bool(supports and support_blocker_hash),
                     "support_blocker_revision": "c1-lace-support-blockers-v1" if support_blocker_hash else "disabled",
                     "support_blocker_input_sha256": support_blocker_hash},
            "profile_fingerprint": profile_hash,
            "orientation": {"margin_mm_each_side_xy": margin, "max_z_mm": 203,
                            "usable_xy_mm": [250 - 2*margin, 210 - 2*margin],
                            "revision": PREORIENTED_REV if preoriented else ORIENTATION_REV,
                            "preoriented_input": preoriented},
            "resources": {"jobs": jobs, "threads_per_job": threads},
            "summary": summary, "parts": parts}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE_DEFAULT)
    parser.add_argument("--output", type=Path, default=OUTPUT_DEFAULT)
    parser.add_argument("--slicer", help="PrusaSlicer console executable path")
    parser.add_argument("--jobs", type=int, default=1, help="parallel parts (1–2; default 1)")
    parser.add_argument("--threads", type=int, default=2, help="slicer threads per part (1–4; max 4 total)")
    parser.add_argument("--margin", type=float, default=7, help="edge margin on each X/Y side in mm")
    parser.add_argument("--brim", type=float, default=3, help="slicer brim width in mm")
    parser.add_argument("--no-supports", action="store_true")
    parser.add_argument("--support-style", choices=("grid", "snug", "organic"), default=SUPPORT_STYLE)
    parser.add_argument("--preoriented", action="store_true",
                        help="preserve STL rotation and check only its axis-aligned bed extents")
    parser.add_argument("--limit", type=int, help="process only first N STL files")
    parser.add_argument("--force", action="store_true", help="ignore successful cache entries")
    parser.add_argument("--keep-oriented", action="store_true", help="retain oriented scratch STLs under build/printing")
    parser.add_argument("--dry-run", action="store_true", help="orient and report only; do not run slicer")
    parser.add_argument("--manifest", type=Path, help="matching Workshop manifest (defaults beside Print/)")
    parser.add_argument("--stitches", type=Path, help="matching Stitches.json (defaults beside Print/)")
    parser.add_argument("--no-eye-blockers", action="store_true",
                        help="explicit comparison run without registered lace-hole support blockers")
    args = parser.parse_args(argv)
    try:
        report = run_batch(args.source, args.output, slicer=args.slicer, jobs=args.jobs,
                           threads=args.threads, margin=args.margin, supports=not args.no_supports,
                           support_style=args.support_style, brim=args.brim, limit=args.limit, force=args.force,
                           preoriented=args.preoriented, keep_orientation=args.keep_oriented,
            dry_run=args.dry_run, manifest=args.manifest, stitches=args.stitches,
            eye_blockers=not args.no_eye_blockers)
    except Exception as exc:
        print(f"slicing failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report["summary"], indent=2))
    print(f"Report: {args.output}")
    if report["summary"]["failed"]:
        return 1
    return 3 if report["summary"]["manual_review_required"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
