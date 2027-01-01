"""Bench test of a separable nape and front cap. All distances in mm.

Translations use complete swept triangle surfaces, including concave
returns. The crossed directions are individual probes, not an assertion
about intermediate angles. No forces, textiles or live wearer are simulated.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import trimesh
from trimesh.collision import CollisionManager

from assembly import VIEW, assembly, finish_form, movement, shape_id
from fitting import OUT, save_json
from geometry import MARKS, BOTH

REAR = ("C-H01-L", "C-H01-R")
# rearward/up from horizontal, forward/up from horizontal. Extra
# travel separates the two modules completely from the head form.
PULLS = {"nape": ((0,180,84), (-5,180,60), (5,180,108)),
         "cap": ((0,-280,334), (0,-285,330), (-8,-232,371))}
LIMITS = {"nape": 1.5, "cap": 3.0}


def shell(moving, delta):
    """Boundary of the translational sweep plus internal starting faces."""
    if not moving.is_watertight or not moving.is_winding_consistent:
        raise ValueError("A closed and consistently wound moving shell is required")
    # Every lateral face comes from a silhouette edge. Include both
    # directions for tangent triangles. Extra internal faces touch
    # actual moving material, so they cannot create spurious conflicts.
    sides = moving.face_normals @ np.asarray(delta)
    a, b = sides[moving.face_adjacency].T
    i, j = moving.face_adjacency_edges[a*b <= 0].T
    n = len(moving.vertices)
    faces = np.vstack((moving.faces, moving.faces+n,
                       np.c_[i,j,j+n], np.c_[i,j+n,i+n]))
    return trimesh.Trimesh(np.vstack((moving.vertices, moving.vertices+delta)),
                           faces, process=False)


def groups(reg, mark, tilt):
    rear, cap, suit = {}, {}, {}
    for k, p in reg.parts.items():
        if p.mark not in (BOTH,mark) or p.mount == "display":
            continue
        if p.region != "Helmet":
            suit[k] = p.mesh
        elif k in REAR:
            rear[k] = p.mesh
        elif p.movement == "visor" and tilt:
            cap[k] = p.mesh.copy().apply_transform(movement(reg,p,tilt))
        else:
            cap[k] = p.mesh
    if set(rear) != set(REAR) or mark+"-H10" not in cap:
        raise ValueError("Helmet membership is incomplete")
    return rear, cap, suit


def fixture(body, others, bottom):
    # All tested motions have nonnegative Z. Retain all complete
    # triangles that can reach the bottom of the swept volume.
    floor = bottom - 80.
    fixed = CollisionManager()
    tri = np.flatnonzero(body.triangles[:,:,2].max(axis=1) >= floor)
    patch = body.submesh([tri],append=True,repair=False)
    fixed.add_object("form",patch)
    for k, mesh in others.items():
        if mesh.bounds[1,2] >= floor:
            fixed.add_object(k,mesh)
    return fixed, patch


def check(moving, fixed, body, delta, group):
    d = np.asarray(delta,dtype=float)
    if d[2] < 0:
        raise ValueError("Downward paths need the entire fixture")
    sweep = shell(moving,d)
    hit, names = fixed.in_collision_single(sweep,return_names=True)
    gap, closest = (0.,None) if hit else fixed.min_distance_single(sweep,return_name=True)
    # Show that the final module lies wholly beyond a separating plane,
    # not just that travel ended at another point inside the helmet.
    unit = d / np.linalg.norm(d)
    beyond = min((moving.vertices+d) @ unit) - max(body.vertices @ unit)
    return dict(delta=delta, angle=round(float(np.degrees(np.arcsin(unit[2]))),1),
                triangles=len(sweep.faces), collision=hit, contacts=sorted(names),
                closest=closest, minimum=round(float(gap),3), beyond=round(float(beyond),2),
                passed=bool(not hit and gap>=LIMITS[group] and beyond>5.))


def views():
    def place(name, fraction):
        return (VIEW[:3,:3]@(np.array(PULLS[name][0])*fraction)).round(7).tolist()
    return dict(order="front-first",rear=list(REAR),frames=[
        dict(nape=place("nape",0),cap=place("cap",0)),
        dict(nape=place("nape",0),cap=place("cap",.18)),
        dict(nape=place("nape",0),cap=place("cap",.56)),
        dict(nape=place("nape",0),cap=place("cap",1)),
        dict(nape=place("nape",.32),cap=None),
        dict(nape=place("nape",1),cap=None)])


def report(reg,synthetic=False):
    body = reg.fit.mesh() if synthetic else reg.fit.body()
    opened = float(reg.fit.a["visor_open_degrees"])
    tests, warnings = [], []
    for mark in MARKS:
        for tilt in (0.,opened):
            rear, cap, suit = groups(reg,mark,tilt)
            for name, pieces, others in (("cap",cap,{**suit,**rear}),("nape",rear,suit)):
                moving = trimesh.util.concatenate(list(pieces.values()))
                test, patch = fixture(body,others,moving.bounds[0,2])
                for slot, delta in enumerate(PULLS[name]):
                    result = check(moving,test,patch,delta,name)
                    row = dict(mark=mark,visor=tilt,stage=name,probe=slot,**result)
                    print(mark,tilt,name,delta,result["minimum"],result["beyond"],
                          result["contacts"] or result["closest"],result["passed"],flush=True)
                    tests.append(row)
                if not tilt:
                    shift = (0,180,0) if name=="nape" else (0,0,395)
                    hit, obstacles = test.in_collision_single(shell(moving,shift),return_names=True)
                    warnings.append(dict(mark=mark,stage=name,delta=shift,collision=hit,
                                         contacts=sorted(obstacles)))
            if not tilt:
                both = trimesh.util.concatenate(list(rear.values())+list(cap.values()))
                obstacles, _ = fixture(body,suit,both.bounds[0,2])
                hit, parts = obstacles.in_collision_single(shell(both,(0,0,395)),return_names=True)
                warnings.append(dict(mark=mark,stage="whole",delta=(0,0,395),collision=hit,
                                     contacts=sorted(parts)))
    ok = len(tests)==24 and all(t["passed"] for t in tests)
    return dict(revision="C1",units="mm",shapeId=shape_id(reg),method="front-first",
                visorStop=opened,synthetic=synthetic,bodyTested=True,
                passed=ok,physicalTrial="hold",minimumByStage=LIMITS,tests=tests,
                wrongDirections=warnings,views=views() if ok else {})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo",action="store_true")
    parser.add_argument("--output-dir",type=Path)
    parser.add_argument("--no-guide",action="store_true")
    args=parser.parse_args()
    if args.demo:
        from display_form import DisplayForm
        reg=finish_form(DisplayForm())
    else:
        reg=assembly()
    out=args.output_dir or (OUT.parents[1]/"build/helmet-don" if args.demo else OUT)
    result=report(reg,args.demo)
    save_json(out/"Helmet-entry.json",result)
    if result["passed"] and not args.no_guide:
        import helmet_book
        helmet_book.build(reg,result,out/"Helmet-entry.pdf")
    return int(not result["passed"])


if __name__=="__main__":
    raise SystemExit(main())
