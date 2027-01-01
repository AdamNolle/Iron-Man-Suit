"""Compare candidate bed orientations using the actual installed PrusaSlicer.

The default run never replaces an STL or plate. Candidate matrices and slice
estimates are keyed to the original STL digest, printer profile and part ID.
The --select step writes a local advisory pose file, used on the next build.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import math
import numpy as np

from assembly import assembly
from fitting import ROOT, OUT, save_json
from paintable import print_metrics, yaw_box
from slice_batch import _slice_one, discover_slicer, slicer_version, profile_fingerprint
from toolpath import remember

CACHE=ROOT/"build"/"printing"/"comparison"
CHOICES=OUT/"orientations.json"


def candidates(mesh,limit,base):
    v=mesh.vertices-mesh.centroid
    centers=mesh.triangles_center-mesh.centroid
    normals=mesh.face_normals
    area=mesh.area_faces
    n=len(mesh.metadata["uv_faces"])
    paint=slice(n,2*n)
    avg=np.average(normals[paint],axis=0,weights=area[paint])
    avg/=np.linalg.norm(avg)
    region=area[paint].sum()
    # Thin faces along the rim and axes tilted around the preferred face.
    rim=normals[2*n:]
    edge_area=area[2*n:]
    order=(-edge_area).argsort()
    directions=[-rim[i] for i in order[:38]]
    _,axes=np.linalg.eigh(np.cov(v.T))
    u=axes[:,2]-avg*np.dot(avg,axes[:,2])
    u/=np.linalg.norm(u)
    w=np.cross(avg,u)
    for azi in np.arange(0,360,15):
        a=math.radians(float(azi))
        tilt=u*math.cos(a)+w*math.sin(a)
        for elev in [40,54,62,70,76,82,87,90]:
            b=math.radians(elev)
            directions.append(tilt*math.sin(b)+avg*math.cos(b))
    original=np.array(base["printPose"])[2,:3]
    rankings=[]
    for axis in directions:
        if np.dot(axis,avg)<-.09 or np.dot(axis,original)>.99997:continue
        projection=v@axis
        height=np.ptp(projection)
        if height>min(175,limit) or height<1:continue
        levels=projection-projection.min()
        h=centers@axis-projection.min()
        nz=normals@axis
        downside=nz<-.45
        touch=(nz<-.80)&(h<.25)
        if area[paint][touch[paint]].sum()>.02: continue
        marks=area[paint][downside[paint]].sum()
        if marks>max(.06,region*.0008): continue
        ground=v[levels<.36]
        run=np.linalg.norm(np.ptp(ground,axis=0))
        direct=area[touch].sum()
        ground_penalty=(1.-min(direct/48.,1.))*(1.-min(run/63.,1.))
        overhang=nz<-.48
        drop=(h-.25).clip(0.)
        mass=np.dot(area[overhang],drop[overhang]*-nz[overhang])*.00030
        # Prefer machines with no material on the outside and a long low edge.
        low=1.6*math.sqrt(height/50)+2.0*(height/150)**3
        score=mass+low+4.5*ground_penalty+marks*.25
        rankings.append((float(score),float(direct),float(run),axis))
    tried=[]
    for score,contact,run,axis in sorted(rankings,key=lambda row:row[0]):
        if any(axis@prev>.978 for prev in tried):continue
        rot=yaw_box(v,axis)
        if rot is None:continue
        tf=np.eye(4)
        tf[:3,:3]=rot
        vertex=mesh.vertices@rot.T
        tf[:2,3]=-(vertex.max(axis=0)[:2]+vertex.min(axis=0)[:2])/2
        tf[2,3]=-vertex[:,2].min()
        tried.append(axis)
        yield tf,np.ptp(vertex,axis=0)
        if len(tried)>=5:break


def run_job(pair,executable,version,profile,threads):
    source,p,tf,size=pair
    posed=p.mesh.copy().apply_transform(tf)
    blob=posed.export(file_type="stl")
    digest=hashlib.sha256(blob).hexdigest()
    path=CACHE/(p.id+"-"+digest[:10]+".stl")
    path.write_bytes(blob)
    remember(posed,digest)
    stats=path.with_suffix(".json")
    if stats.exists():
        before=json.loads(stats.read_text(encoding="utf8"))
        if (before.get("profile_fingerprint")==profile and before.get("stl_sha256")==digest
            and before.get("source")==source and before["status"]=="estimated"):
            return before
    trial=_slice_one(path,path.name,digest,executable,version,profile,7,True,"snug",3.,threads,True)
    if trial["status"]=="failed":
        trial=_slice_one(path,path.name,digest,executable,version,profile,7,True,"snug",3.,1,True)
    trial.update(id=p.id,source=source,pose=tf.tolist(),printSize=np.round(size,3).tolist(),
                 paint=print_metrics(p.mesh,tf))
    save_json(stats,trial)
    return trial


def classify(row,old):
    q=old["paths"]
    if row.get("paint") is None:return 0
    if (old["support_filament_g_estimate"]>21 or row["printSize"][2]>180
        or q.get("interface",{}).get("nearFace",0)>10):return 4
    if q["supportFraction"]>.425 or q["firstObjectLayer"]>.21:return 3
    if old["support_filament_g_estimate"]>8 or row["printSize"][2]>=150:return 2
    if q["supportFraction"]>.30 or q.get("interface",{}).get("nearFace",0) or (row["printSize"][2]>75 and q["baseModel"][2]<15):return 1
    return 0


def physical_screen(height,path):
    # Reduce the incentive to put an extremely tall piece on a thin line.
    little=path["baseModel"][2]
    total=path["baseTotal"]
    if height>60 and (total[2]<450 or min(total[:2])<23):return False
    if height>135 and (total[2]<880 or min(total[:2])<31):return False
    if height>125 and (little<5 or path["firstObjectLayer"]>.201):return False
    if height>80 and little<1 and total[2]<1100:return False
    return True


def judge(old,item,trial):
    if trial.get("status")!="estimated": return None
    new=trial["slice"]
    if new["warnings"]:return None
    y,x=old["paths"],new["paths"]
    oldz,newz=item["printSize"][2],trial["printSize"][2]
    if not physical_screen(newz,x):return None
    if newz>oldz+20 and y["baseModel"][2]>=4 and x["baseModel"][2]<.4*y["baseModel"][2]:return None
    ma,mb=[d.get("interface",{}).get("nearFace",0) for d in (y,x)]
    if mb>ma or trial["paint"]["bedPct"]>0:return None
    if trial["paint"]["downPct"]>max(.02,item["paint"]["downPct"]):return None
    hs=(old["estimated_seconds"]-new["estimated_seconds"])/3600
    gs=old["filament_g"]-new["filament_g"]
    if gs<-.5 or hs<-.06:return None
    if oldz<55 and newz>90 and (new["filament_g"]>old["filament_g"]*.80 or x["baseModel"][2]<10):return None
    if y["firstObjectLayer"]<x["firstObjectLayer"]:return None
    if y["baseModel"][2]>=20 and x["baseModel"][2]<min(12,.55*y["baseModel"][2]):return None
    # Prefer a real base under the model even if time and weight are similar.
    early=y["firstObjectLayer"]>.201 and x["firstObjectLayer"]<.201
    better=early and x["baseModel"][2]>2 or (ma>=4 and mb==0)
    if not better and not (hs>.27 or gs>3 or (newz<oldz-24 and hs>0)):return None
    return (hs+gs/10.+int(early)*.75+min(ma-mb,20)*.04+
        .40*min(x["baseModel"][2]/40,1.)+.004*(oldz-newz))


def sample(manifest,rows,args):
    CACHE.mkdir(parents=True,exist_ok=True)
    reg=assembly()
    exe=discover_slicer()
    version=slicer_version(exe)
    sig=profile_fingerprint(exe,version,7,True,"snug",3,True)
    futures={}
    ordered=sorted([p for p in manifest["parts"] if p["printable"]],key=lambda item:-rows[item["id"]]["slice"]["support_filament_g_estimate"])
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for item in ordered:
            pid=item["id"]
            if args.only and pid not in args.only:continue
            assert item["sha256"]==rows[pid]["stl_sha256"],pid
            before=rows[pid]["slice"]
            if not (qty:=classify(item,before)):continue
            p=reg.parts[pid]
            ceiling=max(72,item["printSize"][2]+73)
            for i,(tf,size) in enumerate(candidates(p.mesh,ceiling,item)):
                if i>=qty:break
                fut=pool.submit(run_job,(item["sha256"],p,tf,size),exe,version,sig,args.threads)
                futures[fut]=(item,before)
    print(len(futures),"comparisons",flush=True)
    for i,job in enumerate(as_completed(futures)):
        item,old=futures[job]
        trial=job.result()
        if (score:=judge(old,item,trial)) is not None:
            print(f"{item['id']} saves {old['filament_g']-trial['slice']['filament_g']:.1f} g",flush=True)


def choose(manifest,rows,write):
    by_id={p["id"]:p for p in manifest["parts"] if p["printable"]}
    candidates={}
    for file in CACHE.glob("*.json"):
        trial=json.loads(file.read_text(encoding="utf8"))
        if trial.get("status")!="estimated":continue
        pid=trial["id"]
        if pid not in by_id or trial["source"]!=by_id[pid]["sha256"]:continue
        before=rows[pid]
        if trial["profile_fingerprint"]!=before["profile_fingerprint"]:continue
        if before["stl_sha256"]!=trial["source"]: raise ValueError("Re-slice current STL first: "+pid)
        grade=judge(before["slice"],by_id[pid],trial)
        if grade is None:continue
        if pid not in candidates or grade>candidates[pid][0]:
            candidates[pid]=(grade,trial)
    g=t=0
    plan={}
    if CHOICES.exists():
        prior=json.loads(CHOICES.read_bytes()).get("parts",{})
        for pid,entry in prior.items():
            if pid in by_id and by_id[pid]["sha256"]==entry["sha256"]:
                plan[pid]=entry
    for pid,(grade,trial) in sorted(candidates.items()):
        a,b=rows[pid]["slice"],trial["slice"]
        dg=a["filament_g"]-b["filament_g"]
        dt=a["estimated_seconds"]-b["estimated_seconds"]
        g+=dg;t+=dt
        initial=plan.get(pid,{})
        plan[pid]=dict(prior=initial.get("prior",trial["source"]),pose=trial["pose"],
                       sha256=trial["stl_sha256"],savedG=round(dg+initial.get("savedG",0.),3),
                       savedSeconds=dt+initial.get("savedSeconds",0))
    print(f"{len(candidates)} revised poses. Individual savings {g:.2f} g, {t/3600:.2f} h")
    if write:
        if not plan:raise ValueError("No validated improvements for this export")
        save_json(CHOICES,dict(version=1,source=manifest["revision"],parts=plan))
    return plan


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs",type=int,choices=(1,2,3),default=2)
    parser.add_argument("--threads",type=int,choices=(1,2,3),default=2)
    parser.add_argument("--only",nargs="*")
    parser.add_argument("--select",action="store_true")
    parser.add_argument("--review",action="store_true")
    opts=parser.parse_args()
    current=json.loads((OUT/"manifest.json").read_text(encoding="utf8"))
    estimates=json.loads((OUT/"slicing.json").read_text(encoding="utf8"))
    rows={p["id"]:p for p in estimates["parts"] if p["status"]=="estimated"}
    if not (opts.select or opts.review):sample(current,rows,opts)
    choose(current,rows,opts.select)
