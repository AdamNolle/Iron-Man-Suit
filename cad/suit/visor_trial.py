"""C1 tool-free visor pivot coupon and full-range digital clearance study.

All generated STL and JSON evidence goes under build/visor-test by default.
No workshop manifest or dashboard output is touched.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

import manifold3d as md
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))

from assembly import movement, source_scan
from display_form import DisplayForm
from fitting import Fit, PRIVATE
from geometry import Registry
from helmet import build_helmet


def manifold(mesh):
    result = md.Manifold(md.Mesh(np.asarray(mesh.vertices, dtype=np.float32),
                                 np.asarray(mesh.faces, dtype=np.uint32)))
    if result.status() != md.Error.NoError or result.is_empty():
        raise ValueError("Could not convert helmet trial solid to manifold")
    return result


def same_mark(a, b):
    return "Common" in (a.mark, b.mark) or a.mark == b.mark


def sample_meshes(reg):
    return [reg.parts[k].mesh for k in ("C-H31-L", "C-H32-L", "C-H33-L", "C-H34-L")]


def insertion(reg):
    """Assemble the two yokes on a bench before placing the pads on the mask."""
    records=[]
    for hand,sign in [("L",1),("R",-1)]:
        a,b,pin,clip=[manifold(reg.parts[f"C-H{i}-{hand}"].mesh) for i in range(31,35)]
        smallest=20.
        worst=0.
        steps=0
        for d in np.linspace(24.,0.,97):
            pos=pin.translate([d*sign,0,0])
            for shell in (a,b):
                smallest=min(smallest,pos.min_gap(shell,10.))
                worst=max(worst,abs((pos^shell).volume()))
            steps+=1
        # A split keeper is a press fit only while its throat crosses the groove.
        # The two lips can flex, but the yokes cannot occupy its insertion space.
        flex=[]
        for dy in np.linspace(15.,0.,76):
            pos=clip.translate([0,dy,0])
            for shell in (a,b):
                smallest=min(smallest,pos.min_gap(shell,10.))
                worst=max(worst,abs((pos^shell).volume()))
            if abs((pos^pin).volume())>1e-4:flex.append(dy)
        if worst>.001 or smallest<.15 or not flex or min(flex)<=0:
            raise ValueError(f"Obstructed pin, collar or fork, {hand} {smallest} {worst} {flex[:3]}")
        records.append(dict(side=hand,pinPositions=steps,clipPositions=76,minYokeGap=round(smallest,3),
            maxYokeOverlap=round(worst,6),clipThroatContactTravel=[round(min(flex),2),round(max(flex),2)],
            requiredLipDeflectionMm=.13))
    return records


def display_trial(reg):
    """Eye stacks move only at the bench. Keep the entire helmet off the head."""
    mounted=[p for p in reg.parts.values() if p.movement=="visor"]
    solids={p.id:manifold(p.mesh) for p in mounted}
    report=[]

    def test(name, movers, fixed, direction):
        from helmet_entry import shell
        # Check the entire straight withdrawal, including the part of the path
        # beyond the local attachment. Require separation by a plane at the end.
        axis=np.array([0.,float(direction),0.])
        cloud=trimesh.util.concatenate([p.mesh for p in movers])
        far=max(float(np.max(p.mesh.vertices@axis)) for p in fixed)
        first=float(np.min(cloud.vertices@axis))
        reach=max(35,math.ceil(far-first+8.))
        travel=np.linspace(0.,reach,2*reach+1)
        tree=trimesh.collision.CollisionManager()
        for p in fixed:
            tree.add_object(p.id,p.mesh)
        sweep=shell(cloud,axis*reach)
        hit,keys=tree.in_collision_single(sweep,return_names=True)
        if hit:
            raise ValueError(f"{name} contacts {sorted(keys)} between endpoints")
        full_gap,part=tree.min_distance_single(sweep,return_name=True)
        if full_gap<.28:
            raise ValueError(f"{name} narrows at {part}, {full_gap:.3f} mm")
        gap=3.
        closest=None
        for distance in travel:
            shift=np.array([0.,distance*direction,0.])
            for a in movers:
                lo,hi=a.mesh.bounds+shift
                moved=solids[a.id].translate(shift)
                for b in fixed:
                    separation=np.maximum(b.mesh.bounds[0]-hi,lo-b.mesh.bounds[1])
                    if np.max(separation)>gap:
                        continue
                    # Intersections have zero separation. Resolve even a
                    # tangency as a failure of this detachable interface.
                    d=moved.min_gap(solids[b.id],gap+.02)
                    if d<gap:
                        gap=float(d)
                        closest=(a.id,b.id,round(float(distance),2))
                    if d<.28:
                        raise ValueError(f"{name} binds at {closest}, {d:.3f} mm")
        report.append(dict(test=name,samples=len(travel),directionY=direction,travelMm=reach,
                           endSeparationMm=round(first+reach-far,3),continuousGapMm=round(float(full_gap),3),
                           continuousClosest=part,
                           minGapMm=round(gap,3),nearest=closest))

    for side in ("L","R"):
        land,carrier,insert=[reg.parts[f"C-H{n}-{side}"] for n in (16,18,17)]
        test(side+" white backing",[insert],[carrier,land],1)
        test(side+" gold land",[land],[carrier],-1)
        for mark in ("43","46"):
            stack=[land,carrier,insert]
            fixed=[p for p in mounted if p.mark in (mark,"Common") and p.id not in {s.id for s in stack}]
            test(f"{mark} {side} stack through rear of detached mask",stack,fixed,1)
    return report


def check_sweep(label, reg):
    moving = [p for p in reg.parts.values() if p.movement == "visor"]
    fixed = [p for p in reg.parts.values() if p.movement!="visor" and p.region=="Helmet" and p.printable]
    fixed_m = {p.id: manifold(p.mesh) for p in fixed}
    moving_m = {p.id: manifold(p.mesh) for p in moving}
    fixed_bounds = {key: np.asarray(m.bounding_box()).reshape(2, 3) for key, m in fixed_m.items()}
    worst = {"volume": 0.0, "pair": None, "degrees": None}
    nearest = {"gap": float("inf"), "pair": None, "degrees": None}
    intended = {"maxVolume": 0.0, "pair": None, "degrees": None}
    steps = range(103)
    for angle in steps:
        for p in moving:
            posed_m = moving_m[p.id].transform(movement(reg, p, deg=angle)[:3])
            bounds = np.asarray(posed_m.bounding_box()).reshape(2, 3)
            for q in fixed:
                if not same_mark(p, q):
                    continue
                other = fixed_bounds[q.id]
                separation = np.maximum(bounds[0] - other[1], other[0] - bounds[1]).max()
                # Disjoint boxes can still hold the closest two surfaces.
                radius = min(40., nearest["gap"] + .01)
                if separation > radius:
                    continue
                volume = 0.0 if separation > 0 else abs((posed_m ^ fixed_m[q.id]).volume())
                pair = f"{p.id} / {q.id}"
                # Measure interfaces separately. Every intersection fails, including the axle.
                is_pivot_contact = p.id.startswith("C-H32-") and q.id.startswith(("C-H31-", "C-H33-", "C-H34-"))
                if is_pivot_contact:
                    if volume > intended["maxVolume"]:
                        intended = {"maxVolume": float(volume), "pair": pair, "degrees": angle}
                    continue
                if volume > worst["volume"]:
                    worst = {"volume": float(volume), "pair": pair, "degrees": angle}
                if volume <= 1e-4:
                    gap = float(posed_m.min_gap(fixed_m[q.id], radius))
                    if gap < min(radius, nearest["gap"]):
                        nearest = {"gap": gap, "pair": pair, "degrees": angle}
    pivot_pairs=[]
    for sign in ("L", "R"):
        members=[reg.parts[f"C-H{k}-{sign}"] for k in ("31","32","33","34")]
        solids={p.id:manifold(p.mesh) for p in members}
        for i,left in enumerate(members):
            for right in members[i+1:]:
                if np.any(np.minimum(left.mesh.bounds[1],right.mesh.bounds[1]) <
                          np.maximum(left.mesh.bounds[0],right.mesh.bounds[0])-1e-5):
                    volume=0.0
                else:
                    volume=float(abs((solids[left.id] ^ solids[right.id]).volume()))
                pivot_pairs.append({"pair":f"{left.id} / {right.id}","overlapMm3":volume})
    max_static=max(row["overlapMm3"] for row in pivot_pairs)
    if max(worst["volume"],intended["maxVolume"])>.001:
        raise ValueError(f"Overlap during visor travel on {label}: {worst} {intended}")
    if max_static > .001:
        raise ValueError(f"Nominal pivot solids interpenetrate on {label}: {pivot_pairs}")
    return {"form": label, "anglesTested": len(steps), "angleRangeDegrees":[0,102],"insertion":insertion(reg),
            "offHeadDisplayRemoval":display_trial(reg), "unexpectedOverlapMm3": worst, "nearestNonPivotGapMm": nearest,
            "pivotContactEnvelopeMm3": intended, "pivotRestPairs":pivot_pairs}


def oriented(mesh):
    result = mesh.copy()
    matrix = np.asarray(result.metadata.get("print_datum", np.eye(4)), dtype=float)
    result.apply_transform(matrix)
    shift = -np.r_[result.bounds.mean(axis=0)[:2], result.bounds[0, 2]]
    result.apply_translation(shift)
    return result


def write_coupons(reg, out):
    out.mkdir(parents=True, exist_ok=True)
    data = []
    for side in ("L", "R"):
        for code in ("31", "32", "33", "34"):
            key=f"C-H{code}-{side}"
            p = reg.parts[key]
            mesh = oriented(p.mesh)
            if not mesh.is_volume or mesh.body_count != 1:
                raise ValueError(f"{key} is not one closed printable body")
            if np.any(mesh.extents > np.array([250.0, 210.0, 210.0]) + 1e-4):
                raise ValueError(f"{key} exceeds the MK3S+ nominal build envelope")
            dest = out / f"sample-{key}.stl"
            dest.write_bytes(mesh.export(file_type="stl"))
            reopened = trimesh.load_mesh(dest, file_type="stl", process=True)
            if not reopened.is_volume or reopened.body_count != 1:
                raise ValueError(f"STL round trip failed for {key}")
            data.append({"id": key, "sizeMm": np.round(reopened.extents, 3).tolist(),
                         "volumeMm3": round(float(reopened.volume), 2), "oneSolid": True})
    return data


def make_registry(form):
    from assembly import finish_form
    return finish_form(form)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "visor-test")
    parser.add_argument("--skip-fit", action="store_true", help="Only check the synthetic display form")
    args = parser.parse_args()
    forms = [("synthetic DisplayForm", DisplayForm())]
    if not args.skip_fit:
        forms.insert(0, ("private Fit", Fit(PRIVATE / "mark46-fit.json", source_scan())))
    reports=[]
    sample_info=None
    for label, form in forms:
        reg=make_registry(form)
        reports.append(check_sweep(label, reg))
        if label == "private Fit":
            sample_info=write_coupons(reg, args.output)
    result={"revision":"C1", "mechanism":"printed PETG pin plus removable C-retainer",
            "units":"mm", "nominalDesignClearancesMm":{
                "yokeBoreDiameter":4.1,"pinJournalDiameter":3.5,"radialJournalClearance":.3,
                "pinGrooveDiameter":2.7,"retainerBoreDiameter":3.1,
                "radialGrooveClearance":.2,"radialShoulderInterferenceForRetention":.2,
                "retainerMouthWidth":2.44,"mainPinDiameter":3.5,
                "thrustGap":.6,"grooveAxialMm":2.20,"clipThickMm":1.60,"axialAllowanceEachSide":.30},
            "forms":reports, "sampleParts":sample_info,
            "limits":["Digital geometry only. No printed or worn fit was tested.",
                      "PETG snap-cycle life, layer orientation, wear, noise and hand force need coupon tests.",
                      "No load rating or protective function is claimed."]}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "trial.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
