"""Check digital assembly geometry. A pass never substitutes for a physical fit test."""
from __future__ import annotations
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import time

import manifold3d as md
import numpy as np
from scipy.spatial import cKDTree
import trimesh

from assembly import assembly, movement, shape_id
from fitting import OUT, save_json, SIDES, transform_matrix
from continuous_knit import pose_split_panel
from geometry import BOTH, MARKS
from mounts import survey
from thickness import separation


def solid(mesh):
    result=md.Manifold(md.Mesh(np.asarray(mesh.vertices,dtype=np.float32),np.asarray(mesh.faces,dtype=np.uint32)))
    if result.status()!=md.Error.NoError or result.is_empty():
        raise ValueError("Manifold conversion failed")
    return result


def matches(left,right):
    return BOTH in (left.mark,right.mark) or left.mark==right.mark


def candidates(bounds,box):
    return np.flatnonzero(np.all(np.minimum(box[1],bounds[:,1,:])-np.maximum(box[0],bounds[:,0,:])>=-1e-5,axis=1))


def overlaps(a,b):
    cut=a^b
    if cut.status()!=md.Error.NoError:
        raise ValueError("Intersection could not be evaluated.")
    return abs(cut.volume())


class Check:
    def __init__(self,reg,*,motion_only=False):
        self.reg=reg
        self.pieces=list(reg.parts.values())
        self.bounds=np.array([p.mesh.bounds for p in self.pieces])
        self.solids=[solid(p.mesh) for p in self.pieces]
        self.report=dict(parts={},contacts=[],sweeps={},mobility={})
        if motion_only:return
        self.mounts=survey(self.reg)
        self.body=reg.fit.body()
        self.tree=cKDTree(self.body.vertices)

    def at_rest(self):
        points=np.vstack([p.mesh.vertices for p in self.pieces])
        distances,nearest=self.tree.query(points,workers=4)
        # Normal sign can be unreliable at creases. Use ray-based containment on
        # the entire reference rather than assuming the nearest normal is correct.
        inside=self.body.contains(points)
        skin=solid(self.body)
        contacts=[]
        cursor=0
        for i,p in enumerate(self.pieces):
            if not p.mesh.is_volume or p.mesh.body_count!=1:
                raise ValueError(f"Non-solid region in {p.id}")
            end=cursor+len(p.mesh.vertices)
            mount=self.mounts[p.id]
            w=separation(p.mesh)
            metrics=dict(wall=w if p.printable else None,verticesInside=int(inside[cursor:end].sum()),
                vertexDistance=round(float(distances[cursor:end].min()),2),neighbors=[])
            gap=self.solids[i].min_gap(skin,20.)
            metrics["surfaceGap"]=round(gap,3) if gap<20. else None
            if gap<.0001:
                metrics["intersectionVolume"]=round(overlaps(skin,self.solids[i]),4)
            self.report["parts"][p.id]=metrics
            cursor=end
            for j in candidates(self.bounds[:i],self.bounds[i]+np.array([[-4.], [4.]])):
                q=self.pieces[j]
                if not matches(p,q):
                    continue
                v=overlaps(self.solids[i],self.solids[j]) if np.all(np.minimum(self.bounds[i,1],self.bounds[j,1])>np.maximum(self.bounds[i,0],self.bounds[j,0])) else 0.
                if v>.01:
                    contacts.append([p.id,q.id,round(v,4)])
                gap=self.solids[i].min_gap(self.solids[j],4.)
                if gap<4:
                    self.report["parts"][q.id]["neighbors"].append(p.id)
                    metrics["neighbors"].append(q.id)
        self.report["contacts"]=contacts
        self.report["sampledVertices"]=len(points)
        self.report["mountingPads"]=sum(len(m["pads"]) for m in self.mounts.values())
        self.report["perSet"]={m:dict(items=sum(p.mark in (m,BOTH) for p in self.pieces),
                printable=sum(p.mark in (m,BOTH) and p.printable for p in self.pieces)) for m in MARKS}
        self.report["noBacking"]=[k for k,r in self.mounts.items() if r.get("supportedPct",100)<60]
        self.report["thin"]=[k for k,r in self.report["parts"].items() if r["wall"] and
                            (r["wall"]["minimum"]<1 or r["wall"]["p05"]<1.15 or r["wall"]["folded"])]
        self.report["intrusions"]=[k for k,r in self.report["parts"].items() if r["verticesInside"] or r.get("intersectionVolume",0)>.01]
        print("rest",self.report["contacts"][:15],"body",self.report["intrusions"],"walls",self.report["thin"],
              "backing",self.report["noBacking"],flush=True)

    def travel(self,label,group,pose,steps,*,mobility=False,body=False,skip=None,link=None,deform=None):
        """Check every moving link against the fixed scene and other moving links."""
        moving=[i for i,p in enumerate(self.pieces) if group(p) and not (skip and skip(p))]
        if not moving:
            raise ValueError("No parts selected for "+label)
        keep=np.asarray([i for i,p in enumerate(self.pieces) if i not in moving and not (skip and skip(p))])
        fixed=self.bounds[keep]
        rear=label=="rear"
        first={}
        clashes=[]
        min_open=[]
        near=None
        steps=list(steps)
        if rear:
            from controls import cord_mesh,route
            self.report["pulls"]={}
            for opening in [True,False]:
                paths=[route(self.reg.fit,opening,d) for d in steps]
                lengths=np.array([p.length for p in paths])
                if (opening and (np.diff(lengths)>=0).any()) or (not opening and (np.diff(lengths)<=0).any()):
                    raise ValueError("Direction reversal on pull line.")
                self.report["pulls"]["open" if opening else "close"]=dict(
                    travel=round(float(np.ptp(lengths)),2),
                    sleeve=round(float(np.linalg.norm(np.diff(paths[0].sleeve,axis=0),axis=1).sum()),2),
                    leadToTab=round(paths[0].lead_to_tab,2),
                    aroundEyes=round(paths[0].extra_stock,2),
                    handDraw=round(paths[0].hand_draw(float(np.ptp(lengths)),opening),2),
                    fixedThroat=paths[0].sleeve[0].round(2).tolist(),
                    centers=paths[0].sleeve[::7].round(2).tolist(),
                    minSleeveBend=round(min(float(p.bend) for p in paths),2),
                    minLever=round(min(p.lever for p in paths),2),minWrap=round(min(p.wrap for p in paths),2),
                    maxWrap=round(max(p.wrap for p in paths),2),maxLead=round(float(lengths.max()),2))
        for d in steps:
            temp=[]
            trouble=[]
            clear=[]
            moving_bounds=[]
            body_points=[]
            def contact(p,q,a,b):
                if not matches(p,q):return
                v=overlaps(a,b)
                if v>.01:
                    trouble.append((p.id,q.id,round(v,3)))
                    first.setdefault(p.id+" / "+q.id,d)
            for i in moving:
                p=self.pieces[i]
                bent=deform(p,d) if deform else None
                if bent is not None:
                    shape=solid(bent)
                    key=link(p) if link else p.id
                    points=bent.vertices
                elif rear and p.movement=="cord":
                    mesh=cord_mesh(self.reg.fit,p,d)
                    shape=solid(mesh)
                    key=p.id
                    points=mesh.vertices
                else:
                    mat=pose(p,d)
                    shape=self.solids[i].transform(mat[:3])
                    key=link(p) if link else (p.side if rear else "")
                    if body:
                        points=trimesh.transform_points(p.mesh.vertices,mat)
                box=np.asarray(shape.bounding_box()).reshape((2,3))
                if rear and p.movement=="wing" and p.side=="left":
                    clear.append(box[0,0]*2)
                for j in keep[candidates(fixed,box)]:
                    contact(p,self.pieces[j],shape,self.solids[j])
                if moving_bounds and (rear or link or deform):
                    for j in candidates(np.asarray(moving_bounds),box):
                        other,other_solid,other_key=temp[j]
                        if key!=other_key:
                            contact(p,other,shape,other_solid)
                moving_bounds.append(box)
                temp.append((p,shape,key))
                if body:
                    body_points.append(points)
            if body:
                # All posed assembly vertices, batched. A nearest point alone
                # cannot establish which side of a concavity the point lies on.
                batch=np.vstack(body_points)
                dist,ids=self.tree.query(batch,distance_upper_bound=80.,workers=6)
                candidate=float(dist.min())
                if np.isfinite(candidate):
                    near=candidate if near is None else min(near,candidate)
                close=np.flatnonzero(dist<10)
                if len(close):
                    interior=close[self.body.contains(batch[close])]
                    total=np.cumsum([len(points) for points in body_points])
                    for i in np.unique(np.searchsorted(total,interior,side="right")):
                        p=temp[i][0]
                        trouble.append((p.id,"body",None))
                        first.setdefault(p.id+" / body",d)
            if clear:
                min_open.append([d,round(float(min(clear)),2)])
            if trouble:
                clashes.append(dict(at=d,hits=trouble))
        result=dict(samples=steps,firstContact=first,contacts=clashes,
                    minSampledBodyDistance=round(near,2) if near is not None else None)
        if min_open:
            result["span"]=min_open
        self.report["mobility" if mobility else "sweeps"][label]=result
        print(label,len(steps),"stations",len(clashes),"with hits",list(first.items())[:7],
              "last span",min_open[-1:] if min_open else None,flush=True)

    def check_poses(self,step):
        reg=self.reg
        for group,key,label in (("wing","rear_open_degrees","rear"),("visor","visor_open_degrees","visor")):
            limit=reg.fit.a[key]
            self.travel(label,lambda p:p.movement==group or (group=="wing" and p.movement=="cord"),lambda p,d:movement(reg,p,d),
                        sorted(set(range(0,limit+1,step))|{limit}),body=True)
        self.travel("apron",lambda p:p.movement=="access",lambda p,d: transform_matrix((0,-d,0)),
                    range(0,181),body=True)

    def motion_studies(self):
        from mobility import advanced
        f=self.reg.fit
        rot=trimesh.transformations.rotation_matrix
        turn=lambda deg,axis,center:rot(math.radians(deg),axis,center)
        helmet=lambda p:p.region=="Helmet"
        for sign in (1,-1):
            self.travel("head "+("left" if sign==1 else "right"),helmet,
                  lambda p,d:turn(sign*d,[0,0,1],[0,f.head_y,f.eye-40]),range(0,61),mobility=True)
        self.travel("look down",helmet,lambda p,d:turn(d,[1,0,0],[0,f.head_y,f.eye-39]),
                    range(0,31),mobility=True)
        for sign,side in SIDES.items():
            arm=f.arm[sign]
            elbow=arm@np.array([0,0,-f.arm_info[side]["upper_mockup"],1])
            knee=f.mm["knee_height_"+side]
            s=f.section(knee,"leg",sign)
            self.travel(f"{side} shoulder reach",lambda p:p.side==side and p.region in
                        ("Shoulders","Upper arms","Elbows","Forearms","Hands"),
                        lambda p,d:turn(-d,[1,0,0],arm[:3,3]),range(0,91),mobility=True)
            self.travel(f"{side} elbow",lambda p:p.side==side and p.region in ("Forearms","Hands"),
                        lambda p,d:turn(-d,[1,0,0],elbow[:3]),range(0,126),mobility=True)
            def knit_knee(p,d):
                if p.id.startswith(("C-KN01-","C-KN02-")):
                    return pose_split_panel(p,f,self.reg.fit.body(),d)
                return None
            self.travel(f"{side} knee",lambda p:p.side==side and
                        (p.region in ("Shins","Boots") or p.id in ("C-KN01-"+p.side[0].upper(),"C-KN02-"+p.side[0].upper())),
                        lambda p,d:turn(d,[1,0,0],[s['cx']*sign,s['cy'],knee]),
                        range(0,101),mobility=True,deform=knit_knee)
            self.travel(f"{side} stride",lambda p:p.side==side and p.region in ("Thighs","Knees","Shins","Boots"),
                        lambda p,d:turn(-d,[1,0,0],[s['cx']*sign,20,f.joint]),range(0,51),mobility=True)

        advanced(self)

    def finish(self):
        r=self.report
        fail=bool(r["contacts"] or r["intrusions"] or r["thin"] or r["noBacking"]
                  or any(m["contacts"] for m in r["sweeps"].values()) or any(m["contacts"] for m in r["mobility"].values()))
        r["restAndMechanisms"]=("review" if fail else "no sampled interference")
        r["shapeId"]=shape_id(self.reg)
        save_json(OUT/"assembly-check.json",r)
        save_json(OUT/"mounts.json",self.mounts)
        return fail


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step",type=int,choices=range(1,11),default=1)
    parser.add_argument("--skip-mobility",action="store_true")
    args=parser.parse_args()
    check=Check(assembly())
    check.at_rest()
    check.check_poses(args.step)
    if not args.skip_mobility:
        check.motion_studies()
    raise SystemExit(int(check.finish()))
