"""Continuous rear legging with a raised chevron knit at the knee."""
from __future__ import annotations

import numpy as np
import trimesh

from fitting import SIDES
from geometry import skin

STOCK_GROUP = "compression-leggings"
PART_CODE = "KN01"
KNEE_FOLD_TAKEUP_MM = 19.0
KNEE_FOLD_STRETCH_LIMIT = 0.08


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def build_continuous_knit(reg, *, body_clearance_mm=1.2, wall_mm=0.8):
    """Replace KF01–KF05 and YK01 with one posterior knee panel per leg.

    The panel bridges the lower hamstring shield and upper calf return. Its
    circumferential pleats and chevron relief are integrated into one shell,
    not separate overlapping soft plates. Geometry follows the body at rest.
    """
    fit = reg.fit
    body = fit.body() if hasattr(fit, "scan") else fit.mesh()
    results = []
    z0, z1 = -78.0, 88.0
    z_grid = np.linspace(z0, z1, 97)

    for sign, side in SIDES.items():
        knee = fit.mm["knee_height_" + side]
        sections = [fit.section(knee + float(z), "leg", sign) for z in z_grid]
        cx = np.asarray([s["cx"] for s in sections])
        rx = np.asarray([s["width"] * .5 for s in sections])
        body_far_y = float(body.bounds[1, 1] + 160.0)

        def patch(u, v, t):
            z = np.clip(np.asarray(v, dtype=float), z0, z1)
            angle = np.deg2rad(np.asarray(u, dtype=float))
            center_x = np.interp(z, z_grid, cx)
            radius_x = np.interp(z, z_grid, rx)
            x = sign * (center_x + radius_x * np.sin(angle))
            origins = np.column_stack((x, np.full(len(x), body_far_y), knee + z))
            directions = np.tile((0.0, -1.0, 0.0), (len(x), 1))
            points, ray_ids, faces = body.ray.intersects_location(
                origins, directions, multiple_hits=False)
            surface = np.empty_like(origins)
            face_ids = np.empty(len(x), dtype=int)
            surface[ray_ids] = points
            face_ids[ray_ids] = faces
            missing = np.setdiff1d(np.arange(len(x)), ray_ids, assume_unique=False)
            if len(missing):
                nearest, _, nearest_faces = trimesh.proximity.closest_point(body, origins[missing])
                surface[missing] = nearest
                face_ids[missing] = nearest_faces
            # Restore the shell's local cross-section center only as a stable
            # lateral datum; the ray hit supplies the real posterior surface.
            triangles = body.faces[face_ids]
            bary = trimesh.triangles.points_to_barycentric(body.triangles[face_ids], surface)
            normals = (body.vertex_normals[triangles] * bary[:, :, None]).sum(axis=1)
            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)

            abs_u = np.abs(np.asarray(u, dtype=float))
            knee_gate = _smooth((z + 78.0) / 18.0) * (1.0 - _smooth((z - 38.0) / 22.0))
            edge_gate = np.clip(np.cos(np.deg2rad(abs_u) * .90), 0.0, 1.0) ** 2
            phase = (z + .24 * abs_u + 63.0) / 17.0
            pleat = .88 * (.5 + .5 * np.cos(2.0 * np.pi * phase)) * knee_gate * edge_gate
            chevron_phase = (z - .52 * abs_u + 8.0) / 29.0
            chevron = .30 * np.maximum(0.0, np.cos(2.0 * np.pi * chevron_phase)) * edge_gate
            relief = pleat + chevron
            return surface + normals * (np.asarray(t, dtype=float).reshape(-1, 1) + relief.reshape(-1, 1))

        # Tapered ends keep the knit edge under the neighboring shell returns.
        outline = [
            (-43, -78), (-28, -78), (-12, -76), (12, -76), (28, -78), (43, -78),
            (51, -66), (54, -42), (54, 2), (52, 40), (51, 68), (49, 78),
            (44, 86), (34, 88), (21, 88), (8, 83), (0, 80),
            (-8, 83), (-21, 88), (-34, 88), (-44, 86), (-49, 78),
            (-51, 68), (-52, 40), (-54, 2), (-54, -42), (-51, -66),
        ]
        mesh = skin(patch, outline, offset=body_clearance_mm, wall=wall_mm,
                    radius=4.0, area=3.0)
        mesh.metadata.update({
            "stockGroup": STOCK_GROUP,
            "textile": "posterior knee crease knit with integrated accordion pleats and chevrons",
            "flexible": True,
            "linkedSegment": "posterior knee crease and upper calf",
            "openEnds": "tapered below hamstring shield and at calf return",
            "singleContinuousPanel": True,
            "bodyClearanceMm": float(body_clearance_mm),
            "wallMm": float(wall_mm),
            "dynamicFoldTakeupMm": KNEE_FOLD_TAKEUP_MM,
            "tensileStrainLimit": KNEE_FOLD_STRETCH_LIMIT,
        })
        # Geometry is already in wearer coordinates; identity avoids a second
        # mirror while retaining the side tag for motion filters.
        reg.group("Thighs", sign=sign, matrix=np.eye(4), move="textile", mount="textile")
        results.append(reg.add(PART_CODE, "Continuous posterior knit", "Garnet", mesh,
                               mount="textile", printable=False))
    return results


def accordion_knee_fold(mesh, body, degrees, knee_z, *, center_x=0.0,
                        fold_takeup_mm=KNEE_FOLD_TAKEUP_MM,
                        stretch_limit=KNEE_FOLD_STRETCH_LIMIT):
    """Add a bounded posterior accordion reserve for a flexing knee.

    The fold field is distributed over the 175 mm crease span. Its maximum
    outward relief is limited to 8 percent of that span, instead of stretching
    the entire garment. This is a geometric allowance for a folded textile
    mock-up; the physical knit and seam card must establish actual strain.
    """
    result = mesh.copy()
    points = np.asarray(result.vertices, dtype=float)
    span = 242.0
    takeup = min(float(fold_takeup_mm), span * float(stretch_limit))
    flex = np.sin(np.clip(float(degrees) / 100.0, 0.0, 1.0) * np.pi * 0.5)
    proximal_gate = np.exp(-((points[:, 2] - (knee_z - 18.0)) / 62.0) ** 2)
    # Four broad alternating folds cross the soft crease. At full flex the
    # field ranges from a 55% base lift to the 8% span limit at each crest.
    phase = (points[:, 2] - (knee_z - 72.0)) / 43.75
    wave = 0.5 + 0.5 * np.cos(2.0 * np.pi * phase)
    lift = flex * proximal_gate * takeup * (0.55 + 0.45 * wave)
    nearest, _, face_ids = trimesh.proximity.closest_point(body, points)
    normals = body.face_normals[face_ids]
    result.vertices = points + normals * lift[:, None]
    result.fix_normals()
    result.metadata.update({
        "accordionFlexDegrees": float(degrees),
        "accordionTakeupLimitMm": float(takeup),
        "accordionNominalStrainLimit": float(stretch_limit),
    })
    return result


def bend_continuous_panel(mesh, fit, body, side, degrees, *,
                          hip_degrees=0.0, hip_center=None):
    """Apply bounded knee fold to one registered panel for motion workflows."""
    sign = 1 if side == "left" else -1
    knee_z = float(fit.mm[f"knee_height_{side}"])
    section = fit.section(knee_z, "leg", sign)
    center = np.asarray([section["cx"] * sign, section["cy"], knee_z], dtype=float)
    result = mesh.copy()
    points = np.asarray(result.vertices, dtype=float)
    transition = 64.0
    proximal = knee_z - 12.0
    u = np.clip((proximal - points[:, 2]) / transition, 0.0, 1.0)
    weight = u * u * (3.0 - 2.0 * u)
    angle = np.radians(float(degrees)) * weight
    sine, cosine = np.sin(angle), np.cos(angle)
    x0 = points[:, 0] - center[0]
    y0 = points[:, 1] - center[1]
    z0 = points[:, 2] - center[2]
    result.vertices = np.column_stack((center[0] + x0,
                                       center[1] + cosine * y0 - sine * z0,
                                       center[2] + sine * y0 + cosine * z0))
    result = accordion_knee_fold(result, body, degrees, knee_z)
    if hip_center is not None and hip_degrees:
        result.apply_transform(trimesh.transformations.rotation_matrix(
            np.radians(float(hip_degrees)), [1, 0, 0], np.asarray(hip_center, dtype=float)))
    return result
