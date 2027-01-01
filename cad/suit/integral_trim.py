"""Promote selected decorative overlays into the printed receiving shell."""
from collections import defaultdict
import math

import numpy as np
import shapely as sh
from shapely.affinity import scale

from mounts import interface
from recess import Pen, _read


PARENTS = {
    "H06": "H05",
    "H12": "H10",
    "H14": "H10",
    "D31": "D01",
    "D32": "D01",
    "D33": "D01",
    "D34": "D01",
    "O14": "O13",
    "F13": "F12",
    "F14": "F10",
    **{f"O19{q}{n}":f"O18{q}{n}" for q in "AHF" for n in (1,2)},
    **{f"O21{n}":f"O20{n}" for n in (1,2)},
}


def profile(code,outline,mark):
    """Selected pairs use the same UV forming chart in their CAD source."""
    x0,y0,x1,y1=outline.bounds
    mx,my=(x0+x1)/2.,(y0+y1)/2.
    xw,hw=(x1-x0)/2.,(y1-y0)/2.
    if code=="H06":
        points=[(30.15*math.cos(a),30.15*math.sin(a)) for a in np.linspace(0,2*math.pi,49)]
        return points,4.8,.86,1.1
    if code=="H12":
        inside=2.5 if mark=="43" else 3.1
        return [(mx-inside-1.,my-.60*hw),(mx-inside+.8,my+.38*hw),
                (mx-inside-1.6,my+.66*hw)],3.65,.48,.83
    if code=="H14":
        # High side of the former overlay. Stay above the eye opening.
        return [(x0+.22*(x1-x0),my+2.),(x0+.63*(x1-x0),my+3.8),
                (x0+.85*(x1-x0),my+2.2)],3.65,.46,.85
    if code=="O14":
        return [(mx+s*xw,my+v*hw) for s,v in ((-.86,-.37),(-.67,-.01),(-.36,.38),
                   (0,-.04),(.36,.38),(.67,-.01),(.86,-.37))],5.05,.74,1.3
    if code.startswith(("O19","O21")) or code in ("F13","F14"):
        axes=np.asarray(outline.minimum_rotated_rectangle.exterior.coords)
        span=axes[1:5]-axes[:4]
        axis=span[np.argmax(np.linalg.norm(span,axis=1))]
        axis/=np.linalg.norm(axis)
        center=np.array(outline.centroid.coords[0])
        coordinates=np.asarray(outline.exterior.coords)-center
        length=np.ptp(coordinates@axis)
        across=np.array([-axis[1],axis[0]])
        return [center-.34*length*axis,center+.09*length*axis+.85*across,
                center+.35*length*axis],4.45,.65,1.05
    return [(mx-.55*xw,my-.23*hw),(mx-.13*xw,my+.26*hw),
            (mx+.41*xw,my+.16*hw)],4.65,.48,1.35


def reflected(p):
    # The small visor trim charts are mirrored by the instance transform.
    # Both are merged into the full two-sided chart of each mark's faceplate.
    return p.id.split("-")[1] in ("H12","H14") and p.side=="right"


def transfer(reg,design,pierced):
    """Keep every current lace or display interface and retire clear reliefs only."""
    referenced={item["other"] for f in design.values() for item in f["stitches"]+f["landings"]}
    for p in reg.parts.values():
        if p.mount=="overlay":
            referenced.update(q.id for q in interface(reg,p))
    pairs=defaultdict(list)
    for p in reg.parts.values():
        chart=design.get(p.id)
        if not chart or chart["code"] not in PARENTS or p.mount!="overlay" or p.id in referenced:
            continue
        if chart["ports"] or chart["stitches"] or chart["landings"]:
            continue
        receiver=[q for q in interface(reg,p) if q.id.split("-")[1].startswith(PARENTS[chart["code"]])
                  and q.movement==p.movement and q.mark==p.mark and q.id in design]
        if receiver:
            outline=p.mesh.metadata["outline"]
            if reflected(p):
                outline=scale(outline,-1.,1.,origin=(0.,0.))
            area=lambda q:q.mesh.metadata["outline"].intersection(outline).area
            best=max(receiver,key=area)
            if area(best)>=.72*outline.area:
                pairs[best.id].append(p)

    removed=[]
    for key,parts in pairs.items():
        parent=reg.parts[key]
        design_row=design[key]
        shape=pierced(parent.mesh.metadata["outline"],design_row)
        pen=Pen(parent,shape,design_row)
        # Narrow embosses sit within intact printed skin. This still keeps
        # at least the full working edge margin from every eye and port.
        rim=4.1 if parent.movement=="visor" else 2.75
        pen.work=shape.buffer(-rim,quad_segs=3)
        pen.safe=shape.buffer(-(rim-.27),quad_segs=3)
        pen.used=[_read(cut["rim"]) for cut in design_row.get("reliefCuts",())]
        if pen.used:
            pen.work=pen.work.difference(sh.union_all([p.buffer(.92,quad_segs=2) for p in pen.used]))
        for p in parts:
            code=design[p.id]["code"]
            points,width,rise,bevel=profile(code,p.mesh.metadata["outline"],p.mark)
            if reflected(p):
                points=[(-x,y) for x,y in points]
            count=len(pen.commands)
            pen.raised(points,width,rise,bevel,"Formed "+p.name)
            if len(pen.commands)>count:
                for cut in pen.commands[count:]:
                    cut["trimFinish"]=p.finish
                design_row.setdefault("integratedTrim",[]).append(p.id)
                removed.append(p.id)
    for key in removed:
        del design[key]


def remove_realized(reg):
    """Retire only trims whose shaped feature is present on the final parent."""
    for key,row in reg.details.items():
        cuts = row.get("reliefCuts", ())
        direct_finish = any(cut.get("trimFinish") for cut in cuts)
        if not direct_finish and not any(row.get(k) for k in ("integratedTrim","continuedTrim","paintTrims")):
            continue
        if not row.get("paintTrims") and not any(cut.get("height") for cut in cuts):
            raise ValueError("Missing integral relief on "+key)
        base=reg.parts[key]
        colors=finish_masks(base.mesh,base.finish,cuts,row.get("paintTrims",()))
        if colors:
            (tint,mark),mask=next(iter(colors.items()))
            base.mesh.metadata["integratedTrimFinish"]=tint
            base.mesh.metadata["integratedTrimMask"]=mask
            base.mesh.metadata["integratedTrimFields"]=tuple(colors.items())
        for retired in row.get("integratedTrim",()):
            reg.parts.pop(retired)


def finish_masks(mesh,parent_finish,cuts,paint):
    """Optional preview/finishing field from the constrained raised face."""
    raised=[q for q in cuts if q.get("trimFinish") and q["trimFinish"]!=parent_finish]
    uv=np.asarray(mesh.metadata["uv"])
    palette={}
    for q in raised:
        field=_read(q["rim"])
        x0,y0,x1,y1=field.bounds
        pick=np.flatnonzero((uv[:,0]>=x0)&(uv[:,0]<=x1)&(uv[:,1]>=y0)&(uv[:,1]<=y1))
        # Include constrained boundary vertices for clean interpolation
        # through the actual chamfer triangles.
        pick=pick[sh.intersects_xy(field,uv[pick,0],uv[pick,1])]
        points=sh.points(uv[pick])
        rise=np.clip(sh.distance(field.boundary,points)/q["bevel"],0.,1.)
        amounts=palette.setdefault((q["trimFinish"],q.get("trimMark","Common")),
                                   np.zeros(len(uv),dtype=np.float32))
        amounts[pick]=np.maximum(amounts[pick],np.clip((rise-.22)/.70,0.,1.))
    for q in paint:
        field=_read(q["meshLoops"])
        x0,y0,x1,y1=field.bounds
        pick=np.flatnonzero((uv[:,0]>=x0)&(uv[:,0]<=x1)&(uv[:,1]>=y0)&(uv[:,1]<=y1))
        pick=pick[sh.intersects_xy(field,uv[pick,0],uv[pick,1])]
        distance=sh.distance(field.boundary,sh.points(uv[pick]))
        amounts=palette.setdefault((q["finish"],q["mark"]),np.zeros(len(uv),dtype=np.float32))
        amounts[pick]=np.maximum(amounts[pick],np.clip(distance/.7,0.,1.))
    return palette
