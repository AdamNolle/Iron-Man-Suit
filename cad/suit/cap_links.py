"""Two removable, soft travel retainers per cap. Never a restraint or lift sling.

Anchor recovery uses actual through-hole boundaries. Sample the free spans
on both sides with their respective link transformations. The fabric loops
at their ends, forces and wearer response need a supervised paper trial.
"""

import math
import numpy as np
import igl
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector

from fitting import SIDES, smoothstep
from stitches import Geometry
from visor_grip import point, norm

STEP = .5
MOUTH = 4.5
HARD = 3.
BODY = 5.
SEPARATION = 6.


def front_site(reg, part):
    """Identify the outer shoulder eye, independent of registration order."""
    outline=reg.parts[part].mesh.metadata["outline"]
    _, lower, _, upper=outline.bounds
    upper_band=upper-(upper-lower)*.3
    rows=[]
    for number,pair in enumerate(reg.details[part]["ports"],1):
        outer,axial=np.asarray(pair["cuts"][0]).mean(axis=0)
        if outer>0. and axial>=upper_band:
            rows.append((axial,number))
    if not rows:
        raise ValueError("No proximal outer shoulder guide on "+part)
    return max(rows)[1]


def guides(geo,mark,side):
    suffix=side[0].upper()
    reg=geo.reg

    def eye(key,site,which):
        part=key+"-"+suffix
        pair=reg.details[part]["ports"][site-1]
        hole=geo.eyes(part,pair)[0]
        outer=which=="upper"
        origin=hole.outermost if outer else hole.innermost
        center=origin+hole.axis()*MOUTH*(1. if outer else -1.)
        return dict(link=which,part=part,site=site,hole=1,face="outer" if outer else "inside",
                    center=center.tolist())

    biceps=mark+"-U10A2"
    return {
        "Front": [eye(biceps,front_site(reg,biceps+"-"+suffix),"upper"),eye("C-S01",3,"cap")],
        "Rear": [eye("C-U01A2",3,"upper"),eye("C-S02",4,"cap")],
    }


class Surface:
    def __init__(self,vertices,faces):
        self.v=np.asfortranarray(vertices,dtype=float)
        self.f=np.asfortranarray(faces,dtype=np.int64)
        self.tree=igl.AABB()
        self.tree.init(self.v,self.f)

    def gap(self,points):
        sq=self.tree.squared_distance(self.v,self.f,np.asfortranarray(points))[0]
        # A point on a line is never more than half a step from a sample.
        return float(np.sqrt(sq.min())-.5*STEP)


def range_surface(pieces):
    if not pieces:
        raise ValueError("Missing shoulder geometry")
    mesh=trimesh.util.concatenate([p.mesh for p in pieces])
    return Surface(mesh.vertices,mesh.faces)


def make_skin(f,sign):
    arm=f.arm[sign]
    body=f.body()
    points=np.asarray(body.vertices)
    uv=(points-arm[:3,3])@arm[:3,:3]
    down=-uv[:,2]
    w=smoothstep((points[:,0]*sign-f.arm_root+124.)/87.)
    w*=smoothstep((down+123.)/49.)*smoothstep((175.-np.abs(uv[:,0]))/45.)
    w=w[:,None]
    mix=smoothstep((down-f.arm_info[SIDES[sign]]["upper_mockup"]+38.)/76.)[:,None]
    keep=np.flatnonzero(w.ravel()>0.)

    def inside(stage,samples):
        moved=points.copy()
        group=points[keep]
        def turn(k):
            m=stage[k]
            return group@m[:3,:3].T+m[:3,3]
        moved[keep]+=w[keep]*((1.-mix[keep])*turn("upper")+mix[keep]*turn("lower")-group)
        # Restrict triangles to a padded rectangle in Y/Z, preserving
        # both sides along X to keep the parity test valid.
        data=np.vstack(samples)
        bottom=data.min(axis=0)[1:]-35.
        top=data.max(axis=0)[1:]+35.
        faces=np.asarray(body.faces)
        yz=moved[:,1:]
        low=np.all(yz[faces].max(axis=1)>=bottom,axis=1)
        high=np.all(yz[faces].min(axis=1)<=top,axis=1)
        faces=faces[low&high]
        if not len(faces):
            return [35.]*len(samples)
        mesh=trimesh.Trimesh(moved,faces,process=False)
        mesh.remove_unreferenced_vertices()
        query=Surface(mesh.vertices,mesh.faces)
        parity=RayMeshIntersector(mesh)
        mid=np.stack([line[len(line)//2] for line in samples])
        _,ray,_=parity.intersects_location(mid,np.tile([float(sign),0.,0.],(len(samples),1)),
                                            multiple_hits=True)
        counts=np.bincount(ray,minlength=len(samples))
        return [-1. if c%2 else min(35.,query.gap(line)) for c,line in zip(counts,samples)]
    return inside


def retainer_trial(reg,mark,sign,groups,road):
    anchors=guides(Geometry(reg),mark,SIDES[sign])
    skin=make_skin(reg.fit,sign)
    results={name:[] for name in anchors}
    narrowest=float("inf")
    # Each link keeps its spatial tree in the part frame. Take the line
    # endpoints back through that link instead of re-meshing the armor.
    trees={link:range_surface(items) for link,items in groups.items()}
    for pose in road:
        lines=[]
        lengths=[]
        for pair in anchors.values():
            a,b=[point(pose[r["link"]],np.array(r["center"])) for r in pair]
            d=float(norm(a-b))
            lengths.append(d)
            lines.append(np.linspace(a,b,1+math.ceil(d/STEP)))
        soft=skin(pose,lines)
        separation=float(norm(lines[0][:,None,:]-lines[1][None,:,:]).min()-STEP)
        narrowest=min(narrowest,separation)
        for (name,rows),line,length,gap in zip(results.items(),lines,lengths,soft):
            def distance(k,surface):
                if k=="fixed":
                    pts=line
                else:
                    m=pose[k]
                    pts=(line-m[:3,3])@m[:3,:3]
                return surface.gap(pts)
            score,key=min((distance(k,t),k) for k,t in trees.items())
            rows.append(dict(step=pose["stage"],length=round(length,3),hard=round(score,3),
                             partGroup=key,body=round(gap,3)))
    summary={}
    for name,rows in results.items():
        lengths=[r["length"] for r in rows]
        summary[name]=dict(ends=anchors[name],minimum=min(lengths),maximum=max(lengths),
                           excursion=round(max(lengths)-min(lengths),3),
                           minimumHard=min(r["hard"] for r in rows),minimumBody=min(r["body"] for r in rows),
                           samples=rows)
    passed=narrowest>=SEPARATION and all(x["minimumHard"]>=HARD and x["minimumBody"]>=BODY
                                        for x in summary.values())
    return dict(routes=summary,mouthMm=MOUTH,combinedDiameterMm=4.,freeSpanStepMm=STEP,
                centerReserveMm={"otherLead":SEPARATION,"printed":HARD,"body":BODY},
                minimumApart=round(narrowest,3),passed=bool(passed))
