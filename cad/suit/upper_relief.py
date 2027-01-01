"""Form cosmetic collar and arm trim into its moving printed receiver."""
from collections import defaultdict
from copy import deepcopy

import numpy as np
import shapely as sh

from arms import SHOULDER_SEAM
from mounts import interface
from recess import Pen, _read


SITES = {
    "C07": ("C05", .63, .87, 2.65),
    "S11": ("S10", .92, 1.12, 2.75),
    "S12": ("S10", .66, .78, 2.45),
    "S14": ("S13", .76, .88, 2.25),
    "U13": ("U12", .88, .92, 2.35),
    "E03": ("E02", 1.02, 1.08, 2.45),
}
INSET_SOURCES = {"U13": "Recessed rib", "E03": "Elbow cap inset"}


def _host_shape(shape, code):
    if code=="C07":
        x0,z0,x1,z1=shape.bounds
        # The narrow outer tip curves sharply into the yoke's return.
        # Keep a rounded termination off that crease.
        short=shape.intersection(sh.box(x0-1.,z0-1.,x1-2.,z1+1.))
        return short.buffer(-.55,quad_segs=4).buffer(.55,quad_segs=4).simplify(.05,preserve_topology=True)
    if code not in {"S11","S12"}:
        return shape

    def reverse_seam(xy):
        z,offset=SHOULDER_SEAM
        return np.column_stack((xy[:,0]-np.interp(xy[:,1],z,offset),xy[:,1]))

    # The source trim uses the unsplit cap chart. The receiver's seam was
    # straightened for subdivision. Map its whole curved footprint.
    return sh.transform(sh.segmentize(shape,2.0),reverse_seam)


def _insets(source, footprint, feature):
    label=INSET_SOURCES.get(source)
    if label is None:
        return footprint
    interior=footprint.buffer(-2.45,quad_segs=5)
    grooves=[_read(item["rim"]).intersection(interior)
             for item in feature.get("reliefCuts",()) if item["label"]==label]
    if not grooves:
        return footprint
    # Use each blind inset as retained lower material inside the new crest.
    channels=sh.union_all(grooves)
    return footprint.difference(channels)


def _trial(host, source, design, pierced, shape, rise, bevel, rim):
    row=deepcopy(design[host.id])
    allowed=pierced(host.mesh.metadata["outline"],row)
    # Replacing the decoration inside this footprint leaves the opening,
    # reverse relief, and routed registration geometries untouched.
    footprint=shape.intersection(allowed.buffer(-rim,quad_segs=3))
    occupied=footprint.buffer(.70,quad_segs=3)
    row["reliefCuts"]=[item for item in row.get("reliefCuts",())
        if item["reverse"] or item.get("trimFinish") or _read(item["rim"]).disjoint(occupied)]
    pen=Pen(host,allowed,row)
    pen.work=allowed.buffer(-rim,quad_segs=3)
    pen.safe=allowed.buffer(-(rim-.27),quad_segs=3)
    pen.used=[_read(item["rim"]) for item in pen.commands if not item["reverse"]]
    if pen.used:
        pen.work=pen.work.difference(sh.union_all([r.buffer(.64,quad_segs=2) for r in pen.used]))
    begin=len(pen.commands)
    pen._carve(shape,0.,bevel,"Integral "+source.name,rise=rise)
    formed=pen.commands[begin:]
    for cut in formed:
        cut["trimFinish"]=source.finish
    coverage=sum(_read(item["rim"]).area for item in formed)/shape.area
    return row,coverage,formed


def transfer_upper(reg,design,pierced):
    """Keep laced overlays. Transfer the freestanding trim on a single host."""
    targets={item["other"] for row in design.values() for item in row["stitches"]+row["landings"]}
    children=defaultdict(set)
    for p in reg.parts.values():
        if p.mount=="overlay":
            for mate in interface(reg,p):
                children[mate.id].add(p.id)
    retired=[]
    for piece in reg.parts.values():
        code=piece.id.split("-")[1]
        source=design.get(piece.id)
        if not source or piece.mount!="overlay" or code not in SITES:
            continue
        if code=="S11" and piece.mark!="46":
            continue
        if piece.id in targets or piece.id in children or any(source[key] for key in ("ports","stitches","landings")):
            continue
        host_code,rise,bevel,rim=SITES[code]
        original=piece.mesh.metadata["outline"]
        shape=_host_shape(original,code)
        retained=shape.area/original.area
        shape=_insets(code,shape,source)
        candidates=[mate for mate in interface(reg,piece)
                    if mate.mark==piece.mark and mate.id in design and
                       mate.id.split("-")[1].startswith(host_code)]
        candidates.sort(key=lambda mate:shape.intersection(mate.mesh.metadata["outline"]).area,reverse=True)
        for mate in candidates:
            row,coverage,cuts=_trial(mate,piece,design,pierced,shape,rise,bevel,rim)
            if coverage<.54:
                continue
            row.setdefault("integratedTrim",[]).append(piece.id)
            row.setdefault("upperTrimCoverage",{})[piece.id]=round(coverage*retained,4)
            row.setdefault("upperTrimCutLabels",[]).extend(item["label"] for item in cuts)
            design[mate.id]=row
            retired.append(piece.id)
            break
    for key in retired:
        del design[key]
