"""Import the private workshop print meshes into one locally saved Fusion design.

The STL files are stored in print-bed pose. Reverse each print pose before
the import to recover the design space and keep reflected fixtures oriented.
No measurements or scan data are sent to the cloud.
"""
import hashlib
import json
import math
from pathlib import Path
import struct
import traceback
from tempfile import TemporaryDirectory
import adsk

import adsk.core as core
import adsk.fusion as fusion


INITIAL_MARK = "46"
VALID_MARKS = ("Common", "43", "46")
BOUND_TOLERANCE_MM = 0.1


def matrix_inverse(matrix):
    """Invert a 4x4 affine matrix without relying on optional packages."""
    rows = [list(map(float, row)) + [1.0 if i == j else 0.0 for j in range(4)]
            for i, row in enumerate(matrix)]
    for col in range(4):
        pivot = max(range(col, 4), key=lambda row: abs(rows[row][col]))
        if abs(rows[pivot][col]) < 1e-12:
            raise ValueError("Manifest printPose is singular")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        scale = rows[col][col]
        rows[col] = [value / scale for value in rows[col]]
        for row in range(4):
            if row == col:
                continue
            factor = rows[row][col]
            rows[row] = [a - factor * b for a, b in zip(rows[row], rows[col])]
    return [row[4:] for row in rows]


def stl_geometry(path, inverse_pose, out_path):
    """Convert the bed mesh to assembly space and reorient reflected triangles.

    Keep the analytic transforms out of the occurrence API. A reflection or
    rounded print basis is not a legal rigid occurrence transform in Fusion.
    """
    data = bytearray(path.read_bytes())
    if len(data) < 84:
        raise ValueError("STL is shorter than its binary header")
    count, = struct.unpack_from("<I", data, 80)
    if count == 0 or len(data) != 84 + count * 50:
        raise ValueError("Expected a complete binary triangle table")
    a,b,c = inverse_pose[:3]
    det = (a[0]*(b[1]*c[2]-b[2]*c[1]) - a[1]*(b[0]*c[2]-b[2]*c[0])
           + a[2]*(b[0]*c[1]-b[1]*c[0]))
    if abs(abs(det)-1.) > 1e-6:
        raise ValueError("Scale is not one millimeter per unit")
    order = (0, 6, 3) if det < 0 else (0, 3, 6)
    low = [math.inf]*3
    high = [-math.inf]*3
    for i in range(84, len(data), 50):
        coords = struct.unpack_from("<9f", data, i+12)
        world = []
        for j in order:
            x,y,z = coords[j:j+3]
            v = (a[0]*x+a[1]*y+a[2]*z+a[3], b[0]*x+b[1]*y+b[2]*z+b[3],
                 c[0]*x+c[1]*y+c[2]*z+c[3])
            for k,q in enumerate(v):
                if q < low[k]: low[k] = q
                if q > high[k]: high[k] = q
            world.extend(v)
        u,v,w = [world[j+3]-world[j] for j in range(3)]
        x,y,z = [world[j+6]-world[j] for j in range(3)]
        normal = (v*z-w*y, w*x-u*z, u*y-v*x)
        length = math.hypot(*normal)
        if length <= 0:
            raise ValueError("Degenerate STL triangle")
        struct.pack_into("<12f", data, i, *(n/length for n in normal), *world)
    out_path.write_bytes(data)
    return count, [low, high]


def fusion_bounds_mm(mesh_body):
    """Return the imported body's local AABB in mm (Fusion uses cm internally)."""
    box = mesh_body.boundingBox
    return [[box.minPoint.x * 10, box.minPoint.y * 10, box.minPoint.z * 10],
            [box.maxPoint.x * 10, box.maxPoint.y * 10, box.maxPoint.z * 10]]


def max_bound_error(a, b):
    return max(abs(float(a[row][axis]) - float(b[row][axis]))
               for row in range(2) for axis in range(3))


def rounded_bounds(bounds):
    return [[round(float(value), 4) for value in row] for row in bounds]


def create_component(parent_occurrences, name, transform=None):
    occurrence = parent_occurrences.addNewComponent(
        core.Matrix3D.create() if transform is None else transform)
    occurrence.component.name = name
    return occurrence


def build_design(app, design, root_path, staging):
    workshop = root_path / "private" / "Workshop"
    manifest_path = workshop / "manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    if manifest.get("units") != "mm":
        raise ValueError("Workshop manifest must declare millimeters")

    parts = [part for part in manifest.get("parts", []) if part.get("printable")]
    if not parts:
        raise ValueError("Manifest has no active printable parts")
    unexpected_marks = sorted({str(part.get("mark")) for part in parts if part.get("mark") not in VALID_MARKS})
    if unexpected_marks:
        raise ValueError("Printable parts have unsupported mark groups: " + ", ".join(unexpected_marks))

    if hasattr(design, "designIntent"):
        design.designIntent = fusion.DesignIntentTypes.HybridDesignIntentType
    design.designType = fusion.DesignTypes.DirectDesignType
    design.fusionUnitsManager.distanceDisplayUnits = fusion.DistanceUnits.MillimeterDistanceUnits
    root_component = design.rootComponent
    mark_occurrences = {}
    region_occurrences = {}
    for mark in VALID_MARKS:
        occ = create_component(root_component.occurrences, "Mark " + mark if mark != "Common" else "Common")
        occ.isLightBulbOn = mark in ("Common", INITIAL_MARK)
        mark_occurrences[mark] = occ

    colors = {}
    for name, rgb in manifest["colors"].items():
        sheen = name in ("Gold", "Champagne", "Pewter", "Steel")
        kinds = core.AppearanceSurfaceTypes
        kind = kinds.MetallicAppearanceSurface if sheen else kinds.OpaqueAppearanceSurface
        finish = design.appearances.add("C1 " + name, kind)
        finish.color = core.Color.create(*bytes.fromhex(rgb), 255)
        finish.roughness = .24 if sheen else (.69 if name in ("Carbon", "Liner", "Matte") else .30)
        colors[name] = finish
    errors = []
    evidence = []
    for index, part in enumerate(parts, 1):
        part_id = str(part.get("id", ""))
        try:
            source_rel = Path(part["file"])
            source = (workshop / source_rel).resolve()
            source.relative_to(workshop.resolve())
            if not source.is_file():
                raise FileNotFoundError("missing STL: " + str(source_rel))
            expected_hash = part.get("sha256")
            actual_hash = hashlib.sha256(source.read_bytes()).hexdigest()
            if expected_hash and actual_hash.lower() != str(expected_hash).lower():
                raise ValueError("STL SHA-256 differs from the manifest")

            inverse_pose = matrix_inverse(part["printPose"])
            fitted_path = staging / (part_id + ".stl")
            triangles, model_bounds = stl_geometry(source, inverse_pose, fitted_path)
            manifest_bounds = part.get("bounds")
            if manifest_bounds and max_bound_error(model_bounds, manifest_bounds) > BOUND_TOLERANCE_MM:
                raise ValueError("inverse printPose bounds disagree with manifest: "
                                 + str(round(max_bound_error(model_bounds, manifest_bounds), 5)) + " mm")

            mark = part["mark"]
            region = str(part.get("region") or "Unspecified")
            key = (mark, region)
            if key not in region_occurrences:
                region_occurrences[key] = create_component(mark_occurrences[mark].component.occurrences, region)
            part_occ = create_component(region_occurrences[key].component.occurrences,
                                        part_id + " · " + str(part.get("name", "")))
            component = part_occ.component
            before = component.meshBodies.count
            imported = component.meshBodies.add(str(fitted_path), fusion.MeshUnits.MillimeterMeshUnit)
            if not imported or component.meshBodies.count != before + 1:
                raise RuntimeError("Fusion did not create exactly one mesh body")
            body = component.meshBodies.item(before)
            body.name = part_id + " · " + str(part.get("name", ""))

            body.appearance = colors[part["finish"]]
            if not body.isClosed or not body.isOriented:
                raise ValueError("Fusion reports an open or unoriented mesh")
            if body.displayMesh.triangleCount != triangles:
                raise ValueError("Mesh triangle count changed on import")
            imported_bounds = fusion_bounds_mm(body)
            import_error = max_bound_error(imported_bounds, model_bounds)
            if import_error > BOUND_TOLERANCE_MM:
                raise ValueError("Fusion import scale/bounds mismatch: " + str(round(import_error, 5)) + " mm")
            evidence.append({
                "id": part_id,
                "mark": mark,
                "region": region,
                "triangles": triangles,
                "sourceStlSha256": actual_hash,
                "component": part_occ.name,
                "finish": body.appearance.name,
                "fusionImportedModelBoundsMm": rounded_bounds(imported_bounds),
                "inversePoseModelBoundsMm": rounded_bounds(model_bounds),
                "manifestModelBoundsMm": rounded_bounds(manifest_bounds) if manifest_bounds else None,
                "fusionImportBoundsErrorMm": round(import_error, 6),
                "manifestBoundsErrorMm": round(max_bound_error(model_bounds, manifest_bounds), 6) if manifest_bounds else None,
            })
        except Exception as error:
            errors.append({"id": part_id, "error": str(error), "traceback": traceback.format_exc()})
        if len(errors) >= 3:
            break
        if index % 20 == 0 or index == 1:
            (root_path / "build" / "workbench" / "fusion-progress.json").write_text(
                json.dumps({"processed":index, "total":len(parts), "errors":errors}), encoding="utf-8")
            adsk.doEvents()

    return evidence, errors, manifest.get("revision"), len(parts), hashlib.sha256(manifest_bytes).hexdigest()


def run(context):
    app = core.Application.get()
    repo = Path(__file__).resolve().parents[3]
    report_path = repo / "build" / "workbench" / "fusion-suit.json"
    archive_path = repo / "private" / "Workshop" / "SuitAssembly.f3d"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    document = None
    report = {"success": False, "archive": str(archive_path), "items": [], "errors": []}
    try:
        document = app.documents.add(core.DocumentTypes.FusionDesignDocumentType)
        design = fusion.Design.cast(app.activeProduct)
        with TemporaryDirectory(dir=archive_path.parent) as staging:
            evidence, errors, revision, expected_count, manifest_hash = build_design(app, design, repo, Path(staging))
        report.update({"manifestRevision": revision, "expectedPrintableParts": expected_count,
                       "importedParts": len(evidence), "items": evidence, "errors": errors,
                       "manifestSha256": manifest_hash,
                       "initialVisibleGroups": ["Common", INITIAL_MARK],
                       "units": "mm", "trianglesPreserved": True})
        if errors or len(evidence) != expected_count:
            raise RuntimeError("Import incomplete; see errors in fusion-suit.json")
        app.activeViewport.fit()
        app.activeViewport.refresh()
        export_options = design.exportManager.createFusionArchiveExportOptions(str(archive_path))
        if not design.exportManager.execute(export_options) or not archive_path.is_file() or archive_path.stat().st_size < 1000:
            raise RuntimeError("Fusion did not create the local archive")
        report.update({"success": True, "archiveBytes": archive_path.stat().st_size,
                       "visibleGroups": ["Common", INITIAL_MARK],
                       "hiddenGroups": ["43" if INITIAL_MARK == "46" else "46"]})
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        if document and document.isValid:
            document.close(False)

