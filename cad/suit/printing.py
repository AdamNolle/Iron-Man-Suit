"""Deterministic print-bed orientation for generated suit panels (millimeters)."""
from __future__ import annotations

from typing import Any

import numpy as np
import trimesh
from scipy.spatial import ConvexHull

BED_MM = (250.0, 210.0, 210.0)
DEFAULT_MARGIN_MM = 7.0
MAX_Z_MM = 203.0
_NORMAL_DOT = float(np.cos(np.deg2rad(7.5)))


def _unit(vector: np.ndarray) -> np.ndarray:
    length = float(np.linalg.norm(vector))
    if length < 1e-10:
        raise ValueError("Cannot orient a mesh with a zero-length direction.")
    return vector / length


def _z_rotation(direction: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return a right-handed basis whose third axis is direction."""
    z = _unit(direction)
    reference = np.array([1.0, 0.0, 0.0])
    if abs(float(reference @ z)) > 0.92:
        reference = np.array([0.0, 1.0, 0.0])
    x = _unit(reference - z * float(reference @ z))
    y = _unit(np.cross(z, x))
    return x, y, z


def _yaw_options(projected: np.ndarray) -> np.ndarray:
    """Angles of convex-hull edges; one of these gives the minimum rectangle."""
    if len(projected) < 3:
        return np.array([0.0])
    hull = ConvexHull(projected)
    polygon = projected[hull.vertices]
    edges = np.roll(polygon, -1, axis=0) - polygon
    angles = np.mod(np.arctan2(edges[:, 1], edges[:, 0]), np.pi / 2)
    # Deduplicate nearly parallel edges and cap pathological noisy hulls.
    angles = np.unique(np.round(angles, 5))
    if len(angles) > 100:
        indices = np.linspace(0, len(angles) - 1, 100).round().astype(int)
        angles = angles[indices]
    return np.r_[0.0, angles]


def _candidate_z_axes(mesh: trimesh.Trimesh) -> list[np.ndarray]:
    """Sample likely broad-face normals, then add principal/world axes as fallbacks."""
    normals = np.asarray(mesh.face_normals, dtype=float)
    areas = np.asarray(mesh.area_faces, dtype=float)
    valid = np.isfinite(normals).all(axis=1) & np.isfinite(areas) & (areas > 1e-9)
    normals, areas = normals[valid], areas[valid]
    if not len(normals):
        raise ValueError("Mesh has no non-degenerate triangular faces.")
    order = np.argsort(areas)[::-1]
    candidates: list[np.ndarray] = []
    for index in order[: min(300, len(order))]:
        # The candidate is the outward print-bed direction; the corresponding
        # mesh face normal points down after rotation and can make a broad base.
        candidate = -_unit(normals[index])
        if not any(float(candidate @ prior) > _NORMAL_DOT for prior in candidates):
            candidates.append(candidate)
            if len(candidates) == 18:
                break
    # Principal axes help curved/noisy meshes where no single triangle dominates.
    centered = np.asarray(mesh.vertices, dtype=float)
    centered = centered - centered.mean(axis=0)
    if len(centered) > 25000:
        centered = centered[:: max(1, len(centered) // 25000)]
    covariance = centered.T @ centered
    _, vectors = np.linalg.eigh(covariance)
    for vector in [*vectors.T, *np.eye(3)]:
        for candidate in (vector, -vector):
            candidate = _unit(candidate)
            if not any(float(candidate @ prior) > _NORMAL_DOT for prior in candidates):
                candidates.append(candidate)
    return candidates


def check_preoriented(mesh: trimesh.Trimesh, margin: float = DEFAULT_MARGIN_MM
                      ) -> tuple[trimesh.Trimesh, dict[str, Any]]:
    """Preserve a supplied orientation and check its axis-aligned bed envelope."""
    margin = float(margin)
    if not np.isfinite(margin) or margin < 0 or margin >= min(BED_MM[:2]) / 2:
        raise ValueError("margin must be finite, nonnegative, and less than half the bed width.")
    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.vertices) < 4 or len(mesh.faces) < 4:
        raise ValueError("Expected a non-empty triangular trimesh.Trimesh.")
    bounds = np.asarray(mesh.bounds, dtype=float)
    if not np.isfinite(bounds).all():
        raise ValueError("Mesh bounds contain NaN or infinity.")
    extents = bounds[1] - bounds[0]
    usable = np.array([BED_MM[0] - 2*margin, BED_MM[1] - 2*margin, MAX_Z_MM])
    fit = bool(np.all(extents <= usable + 1e-5))
    return mesh.copy(), {
        "preoriented": True,
        "bed_mm": {"x": BED_MM[0], "y": BED_MM[1], "z": BED_MM[2]},
        "margin_mm_each_side_xy": margin,
        "usable_mm": {"x": float(usable[0]), "y": float(usable[1]), "z": MAX_Z_MM},
        "extents_mm": {axis: float(size) for axis, size in zip(("x", "y", "z"), extents)},
        "bed_fit": fit,
        "overflow_mm": {axis: float(max(size-limit, 0.0))
                        for axis, size, limit in zip(("x", "y", "z"), extents, usable)},
        "orientation_candidates_checked": 0,
        "transform_original_to_print": np.eye(4).tolist(),
        "bed_center_xy_mm": [float((bounds[0, i] + bounds[1, i]) / 2) for i in (0, 1)],
        "bed_z_min_mm": float(bounds[0, 2]),
    }


def orient_for_print(mesh: trimesh.Trimesh, margin: float = DEFAULT_MARGIN_MM
                     ) -> tuple[trimesh.Trimesh, dict[str, Any]]:
    """Orient a copy for the MK3S+ while favoring a broad, stable bed contact.

    The usable bed rectangle is 250×210 mm with ``margin`` left on each side;
    usable Z is 203 mm. The returned copy has its XY bbox centered at the origin
    and minimum Z exactly zero. The original mesh is never modified.
    """
    margin = float(margin)
    if not np.isfinite(margin) or margin < 0 or margin >= min(BED_MM[:2]) / 2:
        raise ValueError("margin must be finite, nonnegative, and less than half the bed width.")
    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.vertices) < 4 or len(mesh.faces) < 4:
        raise ValueError("Expected a non-empty triangular trimesh.Trimesh.")
    vertices = np.asarray(mesh.vertices, dtype=float)
    if not np.isfinite(vertices).all():
        raise ValueError("Mesh vertices contain NaN or infinity.")
    usable = np.array([BED_MM[0] - 2*margin, BED_MM[1] - 2*margin, MAX_Z_MM])
    faces = np.asarray(mesh.faces, dtype=int)
    tri_centers = vertices[faces].mean(axis=1)
    tri_normals = np.asarray(mesh.face_normals, dtype=float)
    tri_areas = np.asarray(mesh.area_faces, dtype=float)
    best: tuple[tuple[float, ...], np.ndarray, np.ndarray] | None = None
    candidate_count = 0

    for z_axis in _candidate_z_axes(mesh):
        base_x, base_y, z_axis = _z_rotation(z_axis)
        xy0 = np.column_stack((vertices @ base_x, vertices @ base_y))
        try:
            yaws = _yaw_options(xy0)
        except Exception:
            yaws = np.array([0.0])
        height_coords = vertices @ z_axis
        z_floor = float(height_coords.min())
        face_height = tri_centers @ z_axis - z_floor
        normal_z = tri_normals @ z_axis
        contact = (normal_z < -0.985) & (face_height <= 0.15)
        support_area = float(tri_areas[contact].sum())
        down = (normal_z < -0.70710678) & (face_height > 0.15)
        overhang_area = float(tri_areas[down].sum())

        for yaw in yaws:
            candidate_count += 1
            cosine, sine = float(np.cos(yaw)), float(np.sin(yaw))
            x_axis = base_x*cosine + base_y*sine
            y_axis = -base_x*sine + base_y*cosine
            coords = np.column_stack((vertices @ x_axis, vertices @ y_axis, height_coords))
            lower = coords.min(axis=0)
            upper = coords.max(axis=0)
            extent = upper - lower
            overflow = np.maximum(extent - usable, 0.0)
            over = float(np.sum((overflow / usable) ** 2))
            # Fit status dominates. Within equally fitting choices, prefer a
            # broad stable base and low support burden, then lower Z/footprint.
            key = (1.0 if np.any(overflow > 1e-5) else 0.0,
                   over, -support_area, overhang_area, float(extent[2]),
                   float(extent[0] * extent[1]))
            if best is None or key < best[0]:
                rotation = np.vstack((x_axis, y_axis, z_axis))
                translation = -rotation @ vertices.mean(axis=0)
                # Correct translation exactly from the measured oriented bounds.
                translation[:2] = -(coords[:, :2].min(axis=0) + coords[:, :2].max(axis=0)) / 2
                translation[2] = -float((vertices @ z_axis).min())
                matrix = np.eye(4)
                matrix[:3, :3] = rotation
                matrix[:3, 3] = translation
                best = key, matrix, np.r_[extent, support_area, overhang_area]

    if best is None:
        raise ValueError("Unable to find a usable orientation for this mesh.")
    _, transform, scored = best
    result = mesh.copy()
    result.apply_transform(transform)
    bounds = result.bounds
    # Numerically clamp the intended invariants without changing shape.
    correction = np.array([-float((bounds[0, 0] + bounds[1, 0]) / 2),
                           -float((bounds[0, 1] + bounds[1, 1]) / 2),
                           -float(bounds[0, 2])])
    result.apply_translation(correction)
    transform[:3, 3] += correction
    extents = np.asarray(result.extents, dtype=float)
    fit = bool(extents[0] <= usable[0] + 1e-5 and
               extents[1] <= usable[1] + 1e-5 and extents[2] <= MAX_Z_MM + 1e-5)
    info: dict[str, Any] = {
        "bed_mm": {"x": BED_MM[0], "y": BED_MM[1], "z": BED_MM[2]},
        "margin_mm_each_side_xy": margin,
        "usable_mm": {"x": float(usable[0]), "y": float(usable[1]), "z": MAX_Z_MM},
        "extents_mm": {"x": float(extents[0]), "y": float(extents[1]), "z": float(extents[2])},
        "bed_fit": fit,
        "overflow_mm": {axis: float(max(size-limit, 0.0))
                        for axis, size, limit in zip(("x", "y", "z"), extents, usable)},
        "support_contact_area_mm2": float(scored[3]),
        "overhang_area_mm2": float(scored[4]),
        "orientation_candidates_checked": candidate_count,
        "transform_original_to_print": transform.tolist(),
        "bed_center_xy_mm": [0.0, 0.0],
        "bed_z_min_mm": 0.0,
    }
    return result, info
