"""Non-printable H20 soft release tab envelope for fit and motion reviews.

This is a collision/display proxy for a short textile pull tab. It is not a
printable part, retention specification, or finished attachment design.
"""
from __future__ import annotations

import numpy as np
import trimesh
from shapely.geometry import Polygon

from fitting import transform_matrix

TAB_WIDTH = 36.0
TAB_HEIGHT = 16.0
TAB_THICKNESS = 2.0
ANCHOR_WIDTH = 14.0
GRIP_RISE = 38.0
ANCHOR_STANDOFF = 0.0


def tab_geometry(h20: trimesh.Trimesh) -> tuple[trimesh.Trimesh, dict]:
    """Return a broad tapered pad/bridge envelope anchored at the H20 lower lip."""
    vertices = np.asarray(h20.vertices)
    if not len(vertices):
        raise ValueError("H20 has no vertices")
    zmin = float(vertices[:, 2].min())
    target = np.array([0.0, float(vertices[:, 1].min()), zmin + 4.0])
    index = int(np.argmin(np.linalg.norm(vertices - target, axis=1)))
    normal = np.asarray(h20.vertex_normals[index], dtype=float).copy()
    front = np.array([0.0, -1.0, -0.2])
    if normal @ front < 0.0:
        normal *= -1.0
    normal /= np.linalg.norm(normal)
    anchor = vertices[index] + normal * ANCHOR_STANDOFF

    axis = np.array([0.0, 0.0, 1.0]) - normal * normal[2]
    axis /= np.linalg.norm(axis)
    horizontal = np.cross(axis, normal)
    horizontal /= np.linalg.norm(horizontal)

    # One connected outline keeps the proxy a valid solid while expressing a
    # 14 mm attachment neck that flares into a 36 x 16 mm thumb pad.
    outline = Polygon([
        (-ANCHOR_WIDTH / 2, 0.0), (ANCHOR_WIDTH / 2, 0.0),
        (ANCHOR_WIDTH / 2, GRIP_RISE - TAB_HEIGHT),
        (TAB_WIDTH / 2, GRIP_RISE - TAB_HEIGHT / 2),
        (TAB_WIDTH / 2, GRIP_RISE + TAB_HEIGHT / 2),
        (-TAB_WIDTH / 2, GRIP_RISE + TAB_HEIGHT / 2),
        (-TAB_WIDTH / 2, GRIP_RISE - TAB_HEIGHT / 2),
        (-ANCHOR_WIDTH / 2, GRIP_RISE - TAB_HEIGHT),
    ])
    mesh = trimesh.creation.extrude_polygon(outline, TAB_THICKNESS)
    # Polygon XY are local width/rise, and extrusion is local thickness.
    basis = np.column_stack((horizontal, axis, normal))
    transform = np.eye(4)
    transform[:3, :3] = basis
    transform[:3, 3] = anchor
    mesh.apply_transform(transform)
    if not mesh.is_volume or mesh.volume <= 0:
        raise ValueError("Soft tab envelope is not a positive closed volume")
    return mesh, {
        "anchor_mm": anchor.tolist(),
        "normal": normal.tolist(),
        "rise_axis": axis.tolist(),
        "tab_width_mm": TAB_WIDTH,
        "tab_height_mm": TAB_HEIGHT,
        "tab_thickness_mm": TAB_THICKNESS,
        "anchor_width_mm": ANCHOR_WIDTH,
        "grip_rise_mm": GRIP_RISE,
        "mount_proxy": "textile, unvalidated physical attachment",
    }


def build_helmet_soft_tab(reg) -> None:
    """Add one common, non-printable H20 soft-tab envelope to a registry."""
    if "C-H20" not in reg.parts:
        raise ValueError("Build the helmet before adding its soft release tab")
    mesh, metadata = tab_geometry(reg.parts["C-H20"].mesh)
    mesh.metadata["soft_tab_proxy"] = metadata
    reg.group("Helmet", matrix=transform_matrix())
    reg.add("H29", "H20 soft release tab envelope", "Garnet", mesh,
            mount="textile", printable=False)
    reg.parts["C-H29"].mesh.metadata["soft_tab_proxy"] = metadata
