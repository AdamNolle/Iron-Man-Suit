"""A second screen for the belt, independent of the leg panels.

The measured standing and seated thigh loops produce two elliptical
lofts. Sweep both against the as-designed belt, even where the tassets
leave no printed triangle on the surface of the thigh. Record the first
conflicts beyond the step study, without treating the angles as limits
on a person's mobility.
"""
from types import SimpleNamespace

import numpy as np
import trimesh

from cap_reach import Cluster
from fitting import SIDES
from geometry import BOTH, MARKS
from mobility import pitch
from thigh import Thigh

STUDY_DEG=50
MINIMUM=2.


def profile(fit,sign,larger):
    """Build closed thigh proxies. Do not include CAD gap or growth."""
    leg=Thigh(fit,sign)
    sides=128
    levels=53
    lat=np.linspace(0,leg.length,levels)
    z,rx,ry,cx,cy=leg.section(lat,larger)
    if larger:
        rx=rx-leg.ease
        ry=ry-leg.ease
    a=np.arange(sides)*2*np.pi/sides
    points=np.vstack([np.column_stack((sign*(x+w*np.cos(a)),y+d*np.sin(a),
                          np.full(sides,h+leg.z0)))
                      for h,w,d,x,y in zip(z,rx,ry,cx,cy)])
    row=np.arange(levels*sides).reshape(levels,sides)
    first=row[:-1].ravel()
    other=np.roll(row[:-1],-1,axis=1).ravel()
    faces=np.vstack((np.c_[first,other,first+sides],np.c_[first+sides,other,other+sides]))
    for idx,rev in ((0,True),(-1,False)):
        ring=row[idx][::-1] if rev else row[idx]
        faces=np.vstack((faces,np.c_[np.full(sides-2,ring[0]),ring[1:-1],ring[2:]]))
    mesh=trimesh.Trimesh(points,faces,process=False)
    if mesh.volume<0:
        mesh.invert()
    if not mesh.is_volume:
        raise ValueError("Thigh loft is not a closed solid")
    return SimpleNamespace(id="largerLoop" if larger else "standingLoop",mesh=mesh)


def survey(reg,quick=False):
    f=reg.fit
    subjects={}
    samples=list(range(0,91,5 if quick else 1))
    for sign,side in SIDES.items():
        leg=Thigh(f,sign)
        center=[sign*leg.start[0],20.,f.joint]
        textiles=[p for p in reg.parts.values() if p.side==side and p.region=="Thighs"
                  and not p.printable and p.id.startswith(("C-YF","C-YR"))]
        sweeps={p.id:Cluster([p]) for p in (profile(f,sign,False),profile(f,sign,True))}
        if textiles:
            sweeps["tailoring"]=Cluster(textiles)
        for mark in MARKS:
            pieces=[p for p in reg.parts.values() if p.region=="Pelvis" and p.mark in (BOTH,mark)]
            belt=Cluster(pieces)
            records={}
            for name,proxy in sweeps.items():
                rows=[]
                for deg in samples:
                    proxy.set(pitch(-deg,center))
                    gap,source,near=proxy.nearest(belt)
                    rows.append(dict(angle=deg,part=source,belt=near,gap=round(gap,4)))
                low=min((r for r in rows if r["angle"]<=STUDY_DEG),key=lambda r:r["gap"])
                first=next((r for r in rows if r["gap"]<.001),None)
                records[name]=dict(minimum=low,contact=first,rows=rows)
            subjects[mark+"-"+side]=records
    minimum={name:min((study[name]["minimum"] for study in subjects.values()),
                       key=lambda r:r["gap"]) for name in sweeps}
    print("Thigh and belt screen",minimum,flush=True)
    return dict(stations=samples,throughDegrees=STUDY_DEG,screenMm=MINIMUM,
                trials=subjects,minimum=minimum,
                passed=all(r["gap"]>=MINIMUM for r in minimum.values()),
                limits="Elliptical envelope on provisional axes with the belt in place. "
                       "Both thigh loops are checked at every angle. No tissue stress, cloth "
                       "bunching, seated waist or hip pivot has been verified physically. "
                       "The tailoring follows one leg as a shape check. Remove the belt before sitting.")
