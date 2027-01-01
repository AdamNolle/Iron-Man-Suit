"""Create and verify 3MF support blockers around registered lace holes."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
import trimesh


REVISION = "c1-lace-support-blockers-v1"
REQUIRED_IDS = frozenset({
    "C-D23-L", "C-D23-R", "C-O01-L", "C-O01-R", "C-O13-L", "C-O13-R",
})
BLOCKER_EXTENSION_MM = 2.0
BLOCKER_RADIAL_MM = 0.30
LACE_CLEARANCE_RADIUS_MM = 1.35
SUPPORT_SAMPLE_PITCH_MM = 0.15
CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
MODEL = "3D/3dmodel.model"
CONFIG = "Metadata/Slic3r_PE_model.config"
AXES = {b"X": 0, b"Y": 1, b"Z": 2, b"E": 3}
TOKEN = re.compile(rb"([XYZE])([+\-]?(?:\d+(?:\.\d*)?|\.\d+))")
ET.register_namespace("", CORE)


def _tag(name: str) -> str:
    return "{" + CORE + "}" + name


@dataclass(frozen=True)
class Context:
    manifest: dict
    stitches: dict
    manifest_sha256: str
    stitches_sha256: str

    @property
    def support_sha256(self) -> str:
        source_sha256 = sha256(Path(__file__).read_bytes()).hexdigest()
        content = f"{REVISION}\n{source_sha256}\n{self.manifest_sha256}\n{self.stitches_sha256}\n"
        return sha256(content.encode("ascii")).hexdigest()


def load_context(manifest_path: Path, stitches_path: Path) -> Context:
    manifest_path, stitches_path = Path(manifest_path), Path(stitches_path)
    manifest_bytes, stitches_bytes = manifest_path.read_bytes(), stitches_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8-sig"))
    stitches = json.loads(stitches_bytes.decode("utf-8-sig"))
    if manifest.get("units") != "mm" or stitches.get("units") != "mm":
        raise ValueError("Support blockers require millimeter Workshop inputs")
    if manifest.get("revision") != stitches.get("revision"):
        raise ValueError("Workshop manifest and Stitches.json revisions differ")
    shape = manifest.get("shapeId")
    if not shape or shape != stitches.get("shapeId"):
        raise ValueError("Workshop manifest and Stitches.json shape IDs differ or are missing")
    if not isinstance(stitches.get("base"), dict):
        raise ValueError("Stitches.json has no primary base eyelet map")
    parts = {row.get("id"): row for row in manifest.get("parts", []) if row.get("printable")}
    for part_id in REQUIRED_IDS:
        if part_id not in parts:
            raise ValueError("Required lace-bearing part is absent from the printable manifest: " + part_id)
        rows = stitches["base"].get(part_id)
        if not rows:
            raise ValueError("Required lace-bearing part has no registered primary sites: " + part_id)
        if any(not row.get("clear") or len(row.get("ports", [])) != 2 for row in rows):
            raise ValueError("Required part has a held primary site: " + part_id)
    return Context(manifest, stitches, sha256(manifest_bytes).hexdigest(),
                   sha256(stitches_bytes).hexdigest())


def port_rows(context: Context, part_id: str) -> list[dict]:
    rows = context.stitches["base"].get(part_id, [])
    result = []
    for pair in rows:
        if not pair.get("clear"):
            raise ValueError(f"Held primary site cannot be support-blocked: {part_id}")
        for number, eye in enumerate(pair.get("ports", []), start=1):
            ends = np.asarray([eye.get("insideMm"), eye.get("outsideMm")], dtype=float)
            if ends.shape != (2, 3) or not np.isfinite(ends).all():
                raise ValueError(f"Invalid eyelet endpoints for {part_id}")
            radii = [float(eye.get(key, 0.0)) for key in
                     ("insideRimRadiusMm", "outsideRimRadiusMm")]
            if not all(np.isfinite(radii)) or min(radii) <= 0:
                raise ValueError(f"Invalid eyelet rim radius for {part_id}")
            result.append({"pair": pair.get("pair"), "port": number,
                           "ends": ends, "radius": min(radii) + BLOCKER_RADIAL_MM})
    return result


def _transform_ends(ends: np.ndarray, print_pose: np.ndarray, angle: int,
                    offset: np.ndarray, z_min: float) -> np.ndarray:
    printed = ends @ print_pose[:3, :3].T + print_pose[:3, 3]
    radians = np.radians(angle)
    c, s = np.cos(radians), np.sin(radians)
    yaw = np.array(((c, s), (-s, c)))
    placed = printed.copy()
    placed[:, :2] = placed[:, :2] @ yaw + offset[:2]
    placed[:, 2] -= z_min
    return placed


def _cylinder(ends: np.ndarray, radius: float):
    direction = ends[1] - ends[0]
    length = float(np.linalg.norm(direction))
    if not np.isfinite(length) or length < 0.1:
        raise ValueError("Degenerate eyelet axis")
    mesh = trimesh.creation.cylinder(radius=radius,
                                     height=length + 2 * BLOCKER_EXTENSION_MM,
                                     sections=20)
    mesh.apply_transform(trimesh.geometry.align_vectors([0., 0., 1.], direction))
    mesh.apply_translation(ends.mean(axis=0))
    return mesh


def placed_eyes(plate, context: Context) -> list[dict]:
    """Transform Stitches axes into the exact 3MF coordinates for a plate."""
    manifest_parts = {row["id"]: row for row in context.manifest["parts"]}
    result = []
    for object_id, item in enumerate(plate.items, start=1):
        eyes = port_rows(context, item.part.id)
        if not eyes:
            continue
        manifest_row = manifest_parts.get(item.part.id)
        if manifest_row is None or manifest_row.get("sha256") != item.part.digest:
            raise ValueError(f"Stitches input does not match current STL manifest: {item.part.id}")
        print_pose = np.asarray(manifest_row.get("printPose"), dtype=float)
        if (print_pose.shape != (4, 4) or not np.isfinite(print_pose).all() or
                not np.allclose(print_pose[3], [0., 0., 0., 1.], atol=1e-9) or
                not np.allclose(print_pose[:3, :3].T @ print_pose[:3, :3], np.eye(3), atol=1e-6)):
            raise ValueError(f"Invalid original-to-print transform for {item.part.id}")
        offset = np.array([item.x - item.pose.x_min, item.y - item.pose.y_min, 0.])
        for eye in eyes:
            result.append({"objectId": object_id, "partId": item.part.id,
                           "pair": eye["pair"], "port": eye["port"],
                           "ends": _transform_ends(eye["ends"], print_pose,
                                                   item.pose.angle, offset,
                                                   float(item.part.z_min_mm)),
                           "radius": eye["radius"]})
    return result


def _volume_root(config: ET.Element, object_id: int) -> ET.Element:
    row = next((item for item in config.findall("./object")
                if item.get("id") == str(object_id)), None)
    if row is None:
        raise ValueError(f"3MF model config is missing object {object_id}")
    return row


def add_blockers(source: Path, target: Path, plate, context: Context) -> dict:
    """Add one support-blocker volume per registered port in a saved plate."""
    source, target = Path(source), Path(target)
    manifest_parts = {row["id"]: row for row in context.manifest["parts"]}
    expected_ids = {item.part.id for item in plate.items}
    placed = placed_eyes(plate, context)
    by_object = {}
    for eye in placed:
        by_object.setdefault(eye["objectId"], []).append(eye)
    counters = {"parts": 0, "eyes": 0}
    with ZipFile(source, "r") as old, ZipFile(target, "w", ZIP_DEFLATED) as new:
        model = ET.parse(BytesIO(old.read(MODEL)))
        config = ET.fromstring(old.read(CONFIG))
        for object_id, item in enumerate(plate.items, start=1):
            eyes = by_object.get(object_id, [])
            if not eyes:
                continue
            obj = model.getroot().find(
                f"./{_tag('resources')}/{_tag('object')}[@id='{object_id}']")
            if obj is None:
                raise ValueError(f"3MF model is missing planned object {object_id}")
            volume_mesh = obj.find(_tag("mesh"))
            if volume_mesh is None:
                raise ValueError(f"3MF object {object_id} has no mesh")
            vertices, triangles = volume_mesh.find(_tag("vertices")), volume_mesh.find(_tag("triangles"))
            if vertices is None or triangles is None:
                raise ValueError(f"3MF object {object_id} has incomplete geometry")
            config_object = _volume_root(config, object_id)
            for eye in eyes:
                blocker = _cylinder(eye["ends"], eye["radius"])
                vertex_offset, triangle_start = len(vertices), len(triangles)
                for point in blocker.vertices:
                    ET.SubElement(vertices, _tag("vertex"),
                                  {axis: f"{float(value):.6f}" for axis, value in zip("xyz", point, strict=True)})
                for face in blocker.faces:
                    ET.SubElement(triangles, _tag("triangle"),
                                  {f"v{index}": str(int(value) + vertex_offset)
                                   for index, value in enumerate(face, start=1)})
                volume = ET.SubElement(config_object, "volume", firstid=str(triangle_start),
                                       lastid=str(len(triangles) - 1))
                ET.SubElement(volume, "metadata", type="volume", key="name",
                              value=f"Lace eye {eye['pair']}.{eye['port']} keep clear")
                ET.SubElement(volume, "metadata", type="volume", key="volume_type",
                              value="SupportBlocker")
                counters["eyes"] += 1
            counters["parts"] += 1
        if expected_ids - set(manifest_parts):
            raise ValueError("Plate has a part absent from the support manifest")
        for entry in old.infolist():
            if entry.filename == MODEL:
                data = ET.tostring(model.getroot(), encoding="utf-8", xml_declaration=True)
            elif entry.filename == CONFIG:
                data = ET.tostring(config, encoding="utf-8", xml_declaration=True)
            else:
                data = old.read(entry.filename)
            new.writestr(entry, data)
    with ZipFile(target) as check:
        bad = check.testzip()
        if bad is not None:
            raise ValueError(f"Blocker 3MF archive failed integrity check at {bad}")
        checked_model = ET.fromstring(check.read(MODEL))
        checked_config = ET.fromstring(check.read(CONFIG))
    support_volumes = [volume for volume in checked_config.findall("./object/volume")
                       if any(meta.get("key") == "volume_type" and
                              meta.get("value") == "SupportBlocker"
                              for meta in volume.findall("./metadata"))]
    if len(support_volumes) != counters["eyes"]:
        raise ValueError("Saved 3MF blocker volume count does not match requested eyelets")
    if len(checked_model.findall(f"./{_tag('resources')}/{_tag('object')}")) != len(plate.items):
        raise ValueError("Blocker insertion changed the plate object count")
    return {"revision": REVISION, "inputSha256": context.support_sha256,
            "blockedPartCount": counters["parts"], "eyeletCount": counters["eyes"],
            "blockerRadialAllowanceMm": BLOCKER_RADIAL_MM,
            "blockerEndExtensionMm": BLOCKER_EXTENSION_MM}


def support_segments(path: Path) -> np.ndarray:
    """Read deposited support centerlines from stock PrusaSlicer absolute XYZ G-code."""
    point = np.zeros(4, dtype=float)
    kind = b"Custom"
    absolute_xyz, absolute_e = True, False
    found = []
    with Path(path).open("rb") as stream:
        for line in stream:
            if line.startswith(b";TYPE:"):
                kind = line[6:].strip()
                continue
            if line.startswith(b"G90"):
                absolute_xyz = True
                continue
            if line.startswith(b"G91"):
                absolute_xyz = False
                continue
            if line.startswith(b"M82"):
                absolute_e = True
                continue
            if line.startswith(b"M83"):
                absolute_e = False
                continue
            if not line.startswith((b"G0 ", b"G1 ")):
                continue
            old = point.copy()
            for axis, raw in TOKEN.findall(line.split(b";", 1)[0]):
                index, value = AXES[axis], float(raw)
                absolute = absolute_e if index == 3 else absolute_xyz
                point[index] = value if absolute else point[index] + value
            if (kind.startswith(b"Support material") and point[3] > old[3] + 1e-8 and
                    np.linalg.norm(point[:2] - old[:2]) > 1e-8):
                found.append([[old[0], old[1], old[2] - .1],
                              [point[0], point[1], point[2] - .1]])
    return np.asarray(found, dtype=float).reshape((-1, 2, 3))


def _segment_probe_count(paths: np.ndarray, first: np.ndarray, second: np.ndarray,
                         radius: float) -> int:
    if not len(paths):
        return 0
    eye_low, eye_high = np.minimum(first, second) - radius, np.maximum(first, second) + radius
    path_low, path_high = paths.min(axis=1), paths.max(axis=1)
    possible = np.all(path_low <= eye_high, axis=1) & np.all(path_high >= eye_low, axis=1)
    selected = paths[possible]
    if not len(selected):
        return 0
    start, delta = selected[:, 0], selected[:, 1] - selected[:, 0]
    count = np.ceil(np.linalg.norm(delta, axis=1) / SUPPORT_SAMPLE_PITCH_MM).astype(int).clip(1) + 1
    indices = np.repeat(np.arange(len(count)), count)
    step = np.arange(len(indices)) - np.repeat(np.cumsum(count) - count, count)
    samples = start[indices] + delta[indices] * (step / (count[indices] - 1))[:, None]
    axis = second - first
    station = ((samples - first) @ axis) / float(axis @ axis)
    nearest = first + station.clip(0., 1.)[:, None] * axis
    hit = (station >= 0.) & (station <= 1.) & (np.linalg.norm(samples - nearest, axis=1) <= radius)
    return int(np.unique(indices[hit]).size)


def verify_support_clearance(path: Path, eyes: list[dict], *,
                             radius: float = LACE_CLEARANCE_RADIUS_MM) -> dict:
    paths = support_segments(path)
    crossing = [_segment_probe_count(paths, eye["ends"][0], eye["ends"][1], radius)
                for eye in eyes]
    hits = sum(value > 0 for value in crossing)
    return {"eyeletCount": len(eyes), "supportSegments": len(paths),
            "laceClearanceProbeRadiusMm": float(radius),
            "eyeletsWithSupportCrossings": hits,
            "segmentsCrossingEachEyelet": crossing, "passed": hits == 0}
