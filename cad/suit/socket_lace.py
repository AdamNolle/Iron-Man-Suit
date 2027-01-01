"""Shared, independently removable C20 applique for the printed C01 socket.

The socket is an OpenSCAD part, so recover its flat rear and front mouths
from the as-built STL in the original print basis. Both marks share the
same eight tie holes. The two surrounds are mutually exclusive.
"""
from itertools import product
import math

import numpy as np
import trimesh
from shapely import Polygon

from geometry import circle

PAIR_ANGLES=(33.75,41.25)
RADIUS=47.35
EYE=1.15


def groups():
    for sx,sy in product((-1,1),repeat=2):
        yield np.asarray([(sx*RADIUS*math.cos(math.radians(a)),sy*RADIUS*math.sin(math.radians(a)))
                          for a in PAIR_ANGLES])


def paths(reg,design):
    for key in ("43-C20","46-C20"):
        if key not in design:
            continue
        row=design[key]
        if row["stitches"] or row["landings"] or row["ports"] or "C-C01" not in reg.parts:
            raise ValueError("The outer surround needs the dedicated shared socket")
        shape=reg.parts[key].mesh.metadata["outline"]
        for centers in groups():
            cuts=[circle(x,y,EYE,28) for x,y in centers]
            if not all(shape.buffer(-1.12).contains(Polygon(cut)) for cut in cuts):
                raise ValueError("C20 holes do not have enough rim")
            def world(height):
                return np.column_stack((centers[:,0],np.repeat(reg.reactor_y-height,2),
                                        reg.fit.reactor+centers[:,1])).round(5)
            row["stitches"].append(dict(seat="C-C01",point=world(3.7).mean(axis=0).tolist(),
                                         fromCenters=world(3.7).tolist(),toCenters=world(3.2).tolist(),
                                         other="C-C01",cuts=cuts))


def socket_loops(socket):
    """Reconstruct C01's actual bottom boundary, then pair the exit rings."""
    vertices=np.asarray(socket.mesh.vertices)
    local=trimesh.transform_points(vertices,socket.mesh.metadata["print_datum"])
    tol=.002
    bottom=np.flatnonzero(np.all(abs(local[socket.mesh.faces,2])<tol,axis=1))
    face=socket.mesh.faces[bottom]
    if not len(face):
        raise ValueError("Missing C01 rear mounting surface")
    from patterns import _boundary_loops
    rows=[]
    for ids in _boundary_loops(face):
        region=Polygon(local[ids,:2])
        rows.append((region,ids))
    rows.sort(key=lambda row:row[0].area)
    outside=vertices.copy()
    for cuts in groups():
        for point in cuts:
            rings=[ids for poly,ids in rows if np.linalg.norm(np.array(poly.centroid.coords[0])-point)<tol]
            if len(rings)!=1 or len(rings[0])!=28:
                raise ValueError("Rebuild bridge.stl from Lights.scad. Missing C01 trim seat.")
            ids=np.asarray(rings[0])
            if max(abs(np.linalg.norm(local[ids,:2]-point,axis=1)-EYE))>tol:
                raise ValueError("C01 trim bore does not match C20")
            front=np.flatnonzero(abs(local[:,2]-3.2)<tol)
            gap=np.linalg.norm(local[front,:2][:,None,:]-local[ids,:2][None,:,:],axis=-1)
            if gap.min(axis=0).max()>tol:
                raise ValueError("Missing front of C01 trim bore")
            outside[ids]=vertices[front[np.argmin(gap,axis=0)]]
    return vertices,outside,local[:,:2],rows
