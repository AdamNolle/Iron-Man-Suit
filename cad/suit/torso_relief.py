"""Retain vent, trim and reflector profiles on their co-moving torso hosts."""
from copy import deepcopy
from collections import defaultdict

import shapely as sh

from geometry import BOTH
from mounts import interface
from recess import Pen,_read


SINGLE={
    "C09":("C08",.65,1.0),
    "C16":("C12",.58,1.0),
    "C35":("C34",.72,1.1),
    "C37":("C36",.48,.75), "C38":("C36",.48,.75), "C39":("C36",.49,.75),
    "C43":("C42",.72,1.12),
    "B31":("B12",.82,1.05),
    "B32":("B02",.55,.93),
}
LOWER={"A04":"A01","A05":"A02","A06":"A03"}
LOUVERS={"B21","B22","B23","B24"}
CHEST_STACK={"C171":("C15","C181"),"C172":("C11","C182")}


def staged_plan(reg,design,pierced):
    """Transfer decorative profiles while retaining every existing fit hole."""
    routes={q["other"] for row in design.values() for q in row["stitches"]+row["landings"]}
    consumers=defaultdict(set)
    for piece in reg.parts.values():
        if piece.mount=="overlay":
            for mate in interface(reg,piece):
                consumers[mate.id].add(piece.id)

    def loose(key,pack=()):
        item=design.get(key)
        return (item and not (item["ports"] or item["stitches"] or item["landings"])
                and key not in routes and consumers[key].issubset(pack))

    def host(piece,code,common=False):
        eligible=[q for q in interface(reg,piece) if q.id.split("-")[1].startswith(code)
                  and q.movement==piece.movement and q.id in design
                  and (q.mark==piece.mark or common and q.mark==BOTH)]
        if not eligible:
            return None
        original=piece.mesh.metadata["outline"]
        proportion=lambda q:original.intersection(q.mesh.metadata["outline"]).area/original.area
        best=max(eligible,key=proportion)
        return best if proportion(best)>.67 else None

    def finish_paint(pen,shape,source):
        """A shallow cosmetic pigment profile preserves the common solid."""
        edge=shape.intersection(pen.work)
        if edge.is_empty or edge.area<9:
            return False
        ink=pen.feature.setdefault("paintTrims",[])
        ink.extend(dict(meshLoops=[list(map(list,g.exterior.coords)),
                        *[list(map(list,r.coords)) for r in g.interiors]],
                        finish=source.finish,mark=source.mark)
                   for g in sh.get_parts(edge) if g.geom_type=="Polygon" and g.area>=9.)
        return bool(ink)

    def paint(pen,shape,piece,rise,bevel):
        count=len(pen.commands)
        # Preserve the real source contour. The safe allowed footprint clips
        # at underlying host edges and every real vent and lace opening.
        pen._carve(shape,0.,bevel,"Integral "+piece.name,rise=rise)
        for cut in pen.commands[count:]:
            cut["trimFinish"]=piece.finish
            cut["trimMark"]=piece.mark if piece.mark!=pen.mark else BOTH
        return len(pen.commands)>count

    def setup(piece,priority=None):
        current=deepcopy(design[piece.id])
        allowed=pierced(piece.mesh.metadata["outline"],current)
        if priority is not None:
            # A small reflector uses its own former footprint. An incision
            # underneath that crest would no longer have been visible.
            current["reliefCuts"]=[item for item in current.get("reliefCuts",())
                if item["reverse"] or item.get("trimFinish") or _read(item["rim"]).disjoint(priority)]
        pen=Pen(piece,allowed,current)
        pen.feature=current
        rim=2.85 if piece.region!="Back" else 2.65
        pen.work=allowed.buffer(-rim,quad_segs=3)
        pen.safe=allowed.buffer(-(rim-.27),quad_segs=3)
        # Keep all existing surface design except where the incoming real
        # raised shape replaces it. Preserve back-of-panel guides.
        pen.used=[_read(item["rim"]) for item in current.get("reliefCuts",()) if not item["reverse"]]
        if pen.used:
            pen.work=pen.work.difference(sh.union_all([path.buffer(.68,quad_segs=2) for path in pen.used]))
        return pen,current

    retire=[]
    for p in reg.parts.values():
        code=p.id.split("-")[1]
        if p.region not in ("Chest","Abdomen","Back") or p.mount!="overlay":
            continue
        if code in CHEST_STACK:
            target,tip=CHEST_STACK[code]
            suffix="-"+p.side[0].upper()
            outer=reg.parts.get("46-"+tip+suffix)
            receiver=host(p,target)
            if outer is None or receiver is None or not (loose(p.id,(outer.id,)) and loose(outer.id)):
                continue
            footprint=p.mesh.metadata["outline"]
            pen,data=setup(receiver,footprint.buffer(.35))
            center=footprint.centroid
            rim=footprint.difference(center.buffer(4.5,quad_segs=10))
            cap=outer.mesh.metadata["outline"].buffer(-1.65,quad_segs=6)
            if not(paint(pen,rim,p,1.03,1.12) and paint(pen,cap,outer,1.30,.83)):
                continue
            removed=(p.id,outer.id)
        else:
            if code in LOUVERS:
                target,rise,bevel=("B12" if p.mark=="43" else "B11",1.22,1.38)
            elif code in LOWER and p.mark=="43":
                target,rise,bevel=(LOWER[code],.48,1.15)
            elif code in SINGLE:
                target,rise,bevel=SINGLE[code]
            else:
                continue
            receiver=host(p,target,common=code=="B32" or code in LOWER)
            if receiver is None or not loose(p.id):
                continue
            original=p.mesh.metadata["outline"]
            priority=original.buffer(.30) if code in LOUVERS else None
            pen,data=setup(receiver,priority)
            if code in LOWER:
                # The 46 abdomen retains its laced ventral steps. Preserve
                # their same common shells and add pigment only - no raised
                # substrate underneath the other mark's printed overlay.
                if not finish_paint(pen,original,p):
                    continue
            elif code=="B32":
                if not finish_paint(pen,original,p):
                    continue
            elif not paint(pen,original,p,rise,bevel):
                continue
            removed=(p.id,)
        data.setdefault("integratedTrim",[]).extend(removed)
        design[receiver.id]=data
        retire.extend(removed)
    for key in retire:
        del design[key]
