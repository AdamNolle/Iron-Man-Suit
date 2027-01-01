"""C1 stand-free reverse donning study. All coordinates are in millimeters.

Hands hold the textile slings. The stationary outer torso stays open throughout
the lift. A separate study covers wing movement, the eyelets, and the wearer
reaching for the four release ends. A sampled kinematic path cannot establish
balance, grip, tissue compression, fatigue or emergency exit under load.
"""
import math
import time
from pathlib import Path
import igl
import manifold3d as md
import numpy as np
import trimesh

from assembly import assembly, movement, shape_id
from controls import cord_mesh
from check_assembly import solid
from fitting import OUT, PRIVATE, SIDES, save_json, smoothstep
from geometry import BOTH, MARKS
from hardware import SHIRT_LIGHT
from reach import norm, unit

SHELLS=("Chest","Reactor","Entry","Back")
SHIRT_PADS=tuple("C-S"+n+"-"+side for n in ("40","41","46") for side in "LR")
WORN=(*SHIRT_LIGHT,"C-Q01","C-Q02","C-Q05","C-Q09",*SHIRT_PADS)
START=500
FOREARM_PHASE=20
ANCHOR=np.array([282.,55.,-42.])
HOLD=180.
PHASES=(("Approach",500),("Draw",180),("Seat",0),("Neutral",0))


def pickup(back):
    return np.interp(back,[0,50,110,180,240,410,500],[0,55,142,185,205,205,180])


def grip_path(back,sign):
    # The reference station is 14 mm outside the slot at the rounded
    # shoulder of the textile. The grip center stays on one 180 mm radius.
    d=smoothstep((np.asarray(back)-15)/335)
    x=np.interp(d,[0,1],[np.sqrt(HOLD**2-47**2-68**2),110])
    y=np.interp(d,[0,1],[-68,33])
    z=np.sqrt(HOLD**2-x*x-y*y)
    return (np.stack((x,y,z),axis=-1)+ANCHOR)*[sign,1,1]


def arm_points(f,back,sign,outer=False):
    side=SIDES[sign]
    dim=lambda key:f.mm[key+"_"+side]
    palm=min(dim("palm_length"),dim("hand_length")-dim("middle_length"))
    a,b=dim("upper_arm"),dim("forearm")+.62*palm
    x=f.arm_root if outer else f.shoulder
    S=np.column_stack((np.full(len(back),sign*x),13+back,f.shoulder_height-f.waist+pickup(back)))
    G=grip_path(back,sign)
    delta=G-S
    length=norm(delta)
    aim=unit(delta)
    n=np.array([sign,0.,0.])
    outward=unit(n-(aim@n)[:,None]*aim)
    lateral=np.cross(aim,outward)*sign
    along=(a*a-b*b+length**2)/(2*length)
    h=np.sqrt(np.maximum(0,a*a-along**2))
    angle=np.degrees(np.arccos(np.clip((length**2-a*a-b*b)/(2*a*b),-1,1)))
    phase=math.radians(FOREARM_PHASE)
    E=S+along[:,None]*aim+h[:,None]*(outward*math.cos(phase)+lateral*math.sin(phase))
    return S,E,G,angle,a+b-length,a,b


def entry_arm(f,back=START):
    """Pose a separate display copy. The collision screen uses link gauges."""
    pts=f.aligned.copy()
    X,Y,Z=f.aligned.T
    for sign,side in SIDES.items():
        S,E,G,*_,upper,lower=arm_points(f,np.array([back]),sign)
        origin=np.array([sign*f.shoulder,13.,f.shoulder_height])
        u=X*sign-f.shoulder
        q=(u>-40)&(Z>f.shoulder_height-188)
        extent=u[q]
        lines=f.aligned[q]-origin
        # Remove scanner drift by interpolation of the measured arm sections.
        stations=np.linspace(25,upper+f.mm["forearm_"+side],18)
        centers=[]
        for t in stations:
            strip=lines[np.abs(extent-t)<10,1:]
            centers.append((strip.min(axis=0)+strip.max(axis=0))/2)
        for k,c in enumerate(np.array(centers).T):
            lines[:,k+1]-=np.interp(extent,stations,c)
        axis=unit(E[0]-S[0])
        fore=unit(G[0]-E[0])
        ref=np.array([sign,0.,0.])
        shoulder=trimesh.geometry.align_vectors(ref,axis)[:3,:3]
        forearm=trimesh.geometry.align_vectors(axis,fore)[:3,:3]@shoulder
        high=origin+lines@shoulder.T
        low=origin+axis*upper+(lines-ref*upper)@forearm.T
        blend=smoothstep((extent-upper+27)/54)
        shaped=high+(low-high)*blend[:,None]
        weight=smoothstep((extent+40)/100)*smoothstep((Z[q]-f.shoulder_height+188)/69)
        pts[q]+=(shaped-pts[q])*weight[:,None]
    return trimesh.Trimesh(pts,f.faces,process=False)


def open_torso(reg):
    objects=[]
    f=reg.fit
    for p in reg.parts.values():
        if p.region not in SHELLS or p.id in WORN or p.mount=="carry":continue
        m=(cord_mesh(f,p,f.a["rear_open_degrees"]) if p.movement=="cord"
           else p.mesh.copy().apply_transform(movement(reg,p)))
        objects.append((p,m))
    return objects


def positions(reg):
    frames=[]
    for name,back in PHASES:
        offsets={}
        for sign,arm in SIDES.items():
            p=reg.parts["C-G49-"+arm[0].upper()]
            point=grip_path(back,sign)+[0,0,reg.fit.waist]
            delta=point-p.mesh.bounds.mean(axis=0)
            offsets[p.id]=np.round(delta,3).tolist() if name!="Neutral" else [0.,0.,0.]
        frames.append(dict(form=name,back=back,rise=float(pickup(back)),grips=offsets))
    return frames


def preworn_band(reg,mark=None):
    """Wear the independent scales before entering. Both sets share the base."""
    return tuple(p.id for p in reg.parts.values()
                 if p.region=="Abdomen" and (mark is None or p.mark in (BOTH,mark)))


def limb_screen(reg,parts,back,coarse):
    # Query both possible sets simultaneously. A lower bound on clearance to
    # their union also clears either mark when worn individually.
    f=reg.fit
    shell=trimesh.util.concatenate([m for p,m in parts])
    vertices=np.asfortranarray(shell.vertices-[0,0,f.waist])
    faces=np.asfortranarray(shell.faces)
    ids=np.repeat([p.id for p,m in parts],[len(m.faces) for p,m in parts])
    tree=igl.AABB()
    tree.init(vertices,faces)
    preworn=(*WORN,*preworn_band(reg))
    fixed=trimesh.util.concatenate([reg.parts[k].mesh for k in preworn])
    pad_v=np.asfortranarray(fixed.vertices-[0,0,f.waist])
    pad_f=np.asfortranarray(fixed.faces)
    pad_ids=np.repeat(preworn,[len(reg.parts[k].mesh.faces) for k in preworn])
    frame=igl.AABB()
    frame.init(pad_v,pad_f)
    shift=np.column_stack((np.zeros(len(back)),back,pickup(back)))[:,None,:]
    def minimum(probes,radii,query=tree,v=vertices,t=faces,keys=ids):
        d,idx,_=query.squared_distance(v,t,np.asfortranarray(probes.reshape(-1,3)))
        gaps=np.sqrt(d).reshape(probes.shape[:-1])-radii
        low=np.unravel_index(gaps.argmin(),gaps.shape)
        return round(float(gaps[low]),2),str(keys[idx.reshape(gaps.shape)[low]]),float(back[low[0]])
    results=[]
    for sign,side in SIDES.items():
        dim=lambda key:f.mm[key+"_"+side]
        for outer in (False,True):
            S,E,G,angle,extension,a,b=arm_points(f,back,sign,outer)
            # Bare hands only. The wrist scale uses full tape width and the
            # distal grip gauge encloses the parked G49 print in all directions.
            upper=dim("arm_flexed")/(2*np.pi)+2
            lower=dim("forearm_loop")/(2*np.pi)+2
            wrist=dim("wrist_width")/2+2
            hand=max(.5*dim("hand_depth")+10,32.)
            u=np.linspace(0,1,22 if coarse else 81)
            top=S[:,None,:]+(E-S)[:,None,:]*u[None,:,None]
            low=E[:,None,:]+(G-E)[:,None,:]*u[None,:,None]
            radii=np.r_[np.full(len(u),upper),np.interp(u*b,[0.,dim("forearm_peak"),dim("forearm"),b],
                                                                [lower,lower,wrist,hand])]
            all_probes=np.concatenate((top,low),axis=1)
            gap,near,station=minimum(all_probes,radii)
            pad_gap,pad,pad_at=minimum(all_probes-shift,radii,frame,pad_v,pad_f,pad_ids)
            if pad_gap<gap:
                gap,near,station=pad_gap,pad,pad_at
            # Test the free run of a 25 mm strap outside the slot transition.
            base=ANCHOR*[sign,1,1]
            web=base+(G-base)[:,None,:]*np.linspace(.07,1.,35)[None,:,None]
            strap,neighbor,loc=minimum(web,13.)
            pad_web,pad_adj,pad_loc=minimum(web-shift,13.,frame,pad_v,pad_f,pad_ids)
            if pad_web<strap:
                strap,neighbor,loc=pad_web,pad_adj,pad_loc
            if not np.allclose(norm(G-base),HOLD,atol=1e-5):raise ValueError("Carry tab length changed.")
            ok=(min(gap,strap)>3 and extension.min()>10 and angle.max()<=125
                and (E[:,0]*sign>f.shoulder-30).all() and (E[:,1]<S[:,1]+160).all())
            results.append(dict(side=side,axis="outboard" if outer else "tape proxy",
                                shoulderPad=pad,padGap=pad_gap,padAt=pad_at,padToWeb=pad_web,
                                smallest=gap,nearest=near,atBack=station,web=strap,webNear=neighbor,webAt=loc,
                                maxBend=round(float(angle.max()),2),minExtensionReserve=round(float(extension.min()),2),
                                passed=bool(ok),stations=[dict(back=int(y),shoulder=s.round(1).tolist(),
                                elbow=e.round(1).tolist(),grip=g.round(1).tolist()) for y,s,e,g in zip(back,S,E,G)]))
            print("carry",side,outer,gap,near,strap,neighbor,round(float(angle.max()),2),bool(ok),flush=True)
    return results

def report(reg,quick=False):
    parts=open_torso(reg)
    f=reg.fit
    shells={mark:solid(trimesh.util.concatenate([m for p,m in parts if p.mark in (mark,BOTH)]))
            for mark in MARKS}
    # Replace only the extended arms of the aligned copy with two-link
    # gauges. Retain the hips, head, shoulder seat and underarm stations.
    body=solid(trimesh.Trimesh(f.aligned,f.faces,process=False))
    for sign in SIDES:
        x=f.shoulder if sign==1 else -f.shoulder-1300
        body=body-md.Manifold.cube((1300,1000,1100)).translate([x,-500,f.shoulder_height-170])
    if body.status()!=md.Error.NoError or body.is_empty():raise ValueError("Core body clip failed")
    modules=solid(trimesh.util.concatenate([reg.parts[k].mesh for k in WORN]))
    skin=float(modules.min_gap(body,40.))
    band={mark:solid(trimesh.util.concatenate([reg.parts[k].mesh for k in preworn_band(reg,mark)]))
          for mark in MARKS}
    band_skin={mark:round(float(part.min_gap(body,40.)),3) for mark,part in band.items()}
    results=[]
    back=np.array(sorted(set(range(0,START+1,25 if quick else 5))|{b for _,b in PHASES},reverse=True))
    arms=limb_screen(reg,parts,back,quick)
    for i,y in enumerate(back):
        offset=[0,float(y),float(pickup(y))]
        model=body.translate(offset)
        light=modules.translate(offset)
        clearance={mark:round(float(m.min_gap(model,25.)),3) for mark,m in shells.items()}
        pod={mark:round(float(m.min_gap(light,25.)),3) for mark,m in shells.items()}
        dressed={k:b.translate(offset) for k,b in band.items()}
        waist={k:round(float(m.min_gap(dressed[k],25.)),3) for k,m in shells.items()}
        distance={k:min(clearance[k],pod[k],waist[k]) for k in shells}
        review={}
        if min(distance.values())<2.:
            for p,m in parts:
                s=solid(m)
                g=min(s.min_gap(model,2.),s.min_gap(light,2.),
                      *(s.min_gap(b,2.) for mark,b in dressed.items() if p.mark in (BOTH,mark)))
                if g<2:review[p.id]=round(g,3)
        results.append(dict(phase="lift" if y>=180 else "seat",sample=i,back=int(y),
                            rise=round(offset[2],2),gap=distance,lamp=pod,skin=clearance,band=waist,review=review))
        if i%10==0:print("lift",i,clearance,pod,waist,flush=True)
    smallest={k:min(v["gap"][k] for v in results) for k in MARKS}
    clear=min(skin,*smallest.values(),*band_skin.values())>=2. and all(a["passed"] for a in arms)
    print("clearance",smallest,"bib",round(skin,2),"passed",clear,flush=True)
    return dict(revision="C1",shapeId=shape_id(reg),opening=f.a["rear_open_degrees"],start=START,frames=positions(reg),
                regions=(*SHELLS,"Power","Abdomen"),objects=len(parts),
                onShirt=(*WORN,*preworn_band(reg)),shirtPads=SHIRT_PADS,arms=arms,lightToSkin=round(skin,3),
                bandToSkin=band_skin,bandToShell={k:min(v["band"][k] for v in results) for k in MARKS},
                lightToShell={k:min(v["lamp"][k] for v in results) for k in MARKS},
                smallest=smallest,samples=results,cap=25,coarse=quick,passed=clear,hold=HOLD,
                limits="Static distances capped at 25 mm. Arm and free strap probes replace the scan arms. "
                       "The worn envelope includes the light bib, supply, S40/S41 shoulder pads and S46 returns and separate abdominal and lumbar band. "
                       "No grab force, balance, textile stretch, snagging or physical release was tested.")


if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--quick",action="store_true")
    cli.add_argument("--out",type=Path,default=OUT)
    args=cli.parse_args()
    if not args.out.resolve().is_relative_to(PRIVATE.resolve()):cli.error("Use a private output directory.")
    t=time.monotonic()
    r=report(assembly(detailed=not args.quick),args.quick)
    save_json(args.out/("entry-trial.json" if args.quick else "entry.json"),r)
    print("elapsed",round(time.monotonic()-t,1),flush=True)
    raise SystemExit(int(not r["passed"]))
