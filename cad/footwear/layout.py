"""Prepare flat parts and model the deformation of printed flexible bands."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon, box
import trimesh

from footwear import manifold, slab
from printing import check_preoriented


def ready_to_print(mesh):
    poses = []
    for angle in range(0, 180):
        rotation = trimesh.transformations.rotation_matrix(np.radians(angle), [0,0,1])
        bearing = mesh.vertices @ rotation[:3,:3].T
        bounds = np.ptp(bearing, axis=0)
        if np.all(bounds <= [236.,196.,203.]):
            poses.append((angle, max(bounds[0]/236.,bounds[1]/196.), bounds, rotation))
    if not poses:
        raise ValueError('Split this piece, full scale does not fit the MK3S+')
    angle, _, sizes, rotation = min(poses,key=lambda p: (round(p[1],4),p[0]))
    printed, info = check_preoriented(mesh.copy().apply_transform(rotation),margin=7.)
    assert info['bed_fit'] and np.allclose(printed.extents, sizes)
    return printed, angle


def wrap_curve(points, reach):
    points = np.asarray(points)
    proportion = np.r_[0., np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
    track = PchipInterpolator(proportion,points,axis=0)
    curve = track(np.linspace(0.,proportion[-1],160))
    distance = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(curve,axis=0),axis=1))]
    assert np.all(np.diff(distance)>0)
    span = float(distance[-1])
    where = np.asarray(reach)*span
    coord = PchipInterpolator(distance,curve,axis=0)
    center = coord(np.clip(where,0,span))
    t = coord.derivative()(np.clip(where,0,span))
    t /= np.linalg.norm(t,axis=1)[:,None]
    # An excess setup tail folds back across the band. It does not follow
    # the extrapolated arch tangent toward the floor or into the toe.
    lo, hi = where < 0, where > span
    if lo.any():
        center[lo]=coord(np.minimum(-where[lo],span))
        center[lo,2]+=3.0
    if hi.any():
        center[hi]=coord(np.maximum(2*span-where[hi],0.))
        center[hi,2]+=3.0
    return center,t,span


def worn_band(mesh, paper, points, rise_band=False):
    vertices, faces = trimesh.remesh.subdivide_to_size(mesh.vertices,mesh.faces,max_edge=5.0,max_iter=12)
    mesh=trimesh.Trimesh(vertices,faces,process=True)
    _,_,span = wrap_curve(points,[0.,1.])
    holes = sorted(round(Polygon(ring).bounds[2]-2.775,3)
                   for ring in paper.interiors if Polygon(ring).centroid.x>20.)
    selected = min(holes,key=lambda x:abs(x-span))
    step = mesh.vertices[:,0]/selected
    center,axis,_ = wrap_curve(points,step)
    vertical_mix = (np.sin(np.pi*step.clip(0,1))**.70 if rise_band else np.zeros(len(step)))
    binormal = np.column_stack([np.zeros(len(step)),1.-vertical_mix,vertical_mix])
    binormal -= (axis*binormal).sum(axis=1)[:,None]*axis
    norm = np.linalg.norm(binormal,axis=1)
    binormal[norm<.1]=np.array([1.,0.,0.])
    binormal /= np.linalg.norm(binormal,axis=1)[:,None]
    normal = np.cross(axis,binormal)
    placed = mesh.copy()
    placed.vertices = center+binormal*mesh.vertices[:,1:2]+normal*mesh.vertices[:,2:3]
    return placed, span, (span/selected)-1


def last_surrogate(dim, outline, seam):
    """Conservative geometric gauge only. Rebuild from a real foot trace."""
    inset=outline.buffer(-10.5)
    b0=lambda x,y:np.zeros_like(y)
    crown=lambda x,y: b0(x,y)+np.interp(y,[0.,.14*dim.length,dim.instep_at,dim.bend,dim.length],
                                       [9.,28.,47.,23.,9.])
    volumes=[]
    for low,high in ((0.,seam),(seam,dim.length)):
        region=inset.intersection(box(-400,low,400,high))
        def cap(x,y):
            # Stations are only a reportable provisional inner gauge profile.
            scale=np.clip(np.abs(x)/(dim.width/2-10.5),0,1)
            return crown(x,y)*(1.-.28*scale*scale)+.28*scale*scale*b0(x,y)
        volumes.append(slab(region,b0,cap))
    return inset,volumes


def qualify(left, right):
    a,b=(manifold(m) for m in (left,right))
    return dict(scarfOverlapVolumeMm3=round(float((a^b).volume()),5),
                scarfClearanceMm=round(float(a.min_gap(b,4.0)),4))
