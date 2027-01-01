"""Approximate helmet sight-line study. No anatomical or field-of-view certification.

Check continuous straight-ahead corridors on the two eye axes. Catalogue
separate visible islands only in the plots, never in the reported corridors.
The plotted axes on the hood are fitting hypotheses. Confirm with a sight trial.
"""
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector

from assembly import assembly, movement
from fitting import OUT, save_json, SIDES
from geometry import BOTH, MARKS

AZ = np.arange(-85,86)
EL = np.arange(-60,61)
STATES = ("down","lifted","off")


def probe_points(reg):
    fit=reg.fit
    points=fit.body().vertices
    locations=[]
    for sign in SIDES:
        x=sign*fit.mm["pupil_distance"]*.5
        band=(np.abs(points[:,2]-fit.eye)<7)&(np.abs(points[:,0]-x)<8)
        if not np.any(band):
            raise ValueError("No face surface at the provisional pupil height.")
        # Place a probe just in front of the hood surface at each pupil.
        y=np.percentile(points[band,1],2)-1
        locations.append([float(x),round(float(y),2),float(fit.eye)])
    return np.array(locations)


def corridor(row):
    n=len(row)//2
    if not row[n]:return None
    left,right=n,n
    while left>0 and row[left-1]:left-=1
    while right+1<len(row) and row[right+1]:right+=1
    return [left-n,right-n]


def mask(reg,mark,mode):
    meshes=[]
    for p in reg.parts.values():
        # A display cassette blocks sight. It must come out before fitting.
        if p.mark not in (mark,BOTH) or p.region!="Helmet" or p.mount=="display":
            continue
        if mode=="off" and p.movement=="visor" and p.mount!="lift-arm":
            continue
        if mode=="lifted" and p.movement=="visor":
            meshes.append(p.mesh.copy().apply_transform(movement(reg,p)))
        else:
            meshes.append(p.mesh)
    return RayMeshIntersector(trimesh.util.concatenate(meshes))


def field(reg,mark,mode,eyes):
    rays=mask(reg,mark,mode)
    az,el=np.meshgrid(np.radians(AZ),np.radians(EL))
    dirs=np.column_stack(((np.sin(az)*np.cos(el)).ravel(),
                          (-np.cos(az)*np.cos(el)).ravel(),np.sin(el).ravel()))
    paths=[]
    for position in eyes:
        samples=[]
        for delta in [[0,0,0],[0,0,5],[0,0,-5],[0,-5,0],[0,5,0]]:
            origin=np.broadcast_to(position+delta,dirs.shape).copy()
            samples.append(~rays.intersects_any(origin,dirs).reshape(az.shape))
        paths.append(samples)
    seen=np.array(paths)
    nominal=seen[:,0].all(axis=0)
    either=seen[:,0].any(axis=0)
    conservative=seen.all(axis=(0,1))
    def angles(data):
        return dict(horizontal=corridor(data[len(EL)//2,:]),vertical=corridor(data[:,len(AZ)//2]))
    return dict(both=angles(nominal),oneOrBoth=angles(either),offsets=angles(conservative),
                bins=(either.astype(int)+nominal+conservative).tolist())


def inspect(reg):
    eyes=probe_points(reg)
    return {"displayInserts":"Both removed before fitting","azimuth":[int(AZ[0]),int(AZ[-1])],"elevation":[int(EL[0]),int(EL[-1])],
            "probe":eyes.tolist(),"stepDegrees":1,"offsetCheckMm":5,
            "marks":{mark:{mode:field(reg,mark,mode,eyes) for mode in STATES} for mark in MARKS}}


if __name__=="__main__":
    data=inspect(assembly())
    save_json(OUT/"visibility.json",data)
    for name,study in data["marks"].items():
        for pose,row in study.items():
            print(name,pose,row["both"],row["offsets"],flush=True)
