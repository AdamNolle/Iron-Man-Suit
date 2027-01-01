"""Test getting between the open leaves, then lowering the arms.

The hood, belt, limb armor and shoulder caps are separate during entry. This is a
geometric mock-up, not evidence of physical reach, tissue compliance or force.
The soft harness, padding, stop straps and the stand require a second physical trial.
"""
from pathlib import Path
import math
import time

import numpy as np
import trimesh

from assembly import assembly, movement
from controls import cord_mesh
from check_assembly import solid
from fitting import OUT, SIDES, save_json, smoothstep
from geometry import BOTH, MARKS
from hardware import SHIRT_LIGHT

SHELLS=("Chest","Reactor","Entry","Back","Abdomen")
# Nominal trial relationship to the wearer, not new body measurements.
DROP=120
SETBACK=80
START=650
ABOVE_HORIZONTAL=25


def entry_arm(f,progress=0,angle=ABOVE_HORIZONTAL):
    """0 = open-arm scan plus abduction, 1 = the neutral workshop proxy.

    Blend positions for center drift, and rotate long bones about the shoulder
    to avoid the large mid-travel shortening from blending coordinates alone.
    """
    end=f.body()
    if progress==1:
        return end
    x,y,z=f.raw.T
    output=(1-progress)*f.raw+progress*end.vertices
    for sign in SIDES:
        w=smoothstep((x*sign-f.shoulder+40)/100)*smoothstep((z-f.shoulder_height+188)/69)
        idx=w>0
        offset=f.raw[idx]-np.array([sign*f.shoulder,13,f.shoulder_height])
        def turn(deg):
            r=trimesh.transformations.rotation_matrix(math.radians(deg*sign),[0,1,0])
            return offset @ r[:3,:3].T
        finish=90-f.a["arm_pose_degrees"]
        current=-angle*(1-progress)+finish*progress
        delta=turn(current)-(1-progress)*offset-progress*turn(finish)
        output[idx]+=w[idx,None]*delta
    return trimesh.Trimesh(output,f.faces,process=False)


def shirt_envelope(reg):
    # A conservative hull fills all through-holes in the lamp and surrounds its screws.
    # The independent lamp moves with the wearer, including during the approach.
    return trimesh.convex.convex_hull(np.vstack([reg.parts[key].mesh.vertices for key in SHIRT_LIGHT]))


def dock_installation(reg):
    objects=[]
    for p in reg.parts.values():
        if p.region not in SHELLS or p.id in SHIRT_LIGHT: continue
        m=(cord_mesh(reg.fit,p,reg.fit.a["rear_open_degrees"]) if p.movement=="cord"
           else p.mesh.copy().apply_transform(movement(reg,p)))
        objects.append((p,m))
    return objects


def report(reg,quick=False):
    f=reg.fit
    parts=dock_installation(reg)
    shells={}
    # Independent manifold components permit exact closest-triangle queries
    # without joining the individual shells or changing their registration.
    for mark in MARKS:
        shells[mark]=solid(trimesh.util.concatenate([m for p,m in parts if p.mark in (mark,BOTH)]))
    groups={k:solid(m) for p,m in parts for k in [p.id]}
    lamp=solid(shirt_envelope(reg))
    results=[]
    def test(kind,step,model,y,z):
        body=model.translate([0,y,z])
        pod=lamp.translate([0,y,z])
        clearance={k:round(float(q.min_gap(body,40.)),3) for k,q in shells.items()}
        light={k:round(float(q.min_gap(pod,40.)),3) for k,q in shells.items()}
        gap_to_skin=round(float(lamp.min_gap(model,40.)),3)
        distance={k:min(clearance[k],light[k]) for k in shells}
        row=dict(phase=kind,sample=int(step),back=round(y,2),rise=round(z,2),gap=distance,
                 lamp=light,skin=clearance,podToSkin=gap_to_skin)
        if min(distance.values())<2:
            problems={}
            for k,s in groups.items():
                g=min(s.min_gap(body,2),s.min_gap(pod,2))
                if g<2:problems[k]=round(g,3)
            row["review"]=problems
        results.append(row)
    print(len(groups),"objects on open torso dock",flush=True)
    model=solid(entry_arm(f))
    for i,y in enumerate(range(START,SETBACK-1,-30 if quick else -10)):
        test("approach",i,model,y,DROP)
    print("approach min",min(min(v["gap"].values()) for v in results),flush=True)
    n=6 if quick else 24
    for i in range(n+1):
        u=1-i/n
        test("settle",i,model,SETBACK*u,DROP*u)
    print("through settle min",min(min(v["gap"].values()) for v in results),flush=True)
    # The torso is now supported at its final height relative to the wearer.
    n=7 if quick else 36
    for i in range(1,n+1):
        test("lower arms",i,solid(entry_arm(f,i/n)),0,0)
    r=dict(opening=f.a["rear_open_degrees"],start=START,drop=DROP,setback=SETBACK,
           armStudyDegrees=ABOVE_HORIZONTAL,regions=SHELLS,objects=len(parts),onShirt=SHIRT_LIGHT,
           lightToSkin=min(v["podToSkin"] for v in results),
           lightToShell={mark:min(v["lamp"][mark] for v in results) for mark in MARKS},
           smallest={mark:min(v["gap"][mark] for v in results) for mark in MARKS},
           samples=results,cap=40,coarse=quick)
    print("lowest surface distance",r["smallest"],flush=True)
    for item in [w for w in results if w.get("review")][:4]:
        print(item,flush=True)
    return r


if __name__=="__main__":
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--quick",action="store_true")
    args=cli.parse_args()
    t=time.monotonic()
    r=report(assembly(),args.quick)
    save_json(OUT/("entry-trial.json" if args.quick else "entry.json"),r)
    print("elapsed",round(time.monotonic()-t,1),flush=True)
    raise SystemExit(int(min(r["lightToSkin"],*r["smallest"].values())<2.))
