"""Develop both suits’ accent masks in the same exterior charts as Patterns."""
from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass
from html import escape
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import igl
import numpy as np
from shapely.geometry import Polygon
import trimesh

from assembly import assembly, shape_id
from paper import BOLD,INK,RULE,W,Book
from fitting import OUT, ROOT
from geometry import triangulate
import patterns


COLORS={"Pewter":"#858b95","Steel":"#565963","Garnet":"#76202a","Gold":"#dbab58",
        "Ice":"#b4dee9","Carbon":"#252830","Crimson":"#9c2431",
        "Scarlet":"#d23032","Champagne":"#d9b384"}


@dataclass
class Contour:
    flat: np.ndarray
    skin: np.ndarray
    chart_error: float

    def stats(self):
        a=np.linalg.norm(np.roll(self.flat,-1,axis=0)-self.flat,axis=1)
        b=np.linalg.norm(np.roll(self.skin,-1,axis=0)-self.skin,axis=1)
        valid=b>1.e-6
        deviation=np.abs(a[valid]-b[valid])
        return dict(maxUvMappingErrorMm=round(self.chart_error,6),
                    edgeP95Pct=round(float(np.quantile(deviation/b[valid],.95))*100,3),
                    edgePeakPct=round(float(np.max(deviation/b[valid]))*100,3),
                    perimeter2dMm=round(float(a.sum()),3),perimeter3dMm=round(float(b.sum()),3),
                    maxSampleDeviationMm=round(float(deviation.max()),4))


def dense(loop):
    uv=np.asarray(loop,dtype=float)
    if np.linalg.norm(uv[0]-uv[-1])<.0001:
        uv=uv[:-1]
    samples=[]
    for a,b in zip(uv,np.roll(uv,-1,axis=0)):
        n=max(1,int(np.ceil(np.linalg.norm(a-b)/.52)))
        samples.extend(np.linspace(a,b,n,endpoint=False))
    return np.asarray(samples)


def development(part, pat, loops):
    mesh=part.mesh
    uv=np.asarray(mesh.metadata["uv"])
    faces=pat.faces
    chart=np.column_stack((uv,np.zeros(len(uv))))
    outer=mesh.vertices[len(uv):]
    projector=igl.AABB()
    xyz=np.asfortranarray(chart)
    tri=np.asfortranarray(faces)
    projector.init(xyz,tri)
    found=[]
    for loop in loops:
        path=dense(loop)
        raw=np.asfortranarray(np.column_stack((path,np.zeros(len(path)))))
        error,index,pin=projector.squared_distance(xyz,tri,raw)
        weights=trimesh.triangles.points_to_barycentric(chart[faces[index]],pin)
        flat=np.einsum("ij,ijk->ik",weights,pat.points[faces[index]])
        world=np.einsum("ij,ijk->ik",weights,outer[faces[index]])
        found.append(Contour(flat,world,float(np.sqrt(error.max(initial=0.)))))
    return found


def nearest_rim_3d(part,pat,contours):
    """Nearest direct gap from sampled paint lines to a cut or plate edge."""
    n=int(part.mesh.metadata["inner_count"])
    outer=part.mesh.vertices[n:2*n]
    ends=np.vstack([outer[loop] for loop in pat.loops])
    start=np.vstack([outer[np.roll(loop,1)] for loop in pat.loops])
    edge=ends-start
    length_sq=np.einsum("ij,ij->i",edge,edge)
    valid=length_sq>1.e-16
    start,edge,length_sq=start[valid],edge[valid],length_sq[valid]
    best=np.inf
    for contour in contours:
        for sample in np.array_split(contour.skin,max(1,(len(contour.skin)+127)//128)):
            rel=sample[:,None,:]-start
            station=np.clip(np.einsum("ijk,jk->ij",rel,edge)/length_sq,0.,1.)
            delta=rel-station[:,:,None]*edge
            best=min(best,float(np.einsum("ijk,ijk->ij",delta,delta).min()))
    return round(float(np.sqrt(best)),3)


def local_development(part,loops,*,mirrored=False):
    """Flatten one mask independently from the surrounding shell."""
    target=Polygon(dense(loops[0]),[dense(loop) for loop in loops[1:]])
    if not target.is_valid or target.area<1.:
        raise ValueError("Invalid isolated mask")
    uv,faces=triangulate(target,1.45)
    mesh=part.mesh
    source=np.asarray(mesh.metadata["uv"])
    space=np.column_stack((source,np.zeros(len(source))))
    geometry=np.asfortranarray(space)
    triangles=np.asfortranarray(mesh.metadata["uv_faces"])
    tree=igl.AABB()
    tree.init(geometry,triangles)
    q=np.asfortranarray(np.column_stack((uv,np.zeros(len(uv)))))
    error,index,match=tree.squared_distance(geometry,triangles,q)
    bary=trimesh.triangles.points_to_barycentric(space[triangles[index]],match)
    xyz=np.einsum("ij,ijk->ik",bary,mesh.vertices[len(source):][triangles[index]])
    flat=patterns._lscm(xyz,faces)
    orient=np.cross(np.pad(flat[faces[:,1]]-flat[faces[:,0]],((0,0),(0,1))),
                    np.pad(flat[faces[:,2]]-flat[faces[:,0]],((0,0),(0,1))))[:,2]
    if np.median(orient)<0:
        flat[:,1]*=-1
        orient*=-1
    if mirrored:
        flat[:,0]*=-1
    rings=patterns._boundary_loops(faces)
    rings.sort(key=lambda order:Polygon(flat[order]).area,reverse=True)
    contour=[Contour(flat[order],xyz[order],float(np.sqrt(error.max(initial=0.)))) for order in rings]
    return contour,not np.any(orient<1.e-9)


def release_grade(contours,orientation):
    validity=Polygon(contours[0].flat,[a.flat for a in contours[1:]]).is_valid
    return bool(validity and orientation and
                all(c.stats()["maxUvMappingErrorMm"]<.05 and c.stats()["edgeP95Pct"]<4.0 for c in contours))


def ink_regions(part,row):
    pending=defaultdict(list)
    for command in row.get("reliefCuts",()):
        finish=command.get("trimFinish")
        if not finish or finish==part.finish:
            continue
        pending[(finish,command.get("trimMark","Common"),"crest")].extend(command["floor"])
    for item in row.get("paintTrims",()):
        if item["finish"]==part.finish:
            continue
        kind="removable" if part.mark=="Common" and item["mark"]!="Common" else "inlay"
        pending[(item["finish"],item["mark"],kind)].append(item["meshLoops"])
    return pending


def line_svg(coords):
    start,*rest=coords
    return "M %.4f,%.4f"%tuple(start)+"".join(" L %.4f,%.4f"%tuple(v) for v in rest)+" Z"


def write_svg(path,name,loops,outline=None):
    parts=[c.flat for loop in loops for c in loop]
    if outline is not None:
        parts.extend(outline)
    merged=np.vstack(parts)
    z=merged.min(0)
    size=np.maximum(np.ptp(merged,axis=0),[75.,20.] if outline is not None else [1.,1.])+12.
    def translate(a):
        raw=a-z+6.
        return np.column_stack((raw[:,0],size[1]-raw[:,1]))

    tags=[]
    if outline is not None:
        for ring in outline:
            tags.append(f'<path d="{line_svg(translate(ring))}" fill="none" stroke="#787a80" stroke-width=".24"/>')
    for loop in loops:
        data=" ".join(line_svg(translate(c.flat)) for c in loop)
        tags.append(f'<path d="{data}" fill="none" stroke="#a51c27" stroke-width=".15" fill-rule="evenodd"/>')
    if outline is not None:
        y=size[1]-3
        tags.append(f'<path d="M 6,{y:.3f} h 50 M 6,{y-1.5:.3f} v 3 M 56,{y-1.5:.3f} v 3" '
                    'fill="none" stroke="#111" stroke-width=".25"/>')
        tags.append(f'<text x="58" y="{y+.9:.3f}" font-size="2.5" fill="#111">50 mm at 100%</text>')
    size_x,size_y=size
    description="Gray shell and 50 mm scale are placement guides." if outline is not None else "Paths for a supplier-cut sample."
    path.write_text((f'<svg xmlns="http://www.w3.org/2000/svg" width="{size_x:.4f}mm" height="{size_y:.4f}mm" '
                     f'viewBox="0 0 {size_x:.4f} {size_y:.4f}"><title>{escape(name)}</title>'
                     f'<desc>{description}</desc>'+"".join(tags)+"</svg>\n"),encoding="utf8")


def review_status(row):
    if row["grade"]:
        return "Full cut"
    local=sum(piece["grade"] for piece in row["individual"])
    return f"{local}/{len(row['individual'])} local cuts" if local else "Guide only"


def paper(destination,sets):
    book=Book(destination,"Exterior accents and changeable markings","C1 / Finish masks")
    pages=defaultdict(list)
    for record,pat,colors in sets:
        for (finish,mark,kind),zones in colors.items():
            paint_card(book,record,pat,finish,mark,kind,zones)
            pages[record["parent"]].append(book.page)
    book.save()
    return dict(pages)


def paint_card(book,record,pat,finish,mark,kind,zones):
    label=("Both suits" if record["partMark"]==mark=="Common" else
           "Mark "+(mark if mark!="Common" else record["partMark"]))
    part=record["parent"]
    job=next(q for q in record["passes"] if (q["finish"],q["mark"],q["kind"])==(finish,mark,kind))
    job["page"]=book.page+1
    book.start(part+" / "+label,record["name"],
               "Print the guide SVG at actual size. Align the panel edge, holes and formed details. "
               "Test with paper before placing the finish on a detached part.",
               bookmark=f"{part} / {label} / {finish} / {kind}")
    book.ruler(15,55)
    b=np.asarray(pat.bounds).reshape(2,2)
    width,height=b[1]-b[0]
    scale=min((W-40)/width,139./height,1.)
    off=np.array([(W-width*scale)/2.,71.+height*scale])
    def chart(points):
        return off+np.asarray(points)*[scale,-scale]
    for ring in pat.loops:
        book.poly(chart(pat.points[ring]),color=RULE,close=True,t=.29)
    for target in zones:
        for i,contour in enumerate(target):
            tone=COLORS.get(finish,"#57676e")
            book.poly(chart(contour.flat),color=tone,close=True,t=.45,
                      fill=tone if i==0 and len(target)==1 else None)
    book.txt(13,218,f"Panel at {scale:.1%} / Ruler above at full size",9.3,BOLD,INK,maxw=W-26)
    book.txt(13,227,f"{finish} / {label} / {review_status(job)}",12,BOLD,INK,maxw=W-26)
    book.txt(13,234,job["files"][1],9.3,BOLD,INK,maxw=W-26)
    instruction=("Dry-fit a removable accent on the shared shell. Lift it off before changing suits."
                 if kind=="removable" else "Protect holes and return lips. Apply this accent off the wearer.")
    if not job["grade"]:
        instruction+=" Use the large outline for placement only. Check any separate pieces by hand."
    book.para(13,241,instruction,W-26,10,5.2)


def packet(target,*,swap_only=False):
    reg=assembly()
    entries=[]
    for key,p in reg.parts.items():
        row=reg.details.get(key,{})
        if not (row.get("reliefCuts") or row.get("paintTrims")):
            continue
        requested=ink_regions(p,row)
        if swap_only:
            requested={name:polys for name,polys in requested.items() if name[2]=="removable"}
        if not requested:
            continue
        pat=patterns.flatten_part(p,exterior=True)
        full=[pat.points[loop] for loop in pat.loops]
        cards={}
        data=dict(parent=key,name=p.name,region=p.region,partMark=p.mark,outlineMetric=pat.metrics,passes=[])
        for (finish,mark,kind),loops in requested.items():
            colors=cards[(finish,mark,kind)]=[development(p,pat,s) for s in loops]
            bounds=[c.stats() for s in colors for c in s]
            rim_gap=min(nearest_rim_3d(p,pat,s) for s in colors)
            grade=(rim_gap>=1.0 and
                   all(release_grade(s,pat.metrics["flipped_triangles"]==0) for s in colors))
            name=f"{key}-{mark}-{finish}-{kind}"
            vector=target/f"{name}-{'cut' if grade else 'hold'}.svg"
            guide=target/f"{name}-guide.svg"
            write_svg(vector,name,colors)
            write_svg(guide,name,colors,full)
            files=[vector.name,guide.name]
            individual=[]
            if not grade:
                for i,s in enumerate(loops,1):
                    try:
                        chart,orientation=local_development(
                            p,s,
                            mirrored=pat.metrics.get("mirrored_for_exterior",False))
                        near=nearest_rim_3d(p,pat,chart)
                        local_grade=near>=1.0 and release_grade(chart,orientation)
                        placement=target/f"{name}-piece{i:02d}-{'cut' if local_grade else 'hold'}.svg"
                        write_svg(placement,name,[chart])
                        files.append(placement.name)
                        individual.append(dict(piece=i,grade=local_grade,rimGapMm=near,
                               contours=[loop.stats() for loop in chart],file=placement.name))
                    except ValueError as failure:
                        individual.append(dict(piece=i,grade=False,problem=str(failure)))
            data["passes"].append(dict(finish=finish,mark=mark,kind=kind,grade=grade,rimGapMm=rim_gap,
                       limits="Geometric screen only. Trial fit every cut.",
                       contours=bounds,individual=individual,files=files))
        entries.append((data,pat,cards))
        print(key,[(row["finish"],row["grade"]) for row in data["passes"]],flush=True)
    if not entries:
        raise ValueError("The active assembly contains no accent masks.")
    report=dict(revision="C1",units="mm",shapeId=shape_id(reg),physicalAcceptance="pending",
                solver="Patterns",
                charts="Exterior Patterns development, traced with chart barycentrics and true 3D segment lengths.",
                parts=[entry[0] for entry in entries])
    report["pdf_pages_by_id"]=paper(target/"Finish-masks.pdf",entries)
    (target/"Finish-masks.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf8")
    with ZipFile(target/"Finish-masks.zip","w",ZIP_DEFLATED) as z:
        guide=Path(__file__).with_name("TORSO-ACCENTS.md")
        if guide.is_file():
            z.write(guide,guide.name)
        for rec in report["parts"]:
            for job in rec["passes"]:
                for f in job["files"]:
                    z.write(target/f,f)
        for srv in ("Finish-masks.json","Finish-masks.pdf"):
            z.write(target/srv,srv)


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--out",type=Path,default=OUT)
    cli.add_argument("--swap-only",action="store_true")
    opts=cli.parse_args()
    folder=opts.out.resolve()
    if not any(folder.is_relative_to((ROOT/key).resolve()) for key in ("private","build")):
        cli.error("Store the fitted packet under private/ or build/.")
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder,prefix=".mask-layout-") as staging:
        staged=Path(staging)
        packet(staged,swap_only=opts.swap_only)
        for name in ("Finish-masks.json","Finish-masks.pdf","Finish-masks.zip"):
            (staged/name).replace(folder/name)

if __name__=="__main__":
    main()
