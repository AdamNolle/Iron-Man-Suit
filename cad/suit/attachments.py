"""Inside views, three-point chord measurements and overlay checks for each soft pad.

Only the private assembly can be used as a source. The plotted elevations have
their own scales. Numerical reference lengths are straight 3-D chords on the
unpainted print. Test with paper and removable dots before committing a joint.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import csv
import json
import math

import igl
import numpy as np
from scipy.spatial import distance

from assembly import assembly
from fitting import OUT, save_json
from patterns import _boundary_loops
from paper import Book, W, BOLD, BOOK, TITLE, INK, SOFT, MIST, RULE, RED, PINK, COOL, GOLD, WHITE

ZONES = ["Chest", "Reactor", "Entry", "Back", "Abdomen", "Pelvis", "Thighs", "Knees",
         "Shins", "Boots", "Shoulders", "Upper arms", "Elbows", "Forearms", "Hands", "Helmet"]
MOTION = {"wing": "rear leaf", "visor": "lift-off face", "access": "front apron"}


def unit(v):
    return v / np.linalg.norm(v)


def rim_distance(point, segments):
    a, b = segments[:, 0, :], segments[:, 1, :]
    ab = b-a
    u = ((point-a)*ab).sum(axis=1) / np.maximum(1e-12, (ab*ab).sum(axis=1))
    return np.linalg.norm((a+ab*u.clip(0, 1)[:, None])-point, axis=1).min()


def shell(mesh):
    n = int(mesh.metadata["inner_count"])
    inside, outside = np.asarray(mesh.vertices[:n]), np.asarray(mesh.vertices[n:n*2])
    faces = np.asarray(mesh.metadata["uv_faces"], dtype=np.int64)
    loops = _boundary_loops(faces)
    edges = np.vstack([np.column_stack((loop, np.roll(loop, -1))) for loop in loops])
    return inside, outside, loops, edges


def project(inner, outer, rims):
    # The viewer is on the skin side. Rotate in the page plane only.
    normal = unit(np.mean(inner - outer, axis=0))
    up = np.array([0.,0.,1.]) if abs(normal[2]) < .95 else np.array([0.,1.,0.])
    right = unit(np.cross(up, normal))
    up = np.cross(normal, right)
    coords = np.stack((right,-up),axis=1)
    pts = inner[rims] @ coords
    candidates = []
    for degrees in range(-90,90,3):
        c,s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
        rot = np.array([[c,s],[-s,c]])
        screen = pts @ rot
        dx, dy = np.maximum(1e-9, np.ptp(screen, axis=0))
        scale = min(60/dx, 40/dy)
        candidates.append((scale*(1-abs(degrees)*.00045), coords@rot))
    axes = max(candidates, key=lambda v: v[0])[1]
    image = inner @ axes
    ctr = (image.min(axis=0)+image.max(axis=0))*.5
    scale = min(np.array([60.,40.])/np.maximum(1.e-9,np.ptp(image,axis=0)))
    xy = (image-ctr)*scale
    rim_xy = xy[rims]
    i,j = np.unravel_index(np.argmax(distance.cdist(rim_xy, rim_xy)), (len(rims),len(rims)))
    a,b = int(rims[i]),int(rims[j])
    if xy[a,0] > xy[b,0]:
        a,b=b,a
    v=xy[b]-xy[a]
    area = np.abs((rim_xy-xy[a])@np.array([v[1],-v[0]]))
    c=int(rims[area.argmax()])
    return xy, np.array([a,b,c]), lambda q: (q@axes-ctr)*scale


def evaluate(reg, data):
    @lru_cache(None)
    def geometry(key):
        return shell(reg.parts[key].mesh)

    results = {}
    for key, row in data.items():
        if not row["pads"]:
            continue
        p=reg.parts[key]
        inner, outer, loops, edges=geometry(key)
        xy, indices, plot = project(inner,outer,np.unique(edges))
        ref = inner[indices]
        pads = []
        for i, pad in enumerate(row["pads"], 1):
            point=np.array(pad["point"],dtype=float)
            rim = rim_distance(point, inner[edges])
            mate = pad["mate"]
            gap=pad["gap"]
            normal_gap = None
            other_rim = None
            if mate:
                q = reg.parts[mate]
                if q.movement != p.movement or q.side not in ("",p.side):
                    raise ValueError(f"Mount straddles a movement boundary on {key}, {mate}")
                # Use the true nearest triangle as well as the original direction ray.
                sq,_,near = igl.point_mesh_squared_distance(point[None,:], q.mesh.vertices, q.mesh.faces)
                normal_gap = math.sqrt(max(0,float(sq[0])))
                other_rim = None
                if "inner_count" in q.mesh.metadata:
                    _, seat, _, seat_edges = geometry(mate)
                    other_rim = rim_distance(near[0],seat[seat_edges])
                if normal_gap > gap+.03:
                    raise ValueError(f"Check fitted backing or stale file on {key} site {i}")
            if rim<0.01 or not np.all(np.isfinite(point)):
                raise ValueError(f"Degenerate trial site on {key} site {i}")
            chords = np.linalg.norm(point-ref,axis=1)
            shared = bool(mate.startswith("C-") and p.mark!="Common")
            flags = []
            if shared: flags.append("swap")
            if min(rim,other_rim if other_rim is not None else rim) < 3: flags.append("rim")
            if normal_gap is not None and normal_gap < 1: flags.append("thin")
            pads.append(dict(number=i, xyz=point.tolist(), paper=plot(point).round(3).tolist(),
                             distances=chords.round(2).tolist(), rim=round(rim,2), mate=mate,
                             ray=gap, clearance=None if normal_gap is None else round(normal_gap,2),
                             otherRim=None if other_rim is None else round(other_rim,2),flags=flags))
        results[key]=dict(anchors=ref.round(3).tolist(), labels=xy[indices].round(3).tolist(),
                 loops=[xy[loop].round(3).tolist() for loop in loops], sites=pads,
                 carrier=row["carrier"], movement=MOTION.get(p.movement,""), area=p.region,
                 mark=p.mark, name=p.name, finish=p.finish)
    return results


def arrange(points):
    """Place labels clear of all sites and each other in a fixed rectangular frame."""
    points=np.array(points)
    labels=[]
    # Place crowded labels first. Previous points are penalties for crossings.
    order=np.argsort(np.partition(distance.cdist(points, points),1,axis=1)[:,1])
    best={}
    for i in order:
        p=points[i]
        scores=[]
        for d in [4.4,6.4,8.6,11,14,18,21]:
            angles=np.arange(24)*np.pi/12
            opts=p+d*np.column_stack((np.cos(angles),np.sin(angles)))
            valid=(np.abs(opts[:,0])<=36)&(np.abs(opts[:,1])<=24)
            if not valid.any():continue
            opts=opts[valid]
            margin=np.minimum(distance.cdist(opts, points).min(axis=1)-3.65,
                              distance.cdist(opts, labels).min(axis=1)-5.9 if labels else 999)
            score=margin.clip(None,1.6) - d*.14 + (opts@p)*.00058
            possible=(margin>=0)
            if possible.any():
                score[~possible]=-1000
                scores.append((score.max(), opts[score.argmax()]))
                if d>=6.4:break
        if not scores:
            raise ValueError("Labels do not fit in the available drawing")
        label=max(scores,key=lambda v:v[0])[1]
        labels.append(label)
        best[i]=label
    return [best[i] for i in range(len(points))]


def detail(b, key, datum, top, plate, atlas):
    x,y=51,top+36
    b.txt(13,top+2,key,12,BOLD,RED)
    b.txt(46,top+2,datum["name"],12.5,TITLE,INK,maxw=81)
    b.txt(W-13,top+2,f'{plate}    /    Atlas {atlas}    /    {datum["finish"]}',8.5,BOLD,SOFT,"right",maxw=72)
    b.rect(13,top+9,76,54,MIST)
    circles=datum["labels"]+[p["paper"] for p in datum["sites"]]
    labels=arrange(circles)
    for loop in datum["loops"]:
        b.poly(np.array(loop)+[x,y],INK,.33,close=True)
    for i,(a,p) in enumerate(zip(circles,labels)):
        color=COOL if i<3 else RED
        b.line(a[0]+x,a[1]+y,p[0]+x,p[1]+y,.2,color)
    for i,(a,p) in enumerate(zip(circles,labels)):
        color=COOL if i<3 else RED
        b.circle(p[0]+x,p[1]+y,2.32,color,color)
        b.txt(p[0]+x,p[1]+y+.95,"ABC"[i] if i<3 else i-2,7.9,BOLD,WHITE,"center")
        b.circle(a[0]+x,a[1]+y,.93,WHITE,color,.2)
    kind = datum["carrier"]
    b.txt(94,top+11,kind,9.8,BOLD,INK,maxw=W-108)
    for col,xx in zip(["Site","A","B","C","Edge","Gap","Seat"],[95,112,126,140,154,167,172]):
        b.txt(xx,top+18,col,8.3,BOLD,COOL if col in ("A","B","C") else SOFT,"left" if col in ("Site","Seat") else "right")
    b.line(94,top+20,W-13,top+20)
    for j,site in enumerate(datum["sites"]):
        change="swap" in site["flags"]
        tight="rim" in site["flags"]
        yy=top+25+j*6.1
        b.txt(96,yy,str(j+1),9,BOLD,RED)
        for xx,val in zip((112,126,140),site["distances"]):
            b.txt(xx,yy,f"{val:.1f}",9,BOOK,INK,"right")
        b.txt(154,yy,f'{site["rim"]:.1f}',8.9,BOLD if tight else BOOK,RED if tight else INK,"right")
        g=site["clearance"]
        b.txt(167,yy,"—" if g is None else f"{g:.2f}",8.9,BOOK,INK,"right")
        b.txt(172,yy,site["mate"] or "Textile",8.5,BOLD if change else BOOK,RED if change else INK,maxw=30.5)
    a,c,d=np.array(datum["anchors"])
    pairs=[f"{letter}   {np.linalg.norm(t-s):.1f}" for letter,s,t in (("AB",a,c),("AC",a,d),("BC",c,d))]
    b.txt(94,top+50,"       ".join(pairs),8.8,BOLD,COOL)
    flags=set(tag for p in datum["sites"] for tag in p["flags"])
    if key in ("C-C01","46-R10","C-G44-L","C-G44-R"):
        copy="Assembly hardware sets position. Keep optics and bores clear."
    elif "swap" in flags:
        copy="Lift off for a suit change. Keep the shared seat serviceable."
    elif "rim" in flags:
        copy="Trial point close to an edge. Move the support or omit the dot."
    elif "thin" in flags:
        copy="Small gap. Check thin paper first and keep both faces bare."
    elif datum["movement"]:
        copy="Keep the whole attachment on the "+datum["movement"]+"."
    else:
        copy="Fit on the mock-up before trimming the attachment."
    b.para(94,top+56.5,copy,108,8.8,4.1,RED if flags else SOFT)
    b.line(13,top+66.5,W-13,top+66.5,.19)


def guides(b, records, groups, pages):
    sites=[p for row in records.values() for p in row["sites"]]
    flagged=Counter(s for p in sites for s in p["flags"])
    mates=sum(bool(p["mate"]) for p in sites)
    b.start("Index   /   Inside views","Where the pieces meet",
        f'{len(records)} printed panels   /   {len(sites):,} proposed attachment points   /   {mates} land on another panel')
    b.txt(13,50,"Area",9,BOLD,SOFT)
    b.txt(100,50,"Panels",9,BOLD,SOFT,"right")
    b.txt(137,50,"Sites",9,BOLD,SOFT,"right")
    b.txt(W-13,50,"Drawing pages",9,BOLD,SOFT,"right")
    for i,(zone,keys) in enumerate(groups.items()):
        y=58+8.15*i
        if i%2==0:b.rect(13,y-5.4,W-26,8,MIST)
        b.txt(16,y,zone,10,BOLD,INK)
        b.txt(100,y,len(keys),10,BOOK,INK,"right")
        b.txt(137,y,sum(len(records[k]["sites"]) for k in keys),10,BOOK,INK,"right")
        start,stop=pages[keys[0]][0],pages[keys[-1]][0]
        b.txt(W-15,y,f"{start} – {stop}" if start!=stop else str(start),10,BOLD,RED,"right")
        b.c.linkRect("",f"p{start:03d}",(13*72/25.4,(b.height-y-1)*72/25.4,(W-13)*72/25.4,
                        (b.height-y+5)*72/25.4),relative=0,thickness=0)
    b.txt(13,198,"Before you transfer a single mark",15,TITLE,INK)
    b.para(13,206,"Choose one mark and its common parts. Use the plate code for the print and the Atlas page for the installed orientation. All distances are in millimeters. The small views are rotated for clarity. Do not measure paper drawings or use the centers as holes.",W-26,10,4.8)
    b.note(228,"Use the hardware drawings for non-panel mounts",
           "Digit tabs, electronics, axles, rollers and stock parts use their own fixtures. The Atlas covers every piece. "
           "Use the carrier and wiring books for the actual strap and cable paths.",28)
    b.start("Transfer   /   Paper first","Read a panel drawing",
       "Work from the inside of a loose, unfinished print. A, B and C mark the inner lip of the rigid panel.")
    b.rect(13,45,77,64,MIST)
    b.poly([[23,81],[31,58],[69,52],[81,76],[71,99],[36,93]],INK,.4,True)
    for x,y,lab in [(23,81,"A"),(69,52,"B"),(71,99,"C")]:
        b.line(x,y,50,73,.28,COOL,True)
        b.circle(x,y,3,COOL,COOL)
        b.txt(x,y+1.15,lab,9,BOLD,WHITE,"center")
    b.circle(50,73,3,RED,RED)
    b.txt(50,74.2,"1",9,BOLD,WHITE,"center")
    b.txt(96,52,"01    Find the three references",11.2,BOLD,COOL)
    b.para(96,60,"Rotate the loose part to match the outline. Use the long axis, cutouts and handedness. Mark the blue rim points in removable tape. Check AB, AC and BC with dividers or a caliper held in free space.",106,10,4.9)
    b.para(96,91,"All A, B and C lengths are straight chords. A tape wrapped along a curved face will read too long.",106,9.6,4.7,SOFT)
    for y,title,copy in [
         (119,"02    Mark a trial center",
          "Use A and B to position the red dot, then C as a cross-check. Use cardboard sticks cut to length for larger spans. If you cannot reach the point in a straight line, transfer onto a mock-up using the isolated 3D view. Check the part ID again if the three spans disagree."),
         (151,"03    Check both edges and the gap",
          f"Edge is the distance to the nearest rim on this panel. The {flagged['rim']} red edge entries have less than 3 mm on one side of the joint. Gap is the nearest bare CAD surface on the listed seat. A dash means no rigid seat was specified. The CSV also reports the second rim and the original survey ray."),
         (183,"04    Choose the attachment after a dry fit",
          f"{flagged['thin']} sites are below 1 mm of separation. Try a paper feeler at each actual spot. Mask the contact faces. Use the backing or a keeper around the edge when a soft pad would lift the trim. Do not put a thick pad or hook tape in a narrow relief."),
         (215,"05    Preserve the changeover",
          f"Red seat codes identify {flagged['swap']} sites where a variant meets a common part. Fasten to a removable cover or a thin captive tab carried by the variant. Keep shared parts intact. Label left and right and repeat the complete motion check after every change.")]:
        b.txt(13,y,title,11,BOLD,RED)
        end=b.para(13,y+6,copy,W-26,9.9,4.7)
        if end>y+30:raise ValueError(title)
    b.txt(13,252,"Trial points are not structural fasteners. Check every actual stack off the body.",10,BOLD,SOFT)


def run():
    def get(name):return json.loads((OUT/(name+".json")).read_text(encoding="utf8"))
    manifest=get("manifest")
    atlas=get("Atlas")
    plates=get("plates")
    revision=manifest["revision"]
    if revision!=atlas["revision"] or revision!=plates["manifestRevision"]:
        raise ValueError("Rebuild the atlas and plates before the attachment book")
    plate_ids={p["id"]:q["id"] for q in plates["plates"] for p in q["parts"]}
    reg=assembly()
    for rec in manifest["parts"]:
        obj=reg.parts[rec["id"]]
        if not np.allclose(rec["bounds"],obj.mesh.bounds,atol=.001,rtol=0):
            raise ValueError("Rebuild geometry first: "+obj.id)
    rows=evaluate(reg,get("mounts"))
    counts=Counter(tag for v in rows.values() for p in v["sites"] for tag in p["flags"])
    print(len(rows),"panels,",sum(len(v["sites"]) for v in rows.values()),"dots,",counts)
    groups=defaultdict(list)
    pages={}
    tasks=[]
    for i,area in enumerate(ZONES):
        keys=sorted((k for k,v in rows.items() if v["area"]==area),
                     key=lambda k:({"Common":0,"43":1,"46":2}[rows[k]["mark"]],k))
        if not keys:continue
        groups[area]=keys
        for start in range(0,len(keys),3):
            subset=keys[start:start+3]
            for key in subset:pages[key]=[3+len(tasks)]
            tasks.append((area,subset))
    assert set(pages)==set(rows)
    b=Book(OUT/"Mounting.pdf","Attachment maps · "+revision,"Assembly    /    "+revision+"    /    Mounting")
    guides(b,rows,groups,pages)
    for area,keys in tasks:
        b.start("Inside view   /   Reference only",area+"    /    "+keys[0],
            "Use straight spans from the blue points. Check red seats for a removable connection. See page 2.",
            bookmark=area+"   ·   "+keys[0] if keys[0]==groups[area][0] else False)
        for k,key in enumerate(keys):
            detail(b,key,rows[key],45+k*72,plate_ids[key],", ".join(map(str,atlas["pdf_pages_by_id"][key])))
    b.save()
    save_json(OUT/"Mounting.json",dict(revision=revision,units="mm",pdf_pages_by_id=pages,
              flags=counts,manifest_entries=len(rows),page_count=b.page,parts=rows))
    with (OUT/"Mounting.csv").open("w",encoding="utf-8-sig",newline="") as fp:
        writer=csv.writer(fp)
        writer.writerow(["Part","Plate","Page","Site","From A mm","From B mm","From C mm","Rim mm","Mate",
                         "Gap mm","Seat rim mm","Ray mm","X mm","Y mm","Z mm","Check","Trial thickness mm","Result"])
        for key in pages:
            for p in rows[key]["sites"]:
                writer.writerow([key,plate_ids[key],pages[key][0],p["number"],*p["distances"],p["rim"],p["mate"],
                            p["clearance"],p["otherRim"],p["ray"],*p["xyz"]," ".join(p["flags"]),"",""])


if __name__=="__main__":
    run()
