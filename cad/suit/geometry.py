"""Closed printable surfaces and a color-coded parts registry. All dimensions in mm."""
from dataclasses import dataclass
import math
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient
import triangle
import trimesh

from fitting import SIDES, transform_matrix

COLORS = {
    "Crimson": "a90d1a", "Garnet": "650916", "Scarlet": "cc1528",
    "Gold": "dcaa5b", "Champagne": "ead39d", "Pewter": "8c939d",
    "Steel": "535967", "Carbon": "22232b", "Liner": "14161d",
    "Ice": "c6f8ff", "Amber": "ef7d35", "Matte": "353b45",
}
BOTH = "Common"
MARKS = ("43", "46")


def circle(x, z, r, n=56):
    return [(x + math.cos(t)*r, z + math.sin(t)*r)
            for t in np.linspace(0, 2*math.pi, n, endpoint=False)]


def rounded(points, radius=1.2):
    outline = Polygon(points)
    if not outline.is_valid:
        raise ValueError(f"Crossed panel outline: {points}")
    if radius == 0:
        return outline
    curve = outline.buffer(-radius, join_style="mitre").buffer(radius, quad_segs=3)
    return curve if curve.geom_type == "Polygon" and not curve.is_empty else outline


def flat(y):
    def patch(u, v, t):
        return np.column_stack((u, y-t, v))
    return patch


class Sweep:
    """The template u-coordinate measures an angle scaled by a nominal radius.
    The v-coordinate is the height relative to the local origin.
    Rows are (height, half-width, half-depth, lateral center, rear center).
    """
    def __init__(self, rows, radius, *, start=0, exponent=1):
        self.rows = np.asarray(sorted(rows), dtype=float)
        self.start = np.deg2rad(start)
        self.r = radius
        self.exponent = exponent

    def __call__(self, u, v, t):
        z, rw, rd, x, y = self.rows.T
        angle = self.start + u / self.r
        si, co = np.sin(angle), np.cos(angle)
        if self.exponent != 1:
            si = np.sign(si) * abs(si)**self.exponent
            co = np.sign(co) * abs(co)**self.exponent
        return np.column_stack((
            np.interp(v, z, x) + si * (np.interp(v, z, rw) + t),
            np.interp(v, z, y) - co * (np.interp(v, z, rd) + t),
            v,
        ))


def triangulate(poly, area, guides=(), samples=()):
    poly = orient(poly, sign=1)
    vertices, segments, holes = [], [], []
    border = [poly.exterior, *poly.interiors]
    for index, ring in enumerate([*border, *guides]):
        loop = list(ring.coords)[:-1]
        base = len(vertices)
        segments.extend((base+j, base+(j+1) % len(loop)) for j in range(len(loop)))
        vertices.extend(loop)
        if 0 < index < len(border):
            holes.append(Polygon(loop).representative_point().coords[0])
    vertices.extend(samples)
    source = {"vertices": vertices, "segments": segments}
    if holes:
        source["holes"] = holes
    result = triangle.triangulate(source, "pq23a%.3fQ" % area)
    return result["vertices"], result["triangles"].astype(int)


def skin(patch, outline, offset=0, wall=2, *, holes=(), radius=1.5, area=44, feature=None):
    p = rounded(outline, radius) if not isinstance(outline, Polygon) else outline
    for h in holes:
        h = h if isinstance(h, Polygon) else Polygon(h)
        p = p.difference(h)
    if p.is_empty or not p.is_valid or p.geom_type != "Polygon":
        raise ValueError(f"Invalid panel cutout {outline}")
    guides=[]
    if feature is not None:
        from machined import cut_detail
        p,guides = cut_detail(p,feature)
        area=min(27,area)
    samples=()
    if feature and feature.get("paintTrims"):
        from pressed import ink_points
        samples=ink_points(p,guides,feature)
    uv, faces = triangulate(p, area, guides, samples)
    n = len(uv)
    u, v = uv.T
    inner = patch(u, v, offset + np.zeros(n))
    outer = patch(u, v, offset + wall + np.zeros(n))
    if feature is not None:
        from machined import facets
        outer, wash = facets(inner,outer,uv,faces,p,feature,wall)
    edges = trimesh.geometry.faces_to_edges(faces)
    boundary = edges[trimesh.grouping.group_rows(np.sort(edges, axis=1), require_count=1)].reshape(-1, 2)
    a, b = boundary.T
    sides = np.vstack((np.column_stack([a,b,b+n]), np.column_stack([a,b+n,a+n])))
    mesh = trimesh.Trimesh(np.vstack((inner,outer)), np.vstack([faces[:,::-1],faces+n,sides]),
                           process=False)
    if mesh.volume < 0:
        mesh.invert()
    # Preserve indices for the local mounting survey. Rigid transforms never change order.
    mesh.metadata["uv"] = uv
    mesh.metadata["outline"] = p
    mesh.metadata["inner_count"] = n
    mesh.metadata["uv_faces"] = faces
    if feature is not None and wash.max(initial=0)>0:
        mesh.metadata["wash"] = wash
    mesh.metadata["edge_vertices"] = np.unique(boundary)

    return mesh


def panel_segments(outline, vertical=(), horizontal=(), gap=0.95):
    """Partition at designed seam lines before mapping to a surface."""
    polygon = rounded(outline)
    x0, z0, x1, z1 = polygon.bounds
    xs = [x0-1, *vertical, x1+1]
    zs = [z0-1, *horizontal, z1+1]
    for i, (left, right) in enumerate(zip(xs, xs[1:])):
        for j, (bottom, top) in enumerate(zip(zs, zs[1:])):
            sub = polygon.intersection(box(left+gap/2,bottom+gap/2,right-gap/2,top-gap/2))
            if not sub.is_empty and sub.area > 1:
                yield f"{chr(65+i)}{j+1}", sub


@dataclass
class Piece:
    id: str
    name: str
    region: str
    finish: str
    mesh: trimesh.Trimesh
    mark: str
    side: str
    movement: str
    mount: str
    printable: bool


class Registry:
    def __init__(self, fit, details=None):
        self.details=details
        self.fit = fit
        self.parts = {}
        self.matrix = np.eye(4)
        self.side = ""
        self.mark = BOTH
        self.movement = ""
        self.mount = "carrier"
        self.region = "Chest"

    def group(self, region, mark=BOTH, sign=0, *, move="", mount="carrier", matrix=None):
        self.region, self.mark, self.movement, self.mount = region, mark, move, mount
        self.side = SIDES[sign] if sign else ""
        self.matrix = matrix if matrix is not None else transform_matrix(side=sign or 1)

    def add(self, code, name, finish, mesh, *, mount=None, printable=True):
        tag = "C" if self.mark == BOTH else self.mark
        suffix = ("-" + self.side[0].upper()) if self.side else ""
        key = f"{tag}-{code}{suffix}"
        if key in self.parts:
            raise ValueError(f"Duplicate part {key}")
        mesh.apply_transform(self.matrix)
        if not mesh.is_volume or not np.isfinite(mesh.vertices).all() or mesh.volume <= 0:
            raise ValueError(f"Non-solid {key}: watertight={mesh.is_watertight}, "
                             f"winding={mesh.is_winding_consistent}, volume={mesh.volume}")
        mesh.visual.face_colors = list(bytes.fromhex(COLORS[finish])) + [255]
        self.parts[key] = Piece(key, name, self.region, finish, mesh, self.mark, self.side,
                                self.movement, mount or self.mount, printable)
        return mesh

    def panel(self, code, name, finish, patch, points, *, offset=0, wall=None,
              holes=(), radius=1.5, area=44, mount=None, printable=True):
        if wall is None:
            wall = self.fit.a["shell"]
        suffix=("-"+self.side[0].upper()) if self.side else ""
        key=("C" if self.mark==BOTH else self.mark)+"-"+code+suffix
        feature=self.details.get(key) if self.details else None
        from tailor import contour
        mesh = skin(contour(self,code,patch), points, offset, wall, holes=holes, radius=radius, area=area,feature=feature)
        return self.add(code, name, finish, mesh, mount=mount, printable=printable)

    def trim(self, code, name, finish, patch, points, *, offset=2.5, **kwargs):
        return self.panel(code, name, finish, patch, points, wall=kwargs.pop("wall",self.fit.a["detail"]),
                          offset=offset, mount="overlay", **kwargs)

    def split(self, code, name, finish, patch, outline, *, vertical=(), horizontal=(), **kwargs):
        for idx, p in panel_segments(outline, vertical, horizontal):
            self.panel(code+idx, name+" "+idx, finish, patch, p, **kwargs)
