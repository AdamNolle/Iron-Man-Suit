"""Registered two-strand tie seats across decorative plates and their receivers.

A trim records a pair in "stitches". Its receiver records the other half under
"landings". Both rings are cut on the original local charts, preserving the
part's wall, flange orientation, triangle pairing and print-frame transform.
"""
import numpy as np
import shapely as sh
from shapely import Polygon
import trimesh

from machined import Surface, available, port_candidates, eyes
from mounts import interface
from geometry import BOTH

# Keep the front of the visor clean. Do not put any new openings beside the
# eyes, on the removable jaw liner, or by the finger and reactor lens seats.
# T12 is stamped separately onto each side of the thigh print seam.
RESERVED = {"C20","T12","H10","H20","H23","H21","H22","D01","D02","D31","D32","D33","D34"}
MIN_CUT_AREA = 230.


def receiver(s,xyz,inv):
    # Project both centers to the receiver's middle surface. Projecting
    # twice avoids chord errors where a key wraps around an angled corner.
    pts=xyz.reshape(-1,3)
    uv=s.chart(pts,True)
    pos,g,back=s.chart(uv)
    uv+=np.einsum("ij,ijk->ik",pts-pos,back)
    pos,g,back=s.chart(uv)
    width=np.linalg.svd(g,compute_uv=False)
    spacing=np.linalg.norm(np.diff(pos.reshape(-1,2,3),axis=1),axis=2).ravel()
    delta=np.linalg.norm(pos-pts,axis=1)
    points=sh.points(uv)
    room=sh.distance(s.free.boundary,points)*width[:,1]
    ok=(sh.contains(s.free,points)&(room>4.1)&(width[:,1]>.62)&(width[:,0]<1.8)
        &(delta>=1.4)&(delta<=(6.2 if s.feature["code"] in ("C31", "K01") else 4.6)))
    ok=ok.reshape(-1,2).all(axis=1)&(spacing>7)&(spacing<9.3)
    return ok,uv.reshape(-1,2,2),pos.reshape(-1,2,3),back.reshape(-1,2,3,2),room.reshape(-1,2).min(axis=1)


def next_open(s):
    blockers=[Polygon(c) for kind in ("ports","stitches","landings")
              for pair in s.feature.get(kind,()) for c in pair["cuts"]]
    if blockers:s.free=s.free.difference(sh.union_all(blockers))
    s.rim=s.free.boundary


def attach(s,targets,items):
    choices=port_candidates(s,True)
    if choices is None or not len(choices[0]):return
    centers,pairs,xyz,inverses,rims=choices
    proposals=[]
    active=[p for p in items if s.p.mark==BOTH or p.mark in (BOTH,s.p.mark)]
    for target in targets:
        ok,uv,pos,back,room=receiver(target,xyz,inverses)
        # Avoid the double-walled removable fly and the crease at the
        # sharply swept front end of the cord cover.
        if s.feature["code"]=="P10":ok&=pairs[:,:,1].min(axis=1)>-200
        if s.feature["code"]=="G48":ok&=pairs[:,:,0].min(axis=1)>-101
        if not ok.any():continue
        keys=np.flatnonzero(ok)
        # The outside bridge is exposed on the trim only. Leave a tying
        # route behind its backing, including clearance to another trim.
        # A common base never carries both paint sets together. Its unused
        # landing cuts stay reserved, but the alternate overlay is absent.
        gap=available(s,active,xyz[keys],skip=[target.p.id])
        free=available(target,active,pos[keys],skip=[s.p.id])
        for index,g,b in zip(keys,gap,free):
            if min(g,b)<2.15:continue
            proposals.append((index,target,uv[index],pos[index],back[index],
                              min(8.,g,b)+min(9.,room[index])))
    if not proposals:return
    length=float(np.linalg.norm(s.p.mesh.extents))
    limit=1 if length<50 else (2 if length<135 else 3)
    keys=np.array([q[0] for q in proposals])
    priority=np.array([q[-1] for q in proposals])
    first=np.linalg.norm(centers-s.p.mesh.bounds.mean(axis=0),axis=1)
    spread=np.full(len(centers),1e3)
    for slot in range(limit):
        score=(spread if slot else first*(.72 if limit>1 else -1))[keys]+priority
        found=False
        for choice in np.argsort(-score):
            i,target,uv,pos,back,_=proposals[choice]
            if spread[i]<max(19.,min(length*.26,36.)):continue
            a=eyes(pairs[i],inverses[i],1.35)
            b=eyes(uv,back,1.55)
            if not all(s.free.buffer(-1.68).contains(Polygon(c)) for c in a):continue
            if not all(target.free.buffer(-1.72).contains(Polygon(c)) for c in b):continue
            route=dict(seat=target.p.id,point=centers[i].round(5).tolist(),
                       fromCenters=xyz[i].round(5).tolist(),toCenters=pos.round(5).tolist())
            s.feature["stitches"].append(dict(route,other=target.p.id,cuts=a))
            target.feature["landings"].append(dict(route,other=s.p.id,cuts=b))
            for x,cut in ((s,a),(target,b)):
                x.free=x.free.difference(sh.union_all([Polygon(c) for c in cut]))
                x.rim=x.free.boundary
            spread=np.minimum(spread,np.linalg.norm(centers-centers[i],axis=1))
            found=True
            break
        if not found:break


def register(reg,design,items):
    surfaces={k:Surface(reg.parts[k],info) for k,info in design.items()}
    for s in surfaces.values():
        s.feature.update(stitches=[],landings=[])
        next_open(s)
    for s in surfaces.values():
        p=s.p
        if p.mount!="overlay" or p.movement=="visor":continue
        if s.feature["code"] in RESERVED or s.polygon.area<MIN_CUT_AREA:continue
        targets=[surfaces[q.id] for q in interface(reg,p)
                 if q.id in surfaces and q.id.split("-")[1] not in RESERVED]
        if targets:attach(s,targets,items)
