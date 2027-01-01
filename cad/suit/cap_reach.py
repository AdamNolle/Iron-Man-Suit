"""Screen the actual arm plates during one independent visor pickup.

The candidate starts in the neutral fitting pose. We form the grip in free
space, move the elbow out before raising it, open the thumb for the tab and
close it as the glove arrives. Keep the resulting paths in private/. No
motion here actuates hardware or proves the wearer can perform the lift.
"""

import argparse
from itertools import combinations
from pathlib import Path

import fcl
import numpy as np

from assembly import assembly, VIEW, shape_id
from fitting import OUT, PRIVATE, SIDES, save_json
from geometry import MARKS, BOTH
from visor_grip import Pickup, key_link, key_pose, point, norm, VISOR_PICKUP

LIMIT_MM = .75
LAYERS = ("upper","cap","lower","palm","mask","fixed")
# A cluster contains solid triangular surfaces in their as-cut orientation.
# Distances are between triangles, without paint, webbing or the wearer's skin.


class Cluster:
    def __init__(self,pieces):
        self.ids=[p.id for p in pieces]
        self.ends=np.cumsum([len(p.mesh.faces) for p in pieces])
        model=fcl.BVHModel()
        model.beginModel(int(self.ends[-1]),sum(len(p.mesh.vertices) for p in pieces))
        # Build a single indexing table so the closest triangle can be
        # traced back to a part without joining the actual printer meshes.
        counts=[len(p.mesh.vertices) for p in pieces]
        offsets=np.r_[0,np.cumsum(counts)[:-1]]
        vertices=np.vstack([p.mesh.vertices for p in pieces])
        faces=np.vstack([p.mesh.faces+base for p,base in zip(pieces,offsets)])
        model.addSubModel(vertices,np.asarray(faces,dtype=np.int32))
        model.endModel()
        self.solid=fcl.CollisionObject(model,fcl.Transform())

    def set(self,matrix):
        self.solid.setTransform(fcl.Transform(np.ascontiguousarray(matrix[:3,:3]),
                                              np.ascontiguousarray(matrix[:3,3])))

    def nearest(self,other):
        hit=fcl.DistanceResult()
        gap=fcl.distance(self.solid,other.solid,fcl.DistanceRequest(False),hit)
        if not np.isfinite(gap) or gap<0 or hit.b1<0 or hit.b2<0:
            raise ValueError(f"Invalid mesh distance for {self.ids[0]} and {other.ids[0]}")
        return (float(gap),self.ids[np.searchsorted(self.ends,hit.b1,side="right")],
                other.ids[np.searchsorted(other.ends,hit.b2,side="right")])


def mapped(p,side):
    if p.side==side and key_link(p):
        return key_link(p)
    if p.movement=="visor":
        return "mask"
    return "fixed"


def groups(reg,mark,side):
    by_link={}
    for p in reg.parts.values():
        if p.mark not in (BOTH,mark) or not p.printable or p.mount=="display":
            continue
        by_link.setdefault(mapped(p,side),[]).append(p)
    return by_link


def openness(f):
    # The flat tab does not pass through a closed fist. Provide an
    # open approach before checking the final pinched arrangement.
    d=f["openMm"]
    if d is None:
        return .60
    return 1.-.40*d/VISOR_PICKUP


def full_stage(rig,f):
    # The cuff and palm share a moving wrist. Each finger scale is
    # transformed about its own phalanx, in the measured glove frame.
    mat={k:f[k] for k in LAYERS[:-1]}
    pos=key_pose(rig.reg.fit,rig.sign,openness(f))
    mat.update({k:mat["palm"]@v for k,v in pos["skins"].items()})
    return mat


def record(stat,group,station,a,b):
    d,left,right=a.nearest(b)
    if group not in stat or d<stat[group]["gap"]:
        stat[group]=dict(gap=round(d,4),a=left,b=right,stage=station)


def grip_study(rig,actors):
    """Flex from the open neutral glove through the side pinch on a bench."""
    fingers=[k for k in actors if k.startswith("D")]
    low={}
    for t in np.linspace(0.,1.,41):
        state=key_pose(rig.reg.fit,rig.sign,t)
        for k in fingers:
            actors[k].set(state["skins"][k])
        for a,b in combinations(fingers+["palm"],2):
            record(low,"scale",round(float(t),3),actors[a],actors[b])
    return low["scale"]


def replay(reg,mark,sign):
    side=SIDES[sign]
    rig=Pickup(reg,mark,sign)
    items=groups(reg,mark,side)
    actors={key:Cluster(batch) for key,batch in items.items()}
    fingers=[k for k in actors if k.startswith("D")]
    if len(fingers)!=14 or any(k not in actors for k in LAYERS):
        raise ValueError("Arm, mask or finger link missing")
    grip=grip_study(rig,actors)
    stats={}
    name=f"{mark}-{side}"
    samples=list(rig.stages())
    span=[]
    road=[]
    view=[]
    roll=[]
    n=len(samples)
    saved={0,round(n*.23),round(n*.41),round(n*.64),n-18,n-10,n-1}
    inv=np.linalg.inv(VIEW)
    mapping={p.id:k for k,parts in items.items() if k!="fixed" for p in parts}
    for i,f in enumerate(samples):
        mat=full_stage(rig,f)
        station=f["stage"]
        for key,pose in mat.items():
            actors[key].set(pose)
        # Internal connections on each rigid link have their own rest check.
        # The neutral study also handles the fixed and swinging helmet halves.
        for a,b in combinations(LAYERS,2):
            if a=="mask" and b=="fixed":
                continue
            record(stats,a+"-"+b,station,actors[a],actors[b])
        for k in fingers:
            for other in ("lower","upper","cap","mask","fixed"):
                record(stats,"digits-"+other,station,actors[k],actors[other])
        span.append(norm(point(f["cap"],rig.start)-rig.start))
        roll.append(np.degrees(np.arccos(np.clip(
            (f["palm"][:3,:3]@rig.axis)@(f["lower"][:3,:3]@rig.axis),-1.,1.))))
        road.append(dict(stage=station,liftDegrees=f["lift"],**mat))
        if i in saved:
            view.append(dict(stage=station,lift=f["lift"],step=i,grip=round(float(openness(f)),3),
                   links={k:(VIEW@m@inv).round(8).tolist() for k,m in mat.items()}))
    low=min([*stats.values(),grip],key=lambda s:s["gap"])
    print(name,n,"positions, lowest gap",low,"wrist",round(max(roll),1),flush=True)
    screen=dict(samples=n,scaleSweep=grip,closest=low,pairs=stats,originTravelMm=round(max(span),3),
                mechanicalBendDeg=round(float(max(f["angle"] for f in samples)),2),
                wristDeg=round(float(max(roll)),2),passed=bool(low["gap"]>=LIMIT_MM),
                links=mapping,views=view)
    return screen,road


def report(reg):
    results={}
    for mark in MARKS:
        for sign,side in SIDES.items():
            results[f"{mark}-{side}"],_=replay(reg,mark,sign)
    review=dict(units="mm",revision="C1",shapeId=shape_id(reg),threshold=LIMIT_MM,trials=results,
                passed=all(row["passed"] for row in results.values()),
                limits=["One arm at a time. The rest of the hard assembly stays in neutral.",
                        "Printed panels only, with bench display cartridges removed.",
                        "No prediction of tissue, cloth folds, grasp strength or return forces.",
                        "The last position tests the start of the lift. Remove the mask before walking."])
    return review


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out",type=Path,default=OUT)
    args=cli.parse_args()
    if not args.out.resolve().is_relative_to(PRIVATE.resolve()):
        cli.error("Choose a private folder")
    review=report(assembly())
    save_json(args.out/"Cap-reach.json",review)
    raise SystemExit(int(not review["passed"]))


if __name__=="__main__":
    main()
