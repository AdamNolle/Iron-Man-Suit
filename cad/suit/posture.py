"""Separate still-pose and helmet-to-shoulder tests on the indexed shells.

This report supplements check_assembly.py. A shell can clear every other
shell and still strike the wearer's shoulder. Keep the contact map, including
the difficult combined head angles, with the private fit rather than reporting
a single unrestricted movement range.
"""
import argparse
from pathlib import Path

import manifold3d as md
import numpy as np
import trimesh

from assembly import assembly, finish_form, populate, shape_id
from cap_reach import Cluster, LIMIT_MM as SHELL_SCREEN_MM
from check_assembly import candidates, matches, overlaps, solid
from fitting import PRIVATE, OUT, save_json
from geometry import BOTH, MARKS
from mobility import turn, pitch
from stance import HEAD, SETTINGS, Stance

# Sampling targets for the fit study in degrees. Positive nod is downward.
# These are engineering goals, not instructions to move this far in the suit.
TURN_BY_NOD={-6:50,0:60,5:45,10:32,12:30,15:20,20:10,22:0}
SCREEN_MM=4.
CAP_MM=25.


def standing(reg, body, *, synthetic=False):
    rig=Stance(reg.fit,reg.parts)
    parts=list(reg.parts.values())
    dressed=rig.model(body)
    if not dressed.is_volume:
        raise ValueError("Pose damaged the garment proxy")
    model=solid(dressed)
    placed=[]
    changed=[]
    for part in parts:
        link=rig.links.get(part.id)
        if rig.is_draped(part):
            mesh=rig.drape(part)
        elif link:
            mesh=part.mesh.copy().apply_transform(rig.moves[link])
        else:
            mesh=part.mesh
        placed.append(solid(mesh))
        changed.append(mesh.vertices)
    bounds=np.array([m.bounding_box() for m in placed]).reshape(-1,2,3)
    hits=[]
    near=[]
    for i,(p,m) in enumerate(zip(parts,placed)):
        # Neutral collisions are checked separately. Repeat pairs involving
        # different transforms or deformed fabric, including wing/arm pairs.
        for j in candidates(bounds[:i],bounds[i]+np.array([[-3.],[3.]])):
            q=parts[j]
            if not matches(p,q):
                continue
            if (rig.links.get(p.id)==rig.links.get(q.id) and
                    not (rig.is_draped(p) or rig.is_draped(q))):
                continue
            gap=m.min_gap(placed[j],3.)
            if gap<.0001:
                vol=overlaps(m,placed[j])
                if vol>.001:
                    hits.append([p.id,q.id,round(vol,4)])
            if gap<3.:
                near.append([round(gap,3),p.id,q.id])
    skin={}
    counts={}
    if model is not None:
        # The display and fitted mannequins both have closed skins.
        occupied=dressed.contains(np.vstack(changed))
        boundaries=np.cumsum([len(v) for v in changed])[:-1]
        for p,mask,m in zip(parts,np.split(occupied,boundaries),placed):
            if mask.any():
                counts[p.id]=int(mask.sum())
            if m.min_gap(model,1.)<.0001:
                vol=overlaps(model,m)
                if vol>.01:
                    skin[p.id]=round(vol,4)
    return dict(settings=SETTINGS,head=HEAD,parts=len(parts),pairs=hits,
                nearbyMm=sorted(near),rigidLinks=len(rig.links),
                bodyTested=model is not None,verticesInside=counts,intersectionsMm3=skin,
                volumeRatio=round(float(dressed.volume/body.volume),7),
                passed=not (hits or counts or skin))


def shoulders(f,body):
    # Stationary tissue from the upper chest to the neutral chin plane.
    # Avoid counting the whole head as a stationary obstruction to itself.
    roof=f.stature-f.mm["head_height"]
    window=md.Manifold.cube((1000.,650.,240.)).translate([-500.,-325.,roof-240.])
    stationary=solid(body)^window
    if stationary.status()!=md.Error.NoError or stationary.is_empty():
        raise ValueError("Missing upper-body section")
    return stationary


def helmet_pairs(reg):
    """Fixed shells for neutral body posture. Omit bench-only eye inserts.

    The nod and turn axes cross the center line one mm apart. No point on
    the helmet can move below the lower pole of its nod sphere. Using that
    lower bound prevents loading the legs, without discarding a possible
    nearest pair inside the clearance cap.
    """
    pivot = np.array([0.,reg.fit.head_y,reg.fit.eye-39.])
    pairs = {}
    for mark in MARKS:
        parts = [p for p in reg.parts.values() if p.mark in (mark,BOTH)
                 and p.printable and p.mount!="display"]
        moving = [p for p in parts if p.region=="Helmet"]
        radius = max(np.linalg.norm(p.mesh.vertices-pivot,axis=1).max() for p in moving)
        fixed = [p for p in parts if p.region!="Helmet" and
                 p.mesh.bounds[1,2]>=pivot[2]-radius-CAP_MM]
        pairs[mark] = (Cluster(moving),Cluster(fixed))
    return pairs


def hard_gaps(pairs, mat):
    results = {}
    for mark,(helmet,fixed) in pairs.items():
        helmet.set(mat)
        gap,part,neighbor = helmet.nearest(fixed)
        results[mark] = dict(mm=round(min(gap,CAP_MM),4),part=part,neighbor=neighbor)
    return results


def head_study(reg,body,step):
    f=reg.fit
    block=shoulders(f,body)
    from collar_trial import CollarTrial
    collar=CollarTrial(reg)
    pairs=helmet_pairs(reg)
    shells={k:[] for k in (BOTH,*MARKS)}
    for p in reg.parts.values():
        if p.region=="Helmet" and p.mount!="display":
            shells[p.mark].append(p.mesh)
    # Keep alternatives separate. Common geometry is sampled just once.
    pieces={k:solid(trimesh.util.concatenate(items)) for k,items in shells.items()}
    rows=[]
    for nod,limit in [*TURN_BY_NOD.items(),(25,None),(30,None)]:
        tip=pitch(nod,[0,f.head_y,f.eye-39])
        samples=[]
        included=set(range(-60,61,step))
        if limit is not None:
            included.update((limit,-limit))
        for yaw in sorted(included):
            mat=turn(yaw,[0,0,1],[0,f.head_y,f.eye-40])@tip
            gaps={k:s.transform(mat[:3,:]).min_gap(block,CAP_MM) for k,s in pieces.items()}
            distances={mark:round(min(gaps[BOTH],gaps[mark]),3) for mark in MARKS}
            within=limit is not None and abs(yaw)<=limit
            samples.append(dict(yaw=yaw,within=within,
                                collar=collar.sample(mat) if within else None,
                                clearance=distances,armor=hard_gaps(pairs,mat)))
        allowed=[min(s['clearance'].values()) for s in samples if s["within"]]
        outside=sum(not s['within'] and min(s['clearance'].values())<SCREEN_MM for s in samples)
        gaps=[(val["mm"],s["yaw"],key,val["part"],val["neighbor"]) for s in samples
              if s["within"] for key,val in s["armor"].items()]
        exterior=sum(not s["within"] and min(val["mm"] for val in s["armor"].values())<SHELL_SCREEN_MM
                     for s in samples)
        rows.append(dict(nod=nod,yawLimit=limit,withinMin=min(allowed,default=None),
                         nearestArmor=min(gaps,default=None),exteriorArmorFlags=exterior,
                         exteriorFlags=outside,stations=samples))
        print("Nod",nod,"target",limit,"minimum",rows[-1]["withinMin"],"outside flags",outside,"nearest armor",rows[-1]["nearestArmor"],flush=True)
    tested=[s for row in rows for s in row["stations"] if s["within"]]
    minimum=min(min(s["clearance"].values()) for s in tested)
    margin=min(v["mm"] for s in tested for v in s["armor"].values())
    neck_min=min(s["collar"][side][0] for side in ("helmet","fixed") for s in tested)
    volume_min=min(s["collar"]["jacobian"] for s in tested)
    print("Collar in motion",neck_min,"mm to assembly, min local determinant",volume_min,flush=True)
    return dict(armorMinimumMm=margin,armorScreenMm=SHELL_SCREEN_MM,
                foldedCollarMinimumMm=neck_min,minLocalJacobian=volume_min,
                exteriorArmorFlags=sum(r["exteriorArmorFlags"] for r in rows),
                rows=rows,screenMm=SCREEN_MM,cappedAtMm=CAP_MM,withinStations=len(tested),
                withinMinimumMm=minimum,exteriorFlags=sum(r['exteriorFlags'] for r in rows),
                stations=sum(len(r['stations']) for r in rows),
                passed=(minimum>=SCREEN_MM and margin>=SHELL_SCREEN_MM and
                        neck_min>=SHELL_SCREEN_MM and volume_min>0.))


def report(reg,synthetic=False,step=2):
    body=reg.fit.mesh() if synthetic else reg.fit.body()
    stand=standing(reg,body,synthetic=synthetic)
    print("Standing pose",stand["pairs"][:8],stand["verticesInside"],stand["intersectionsMm3"],flush=True)
    head=head_study(reg,body,step)
    return dict(revision="C1",units="mm",shapeId=shape_id(reg),sampleStepDegrees=step,synthetic=synthetic,
                standing=stand,head=head,withinStudy=stand["passed"] and head["passed"],
                limits="Helmet samples retain the fixed upper chest through the neutral chin plane. "
                "Closed helmet neutral to the head, bench inserts removed. Rigid shells are checked separately. "
                "The sewn mock neck deforms with the preview at in-range stations. "
                "Vertex determinants screen for local folding. Neither this nor a surface distance "
                "models tissue above the plane, cloth strain, the liner or real neck motion. "
                "Angles outside the target are separate stress cases and may make contact. "
                "Never force a movement to reach a test angle. Use a card mock-up first. "
                "The display body is for illustration only.")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--synthetic",action="store_true")
    cli.add_argument("--quick",action="store_true",help="Coarse trial before detail passes")
    cli.add_argument("--step",type=int,choices=(1,2,3,5,10))
    cli.add_argument("--out",type=Path,default=OUT)
    opts=cli.parse_args()
    if not opts.out.resolve().is_relative_to(PRIVATE.resolve()):
        cli.error("Use an ignored private output folder")
    if opts.synthetic:
        from display_form import DisplayForm
        source=(populate if opts.quick else finish_form)(DisplayForm())
    else:
        source=assembly(detailed=not opts.quick)
    result=report(source,opts.synthetic,opts.step or (5 if opts.quick else 2))
    stem="posture"+("-sample" if opts.synthetic else "")+("-quick" if opts.quick else "")
    save_json(opts.out/(stem+".json"),result)
    raise SystemExit(int(not result["withinStudy"]))
