"""Survey shell undersides and generate a component-level mounting map.

Coordinates are virtual starting locations for a paper/foam trial, not drill marks.
Never join two sides of an opening with a permanent pad.
"""
from functools import lru_cache
from collections import Counter
import numpy as np
from scipy.spatial import cKDTree
import trimesh

from geometry import BOTH, MARKS


# The prefix C. indicates an underlying component shared across suits. Keep this
# map explicit, so a nearby part from an unrelated joint cannot become a mount.
BASE = {
    "C37":"C36","C38":"C36","C39":"C36",
    "S45":"S44","C41":"C40","C43":"C42","S43":"S42","S41":"S40","C35":"C34","T18":"C.T17","D22":"D21","D24":"D23","T08":"T01","O14":"O13","L09":"L08",
    "C32":"C31","C33":"C.C32","B42":"B40","B43":"C.B41","B46":"B45","G70":"G69","G68":"C.G67","G48":"G46","G58":"G57","G63":"G62","G64":"G62",
    "L07":"L06","T09":"T08",
    "C03":"C02","C06":"C05","C07":"C05","C09":"C08",
    "C13":"C11","C14":"C11","C15":"C10","C16":"C12","C171":"C15 C10",
    "C172":"C11","C181":"C171","C182":"C172","C20":"C.C01",
    "B04":"B01","B06":"B05","B11":"B10","B12":"B10","B13":"B10",
    "B21":"B12 B10","B22":"B12 B10","B23":"B12 B10","B24":"B12 B10",
    "B30":"C.B01","B31":"B12","B32":"C.B02",
    "A04":"C.A01","A05":"C.A02","A06":"C.A03","P18":"C.P11",
    "A21":"A11","A22":"A12","A23":"A13",
    "P02":"P01","P06":"P05","P10":"P01","P12":"P11","P15":"C.P12",
    "H06":"H05","H07":"H02","H08":"H02","H11":"H10","H12":"H10","H13":"H10","H14":"H10","H15":"H10",
    "H21":"C.H20","H22":"H20","H24":"H23","H25":"H23","H27":"H26","H28":"H24",
    "S04":"S01","S05":"S02","S11":"S10","S12":"S10","S13":"S10","S14":"S13","U11":"U10","U12":"U10","U13":"U12",
    "E02":"E01","E03":"E02",
    "F11":"F10","F12":"F10","F13":"F12","F14":"F10",
    "D02":"C.D01","D31":"D01","D32":"D01","D33":"D01","D34":"D01",
    "T20":"T19","T04":"T02","T06":"T05","T11A1":"T10","T11A2":"T10","T12":"T11 T10","T13":"T10",
    "T14":"T10","T15":"C.T04","T16":"T11",
    "K03":"K02","K10":"C.K01","K11":"K10 C.K01",
    "K21":"K11","K22":"K11","K23":"K11","K12":"C.K03",
    "L03":"L01","L04":"L03","L11":"L10","L12":"L10","L13":"L10","L14":"C.L02",
    **{f"O18{q}{i}":k for q,k in (("H","O06"),("F","O03")) for i in (1,2)},
    **{f"O19{q}{i}":f"O18{q}{i}" for q in "HFA" for i in (1,2)},
    **{f"O2{q}{i}":f"O20{i}" for q in (1,2) for i in (1,2)},
    "O02":"O01","O04":"O03","O05":"O03","O07":"O06","O11":"C.O07",
    "G41":"G40","G42":"G40","G45":"G44","G61":"G60"
}
OVERRIDES={
    "46-C14":"C10", "46-C16":"C15 C10",
    "46-B21":"B11 B10","46-B22":"B11 B10","46-B23":"B11 B10","46-B24":"B11 B10",
    "46-L13":"L12 L10",
}
CARRIER={
    "web-end":"Web end through both slots on its own release grip",
 "display":"Shelf insert only. Remove the entire insert before wearing.",
   "carry":"Soft torso carry tab through G47",
   "cell":"Independent light supply carrier", "hand-pin":"Printed visor axle", "gate-pin":"Printed pin and soft keeper",
   "upper-peel":"Upper front textile tail", "pull":"Separate open or close cord",
"bolts":"Stock fastener and seat",
"bib":"Soft chest bib, completely separate from the armor",
"window":"Inside lip of the shirt lamp guard",
"crown-pivot":"Brow support on H04, secured with compliant backing",
"lift-arm":"H10 removable brow seat",
"cord":"Separate sewn sleeve, horn and roller",
"repeater":"Outer biceps pocket",
   "side-sling":"Stationary side sling on G43","rib-strap":"Soft G62 keeper on G40",
   "carrier":"Removable front carrier","bridge":"Front sternum saddle","wing":"Door lining",
   "flex":"Independent elastic band","peel":"Peel-away fly backing","belt":"Independent hip belt",
   "cap":"Padded cap","brow":"Lift-off brow tabs","float":"Two-point elastic suspension",
   "shirt-pad":"Independent padded shoulder on undershirt",
   "cuff":"Open fabric cuff","hand":"Dorsal hand strap","digit":"Soft digit tab",
   "thigh":"Thigh suspender","toe-knit":"Flexible toe gusset","spat":"Soft ankle wrap O12","lace":"Shoe or laces","palm":"Palm strap","rail":"Hinge rail assembly",
   "reactor":"Reactor stack","lighting":"Lighting circuit","controller":"Belt case assembly",
   "controls":"Release hardware","diffuser":"Opal lens seat","power":"Quick-release power pouch",
   "squeeze":"Front riser buckle · R1 and R2","tear":"R6 lower peel","hip-release":"Independent belt over P03",
   "textile":"Flexible trim","shoe":"Shoe reference",
}


def interface(reg,p):
    tag,key,*rest=p.id.split("-")
    look=OVERRIDES.get(tag+"-"+key,BASE.get(key))
    parts=[]
    if p.mount!="overlay":
        return parts
    if not look:
        raise ValueError(p.id+" has no backing definition.")
    for src in look.split():
        code=(src.replace(".","-") if "." in src else tag+"-"+src)
        for q in reg.parts.values():
            if (q.id.startswith(code) and q.side in ("",p.side)
                and q.movement==p.movement and q.id!=p.id and q not in parts):
                parts.append(q)
    if not parts:
        raise ValueError(f"No matching {look} for {p.id}")
    return parts


def survey(reg):
    @lru_cache(None)
    def rays(key):
        return trimesh.ray.ray_pyembree.RayMeshIntersector(reg.parts[key].mesh)
    result={}
    for p in reg.parts.values():
        mesh=p.mesh
        backing=interface(reg,p)
        data=dict(carrier="Overlay" if backing else CARRIER[p.mount],
                  mates=[q.id for q in backing],pads=[])
        if p.id in ("C-R04","C-R08"):
            data["mates"]=["C-R05","C-R06"]
        if p.id in ("C-R06","C-R05"):
            data["mates"]=[k for k in ("C-R04","C-R08","C-R05","C-R06") if p.id!=k]
        if p.id in ("C-C01","C-R03","43-R02","46-R10"):
            data["mates"]=[k for k in ("C-C01","C-R03","43-R02","46-R10")
                           if k!=p.id and (p.mark==BOTH or k.startswith(("C-",p.mark+"-")))]
        if p.mount=="palm" or p.id.startswith(("C-D12","C-D13")):
            data["mates"]=[k for k in (f"C-D1{i}-"+p.id[-1] for i in range(4)) if k!=p.id]
        if p.mount=="display":
            side=p.id[-1]
            if p.id.startswith("C-H18"):
                data["mates"]=["43-H10","46-H10","C-H16-"+side,"C-H17-"+side]
            else:
                data["mates"]=["C-H18-"+side]
            result[p.id]=data
            continue
        if p.mount=="crown-pivot":
            data["mates"]=["C-H04-"+p.id[-1]]
        if p.mount=="lift-arm":
            data["mates"]=["43-H10","46-H10","C-H33-"+p.id[-1]]
        if p.id.startswith("C-H33-"):
            data["mates"]=["C-"+k+"-"+p.id[-1] for k in ("H31","H32")]
        if p.mount=="web-end":
            code={"G55":"G53","G56":"G54","P19":"P16","P20":"P17"}[p.id.split("-")[1]]
            data["mates"]=["C-"+code+"-"+p.id[-1]]
        if p.mount in ("upper-peel","tear"):
            data["mates"]=["C-C04-"+p.id[-1],"C-G43-"+p.id[-1]]
        if not backing and p.mount=="side-sling":data["mates"]=["C-G43-"+p.id[-1]]
        if p.mount=="rib-strap":data["mates"]=[f"C-{code}-{p.id[-1]}" for code in ("G40","G62")]
        if p.mount=="spat":data["mates"]=["C-O12-"+p.id[-1]]
        if p.mount=="carry":data["mates"]=["C-G47-"+p.id[-1],"C-G43-"+p.id[-1]]
        if p.mount=="hip-release":
            data["mates"]=["C-P04-"+p.id[-1],"C-P05-"+p.id[-1]]
        if p.id.startswith("C-P16-"):
            data["mates"]=["C-P01","C-P02"]
        result[p.id]=data
        if not p.printable or "inner_count" not in mesh.metadata or p.mount=="digit":
            continue
        n=mesh.metadata["inner_count"]
        triangles=mesh.metadata["uv_faces"]
        inside=mesh.vertices[:n]
        outside=mesh.vertices[n:2*n]
        samples=inside[triangles].mean(axis=1)
        inward=trimesh.unitize(samples-outside[triangles].mean(axis=1))
        # The closest sampled edge gives a conservative working estimate when
        # combined with a cap on pad width. Always confirm on the print.
        edge_samples=inside[mesh.metadata["edge_vertices"]]
        edge_distance=cKDTree(edge_samples).query(samples)[0]
        distance=np.full(len(samples),np.inf if backing else 0.)
        receiver=np.full(len(samples),"",dtype=object)
        for q in backing:
            hits,idx,_=rays(q.id).intersects_location(samples,inward,multiple_hits=False)
            if len(idx)==0:
                continue
            gap=np.linalg.norm(hits-samples[idx],axis=1)
            replace=gap<distance[idx]
            receiver[idx[replace]]=q.id
            distance[idx[replace]]=gap[replace]
        area=trimesh.triangles.area(inside[triangles])
        ok=distance<9
        good=np.flatnonzero(ok)
        if backing:
            data["supportedPct"]=round(float(area[ok].sum()/area.sum()*100),1)
            data["gap"]=round(float(np.median(distance[ok])),2) if ok.any() else None
            data["mates"]=list(dict.fromkeys(str(q) for q in receiver[ok]))
            if not len(good):
                data["mates"]=[q.id for q in backing]
        if not len(good):
            continue
        points=samples[good]
        size=np.ptp(points,axis=0)
        diameter=np.linalg.norm(size)
        # Target rim clearance scales with the available footprint. Display one
        # center on narrow details and spread larger patches across each panel.
        limit=1 if diameter<25 else 2 if diameter<82 else 3 if diameter<171 else 4
        edges=edge_distance[good]
        threshold=min(11,.60*edges.max())
        quality=np.clip(edges/(threshold+.01),0,1)**2
        centers=[]
        seed=np.mean(points,axis=0)
        for j in range(limit):
            if not centers:
                score=quality*np.linalg.norm(points-seed,axis=1) if limit>1 else edges
            else:
                score=quality*np.min([np.linalg.norm(points-a,axis=1) for a in centers],axis=0)
            k=score.argmax()
            index=good[k]
            if j and score[k]<12:break
            center=points[k]
            centers.append(center)
            data["pads"].append(dict(point=center.round(2).tolist(),
                normal=inward[index].round(4).tolist(),
                gap=round(float(distance[index]),2) if backing else None,
                mate=receiver[index],edge=round(float(edges[k]),1)))
    return result


if __name__=="__main__":
    from assembly import assembly
    from fitting import save_json,OUT
    model=assembly()
    rows=survey(model)
    save_json(OUT/"mounts.json",rows)
    print("Survey",len(rows),"total",sum(len(p["pads"]) for p in rows.values()),"pad references")
    thin={k:(q['mates'],q.get('supportedPct'),q.get("gap")) for k,q in rows.items()
          if q.get('supportedPct',100)<65 and not k.endswith("-R")}
    print("Review",len(thin),thin)
