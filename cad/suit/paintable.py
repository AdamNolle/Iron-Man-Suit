"""Choose print poses from panel construction data, preserving the outside finish.
The outside is identified by surface provenance, not a guess from the shape.
The estimates below are geometric screens. Always check the slicer's toolpaths.
"""
from __future__ import annotations
import math
import numpy as np
import trimesh
from scipy.spatial import ConvexHull
from printing import _unit, _z_rotation, _candidate_z_axes, check_preoriented, orient_for_print


def yaw_box(vertices,normal):
    """Tightest in-plane footprint within the reduced printer envelope."""
    x0,y0,_=_z_rotation(normal)
    xy=np.column_stack((vertices@x0,vertices@y0))
    hull=xy[ConvexHull(xy).vertices]
    edges=np.roll(hull,-1,axis=0)-hull
    angles=np.r_[0,np.unique(np.mod(np.arctan2(edges[:,1],edges[:,0]),math.pi/2))]
    angles=np.r_[angles,angles+math.pi/2]
    cs,sn=np.cos(angles),np.sin(angles)
    sx,sy=hull[:,0,None],hull[:,1,None]
    xs,ys=np.ptp(cs*sx+sn*sy,axis=0),np.ptp(-sn*sx+cs*sy,axis=0)
    fits=(xs<=236.000001)&(ys<=196.000001)
    if not fits.any():return
    i=int(np.argmin(np.where(fits,xs*ys+2*np.abs(xs/236-ys/196),np.inf)))
    return np.vstack((x0*cs[i]+y0*sn[i],y0*cs[i]-x0*sn[i],normal))


def print_metrics(mesh,matrix):
    """Flag the outside where build-plate texture or support scarring is plausible."""
    if 'uv_faces' not in mesh.metadata:return None
    Z=matrix[2,:3]
    n=len(mesh.metadata["uv_faces"])
    area=mesh.area_faces
    h=mesh.triangles_center@Z+matrix[2,3]
    nz=mesh.face_normals@Z
    contact=(h<=.25)&(nz<-.84)
    risk=(nz<-.50)|(contact)
    surface=slice(n,n*2)
    total=area[surface].sum()
    pct=lambda q:round(float(100*area[surface][q[surface]].sum()/total),2)
    return dict(outsideArea=round(float(total),1),downPct=pct(risk),bedPct=pct(contact),
                faceUpPct=pct(nz>.3),footprint=round(float(area[contact].sum()),1))


def prepare(mesh):
    if "uv_faces" not in mesh.metadata:
        return orient_for_print(mesh)
    v=mesh.vertices
    centers=mesh.triangles_center
    normals=mesh.face_normals
    area=mesh.area_faces
    n=len(mesh.metadata["uv_faces"])
    outer=slice(n,n*2)
    visible=area[outer]
    skin=visible.sum()
    average=np.average(normals[outer],axis=0,weights=visible)
    if np.linalg.norm(average)<1e-7:
        return orient_for_print(mesh)
    average=_unit(average)
    _,vec=np.linalg.eigh(np.cov(v.T))
    # Span along and across the two long axes; tilt until supports move
    # to an unseen edge. Test stable flats and a true outward pose as well.
    axes=[average]
    edge=vec[:,2]-np.dot(vec[:,2],average)*average
    edge=_unit(edge) if np.linalg.norm(edge)>1.e-5 else _z_rotation(average)[0]
    for axis in (edge,np.cross(average,edge)):
        for angle in (22,45,60,75,90):
            for sign in [1,-1]:
                a=math.radians(angle)*sign
                axes.append(average*math.cos(a)+axis*math.sin(a))
    axes.extend(_candidate_z_axes(mesh))
    low=np.min(v,axis=0)
    diagonal=np.linalg.norm(np.ptp(v,axis=0))
    limit=max(1.,diagonal)
    max_contact=min(160.,skin*.054)
    rankings=[]
    for axis in axes:
        normal=_unit(axis)
        if normal@average<-.03:continue
        heights=v@normal
        height=np.ptp(heights)
        if height>203:continue
        z=centers@normal-heights.min()
        nz=normals@normal
        down=(-nz).clip(0.,1.)
        touch=(z<.22)&(nz<-.82)
        contact=float(area[touch].sum())
        # Approximate support burden as projected area times sag height.
        # PETG bridges should still be inspected in the real print preview.
        steep=(nz<-.52)&~touch
        supports=np.dot(area[steep],(z*down)[steep])/(skin*limit)
        scars=(visible*((nz[outer]<-.49)|touch[outer])).sum()/skin
        outward=np.dot(visible,np.clip(nz[outer],0.,1.))/skin
        # Reward long contact edges, resist resting a curved shell on a point,
        # and avoid tall, narrow fins on a moving bed.
        ground=v[heights<heights.min()+.7]
        trace=np.linalg.norm(np.ptp(ground,axis=0))/limit
        unsupported=max(0.,.18-trace)
        cost=(100*scars+35*supports+4.3*(height/limit)**1.65+.85*(1-outward)+
              .55*(1-min(1.,contact/max_contact))+4*unsupported)
        rankings.append((float(cost),normal))
    for _,axis in sorted(rankings,key=lambda a:a[0]):
        rotation=yaw_box(v,axis)
        if rotation is None:continue
        m=np.eye(4)
        m[:3,:3]=rotation
        result=mesh.copy().apply_transform(m)
        m[:3,3]=-np.r_[result.bounds.mean(axis=0)[:2],result.bounds[0,2]]
        result.apply_translation(m[:3,3])
        ready,info=check_preoriented(result)
        info.update(orientation_candidates_checked=len(rankings),transform_original_to_print=m.tolist())
        return ready,info
    return orient_for_print(mesh)
