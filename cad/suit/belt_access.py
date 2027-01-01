"""Measure the P16/P17 strip-down path and compare three seated configurations.

Collision tests use unloaded nominal solids in millimeters. A sweep is a set
of discrete samples. Its angle is a rig coordinate, not a human range limit.
"""
import argparse
from pathlib import Path
import time

import manifold3d as md
import numpy as np

from assembly import assembly, shape_id
from hip_clearance import survey as thigh_screen
from check_assembly import Check, matches, overlaps, solid, candidates
from fitting import OUT, PRIVATE, SIDES, save_json, transform_matrix
from geometry import BOTH, MARKS
from mobility import pitch, turn
from continuous_knit import pose_split_panel

ANGLE=28
DROP=12
TRAVEL=360
FORWARD=260
TOLERANCE=.01
FRONT={"P03","P04","P11","P12","P15","P18"}
FLANK={"P05","P06","P13","P17","P20"}
BACK={"P07","P08","P14"}


def section(p):
    if p.region!="Pelvis":return "worn"
    if p.movement=="access":return "apron"
    c=p.id.split("-")[1]
    if c in FRONT:return "bridge"
    if c in FLANK:return "flap"
    if c in BACK:return "back"
    raise ValueError("Unassigned belt part "+p.id)


def pivots(reg):
    axes={}
    for side in SIDES.values():
        p=reg.parts["C-P08-"+side[0].upper()]
        axes[side]=np.array(p.mesh.vertices[p.mesh.vertices[:,1].argmin()])
    return axes


def transform(p,axes,phase,d):
    if phase in ("apron","bridge"):return transform_matrix((0,-d,0))
    angle=d if phase=="splay" else ANGLE
    sign=1 if p.side=="left" else -1
    m=turn(sign*angle,[0,0,1],axes[p.side]) if section(p)=="flap" else np.eye(4)
    if phase=="splay":return m
    if phase=="lower":return transform_matrix((0,0,-d))@m
    if phase=="withdraw":return transform_matrix((0,d,-DROP))@m
    raise ValueError(phase)


def stations(phase,quick):
    limit={"apron":FORWARD,"bridge":FORWARD,"splay":ANGLE,"lower":DROP,"withdraw":TRAVEL}[phase]
    dt=(4 if quick else 1) if phase in ("splay","lower") else (8 if quick else 2)
    return sorted(set(range(0,limit+1,dt))|{limit})


def stills(reg):
    """Six independently selectable fitting positions in the same glTF space."""
    from assembly import VIEW
    axes=pivots(reg)
    center=(VIEW @ np.array([0.,0.,reg.fit.waist-135.,1.]))[:3]
    pieces={p.id:p for p in reg.parts.values() if section(p)!="worn"}
    rows=[]
    order=(("worn",0,()),("apron",FORWARD,("apron",)),
           ("bridge",FORWARD,("bridge",)),("splay",ANGLE,("flap",)),
           ("lower",DROP,("flap","back")),("withdraw",TRAVEL,("flap","back")))
    gone=[]
    inv=np.linalg.inv(VIEW)
    for phase,d,groups in order:
        positions={}
        for key,p in pieces.items():
            if section(p) in groups:
                positions[key]=(VIEW @ transform(p,axes,phase,d) @ inv).round(9).tolist()
        rows.append(dict(phase=phase,hidden=list(gone),position=positions))
        if phase in ("apron","bridge"):gone.extend(positions)
    return dict(center=center.round(6).tolist(),frames=rows)


def clearance(reg,quick,skin=True):
    axes=pivots(reg)
    classes={p.id:section(p) for p in reg.parts.values()}
    belt=[p for p in reg.parts.values() if classes[p.id]!="worn"]
    # No point moves above the uppermost edge or below the lower edge
    # plus the prescribed short drop. Retain a margin for distance tests.
    top=max(p.mesh.bounds[1,2] for p in belt)+10
    bottom=min(p.mesh.bounds[0,2] for p in belt)-DROP-10
    pool=[p for p in reg.parts.values() if p.mesh.bounds[0,2]<top and p.mesh.bounds[1,2]>bottom]
    shapes={p.id:solid(p.mesh) for p in pool}
    tissue=None
    if skin:
        standing=solid(reg.fit.body())
        window=md.Manifold.cube((2000,2000,top-bottom)).translate([-1000,-1000,bottom])
        tissue=standing^window
        if tissue.is_empty() or tissue.status()!=md.Error.NoError:raise ValueError("Torso section failed")
    steps={}
    removed=set()
    t=time.time()
    for phase,groups in [("apron",{"apron"}),("bridge",{"bridge"}),("splay",{"flap"}),
                         ("lower",{"flap","back"}),("withdraw",{"flap","back"})]:
        mobile=[p for p in belt if section(p) in groups]
        stationary=[p for p in pool if section(p) not in removed|groups]
        limits=np.array([p.mesh.bounds for p in stationary])
        hits={}
        closest={}
        checks=0
        path=stations(phase,quick)
        # Every component within a rigidly carried group retains its initial
        # relative pose. The two side flaps are independent during splay.
        def assess(p,a,other,b,d):
            nonlocal checks
            if other is not None and not matches(p,other):return
            checks+=1
            q=other.id if other is not None else "standing form"
            pair=p.id+" / "+q
            gap=a.min_gap(b,5.)
            if gap<5. and (pair not in closest or gap<closest[pair]["gap"]):
                closest[pair]=dict(at=d,gap=round(gap,4))
            if gap<.01 and pair not in hits:
                v=overlaps(a,b)
                if v>TOLERANCE:hits[pair]=dict(at=d,volumeMm3=round(v,5))
        for d in path:
            moving=[]
            for p in mobile:
                m=transform(p,axes,phase,d)
                a=shapes[p.id].transform(m[:3])
                box=np.asarray(a.bounding_box()).reshape(2,3)
                for i in candidates(limits,box+np.array([[-5.],[5.]])):
                    q=stationary[i]
                    assess(p,a,q,shapes[q.id],d)
                if phase=="splay":
                    for q,b in moving:
                        if q.side!=p.side:assess(p,a,q,b,d)
                if tissue is not None:assess(p,a,None,tissue,d)
                moving.append((p,a))
        steps[phase]=dict(samples=path,tests=checks,first=hits,belowFiveMm=closest,
                          moving=[p.id for p in mobile],passed=not hits)
        if phase in ("apron","bridge"):removed.add(phase)
        print(phase,len(path),checks,"first",list(hits.items())[:4],"s",round(time.time()-t,1),flush=True)
    return steps

def sitting(reg,quick):
    """Report the extra interference of each belt configuration separately."""
    f=reg.fit
    hips={}
    knees={}
    for sign,side in SIDES.items():
        height=f.mm["knee_height_"+side]
        s=f.section(height,"leg",sign)
        knees[side]=[s["cx"]*sign,s["cy"],height]
        hips[side]=[s["cx"]*sign,20,f.joint]
    def lower(p):return p.region in ("Shins","Boots")
    def leg(p):return lower(p) or p.region in ("Thighs","Knees")
    def sit(p,d):
        pose=pitch(-d,hips[p.side])
        return pose@pitch(d,knees[p.side]) if lower(p) else pose
    def textile(p,d):
        if p.id.startswith(("C-KN01-","C-KN02-")):
            return pose_split_panel(p,f,f.body(),d,hip_degrees=-d,hip_center=hips[p.side])
        return None

    # Use the same station checker and pair filtering as the assembly report.
    # Check the released state once, including the powered bib and all lower
    # band pieces. The contact lists for the other states add back only those
    # hits caused by the belt, with and without the detachable apron.
    check=Check(reg,motion_only=True)
    angles=range(0,91,3 if quick else 1)
    check.travel("seated after release",leg,sit,angles,mobility=True,
                 skip=lambda p:p.region=="Pelvis",
                 link=lambda p:("textile",p.id) if p.id.startswith(("C-KN01-","C-KN02-")) else (p.side,lower(p)),
                 deform=textile)
    full=check.report["mobility"]["seated after release"]
    check.travel("added belt",leg,sit,angles,mobility=True,
                 skip=lambda p:not leg(p) and p.region!="Pelvis",deform=textile)
    extra=check.report["mobility"]["added belt"]
    result={}
    for state in ("complete","apronOff","beltOff"):
        result[state]={}
        for mark in MARKS:
            contacts=[]
            for group in [full,extra] if state!="beltOff" else [full]:
                for c in group["contacts"]:
                    for k,q,v in c["hits"]:
                        if any(reg.parts[i].mark not in (BOTH,mark) for i in (k,q)):continue
                        if state=="apronOff" and section(reg.parts[q])=="apron":continue
                        contacts.append(dict(angle=int(c["at"]),a=k,b=q,mm3=v))
            contacts.sort(key=lambda h:h["angle"])
            result[state][mark]=dict(first=contacts[0] if contacts else None,
                affectedAngles=sorted({h["angle"] for h in contacts}),
                pairs=sorted({(h["a"],h["b"]) for h in contacts}))
    return dict(samples=list(angles),states=result)


def report(reg,quick=False,skin=True):
    path=clearance(reg,quick,skin)
    seat=sitting(reg,quick)
    hip=thigh_screen(reg,quick)
    check=hip["passed"] and all(q["passed"] for q in path.values()) and all(
        v["first"] is None for v in seat["states"]["beltOff"].values())
    return dict(revision="C1",shapeId=shape_id(reg),thigh=hip,coarse=quick,passed=check,bodyTested=skin,removal=path,views=stills(reg),
                axes={k:np.round(v,3).tolist() for k,v in pivots(reg).items()},
                seated=seat,flapDegrees=ANGLE,lowerMm=DROP,forwardMm=FORWARD,rearMm=TRAVEL,
                limits="Unloaded digital clearance. Standing body used only for removal. Both legs bend together "
                "on provisional axes. The seat, moving tissue, hand grip, fabric tension, balance, gravity, "
                "reach behind the body and support of the loose parts require physical trials.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=OUT)
    parser.add_argument("--quick",action="store_true")
    args=parser.parse_args()
    if not args.out.resolve().is_relative_to(PRIVATE.resolve()):parser.error("Use a private output directory")
    args.out.mkdir(parents=True,exist_ok=True)
    reg=assembly(detailed=not args.quick)
    result=report(reg,args.quick)
    save_json(args.out/("belt-trial.json" if args.quick else "belt.json"),result)
    if not args.quick and result["passed"]:
        from belt_book import build
        build(reg,result,args.out/"Belt.pdf")
    print(result["passed"],{s:{m:v["first"] for m,v in x.items()} for s,x in result["seated"]["states"].items()})
    raise SystemExit(int(not result["passed"]))
