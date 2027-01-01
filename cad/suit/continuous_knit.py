"""Scratch split knit overlays; continuous compression leggings remain below."""
from __future__ import annotations

import numpy as np
import trimesh
from fitting import SIDES
from geometry import skin

STOCK = "compression-leggings"


def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def build_continuous_knit(reg, *, body_clearance_mm=1.2, wall_mm=0.8):
    """Register separate upper/lower knit reinforcement over continuous base fabric.

    The 24 mm knee reveal is uncovered reinforcement only: the base leggings
    remain continuous underneath and carry the real textile over the crease.
    """
    fit = reg.fit
    body = fit.body() if hasattr(fit, "body") else fit.mesh()
    results = []
    segments = (("KN01", "Thighs", 12.0, 72.0),)
    for sign, side in SIDES.items():
        knee = fit.mm["knee_height_" + side]
        for code, region, z0, z1 in segments:
            z_grid = np.linspace(z0, z1, 31)
            sections = [fit.section(knee + float(z), "leg", sign) for z in z_grid]
            cx = np.asarray([s["cx"] for s in sections])
            rx = np.asarray([s["width"] * .5 for s in sections])
            body_far_y = float(body.bounds[1, 1] + 160.0)

            def patch(u, v, t):
                z = np.clip(np.asarray(v, dtype=float), z0, z1)
                angle = np.deg2rad(np.asarray(u, dtype=float))
                x = sign * (np.interp(z, z_grid, cx) +
                            np.interp(z, z_grid, rx) * np.sin(angle))
                origins = np.column_stack((x, np.full(len(x), body_far_y), knee + z))
                directions = np.tile((0.0, -1.0, 0.0), (len(x), 1))
                points, ray_ids, faces = body.ray.intersects_location(
                    origins, directions, multiple_hits=False)
                surface = np.empty_like(origins)
                face_ids = np.empty(len(x), dtype=int)
                surface[ray_ids], face_ids[ray_ids] = points, faces
                missing = np.setdiff1d(np.arange(len(x)), ray_ids, assume_unique=False)
                if len(missing):
                    near, _, near_faces = trimesh.proximity.closest_point(body, origins[missing])
                    surface[missing], face_ids[missing] = near, near_faces
                triangles = body.faces[face_ids]
                bary = trimesh.triangles.points_to_barycentric(body.triangles[face_ids], surface)
                normals = (body.vertex_normals[triangles] * bary[:, :, None]).sum(axis=1)
                normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
                au = np.abs(np.asarray(u, dtype=float))
                end_gate = _smooth((z - z0) / 8.0) * (1.0 - _smooth((z1 - z) / 8.0))
                edge_gate = np.clip(np.cos(np.deg2rad(au) * .9), 0.0, 1.0) ** 2
                ripple = .38 * (.5 + .5 * np.cos(2*np.pi*(z + .22*au) / 14.0))
                chevron = .18 * np.maximum(0.0, np.cos(2*np.pi*(z - .5*au) / 24.0))
                relief = (ripple + chevron) * edge_gate * end_gate
                return surface + normals * (np.asarray(t).reshape(-1, 1) + relief.reshape(-1, 1))

            width = 47.0 if code == "KN01" else 43.0
            outline = [(-width, z0), (0, z0), (width, z0), (width+4, z0+6),
                       (width+1, z1-5), (width-5, z1), (0, z1-3),
                       (-width+5, z1), (-width-1, z1-5), (-width-4, z0+6)]
            mesh = skin(patch, outline, offset=body_clearance_mm, wall=wall_mm,
                        radius=3.0, area=2.0)
            mesh.metadata.update({"stockGroup": STOCK,
                                  "textile": "knit reinforcement over continuous compression leggings",
                                  "flexible": True, "linkedSegment": region,
                                  "continuousBaseUnderlay": True,
                                  "kneeOverlayEdgeAboveCreaseMm": 12.0,
                                  "singleContinuousPanel": False,
                                  "bodyClearanceMm": float(body_clearance_mm),
                                  "wallMm": float(wall_mm)})
            reg.group(region, sign=sign, matrix=np.eye(4), move="textile", mount="textile")
            results.append(reg.add(code, "Knee knit reinforcement", "Garnet", mesh,
                                   mount="textile", printable=False))
    return results


def pose_split_panel(part, fit, body, degrees, *, hip_degrees=0.0, hip_center=None):
    """Move one reinforcement with its anatomical segment, leaving base knit continuous."""
    mesh = part.mesh.copy()
    side = part.side
    sign = 1 if side == "left" else -1
    knee_z = float(fit.mm[f"knee_height_{side}"])
    sec = fit.section(knee_z, "leg", sign)
    knee = np.asarray([sec["cx"] * sign, sec["cy"], knee_z])
    if part.id.startswith("C-KN02-"):
        mesh.apply_transform(trimesh.transformations.rotation_matrix(
            np.radians(float(degrees)), [1, 0, 0], knee))
    if hip_center is not None and hip_degrees:
        mesh.apply_transform(trimesh.transformations.rotation_matrix(
            np.radians(float(hip_degrees)), [1, 0, 0], np.asarray(hip_center, dtype=float)))
    return mesh
