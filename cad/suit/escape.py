"""Manual breakaway study. No electronic interlocks or driven parts.

The chest carrier and the two independent side modules peel apart. A rear
module includes its own controls, guard, cords and wing. Keep the abdominal
scales separate so the rear controls cannot trap the chest. Model both door
halves at the same sampled stop, open the front, raise the arms, then separate
the sides. Removal forces, gravity, fabric stretch and fatigue are unmodeled.
"""
from pathlib import Path
import time
import math
import argparse
import trimesh
import numpy as np

from assembly import assembly,movement,shape_id
from controls import cord_mesh
from check_assembly import solid,overlaps,candidates,matches
from fitting import OUT,PRIVATE,save_json,SIDES
from entry import WORN

ARM={"Shoulders","Upper arms","Elbows","Forearms","Hands"}


def section(p):
    if p.id.startswith("C-NK"):return "stay"
    if p.id in WORN:return "bib"
    if p.region in ("Chest","Reactor") or p.id.startswith(("C-G53","C-G54","C-G55","C-G56")):return "chest"
    if p.region in ("Entry","Back"):return "side"
    if p.region in ARM:return "arm"
    return "stay"


def pitch(f,sign,angle):
    return trimesh.transformations.rotation_matrix(-math.radians(angle),[1,0,0],f.arm[sign][:3,3])


def bounds(m):
    return np.asarray(m.bounding_box()).reshape(2,3)


def exclusive_x(left_boxes,right_boxes,d,epsilon=1e-5):
    """Prove two outward-moving sets disjoint by their sampled x half spaces."""
    left_min=float(np.min(np.asarray(left_boxes)[:,0,0]))+d
    right_max=float(np.max(np.asarray(right_boxes)[:,1,0]))-d
    return left_min > right_max + epsilon


def objects(reg):
    return {p.id:solid(p.mesh) for p in reg.parts.values()}


class LinearScreen:
    """Skip exact volume cuts only along a proven disjoint translation.

    A rigid translation of D mm can close a surface gap by at most D mm.
    If two endpoint gaps sum to more than the path length, their open
    separation intervals overlap. The first tested position must have zero
    *volume* overlap, since separated surfaces could still be nested. Retain
    the volume test at every unproved sample. Never use this for rotations.
    """
    MARGIN = .05

    @staticmethod
    def tree(shape):
        from types import SimpleNamespace
        from cap_reach import Cluster
        indexed=shape.to_mesh64()
        points=np.ascontiguousarray(indexed.vert_properties[:,:3],dtype=float)
        mesh=SimpleNamespace(vertices=points,faces=indexed.tri_verts)
        return Cluster([SimpleNamespace(mesh=mesh,id="body")])

    def __init__(self,body):
        self.fixed=self.tree(body)
        self.probes=0
        self.cuts=0
        self.certified=0

    def clear(self,history,key,position,source,placed,body):
        prev=history.get(key)
        if prev is None:
            probe=self.tree(source)
        else:
            probe,point,margin=prev
            travel=float(np.linalg.norm(position-point))
            if travel+self.MARGIN<margin:
                self.certified+=1
                return 0.
        matrix=np.eye(4)
        matrix[:3,3]=position
        probe.set(matrix)
        self.probes+=1
        gap=probe.nearest(self.fixed)[0]
        if prev is not None and travel+self.MARGIN < margin+gap:
            self.certified+=1
            v=0.
        else:
            self.cuts+=1
            v=overlaps(placed,body)
        if v==0. and gap>self.MARGIN:
            history[key]=(probe,position.copy(),gap)
        else:
            history.pop(key,None)
        return v


def report(reg,quick=False):
    t=time.time()
    pieces=list(reg.parts.values())
    f=reg.fit
    classes={g:[p for p in pieces if section(p)==g] for g in ("chest","side","arm","stay","bib")}
    base=objects(reg)
    # Skin model: pose the same indexed neutral arms used in the CAD rig.
    neutral=f.body()
    skin=solid(neutral)
    points=neutral.vertices.copy()
    for sign in SIDES:
        x,y,z=neutral.vertices.T
        root=f.arm[sign]
        local=(neutral.vertices-root[:3,3])@root[:3,:3]
        weight=np.clip((x*sign-f.shoulder+38.)/100.,0.,1.)
        weight*=np.clip((130.-np.abs(local[:,0]))/44.,0.,1.)*np.clip((130.-local[:,2])/62.,0.,1.)
        a=weight>0
        w=weight[a,None]
        points[a]+=w*(trimesh.transform_points(neutral.vertices[a],pitch(f,sign,75))-neutral.vertices[a])
    arms_up=solid(trimesh.Trimesh(points,neutral.faces,process=False))
    fixed=classes["stay"]+classes["bib"]
    vol,tests,near=0.,0,{}
    body_boxes={id(m):bounds(m) for m in (skin,arms_up)}
    screens={id(m):LinearScreen(m) for m in (skin,arms_up)}
    def trial(stage,group,keep,transform,steps,body=None,compare=False):
        nonlocal vol,tests
        first={}
        histories={}
        boxes=np.array([bounds(parts[q.id]) for q in keep])
        for d in steps:
            moved=[]
            for p in group:
                delta=transform(p,d)
                a=parts[p.id].transform(delta[:3]) if np.asarray(delta).shape==(4,4) else parts[p.id].translate(delta)
                ab=bounds(a)
                def check(q,shape):
                    nonlocal vol,tests
                    key=(p.id,q.id if q is not None else "body")
                    if key in first:return
                    if q is not None and not matches(p,q):return
                    tests+=1
                    if q is None and np.asarray(delta).shape==(3,):
                        v=screens[id(shape)].clear(histories,p.id,np.asarray(delta,dtype=float),
                                                   parts[p.id],a,shape)
                    else:
                        v=overlaps(a,shape)
                    vol=max(vol,v)
                    if v>.01:first[key]=int(d)
                for i in candidates(boxes,ab):
                    q=keep[i]
                    check(q,parts[q.id])
                if body is not None and (not stop or p.movement in ("wing","cord")):
                    box=body_boxes[id(body)]
                    if np.all(np.minimum(ab[1],box[1])>np.maximum(ab[0],box[0])):
                        check(None,body)
                if compare and p.side=="right":
                    for j in candidates(np.asarray(left_bounds[d]),ab):
                        q,b=left_parts[d][j]
                        check(q,b)
                if compare and p.side=="left":
                    left_bounds[d].append(ab)
                    left_parts[d].append((p,a))
        print(stage,"pairs",tests,"hits",len(first),list(first.items())[:8],round(time.time()-t,2),flush=True)
        near[stage]=dict(count=len(steps),end=int(steps[-1]),first=[dict(a=k[0],b=k[1],at=v) for k,v in first.items()])

    def stations(n,delta):
        return sorted(set(range(0,n+1,delta))|{n})
    linear=stations(420,20 if quick else 5)
    angular=stations(75,5 if quick else 1)
    stops=[0,47,94] if quick else [0,15,31,47,63,79,94]
    for stop in stops:
        parts=dict(base)
        for p in classes["side"]:
            if p.movement=="wing":parts[p.id]=base[p.id].transform(movement(reg,p,stop)[:3])
            if p.movement=="cord":parts[p.id]=solid(cord_mesh(f,p,stop))
        g=classes["chest"]
        wings=classes["side"]
        arms=classes["arm"]
        # Closed armor and skin relations for the front do not depend on
        # the angle of a stalled leaf. Evaluate those only on the first pass.
        trial(str(stop)+" front",g,wings+arms+fixed if stop==0 else wings,
              lambda p,d:[0,-d,0],linear,skin if stop==0 else None)
        raise_arm=lambda p,d:pitch(f,1 if p.side=="left" else -1,d)
        trial(str(stop)+" raise",arms,(fixed if stop==0 else [])+wings,raise_arm,angular)
        for p in arms:parts[p.id]=base[p.id].transform(raise_arm(p,75)[:3])
    # First certify each independent side module moving away from the fixed
    # stay/bib and raised arms at every unique jam angle. These trajectories
    # do not depend on the opposite module's jam angle.
    side_groups={side:sorted([p for p in classes["side"] if p.side==side],
                             key=lambda p:p.id) for side in SIDES.values()}
    poses={side:{} for side in SIDES.values()}
    pose_boxes={side:{} for side in SIDES.values()}
    for stop in stops:
        for side in SIDES.values():
            posed=[]
            for p in side_groups[side]:
                if p.movement=="wing":
                    shape=base[p.id].transform(movement(reg,p,stop)[:3])
                elif p.movement=="cord":
                    shape=solid(cord_mesh(f,p,stop))
                else:
                    shape=base[p.id]
                posed.append((p,shape))
            poses[side][stop]=posed
            pose_boxes[side][stop]=np.asarray([bounds(shape) for _,shape in posed])
        parts=dict(base)
        for side in SIDES.values():
            parts.update({p.id:shape for p,shape in poses[side][stop]})
        for p in arms:
            parts[p.id]=base[p.id].transform(raise_arm(p,75)[:3])
        trial(f"{stop} split fixed",sorted(wings,key=lambda p:p.side),fixed+arms,
              lambda p,d:[d if p.side=="left" else -d,0,0],linear,arms_up)

    # Cross-side collisions only need exact checks while the module sets have
    # overlapping x projections. Once the full left/right sets occupy
    # exclusive half spaces, every later outward sample is certified clear.
    moved_cache={}
    def moved(side,stop,d):
        key=(side,stop,d)
        if key not in moved_cache:
            sign=1 if side=="left" else -1
            moved_cache[key]=[(p,shape.translate([sign*d,0,0]),
                               np.asarray(bounds(shape))+np.array([[sign*d,0,0],
                                                                  [sign*d,0,0]]))
                              for p,shape in poses[side][stop]]
        return moved_cache[key]

    stop_pairs=[]
    for left_stop in stops:
        for right_stop in stops:
            first={}
            pair_tests=0
            exclusive_at=None
            stop_pairs.append([left_stop,right_stop])
            for d in linear:
                if exclusive_x(pose_boxes["left"][left_stop],
                               pose_boxes["right"][right_stop],d):
                    exclusive_at=int(d)
                    break
                left=moved("left",left_stop,d)
                right=moved("right",right_stop,d)
                right_box=np.asarray([row[2] for row in right])
                for p,a,ab in left:
                    for j in candidates(right_box,ab):
                        q,b,_=right[j]
                        if not matches(p,q):
                            continue
                        pair=(p.id,q.id)
                        if pair in first:
                            continue
                        tests+=1
                        pair_tests+=1
                        volume=overlaps(a,b)
                        vol=max(vol,volume)
                        if volume>.01:
                            first[pair]=int(d)
            label=(f"{left_stop} split" if left_stop==right_stop
                   else f"{left_stop}/{right_stop} split")
            near[label]=dict(count=len(linear),end=int(linear[-1]),
                             first=[dict(a=k[0],b=k[1],at=v)
                                    for k,v in first.items()],
                             exclusiveFromMm=exclusive_at,
                             remainingSamplesCertifiedByX=(
                                 sum(d>exclusive_at for d in linear)
                                 if exclusive_at is not None else 0))
            print(label,"samples",len(linear),"exact tests",pair_tests,
                  "hits",len(first),"x-exclusive",exclusive_at,
                  round(time.time()-t,2),flush=True)
    counts={label:dict(probes=s.probes,exactCuts=s.cuts,disjointTranslations=s.certified)
            for label,m in [("lowered",skin),("raised",arms_up)] for s in [screens[id(m)]]}
    print("Skin gap verification",counts,flush=True)
    return dict(revision="C1",shapeId=shape_id(reg),skinChecks=counts,passed=not any(v["first"] for v in near.values()),
                assemblies={key:[p.id for p in val] for key,val in classes.items()},stops=stops,
                splitStopPairs=stop_pairs,
                legsOfTravel=near,solidPairs=tests,maxOverlap=round(vol,6),armRaise=75,peelTravel=420,
                maxStep=20 if quick else 5,coarse=quick,
                limits="Bench study. No fabric, force, slippage, gravity or restraint rating. "
                "Skin sampled at pre-raise and raised endpoints. Each split module is tested outward independently; all stop pairs are cross-checked at every sample until their x projections are exclusive. "
                "Prove physical escape on an unworn mock-up before any wear.")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--quick",action="store_true")
    cli.add_argument("--out",type=Path,default=OUT)
    args=cli.parse_args()
    if not args.out.resolve().is_relative_to(PRIVATE.resolve()):
        cli.error("Use a private output directory")
    result=report(assembly(detailed=not args.quick),args.quick)
    save_json(args.out/("escape-preview.json" if args.quick else "escape.json"),result)
    raise SystemExit(int(not result["passed"]))
