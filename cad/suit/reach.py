"""Provisional solo-control reach study. Write fitted coordinates only to the local workshop.

This screens a family of elbow positions and clearance envelopes. It cannot establish
what the wearer can reach, how much force a buckle takes or whether the rig will release.
"""
import json
import math
from dataclasses import dataclass, replace
import numpy as np
import igl
import trimesh
from assembly import assembly
from fitting import OUT, SIDES, save_json
from controls import route
from geometry import MARKS, BOTH

EXCLUDE = {"Shoulders", "Upper arms", "Elbows", "Forearms", "Hands"}
EPS=1e-8
PHASES=np.deg2rad(np.arange(-85,86,5))


def norm(v):
    return np.linalg.norm(v,axis=-1)


def unit(v):
    return v / np.maximum(EPS,norm(v))[...,None]


@dataclass
class Target:
    key:str
    title:str
    point:np.ndarray
    normal:np.ndarray
    stroke:float
    code:str
    cord:float=0.
    center_grip:np.ndarray|None=None


def controls(reg,sign,mark):
    letter=SIDES[sign][0].upper()
    f=reg.fit
    for key,title,yaw,travel in [
            ("G53","Shoulder buckle",24,0),("G54","Red lower peel",33,35),
            ("G51","Ribbed OPEN",29,1),("G52","Smooth CLOSE",29,1),
            ("P16","Apron tab",9,40),("P17","Belt buckle",75,0),
            ("Q07","Power off",-49,0),("Q08","Mode button",-49,0),
            ("H10","Peel visor",0,30)]:
        twin=key not in ("Q07","Q08","H10")
        pid=(mark if key=="H10" else "C")+"-"+key+("-"+letter if twin else "")
        mesh=reg.parts[pid].mesh
        theta=math.radians(yaw*(sign if twin else 1))
        direction=np.array([math.sin(theta),-math.cos(theta),0.])
        center=mesh.bounds.mean(axis=0)
        center_grip=None
        if key=="P16":
            center=mesh.vertices[mesh.vertices[:,2]>=mesh.bounds[1,2]-15].mean(axis=0)+direction*1.5
        elif key=="H10":
            # Lowest mask edge. Hands work on the rim, clear of eye openings.
            rim=mesh.vertices[mesh.vertices[:,2] < mesh.bounds[0,2]+14]
            def position(x):
                distance=abs(rim[:,0]-x*sign)+.12*(rim[:,2]-rim[:,2].min())
                return rim[distance.argmin()]-[0.,5.,0.]
            # The inner shoulder axis makes crossing toward midline difficult.
            # Test lateral rim with bare hands and a central lift with the cuff on.
            center=position(52)
            center_grip=position(7)
        else:
            center+=direction*((mesh.vertices-center)@direction).max()
        stroke=0.
        if key in ("G51","G52"):
            a,b=[route(f,key=="G51",deg) for deg in [0,f.a["rear_open_degrees"]]]
            stroke=abs(a.length-b.length)
            lead=(a.tail[-1]-a.tail[0])*[sign,1,1]
            lead*=1+6/norm(lead)
            # The grip direction is angled to the first free lead. A straight
            # hand displacement must be longer than the change at the horn.
            projection=float(lead@direction)
            travel=math.sqrt(projection**2+stroke**2+2*norm(lead)*stroke)-projection
        yield Target(pid,title,center,direction,travel,key,stroke,center_grip)


class Surfaces:
    def __init__(self,reg,mark,omit=()):
        parts=[p for p in reg.parts.values() if p.mark in (BOTH,mark) and
               p.mount not in omit and p.region not in EXCLUDE and (p.region not in ("Shins","Boots","Knees"))]
        mesh=trimesh.util.concatenate([p.mesh for p in parts])
        self.names=np.repeat([p.id for p in parts],[len(p.mesh.faces) for p in parts])
        self.v=np.array(mesh.vertices,order='F')
        self.f=np.array(mesh.faces,order='F')
        self.bvh=igl.AABB()
        self.bvh.init(self.v,self.f)

    def gaps(self,points,radii):
        count=points.shape[:-1]
        d,face,_=self.bvh.squared_distance(self.v,self.f,np.asfortranarray(points.reshape(-1,3)))
        return np.sqrt(d).reshape(count)-radii,self.names[face].reshape(count)


def sweep(f,space,sign,target,case):
    arm=SIDES[sign]
    def m(key):return f.mm[key+"_"+arm]
    upper=f.arm_info[arm]["upper_mockup"]
    lower=f.arm_info[arm]["lower_mockup"]
    glove=case=="sleeves"
    if glove and target.center_grip is not None:
        target=replace(target,point=target.center_grip)
    S=f.arm[sign][:3,3].copy()
    if case=="inset": S[0]=sign*f.shoulder
    hand=min(m("palm_length"),m("hand_length")-m("middle_length"))
    hook=target.code in ("P16",)
    lower_grip=lower+(hand+.40*m("index_length") if hook else hand*(.80 if target.code=="H10" else .58))
    stroke=np.linspace(0,target.stroke,1+math.ceil(target.stroke/10))
    grip=target.point[None,:]+(stroke+((33 if glove else 22) if hook else (64 if glove else 40)))[:,None]*target.normal
    Sp=grip-S
    d=norm(Sp)
    axis=unit(Sp)
    along=(upper**2-lower_grip**2+d**2)/(2*d)
    h=np.sqrt(np.maximum(upper**2-along**2,0))
    angle=np.degrees(np.arccos(np.clip((d**2-upper**2-lower_grip**2)/(2*upper*lower_grip),-1,1)))
    n=np.array([sign,0.,0.])
    outward=unit(n-(axis@n)[:,None]*axis)
    swing=np.cross(axis,outward)*sign
    bend=outward[:,None,:]*np.cos(PHASES)[None,:,None]+swing[:,None,:]*np.sin(PHASES)[None,:,None]
    E=(S+along[:,None]*axis)[:,None,:]+h[:,None,None]*bend
    # Look for one continuous elbow branch for the whole stroke. Don't put
    # it through the torso or turn it far behind the shoulder.
    usable=(E[:,:,0]*sign>f.shoulder-45)&(E[:,:,1]<S[1]+110)&(E[:,:,2]<S[2]+50)
    in_reach=(d<upper+lower_grip-1)&(d>abs(upper-lower_grip)+1)
    flags=[]
    if not in_reach.all(): flags.append("span")
    if angle.max()>(105 if glove else 125):flags.append("bend")
    if not usable.all(axis=0).any():flags.append("posture")
    # Closely spaced balls along each link. The upper shoulder seat and
    # fingertips are omitted. Radii are design probes, not body measurements.
    arm_r=max(72,m("arm_flexed")/(2*np.pi)+18) if glove else m("arm_flexed")/(2*np.pi)+2
    fore_r=max(63,m("forearm_loop")/(2*np.pi)+17) if glove else m("forearm_loop")/(2*np.pi)+2
    wrist_r=m("wrist_width")*.5+(19 if glove else 2)
    palm_r=50 if glove else m("hand_depth")*.5+10
    x=np.linspace(90,upper,1+math.ceil((upper-90)/11))
    y=np.linspace(0,lower_grip,1+math.ceil(lower_grip/11))
    u=S+(E-S)[:,:,None,:]*(x/upper)[None,None,:,None]
    v=E[:,:,None,:]+(grip[:,None,:]-E)[:,:,None,:]*(y/lower_grip)[None,None,:,None]
    radii=np.r_[np.full(len(x),arm_r),np.interp(y,[0,m("forearm_peak"),lower,lower+hand*.55,lower_grip],[fore_r,fore_r,wrist_r,palm_r,(18 if glove else 12) if hook else palm_r])]
    points=np.concatenate((u,v),axis=2)
    gaps,names=space.gaps(points,radii)
    best=gaps.min(axis=(0,2))
    best[~usable.all(axis=0)]=-1e5
    idx=best.argmax()
    low,ball=np.unravel_index(gaps[:,idx].argmin(),gaps[:,idx].shape)
    if best[idx]<3:flags.append("clearance")
    return dict(case=case,hand=arm,cord=round(target.cord,2),id=target.key,code=target.code,title=target.title,
        start=np.round(target.point,1).tolist(),stroke=round(target.stroke,2),
        samples=len(stroke),maxAngle=round(float(angle.max()),1),minAngle=round(float(angle.min()),1),
        extension=round(float(upper+lower_grip-d.max()),1),
        gap=round(float(gaps[low,idx,ball]),1),near=str(names[low,idx,ball]),
        elbow=np.round(E[:,idx],1).tolist(),grip=np.round(grip,1).tolist(),shoulder=S.round(1).tolist(),flags=flags)


def pinch(reg,space,control):
    """22 mm fingertip probes at the two theoretical squeeze ears, without the buckle itself."""
    hip=control.code=="P17"
    box=reg.parts[control.key].mesh
    center=box.bounds.mean(axis=0)
    normal=control.normal
    side=np.array([0.,0.,1.]) if hip else np.array([-normal[1],normal[0],0.])
    radius=11
    half_span=16.5 if hip else 29.25
    probes=np.array([center+side*(half_span+radius)*k+normal*d
                     for k in (-1,1) for d in range(0,41,2)])
    gap,objects=space.gaps(probes,radius)
    return dict(gap=round(float(gap.min()),2),nearest=str(objects[gap.argmin()]),
                probe=radius*2,samples=len(gap))


def examine(reg):
    result={}
    for mark in MARKS:
        space=Surfaces(reg,mark)
        fingers=Surfaces(reg,mark,omit=("hip-release","squeeze"))
        rows=[]
        for sign in SIDES:
            for target in controls(reg,sign,mark):
                results=[sweep(reg.fit,space,sign,target,case) for case in ("plain","inset","sleeves")]
                if target.code in ("P17","G53"):
                    results[0]["ears"]=pinch(reg,fingers,target)
                    print(target.key,"pinch",results[0]["ears"])
                rows.extend(results)
                print(mark,target.key,SIDES[sign]," ".join(f"{r['gap']} at {r['near']} ({r['maxAngle']}) {','.join(r['flags']) or 'ok'}" for r in results),flush=True)
        result[mark]=rows
    return result


def main():
    reg=assembly()
    result=examine(reg)
    save_json(OUT/"reach.json",result)


if __name__=="__main__":
    main()
