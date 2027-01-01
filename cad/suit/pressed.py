"""Form decorative ridges and glazing lands in each plate's own CAD chart.

Small covers with no working joint become integral contours. Compound tracks
on either side of a split stop separately at the print seam. Variant pigments
on a shared shell follow individual templates on the same physical surface.
"""
from collections import defaultdict
from copy import deepcopy

from shapely import union_all
from shapely.affinity import scale

from geometry import BOTH
from recess import Pen, _clean, _polygons, _read, _record


# receiver stem, height above the face, shoulder run in mm.
SINGLE = {
    "H08": ("H02", .97, 1.55),
    "H15": ("H10", .74, 2.46),
    "H11": ("H10", .58, 2.43),
    "H13": ("H10", .68, 1.84),
    "H24": ("H23", 1.26, 2.30),
    "H25": ("H23", .91, 1.55),
    "H22": ("H20", 1.54, 2.45),
    "D33": ("D01", .71, 1.15),
    "D24": ("D23", .78, 1.30),
    "G58": ("G57", .77, 1.23),
    "T09": ("T08", .73, 1.06),
    "T06": ("T05", .84, 1.63),
    "K03": ("K02", 1.32, 2.2),
    "L04": ("L03", .79, 1.60),
    "L07": ("L06", .89, 1.68),
    "L13": ("L10", 1.1, 1.75),
}
# Solid shared between suits, with shallow color masks per variant.
SHARED = {
    "H21": ("H20", 1.42, 2.1),
    "D02": ("D01", 1.39, 2.7),
    "P18": ("P11", .60, 2.05),
}
# Flat reflectors stay flush. Neither pierce a shell nor count as LED modules.
REFLECT = {"P15":"P12", "T15":"T04", "T16":"T11", "L14":"L02", "O11":"O07"}
INSET = {"H24":"H28", "K03":"K12"}


def footprint(piece):
    # The two visor brow and cheek charts share a single full-width H10.
    outline = piece.mesh.metadata["outline"]
    if piece.id.split("-")[1] in {"H11","H13"} and piece.side=="right":
        return scale(outline,-1.,1.,origin=(0.,0.))
    return outline


def mark_color(record,piece,shape):
    fields=[]
    for region in _polygons(shape):
        p=_clean(region)
        if p is not None and p.area>3.:
            fields.append(dict(meshLoops=_record(p),finish=piece.finish,mark=piece.mark,sampleOnly=True))
    if fields:
        record.setdefault("paintTrims",[]).extend(fields)
    return bool(fields)


def inscribe(record, source, p, height, top):
    """Carry cosmetic detail across a transfer using blind cuts inside the flat."""
    code=p.id.split("-")[1]
    if code in (*INSET,"P18") or top.is_empty:
        return
    face={"code":code,"groove":False}
    pen=Pen(p,footprint(p),face)
    pen.work=top.buffer(-.65,quad_segs=3)
    pen.safe=top.buffer(-.33,quad_segs=3)
    if pen.work.is_empty:
        return
    if code=="D02":
        # Same dorsal tendon crease on both glove sets. Follow the narrow
        # common land, ending before the fingers roll beneath the hand.
        low=top.bounds[1]
        pen.line([(-11,-29),(-9,-41),(-5,-46),(12,-54),(17,low+5)],1.87,.39,"Dorsal return")
        pen.line([(10,-30),(18,-35),(27,-47),(31,-63)],1.43,.30,"Metacarpal edge")
        pen.cell([(-4,-33),(4,-31),(14,-36),(13,-41),(1,-42)],.30,"Wrist inset")
        pen.slots(21,-58,9,3,pitch=4.14,angle=119,width=1.51)
    elif code=="K03":
        return
    else:
        for cut in source.get("reliefCuts",()):
            if cut.get("height") or cut["reverse"]:
                continue
            path=_read(cut["rim"])
            if code in {"H11","H13"} and p.side=="right":
                path=scale(path,-1.,1.,origin=(0.,0.))
            pen._carve(path,min(.38,cut["depth"]),cut["bevel"],cut["label"])
    for feature in pen.commands:
        feature["onCrest"]=True
        feature["depth"]=min(feature["depth"],round(height*.50,3))
        record["reliefCuts"].append(feature)


def arrange(reg, design, pierced):
    """Merge only nonmechanical trim in the same moving link and coordinate chart."""
    routes={p["other"] for row in design.values() for p in row["stitches"]+row["landings"]}
    def loose(p):
        if p.id not in design or p.id in routes or p.mount!="overlay":
            return False
        d=design[p.id]
        return not any(d[k] for k in ("ports","stitches","landings","vents"))
    def available(p,code,*,common=False):
        for q in reg.parts.values():
            if q.id not in design or q.region!=p.region or q.movement!=p.movement:
                continue
            if q.mark!=(BOTH if common else p.mark):
                continue
            if q.side!=p.side and not (code=="H10" and not q.side):
                continue
            if q.id.split("-")[1].startswith(code):
                yield q

    def prepare(host, priority):
        record=deepcopy(design[host.id])
        face=pierced(host.mesh.metadata["outline"],record)
        # Preserve the functional rim, all through holes, inner grooves, lacing
        # and already integrated embosses. Only displace an obscured front etch.
        record["reliefCuts"]=[q for q in record.get("reliefCuts",())
            if q["reverse"] or q.get("height") or _read(q["rim"]).disjoint(priority)]
        pen=Pen(host,face,record)
        reserve=3.95 if host.movement=="visor" else 2.65
        pen.work=face.buffer(-reserve,quad_segs=3)
        pen.safe=face.buffer(-(reserve-.28),quad_segs=3)
        if record["groove"]:
            # The .63 mm flank of the peripheral incised line and the raised
            # bevel must not occupy the same strip of printable surface.
            from shapely import Polygon
            keep=Polygon(face.exterior) if host.movement=="visor" else face
            pen.work=pen.work.intersection(keep.buffer(-6.39,quad_segs=3))
            pen.safe=pen.safe.intersection(keep.buffer(-6.02,quad_segs=3))
        pen.used=[_read(q["rim"]) for q in record["reliefCuts"] if not q["reverse"]]
        if pen.used:
            pen.work=pen.work.difference(union_all(pen.used).buffer(.76,quad_segs=3))
        return record,pen

    def best_for(p,stem,common):
        shape=footprint(p)
        choices=[(shape.intersection(q.mesh.metadata["outline"]).area/shape.area,q.id)
                 for q in available(p,stem,common=common)]
        if not choices or max(choices)[0]<.62:
            return None
        return reg.parts[max(choices)[1]]

    def emboss(host,row,p,shape,height,width):
        record,pen=prepare(host,shape)
        start=len(pen.commands)
        pen._carve(shape,0.,width,"Pressed "+p.name,rise=height)
        features=pen.commands[start:]
        if not features:
            return None,None
        area=union_all([_read(x["rim"]) for x in features])
        if area.area<.51*shape.area:
            return None,None
        top=union_all([_read(f) for q in features for f in q["floor"]])
        inscribe(record, design[p.id], p, height, top)
        if row=="single":
            for feature in features:
                feature.update(trimFinish=p.finish,trimMark=BOTH)
            if p.id.endswith("-H15"):
                face=pierced(host.mesh.metadata["outline"],record)
                mark_color(record,p,shape.intersection(face.buffer(-1.52,quad_segs=3)))
        return record,area

    removed=set()
    def commit(host,record,items):
        for p in items:
            if p.id in removed:
                raise ValueError("Duplicate pressed accent "+p.id)
            record.setdefault("integratedTrim",[]).append(p.id)
            removed.add(p.id)
        design[host.id]=record

    # Matte reveal beneath the two shelf-only eye lands. Keep its outer
    # edge clear of the split at the gold visor. The single stencil runs
    # across the open slit. Apply color to the face only, with the white
    # insert removed. No coating, light or insert belongs in the sight slot.
    for pane in reg.parts.values():
        if pane.id.split("-")[1]!="H18":
            continue
        from shapely.geometry import Polygon
        shell=pane.mesh.metadata["outline"]
        slit=max(shell.interiors,key=lambda r:Polygon(r).area)
        reveal=Polygon(slit).buffer(4.35,quad_segs=3)
        if not Polygon(shell.exterior).buffer(-1.45).contains(reveal):
            raise ValueError("Eye-reveal stencil escapes "+pane.id)
        design[pane.id].setdefault("paintTrims",[]).append(
            dict(meshLoops=_record(reveal),finish="Carbon",mark=BOTH,sampleOnly=True))

    candidates=defaultdict(list)
    for p in reg.parts.values():
        if loose(p):
            candidates[p.id.split("-")[1]].append(p)

    for code,(stem,height,bevel) in SINGLE.items():
        for p in candidates[code]:
            host=best_for(p,stem,False)
            if not host:
                continue
            normal=footprint(p)
            if code=='G58':
                from shapely.affinity import translate
                normal=translate(normal,yoff=-3.8)
            row,raised=emboss(host,"single",p,normal,height,bevel)
            if not row:
                continue
            batch=[p]
            if code in INSET:
                # A second accent sits on the same material above the bevel.
                detail=next((q for q in candidates[INSET[code]] if q.side==p.side),None)
                if not detail:
                    continue
                inside=raised.buffer(-bevel-.44,quad_segs=3).intersection(footprint(detail))
                if not mark_color(row,detail,inside):
                    continue
                batch.append(detail)
            commit(host,row,batch)

    for code,(stem,height,bevel) in SHARED.items():
        groups=defaultdict(list)
        for p in candidates[code]:
            groups[p.side].append(p)
        for pair in groups.values():
            if {p.mark for p in pair}!={"43","46"}:
                continue
            host=best_for(pair[0],stem,True)
            if not host:
                continue
            common=footprint(pair[0]).intersection(footprint(pair[1]))
            row,raised=emboss(host,"shared",pair[0],common,height,bevel)
            if not row:
                continue
            allowed=pierced(host.mesh.metadata["outline"],row).buffer(-1.55,quad_segs=3)
            if all(mark_color(row,p,footprint(p).intersection(allowed)) for p in pair):
                commit(host,row,pair)

    for code,stem in REFLECT.items():
        for p in candidates[code]:
            host=best_for(p,stem,code!="T16")
            if host:
                d=deepcopy(design[host.id])
                face=pierced(host.mesh.metadata["outline"],d)
                area=footprint(p).intersection(face.buffer(-1.65,quad_segs=3))
                if mark_color(d,p,area):
                    commit(host,d,[p])

    for p in candidates["T12"]:
        if p.mark not in {"43","46"}:
            continue
        # T11 has an actual horizontal cut, so the stripe must be formed
        # independently on the two halves. No overhang across the joint.
        shape=footprint(p)
        rails=list(available(p,"T11" if p.mark=="43" else "T10A"))
        pending=[]
        for q in rails:
            sub=shape.intersection(q.mesh.metadata["outline"])
            if sub.area<.1*shape.area:continue
            row,raised=emboss(q,"single",p,sub,.95 if p.mark=="43" else 1.42,1.7)
            if row:pending.append((q,row,raised))
        if len(pending)==2 and sum(area.area for _,_,area in pending)>.69*shape.area:
            part_a,part_b=pending
            commit(part_a[0],part_a[1],[p])
            part_b[1].setdefault("continuedTrim",[]).append(p.id)
            design[part_b[0].id]=part_b[1]

    for key in removed:
        del design[key]


def ink_points(poly, guides, feature):
    """Resolve independent paint boundaries without inserting coincident segments.

    A shared bevel and either of its two finishing masks can follow the same
    edge. Sampling the pigment into the face keeps that common edge single.
    """
    fields=[_read(r["meshLoops"]) for r in feature.get("paintTrims",()) if r.get("sampleOnly")]
    if not fields:
        return ()
    import numpy as np
    import shapely as sh
    from scipy.spatial import cKDTree
    paths=[]
    for area in fields:
        for amount in (0.,-.70):
            for p in _polygons(area.buffer(amount,quad_segs=3)):
                for border in (p.exterior,*p.interiors):
                    d=np.linspace(0.,border.length,max(3,int(np.ceil(border.length/.67))),endpoint=False)
                    paths.append(sh.get_coordinates(sh.line_interpolate_point(border,d)))
    points=np.vstack(paths)
    fixed=sh.MultiLineString([poly.exterior,*poly.interiors,*guides])
    points=points[sh.contains_xy(poly,points[:,0],points[:,1]) &
                  (sh.distance(fixed,sh.points(points))>.205)]
    keep=np.ones(len(points),dtype=bool)
    for i,ix in enumerate(cKDTree(points).query_ball_point(points,.22)):
        if keep[i]:
            for j in ix:
                if j>i:keep[j]=False
    return points[keep].tolist()
