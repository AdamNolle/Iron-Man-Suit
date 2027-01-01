"""Match PrusaSlicer interface lines to the actual painted side of a shell.
For the fixed 0.20 Quality PETG single-object estimate only. Do not use for
generic toolpath validation or machine control.
"""
from pathlib import Path
import re
import numpy as np
import trimesh

CACHE=Path(__file__).resolve().parents[2]/"build"/"printing"/"paint-surfaces"
BLOCK=re.compile(rb"^;(?:Z:([.\d]+)|TYPE:([^\r\n]+))",re.M)
XY=re.compile(rb"^G1 X([+\-.\d]+) Y([+\-.\d]+)(?: E([+\-.\d]+))?",re.M)
EXTRUDE=re.compile(rb"^G1 X[+\-.\d]+ Y[+\-.\d]+ E([.\d]+)",re.M)


def sample_path(path):
    content=Path(path).read_bytes()
    if b"\nM83" not in content or b"; use_relative_e_distances = 1" not in content:
        raise ValueError("Use the stock relative-E profile for toolpath estimates")
    # Machine start/end paths such as the nozzle-cleaning line are custom
    # G-code, wholly separate from the generated workpiece.
    markers=list(BLOCK.finditer(content))
    support=total=0
    z=0.
    kind=b"Custom"
    x=y=None
    interface=[]
    base=[]
    first_model=None
    for j,m in enumerate(markers):
        section=m.group(2)
        if section is not None:
            kind=section
        else:
            z=float(m.group(1))
        if not z or kind==b"Custom": continue
        end=markers[j+1].start() if j+1<len(markers) else len(content)
        piece=content[m.end():end]
        if not piece:continue
        amount=sum(map(float,EXTRUDE.findall(piece)))
        total+=amount
        is_support=kind.startswith(b"Support material")
        if is_support:
            support+=amount
        on_object=not is_support and kind!=b"Skirt/Brim"
        if amount and on_object and first_model is None:
            first_model=z
        need=kind==b"Support material interface" or z<=.201
        if not need:
            # Preserve the last travel endpoint at a path-type change.
            xy=XY.findall(piece[max(0,len(piece)-340):])
            if xy:x,y=map(float,xy[-1][:2])
            continue
        for xp,yp,e in XY.findall(piece):
            xx,yy=float(xp),float(yp)
            if e and float(e)>0 and x is not None:
                if z<=.201:
                    base.append((x,y,xx,yy,float(e),int(on_object),int(is_support)))
                if kind==b"Support material interface":
                    interface.append((x,y,xx,yy,z))
            x,y=xx,yy
    if not base or not total:
        raise ValueError("No active base extrusion found")
    a=np.asarray(base)
    def coverage(q):
        rows=a[q]
        if not len(rows):return [0.,0.,0.]
        span=np.array([np.ptp(rows[:,[0,2]]),np.ptp(rows[:,[1,3]])])
        # Projected bead area from filament volume, before any overlap.
        area=rows[:,4].sum()*np.pi*.875**2/.2
        return np.round([*span,area],1).tolist()
    metrics=dict(firstObjectLayer=first_model,baseModel=coverage(a[:,5]==1),
                 baseSupports=coverage(a[:,6]==1),baseTotal=coverage(a[:,5]>=0),
                 supportFraction=round(support/total,5))
    return metrics,interface


def exterior_samples(surface,lines):
    """Sample both sides of support interfaces at up to 1.8 mm pitch.
    Report proximity, not a claim that a particular surface will be marred.
    """
    if not lines:return dict(samples=0,nearFace=0,nearBack=0,nearEdge=0)
    data=np.asarray(lines)
    delta=data[:,2:4]-data[:,:2]
    amount=np.ceil(np.linalg.norm(delta,axis=1)/1.8).clip(1,120).astype(int)
    ids=np.repeat(np.arange(len(amount)),amount)
    k=np.arange(len(ids))-np.repeat(np.cumsum(amount)-amount,amount)
    pts=data[ids,:2]+delta[ids]*((k+.5)/amount[ids])[:,None]
    # Printer origin is front left; all input STLs have their bounding box centered.
    points=np.column_stack([pts-np.array([125,105]),data[ids,4]-.1])
    with np.load(surface) as stored:
        mesh=trimesh.Trimesh(stored["v"],stored["f"],process=False)
        n=int(stored["n"])
    touch=np.zeros(3,dtype=int)
    for sign in [1,-1]:
        directions=np.tile([0.,0.,sign],(len(points),1))
        where,index,tri=mesh.ray.intersects_location(points,directions,multiple_hits=False)
        if len(index):
            close=tri[np.abs(where[:,2]-points[index,2])<.61]
            touch+=np.array([(close<n).sum(),((close>=n)&(close<2*n)).sum(),(close>=2*n).sum()])
    return dict(samples=len(points),nearFace=int(touch[1]),nearBack=int(touch[0]),nearEdge=int(touch[2]))


def analyze(path,digest):
    result,lines=sample_path(path)
    surface=CACHE/(digest+".npz")
    if surface.is_file():
        result["interface"]=exterior_samples(surface,lines)
    return result


def remember(mesh,digest):
    if "uv_faces" not in mesh.metadata:return
    CACHE.mkdir(exist_ok=True,parents=True)
    target=CACHE/(digest+".npz")
    if not target.exists():
        np.savez_compressed(target,v=mesh.vertices,f=mesh.faces,n=len(mesh.metadata["uv_faces"]))


if __name__=="__main__":
    from assembly import assembly
    from fitting import OUT
    import json
    reg=assembly()
    for p in json.loads((OUT/"manifest.json").read_text(encoding="utf8"))["parts"]:
        if p["printable"]:
            instance=reg.parts[p["id"]].mesh.copy().apply_transform(np.asarray(p["printPose"]))
            remember(instance,p["sha256"])
