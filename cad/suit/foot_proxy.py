"""Closed provisional foot, heel registered to the actual footwear and ankle."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator
import trimesh

from footwear import Dimensions, envelope, frame, manifold, slab, sole_top, trimesh_solid


def ellipse(rx, ry, center):
    if min(rx,ry)<=0:
        raise ValueError('Ankle ring must have positive independent radii')
    angle=np.arange(64)/64.*2*np.pi
    return np.c_[center[0]+rx*np.cos(angle),center[1]+ry*np.sin(angle)]


def ankle_shaft(points, heights):
    rings=np.array([np.c_[xy,np.full(len(xy),z)] for xy,z in zip(points,heights,strict=True)])
    count,cap,_=rings.shape
    ids=np.arange(count*cap).reshape(count,cap)
    a=ids[:-1].flatten(); b=np.roll(ids[:-1],-1,axis=1).flatten()
    faces=[np.c_[a,b,b+cap],np.c_[a,b+cap,a+cap]]
    for edge in (ids[0,::-1],ids[-1]):
        faces.append(np.c_[np.full(cap-2,edge[0]),edge[1:-1],edge[2:]])
    mesh=trimesh.Trimesh(rings.reshape(-1,3),np.vstack(faces),process=False)
    if mesh.volume<0:
        mesh.invert()
    return mesh


def provisional_foot(fit,side,ankle_stations):
    """Return a world-frame closed foot and assumptions for one mannequin leg.

    ``ankle_stations`` receives (fit, sign) and supplies rows [Z, rx, ry,
    abs(X), Y] in the same mm frame as mannequin.leg_stations. The foot's
    arch and toes are fitting geometry based on the outside shoe fields.
    """
    dim=Dimensions.from_fit(fit,side)
    direction=1 if side=='left' else -1
    pose=frame(fit,side)
    outer=envelope(dim)
    inside=outer.buffer(-10.5)
    x0,y0,x1,y1=inside.bounds
    if y1-y0<80. or min(x1-x0,dim.width)<40.:
        raise ValueError('Trainer bounds too small for this provisional foot model')
    start=y0+3.
    end=y1-3.
    heights=np.array([(.0,8.0),(.08,23.),(.23,36.),(.40,45.),(.60,28.),(.72,21.),(.88,17.),(1.,7.)])
    y=heights[:,0]*(y1-y0)+y0
    profile=PchipInterpolator(y,heights[:,1])
    # Low, rounded trial toe box with a smoothed approximate arch. The
    # lower face meets the manufactured footbed itself in shop coordinates.
    def base(x,y): return sole_top(dim,y)
    def crown(x,y):
        center=np.interp(y,[start,end],[.3,-2.5])
        rounding=np.maximum(.18,1-.67*((x-center)/(dim.width/2.-10.5))**2)
        return base(x,y)+profile(y)*rounding
    foot=manifold(slab(inside,base,crown))
    rows=np.asarray(ankle_stations(fit,direction),dtype=float)
    if rows.ndim!=2 or rows.shape[0]<4 or rows.shape[1]!=5:
        raise ValueError('Expected five values per mannequin ankle station')
    first,second=rows[0],rows[1]
    inv=np.linalg.inv(pose)

    def local_ankle(record):
        world=np.array([direction*record[3],record[4],record[0],1.])
        return (inv@world)[:3],record[1:3]

    ankle0,radii0=local_ankle(first)
    ankle1,radii1=local_ankle(second)
    heel_mid=np.array([np.clip(ankle0[0],x0+15,x1-15),np.clip(ankle0[1],y0+25,y0+(y1-y0)*.29)])
    foot_level=float(sole_top(dim,heel_mid[1]))
    # Ascend through the inner heel into the starting mannequin ankle. This
    # shared volume allows a single boolean union without a visible join line.
    z=[foot_level+.9,max(foot_level+1.9,ankle0[2]+1.2),max(foot_level+12.5,ankle1[2]+5.0)]
    rings=[ellipse(min(radii0[0]*.70,20.0),min(radii0[1]*.67,23.0),heel_mid),
           ellipse(*radii0,ankle0[:2]),ellipse(*(1.015*radii1),ankle1[:2])]
    stalk=manifold(ankle_shaft(rings,z))
    blend=trimesh_solid(foot+stalk)
    blend.apply_transform(pose)
    mesh=blend
    if not mesh.is_volume or mesh.body_count!=1:
        raise ValueError('Provisional heel-to-ankle connection is disconnected')
    report=dict(kind='outside-trainer foot surrogate with mannequin ankle transition',
                assumedOutlineInsetMm=10.5,trialCrownHeightsMm=heights[:,1].tolist(),
                crownStationsProportion=heights[:,0].tolist(),
                footbedContact='sole_top sampled at matching local Y',
                lowerMannequinRows=rows[:2].tolist(),
                anatomicalProof='Trace both socked feet and measure loaded height. Toe separation and gait are unspecified.')
    return mesh, report
