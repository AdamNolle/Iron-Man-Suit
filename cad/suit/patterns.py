"""Make private, tiled, full-scale paper patterns from suit surface meshes.

The fitted assembly is read locally. Only the selected part IDs and aggregate
distortion results are written to the public documentation; fit-derived pattern
geometry is written under private/Workshop.
"""
from __future__ import annotations

import argparse
from html import escape
from collections import defaultdict
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import zipfile

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.sparse.linalg import splu
from shapely.geometry import Polygon
from shapely.ops import unary_union
import trimesh

from assembly import assembly, shape_id
from fitting import OUT, save_json

PAGE_W, PAGE_H = 215.9, 279.4  # US Letter in mm
mm = 72.0 / 25.4
MARGIN_X, MARGIN_BOTTOM, MARGIN_TOP = 8.0, 18.0, 18.0
TILE_W = PAGE_W - 2 * MARGIN_X
TILE_H = PAGE_H - MARGIN_BOTTOM - MARGIN_TOP
TILE_OVERLAP = 10.0
TILE_STEP_X, TILE_STEP_Y = TILE_W - TILE_OVERLAP, TILE_H - TILE_OVERLAP
DEFAULT_OVERLAP = 0.01
DEFAULT_LIMITS = {
    "fit sample": (5.0, 10.0, 8.0),
    "soft textile": (5.0, 10.0, 8.0),
    "armor overlay practice": (8.0, 12.0, 15.0),
    "segmented armor practice": (8.0, 12.0, 15.0),
}


@dataclass
class FlatPattern:
    part: object
    points: np.ndarray
    faces: np.ndarray
    loops: list[list[int]]
    metrics: dict[str, float | int]
    bounds: tuple[float, float, float, float]


def _mid_surface(mesh: trimesh.Trimesh) -> tuple[np.ndarray, np.ndarray]:
    n = int(mesh.metadata["inner_count"])
    faces = np.asarray(mesh.metadata["uv_faces"], dtype=np.int64)
    if n < 3 or faces.ndim != 2 or faces.shape[1] != 3:
        raise ValueError("missing paired-panel metadata")
    if np.max(faces) >= n or 2 * n > len(mesh.vertices):
        raise ValueError("invalid paired-panel metadata")
    vertices = (mesh.vertices[:n] + mesh.vertices[n:2*n]) * 0.5
    return np.asarray(vertices, dtype=float), faces


def _lscm(points: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """Least-squares conformal development using only intrinsic triangle data."""
    tri = points[faces]
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    x1 = np.linalg.norm(e1, axis=1)
    if np.any(x1 < 1e-10):
        raise ValueError("degenerate triangle edge")
    ex = e1 / x1[:, None]
    proj = np.einsum("ij,ij->i", e2, ex)
    perp = np.cross(ex, e2)
    y2 = np.linalg.norm(perp, axis=1)
    x2 = proj
    area2 = x1 * y2
    if np.any(area2 < 1e-12):
        raise ValueError("degenerate triangle")
    local = np.stack((np.zeros_like(x1), np.zeros_like(x1), x1, np.zeros_like(x1), x2, y2), axis=1).reshape(-1, 3, 2)
    x, y = local[:, :, 0], local[:, :, 1]
    dbl_area = (x[:, 1]-x[:, 0])*(y[:, 2]-y[:, 0]) - (x[:, 2]-x[:, 0])*(y[:, 1]-y[:, 0])
    grads = np.stack((
        np.column_stack((y[:, 1]-y[:, 2], x[:, 2]-x[:, 1])),
        np.column_stack((y[:, 2]-y[:, 0], x[:, 0]-x[:, 2])),
        np.column_stack((y[:, 0]-y[:, 1], x[:, 1]-x[:, 0])),
    ), axis=1) / dbl_area[:, None, None]
    weight = np.sqrt(np.abs(dbl_area) * 0.5)
    grads *= weight[:, None, None]
    # Keep both pins away from relief-scale vertices. A first-triangle
    # chord can be smaller than one tessellation step on engraved faces.
    # Intrinsic distance accounts for cylinders and wrap-around panels.
    edges = np.sort(np.vstack((faces[:, [0,1]],faces[:, [1,2]],faces[:, [2,0]])),axis=1)
    edges, counts = np.unique(edges, axis=0, return_counts=True)
    u, v = edges.T
    original = np.linalg.norm(points[u]-points[v],axis=1)
    border = np.unique(edges[counts==1])
    if len(border)<3 or np.any(counts>2):
        raise ValueError("A single open panel is required")
    graph = coo_matrix((original,(u,v)),shape=(len(points),len(points))).tocsr()

    def farthest(i):
        distances = dijkstra(graph,directed=False,indices=i)
        if not np.isfinite(distances).all():
            raise ValueError("Disconnected panel")
        end = border[np.argmax(distances[border])]
        return int(end),float(distances[end])

    anchor_a,_ = farthest(int(border[0]))
    anchor_b,span = farthest(anchor_a)
    nt,n = len(faces),len(points)
    ids = np.arange(2*nt).reshape(nt,2,1)
    rows = np.broadcast_to(ids,(nt,2,3)).ravel()
    cols = np.broadcast_to(faces[:,None,:],(nt,2,3)).ravel()
    values = grads.transpose(0,2,1)
    # G differentiates both planar coordinates on each local triangle.
    # Each triangle already carries its area weight.
    G = coo_matrix((values.ravel(),(rows,cols)),shape=(2*nt,n)).tocsr()
    twist = np.stack((-values[:,1,:],values[:,0,:]),axis=1)
    A = coo_matrix((np.r_[values.ravel(),twist.ravel()],
                   (np.tile(rows,2),np.r_[cols,n+cols])),shape=(2*nt,2*n)).tocsr()
    fixed = [anchor_a,anchor_b,n+anchor_a,n+anchor_b]
    free = np.ones(2*n,dtype=bool)
    free[fixed]=False
    coordinates=np.zeros(2*n)
    coordinates[anchor_b]=span
    reduced=A[:,free]
    normal=(reduced.T@reduced).tocsc()
    coordinates[free]=splu(normal).solve(-reduced.T@(A@coordinates))
    q=coordinates.reshape(2,n).T.copy()
    typical=original>.65
    if not typical.any():
        typical=original>0
    flat=np.linalg.norm(q[u]-q[v],axis=1)
    q*=np.median(original[typical]/np.maximum(flat[typical],1.e-10))
    if not np.isfinite(q).all():
        raise ValueError("Invalid surface development")

    def score(p):
        # No accuracy credit for folding the chart back over itself.
        tri=p[faces]
        ab,ac=tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]
        ratio=(ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0])/area2
        strain=np.abs(np.linalg.norm(p[u]-p[v],axis=1)/original-1.)
        return (np.count_nonzero(ratio<=0.),max(np.percentile(strain,95),
                .5*strain.max(),.55*np.percentile(abs(ratio-1),95)))

    best=q.copy()
    quality=score(best)
    if quality[0]==0 and quality[1]<.0001:
        return best

    # As-rigid-as-possible refinement with one free orientation and
    # a single fixed origin. Reuse the same factorization for all steps.
    D=G[:,1:]
    solve=splu((D.T@D).tocsc()).solve
    q-=q[0].copy()
    for step in range(24):
        J=(G@q).reshape(nt,2,2)
        dx=J[:,0,0]+J[:,1,1]
        dy=J[:,0,1]-J[:,1,0]
        fac=weight/np.maximum(np.hypot(dx,dy),1.e-16)
        c,s=fac*dx,fac*dy
        target=np.column_stack((c,s,-s,c)).reshape(-1,2)
        next_xy=solve(D.T@target)
        move=np.max(np.abs(next_xy-q[1:]))
        q[1:]=next_xy
        if step in (0,3,9,15,23) or move<.00001:
            candidate=score(q)
            if candidate<quality:
                best=q.copy()
                quality=candidate
            if move<.00001:
                break
    # A small corner can still shrink too far under an area-weighted fit.
    # Correct excess local strain with damped, reweighted edge-length steps.
    # The regularizer removes the rigid null modes without fixing a short edge.
    if not quality[0] and .036<quality[1]<.38:
        current=best.copy()
        basis=np.arange(len(u))
        rows=np.repeat(basis,4)
        pairs=np.column_stack([2*u,2*u+1,2*v,2*v+1]).ravel()
        for step in range(5):
            diff=current[u]-current[v]
            sizes=np.linalg.norm(diff,axis=1)
            relative=sizes/original-1.
            if np.any(sizes<1.e-9):break
            importance=1.+np.minimum(15.,np.maximum(0.,np.abs(relative)-.022)*100.)
            deriv=diff*(importance/(original*sizes))[:,None]
            J=coo_matrix((np.column_stack([deriv,-deriv]).ravel(),(rows,pairs)),
                         shape=(len(basis),2*n)).tocsc()
            normal=(J.T@J).tocsc()
            normal.setdiag(normal.diagonal()+.00001)
            delta=splu(normal).solve(-J.T@(relative*importance)).reshape(-1,2)
            choices=[current+scale*delta for scale in (1.,.5,.25)]
            updated=min(((score(p),i) for i,p in enumerate(choices)))
            if updated[0]>=quality:break
            quality,i=updated
            best=current=choices[i]
            if quality[1]<.027:break
    # Spread residual strain on small compound curves. The regularized
    # Jacobian includes oriented area so nearly-collinear fan triangles
    # cannot absorb the length error by shearing or folding in place.
    if n<=1200 and not quality[0] and .045<quality[1]<.18:
        i,j,k=faces.T
        pairs=np.column_stack([2*u,2*u+1,2*v,2*v+1]).ravel()
        tri=np.column_stack([2*i,2*i+1,2*j,2*j+1,2*k,2*k+1]).ravel()
        cols=np.concatenate((pairs,tri))
        rows=np.concatenate((np.repeat(np.arange(len(u)),4),
                             np.repeat(len(u)+np.arange(nt),6)))
        current=best.copy()
        for step in range(48):
            diff=current[u]-current[v]
            sizes=np.linalg.norm(diff,axis=1)
            if np.any(sizes<1.e-9):break
            dx=current[j]-current[i]
            dy=current[k]-current[i]
            relative=sizes/original-1.
            area=(dx[:,0]*dy[:,1]-dx[:,1]*dy[:,0])/area2-1.
            coeff=.59
            residual=np.concatenate((relative,coeff*area))
            # Smooth approximation to the maximum of edge and area strain.
            penalty=np.minimum(25.,np.maximum(.15,np.abs(residual)/.042)**min(3.,1+step*.25))
            if step>=10:
                limit=np.full_like(residual,.045)
                # Permit a few isolated larger residuals within the same
                # maximum limit, e.g. at the corner of a slot.
                for a,b in ((0,len(u)),(len(u),len(penalty))):
                    count=int(.039*(b-a))
                    if count:
                        peaks=np.argpartition(np.abs(residual[a:b]),-count)[-count:]
                        limit[a+peaks]=.09
                excess=np.clip(residual,-limit,limit)
                active=np.abs(residual)>limit
                penalty=np.where(active,1.,.045)
                residual=np.where(active,residual-excess,.02*residual)
            w=penalty[len(u):]*coeff/area2
            b=w[:,None]*np.column_stack([dy[:,1],-dy[:,0]])
            c=w[:,None]*np.column_stack([-dx[:,1],dx[:,0]])
            e=diff*(penalty[:len(u)]/(original*sizes))[:,None]
            values=np.concatenate((np.column_stack((e,-e)).ravel(),
                                   np.column_stack((-b-c,b,c)).ravel()))
            J=coo_matrix((values,(rows,cols)),shape=(len(residual),2*n)).tocsc()
            normal=(J.T@J).tocsc()
            normal.setdiag(normal.diagonal()+1.e-6)
            delta=splu(normal).solve(-J.T@(penalty*residual)).reshape(-1,2)
            current+=delta*(.67 if step>=10 else max(.16,.65/(1.+step*.45)))
            candidate=score(current)
            if candidate<quality:
                best=current.copy()
                quality=candidate
            if quality[1]<.042:break
    return best


def _boundary_loops(faces: np.ndarray) -> list[list[int]]:
    edges = np.sort(np.vstack((faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]])), axis=1)
    unique, counts = np.unique(edges, axis=0, return_counts=True)
    boundary = unique[counts == 1]
    adjacency: dict[int, list[int]] = defaultdict(list)
    for a, b in boundary:
        adjacency[int(a)].append(int(b))
        adjacency[int(b)].append(int(a))
    if any(len(neighbors) != 2 for neighbors in adjacency.values()):
        raise ValueError("boundary is not a set of closed loops")
    loops, unused = [], {tuple(sorted(map(int, edge))) for edge in boundary}
    while unused:
        edge = next(iter(unused))
        start, cur = edge
        loop = [start, cur]
        unused.discard(tuple(sorted((start, cur))))
        prev = start
        while True:
            options = [v for v in adjacency[cur] if v != prev]
            nxt = options[0]
            if nxt == start:
                unused.discard(tuple(sorted((cur, nxt))))
                break
            key = tuple(sorted((cur, nxt)))
            if key not in unused:
                raise ValueError("boundary traversal did not close")
            unused.remove(key)
            loop.append(nxt)
            prev, cur = cur, nxt
        loops.append(loop)
    return loops


def flatten_part(part, *, exterior=False) -> FlatPattern:
    points3, faces = _mid_surface(part.mesh)
    if exterior:
        n = len(points3)
        points3 = np.asarray(part.mesh.vertices[n:2*n], dtype=float)
    points2 = _lscm(points3, faces)
    # Normalize winding and center for stable output.
    tri2 = points2[faces]
    signed_area = ((tri2[:, 1, 0]-tri2[:, 0, 0])*(tri2[:, 2, 1]-tri2[:, 0, 1])
                   -(tri2[:, 2, 0]-tri2[:, 0, 0])*(tri2[:, 1, 1]-tri2[:, 0, 1])) * 0.5
    if np.median(signed_area) < 0:
        points2[:, 1] *= -1
        tri2 = points2[faces]
        signed_area *= -1
    edges = np.unique(np.sort(np.vstack((faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]])), axis=1), axis=0)
    source_len = np.linalg.norm(points3[edges[:, 0]]-points3[edges[:, 1]], axis=1)
    flat_len = np.linalg.norm(points2[edges[:, 0]]-points2[edges[:, 1]], axis=1)
    edge_strain = flat_len / np.maximum(source_len, 1e-12) - 1
    source_area = trimesh.triangles.area(points3[faces])
    area_ratio = np.abs(signed_area) / np.maximum(source_area, 1e-12)
    area_strain = area_ratio - 1
    triangle_polygons = [Polygon(tri) for tri, twice_area in zip(tri2, signed_area)
                         if abs(twice_area) > 1e-10]
    summed_area = float(sum(poly.area for poly in triangle_polygons))
    union_area = float(unary_union(triangle_polygons).area) if triangle_polygons else 0.0
    overlap_pct = max(0.0, (summed_area-union_area)/max(summed_area, 1e-12)*100)
    metrics = {
        "edge_abs_p50_pct": float(np.percentile(np.abs(edge_strain), 50) * 100),
        "edge_abs_p95_pct": float(np.percentile(np.abs(edge_strain), 95) * 100),
        "edge_abs_max_pct": float(np.max(np.abs(edge_strain)) * 100),
        "edge_signed_min_pct": float(np.min(edge_strain) * 100),
        "edge_signed_max_pct": float(np.max(edge_strain) * 100),
        "area_abs_p95_pct": float(np.percentile(np.abs(area_strain), 95) * 100),
        "overlap_pct": overlap_pct,
        "flipped_triangles": int(np.count_nonzero(signed_area <= 1e-10)),
        "vertices": int(len(points2)),
        "triangles": int(len(faces)),
    }
    # Face the printed side away from the wearer, including mirrored shells.
    # Coordinates in the original chart remain in authoring order when the
    # physical shape is reflected. Determine its actual outward winding in 3D.
    n=len(points3)
    columns=part.mesh.vertices[n:2*n]-part.mesh.vertices[:n]
    t=points3[faces]
    normals=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    facing=np.einsum("ij,ij->i",normals,columns[faces].mean(axis=1))
    if np.sum(facing)<0:
        points2[:,0]*=-1.
    metrics["mirrored_for_exterior"]=bool(np.sum(facing)<0)
    # Align the efficient bounding box with the page. A rotation preserves scale.
    from shapely import MultiPoint
    box=np.asarray(MultiPoint(points2).minimum_rotated_rectangle.exterior.coords)
    edge=np.diff(box,axis=0)
    along=edge[np.argmin(np.linalg.norm(edge,axis=1))]
    along/=np.linalg.norm(along)
    points2=points2@np.array([[along[0],-along[1]],[along[1],along[0]]])
    points2 -= points2.min(axis=0)
    loops = _boundary_loops(faces)
    bounds = (0.0, 0.0, float(points2[:, 0].max()), float(points2[:, 1].max()))
    return FlatPattern(part, points2, faces, loops, metrics, bounds)


def _class(part) -> str:
    if part.mount == "digit":
        return "fit sample"
    if part.mount == "textile":
        return "soft textile"
    if part.mount == "overlay":
        return "armor overlay practice"
    if part.mount in {"cuff", "thigh", "cap", "hand", "brow"}:
        return "segmented armor practice"
    return "surface practice"


def candidates(reg) -> list:
    selected = []
    for part in reg.parts.values():
        if "inner_count" not in part.mesh.metadata:
            continue
        # Curved structural shells are not paper patterns. The included set is
        # meant for fit samples, soft cut parts, trims and authored panel blanks.
        if part.mount in {"digit", "textile", "overlay", "cuff", "thigh", "hand", "brow", "cap"}:
            selected.append(part)
    return selected


def _svg_path(points: np.ndarray, loops: list[list[int]]) -> str:
    chunks = []
    for loop in loops:
        if len(loop) < 3:
            continue
        first = points[loop[0]]
        chunks.append(f"M {first[0]:.4f},{-first[1]:.4f}")
        for idx in loop[1:]:
            x, y = points[idx]
            chunks.append(f"L {x:.4f},{-y:.4f}")
        chunks.append("Z")
    return " ".join(chunks)


def write_svg(pattern: FlatPattern, path: Path) -> None:
    x0, y0, x1, y1 = pattern.bounds
    pad = 4.0
    width, height = x1-x0+2*pad, y1-y0+2*pad
    d = _svg_path(pattern.points + pad, pattern.loops)
    title = f"{pattern.part.id} — {pattern.part.name} — {pattern.part.mark}"
    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{width:.4f}mm" height="{height:.4f}mm" viewBox="0 0 {width:.4f} {height:.4f}">
<title>{escape(title)}</title><desc>Full scale in millimeters. The printed face is the outside. See the local index for distortion.</desc>
<path d="{d}" transform="translate(0,{height:.4f})" fill="none" stroke="#111" stroke-width="0.30" fill-rule="evenodd"/>
</svg>\n'''
    path.write_text(svg, encoding="utf-8")


def _path_for_canvas(canvas, pat: FlatPattern, xoff: float, yoff: float):
    path = canvas.beginPath()
    for loop in pat.loops:
        if len(loop) < 3:
            continue
        x, y = pat.points[loop[0]]
        path.moveTo(xoff+x*mm, yoff+y*mm)
        for idx in loop[1:]:
            x, y = pat.points[idx]
            path.lineTo(xoff+x*mm, yoff+y*mm)
        path.close()
    canvas.drawPath(path, stroke=1, fill=0, fillMode=0)


def _fit_pages(pat: FlatPattern) -> tuple[int, int]:
    width, height = pat.bounds[2], pat.bounds[3]
    return (max(1, math.ceil(max(0.0, width-TILE_OVERLAP) / TILE_STEP_X)),
            max(1, math.ceil(max(0.0, height-TILE_OVERLAP) / TILE_STEP_Y)))


def _tile_origin(pat: FlatPattern, ix: int, iy: int) -> tuple[float, float]:
    """Center the full pattern in the assembled sheet grid with 10 mm overlaps."""
    nx,ny=_fit_pages(pat)
    return (ix*TILE_STEP_X - .5*(TILE_W+(nx-1)*TILE_STEP_X-pat.bounds[2]),
            iy*TILE_STEP_Y - .5*(TILE_H+(ny-1)*TILE_STEP_Y-pat.bounds[3]))


def _registration_mark(c, x: float, y: float) -> None:
    r = 2.0 * mm
    c.line(x-r, y, x+r, y)
    c.line(x, y-r, x, y+r)


def _pack_patterns(patterns: list[FlatPattern]):
    """Pack single-page patterns at 1:1; leave oversized patterns for tiling."""
    small = [p for p in patterns if p.bounds[2] <= TILE_W and p.bounds[3] + 8.0 <= TILE_H]
    small_ids = {id(p) for p in small}
    tiled = [p for p in patterns if id(p) not in small_ids]
    small.sort(key=lambda p: (max(p.bounds[2], p.bounds[3]+8.0), p.bounds[2]*(p.bounds[3]+8.0)), reverse=True)
    pages: list[list[tuple[FlatPattern, float, float]]] = []
    page: list[tuple[FlatPattern, float, float]] = []
    x = y = shelf_h = 0.0
    gap, label_h = 3.5, 7.0
    from reportlab.pdfbase.pdfmetrics import stringWidth
    for pat in small:
        label_w = stringWidth(pat.part.id, "Helvetica-Bold", 7.4)/mm + 1.5
        w, h = max(pat.bounds[2], label_w), pat.bounds[3] + label_h
        if x + w > TILE_W and x > 0:
            x = 0.0
            y += shelf_h + gap
            shelf_h = 0.0
        if y + h > TILE_H and page:
            pages.append(page)
            page = []
            x = y = shelf_h = 0.0
        page.append((pat, x, y + label_h))
        x += w + gap
        shelf_h = max(shelf_h, h)
    if page:
        pages.append(page)
    return pages, tiled


def _draw_scale(c):
    c.setFont("Helvetica", 6.5)
    c.drawString(8*mm, 7*mm, "100 mm scale:")
    c.setLineWidth(0.35*mm)
    c.line(37*mm, 9*mm, 137*mm, 9*mm)
    c.line(37*mm, 7.5*mm, 37*mm, 10.5*mm)
    c.line(137*mm, 7.5*mm, 137*mm, 10.5*mm)
    c.setFont("Helvetica", 6)
    c.drawString(140*mm, 7*mm, "Check before cutting")
    # Simple orientation reference, independent of the suit's body pose.
    c.line(199*mm, 8*mm, 199*mm, 13*mm)
    c.line(199*mm, 13*mm, 198*mm, 11*mm)
    c.line(199*mm, 13*mm, 200*mm, 11*mm)
    c.drawString(202*mm, 8*mm, "+Y")


def make_pdf(patterns: list[FlatPattern], skipped: list[dict], dest: Path) -> dict:
    from reportlab.pdfgen import canvas

    packed_pages, tiled_patterns = _pack_patterns(patterns)
    tiled_ids = {id(p) for p in tiled_patterns}
    dest.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(dest), pagesize=(PAGE_W*mm, PAGE_H*mm), pageCompression=1)
    c.setTitle("Mark 43 and 46 | Full-size paper fitting")
    rows_per = 46
    inventory_pages = max(1, math.ceil(len(patterns) / rows_per))
    pdf_pages_by_id: dict[str, list[int]] = {}
    for page_idx, page in enumerate(packed_pages):
        for pat, _px, _py in page:
            pdf_pages_by_id[pat.part.id] = [inventory_pages + 1 + page_idx]
    page_cursor = inventory_pages + len(packed_pages) + 1
    for pat in tiled_patterns:
        nx, ny = _fit_pages(pat)
        count = nx * ny
        pdf_pages_by_id[pat.part.id] = list(range(page_cursor, page_cursor+count))
        page_cursor += count
    rows = []
    for pat in patterns:
        nx, ny = _fit_pages(pat)
        layout = "packed" if id(pat) not in tiled_ids else f"{nx} × {ny}"
        page_list = pdf_pages_by_id[pat.part.id]
        page_text = str(page_list[0]) if len(page_list) == 1 else f"{page_list[0]}–{page_list[-1]}"
        rows.append((pat.part.id, pat.part.mark, _class(pat.part), page_text, layout))
    for inv_idx in range(inventory_pages):
        c.bookmarkPage("idx"+str(inv_idx))
        c.setFont("Helvetica-Bold", 16)
        c.drawString(10*mm, (PAGE_H-14)*mm, "Suit practice patterns — full size")
        c.setFont("Helvetica", 8)
        c.drawString(10*mm, (PAGE_H-20)*mm, f"US Letter · millimeters · inventory {inv_idx+1}/{inventory_pages}")
        c.drawString(10*mm, (PAGE_H-25)*mm, "Print at 100% / Actual size. Disable fit-to-page. Verify the 100 mm scale bar.")
        c.drawString(10*mm, (PAGE_H-30)*mm, "Select a row for its pattern. Printed side faces out. Join tiled sheets at both crosses in the 10 mm overlap.")
        y = (PAGE_H-39)*mm
        c.setFont("Helvetica-Bold", 7)
        for x, title in ((10, "Part ID"), (51, "Suit"), (69, "Pattern use"), (151, "PDF pages"), (179, "Layout")):
            c.drawString(x*mm, y, title)
        c.setFont("Helvetica", 8)
        for row in rows[inv_idx*rows_per:(inv_idx+1)*rows_per]:
            y -= 4.4*mm
            c.drawString(10*mm, y, row[0])
            c.drawString(51*mm, y, row[1])
            c.drawString(69*mm, y, row[2])
            c.drawString(151*mm, y, row[3])
            c.drawString(179*mm, y, row[4])
            c.linkRect("", "paper"+str(pdf_pages_by_id[row[0]][0]),
                       (9*mm,y-.8*mm,201*mm,y+3.2*mm), relative=0, thickness=0)
        c.setFont("Helvetica", 6.5)
        c.drawString(10*mm, 11*mm, "Practice only. These charts approximate curved shells. Copy each ID onto the paper before cutting.")
        c.drawString(10*mm, 7*mm, "Use the dimensions on the fitting sheets for sizing. Verify movement and removal with a helper before printing shells.")
        c.showPage()

    page_number = inventory_pages
    for packed_idx, page in enumerate(packed_pages, 1):
        page_number += 1
        c.bookmarkPage("paper"+str(page_number))
        c.setFont("Helvetica-Bold", 9)
        c.drawString(8*mm, (PAGE_H-9)*mm, f"Packed practice patterns · sheet {packed_idx}/{len(packed_pages)}")
        c.setFont("Helvetica", 6.5)
        c.drawRightString((PAGE_W-8)*mm, (PAGE_H-9)*mm, f"page {page_number}")
        for pat, px, py in page:
            c.saveState()
            clip = c.beginPath()
            clip.rect(MARGIN_X*mm, MARGIN_BOTTOM*mm, TILE_W*mm, TILE_H*mm)
            c.clipPath(clip, stroke=0, fill=0)
            _path_for_canvas(c, pat, (MARGIN_X+px)*mm, (MARGIN_BOTTOM+py)*mm)
            c.restoreState()
            c.setFont("Helvetica-Bold", 7.4)
            c.drawString((MARGIN_X+px)*mm, (MARGIN_BOTTOM+py-3.9)*mm,
                         pat.part.id)
        _draw_scale(c)
        c.showPage()

    for pat in tiled_patterns:
        nx, ny = _fit_pages(pat)
        for iy in range(ny):
            for ix in range(nx):
                page_number += 1
                c.bookmarkPage("paper"+str(page_number))
                u0,v0=_tile_origin(pat,ix,iy)
                c.saveState()
                c.setFont("Helvetica-Bold", 9)
                c.drawString(8*mm, (PAGE_H-9)*mm, f"{pat.part.id}  ·  {pat.part.name}")
                c.setFont("Helvetica", 6.5)
                c.drawRightString((PAGE_W-8)*mm, (PAGE_H-9)*mm,
                                  f"{pat.part.mark} · tile {ix+1}/{nx} × {iy+1}/{ny} · "
                                  f"column {ix+1} from left, row {iy+1} from base · page {page_number}")
                c.drawString(8*mm, (PAGE_H-13.5)*mm, "Align crosses in the 10 mm overlap. Trim the paper margin first. Printed face outward.")
                clip = c.beginPath()
                clip.rect(MARGIN_X*mm, MARGIN_BOTTOM*mm, TILE_W*mm, TILE_H*mm)
                c.clipPath(clip, stroke=0, fill=0)
                c.setLineWidth(0.25*mm)
                xoff = (MARGIN_X - u0)*mm
                yoff = (MARGIN_BOTTOM - v0)*mm
                _path_for_canvas(c, pat, xoff, yoff)
                c.restoreState()
                c.setLineWidth(0.25*mm)
                if ix > 0:
                    for ry in (25.0, TILE_H-25.0):
                        _registration_mark(c, (MARGIN_X+.5*TILE_OVERLAP)*mm, (MARGIN_BOTTOM+ry)*mm)
                if ix < nx-1:
                    for ry in (25.0, TILE_H-25.0):
                        _registration_mark(c, (MARGIN_X+TILE_STEP_X+.5*TILE_OVERLAP)*mm, (MARGIN_BOTTOM+ry)*mm)
                if iy > 0:
                    for rx in (25.0, TILE_W-25.0):
                        _registration_mark(c, (MARGIN_X+rx)*mm, (MARGIN_BOTTOM+.5*TILE_OVERLAP)*mm)
                if iy < ny-1:
                    for rx in (25.0, TILE_W-25.0):
                        _registration_mark(c, (MARGIN_X+rx)*mm, (MARGIN_BOTTOM+TILE_STEP_Y+.5*TILE_OVERLAP)*mm)
                _draw_scale(c)
                c.setFont("Helvetica", 6.7)
                c.drawString(8*mm, 13*mm,
                    f"{_class(pat.part)} · edge p95 {pat.metrics['edge_abs_p95_pct']:.2f}% · "
                    f"area p95 {pat.metrics['area_abs_p95_pct']:.2f}% · compound curves need forming")
                c.showPage()
    c.save()
    return {"inventory_pages": inventory_pages, "packed_pages": len(packed_pages),
            "tiled_pattern_pages": page_number-inventory_pages-len(packed_pages),
            "pattern_pages": page_number-inventory_pages, "total_pages": page_number,
            "included_parts": len(patterns), "packed_parts": len(patterns)-len(tiled_patterns),
            "tiled_parts": len(tiled_patterns), "skipped_parts": len(skipped),
            "pdf_pages_by_id": pdf_pages_by_id}


def build(reg, pdf: Path, zip_dest: Path | None = None, *, edge_p95=None,
          edge_max=None, area_p95=None,
          overlap=DEFAULT_OVERLAP) -> dict:
    included, skipped = [], []
    for part in candidates(reg):
        try:
            pat = flatten_part(part)
            m = pat.metrics
            use = _class(part)
            default_ep, default_em, default_ap = DEFAULT_LIMITS[use]
            limit_ep = default_ep if edge_p95 is None else edge_p95*100
            limit_em = default_em if edge_max is None else edge_max*100
            limit_ap = default_ap if area_p95 is None else area_p95*100
            reasons = []
            if m["edge_abs_p95_pct"] > limit_ep:
                reasons.append("edge p95")
            if m["edge_abs_max_pct"] > limit_em:
                reasons.append("edge max")
            if m["area_abs_p95_pct"] > limit_ap:
                reasons.append("area p95")
            if m["overlap_pct"] > overlap*100:
                reasons.append("flattened overlap")
            if m["flipped_triangles"]:
                reasons.append("flipped triangles")
            if reasons:
                skipped.append({"id": part.id, "use": _class(part), "reason": ", ".join(reasons), **m})
            else:
                included.append(pat)
        except Exception as exc:
            skipped.append({"id": part.id, "use": _class(part), "reason": f"flatten failed: {type(exc).__name__}"})
    if not included:
        raise RuntimeError("No panels met the flattening limits; inspect skipped results.")
    page_info = make_pdf(included, skipped, pdf)
    pdf_pages_by_id = page_info.pop("pdf_pages_by_id")
    index = {
        "shapeId": shape_id(reg),
        "title": "Private suit practice patterns", "units": "mm", "paper": "US Letter",
        "scale": "1:1; print at 100% / Actual size", "distortion_limits": {
            use: {"edge_abs_p95_pct": limits[0] if edge_p95 is None else edge_p95*100,
                  "edge_abs_max_pct": limits[1] if edge_max is None else edge_max*100,
                  "area_abs_p95_pct": limits[2] if area_p95 is None else area_p95*100,
                  "overlap_pct": overlap*100}
            for use, limits in DEFAULT_LIMITS.items()
        },
        "pages": page_info,
        "pdf_pages_by_id": pdf_pages_by_id,
        "included": [{"id": p.part.id, "name": p.part.name, "suit": p.part.mark,
                      "use": _class(p.part), "bounds_mm": [round(x, 3) for x in p.bounds],
                      **p.metrics} for p in included],
        "skipped": skipped,
    }
    save_json(pdf.with_suffix(".json"), index)
    if zip_dest:
        zip_dest.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for pat in included:
                safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", pat.part.id)
                tmp = pdf.parent / f".{safe}.svg"
                write_svg(pat, tmp)
                archive.write(tmp, f"{safe}.svg")
                tmp.unlink(missing_ok=True)
    return index


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan", type=Path, help="private reference scan path; defaults to assembly()")
    parser.add_argument("--fit", type=Path, help="private fit JSON path; defaults to assembly()")
    parser.add_argument("--pdf", type=Path, default=OUT / "Patterns.pdf")
    parser.add_argument("--zip", type=Path, default=OUT / "Patterns.zip")
    parser.add_argument("--edge-p95", type=float, help="override default edge p95 limit for all pattern classes")
    parser.add_argument("--edge-max", type=float, help="override default max edge-strain limit for all classes")
    parser.add_argument("--area-p95", type=float, help="override default area-strain p95 limit for all classes")
    parser.add_argument("--overlap", type=float, default=DEFAULT_OVERLAP)
    args = parser.parse_args()
    reg = assembly(args.scan, args.fit)
    result = build(reg, args.pdf, args.zip, edge_p95=args.edge_p95,
                   edge_max=args.edge_max, area_p95=args.area_p95, overlap=args.overlap)
    print(json.dumps(result["pages"], indent=2))
    print(f"Flattenable patterns: {len(result['included'])}; distortion-skipped: {len(result['skipped'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
