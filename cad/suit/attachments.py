"""Inside views and soft-tab seat trials for C1 trim without printed lace eyes.

Drawings are private and have their own scales. Numerical reference lengths are
straight 3-D chords on the unpainted print. Stitches.pdf owns all printed eyes.
"""
from argparse import ArgumentParser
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
from fitting import OUT, PRIVATE, save_json
from mounts import interface, survey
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
    refs = [plate, f"Atlas {atlas}" if atlas else "", datum["finish"]]
    b.txt(W-13,top+2,"  /  ".join(ref for ref in refs if ref),8.5,BOLD,SOFT,"right",maxw=72)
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
    b.txt(94,top+11,"Removable soft-tab trial",9.8,BOLD,INK,maxw=W-108)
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
    if "thin" in flags:
        copy="Use an edge keeper if the tab cannot lie flat in the gap."
    elif "rim" in flags:
        copy="Close to a rim. Reposition the soft support on the loose panel."
    elif "swap" in flags:
        copy="Lift off for a suit change. Leave the shared seat clear."
    elif datum["movement"]:
        copy="Keep the whole attachment on the "+datum["movement"]+"."
    else:
        copy="Fit on the mock-up before trimming the attachment."
    b.para(94,top+56.5,copy,108,8.8,4.1,RED if flags else SOFT)
    b.line(13,top+66.5,W-13,top+66.5,.19)


def guides(b, records, groups, pages, digit_count, unresolved_count):
    sites=[p for row in records.values() for p in row["sites"]]
    flagged=Counter(s for p in sites for s in p["flags"])
    mates=sum(bool(p["mate"]) for p in sites)
    extra=f"The final pages cover {digit_count} glove tabs"
    if unresolved_count:
        extra+=f" and {unresolved_count} trim pieces with no candidate seat"
    b.start("Index   /   Soft attachments","Removable soft tabs",
        f'{len(records)} trim pieces with {mates} candidate tab sites. {extra}.')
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
    y = max(138,61+8.15*len(groups))
    b.txt(13,y,"Pick the correct fastening",15,TITLE,INK)
    y = b.para(13,y+8,"Use Stitches.pdf for every existing base or trim eye pair, including HOLD and GUIDE calls. Use this book only for the listed soft-tab trim and glove tabs. Keep hinge, lens, lamp and carrier fixtures on their own assembly sheets.",W-26,10,4.8)
    y = b.para(13,y+4,"Choose one mark and its common parts. Match part ID and handedness. The small views rotate for clarity and are diagram scale. All listed distances are in millimeters.",W-26,10,4.8)
    b.note(y+4,"Attach by hand with prefinished soft parts",
           "Use textile with captive keeper loops, prefinished webbing and removable wrap-around hook-and-loop. "
           "Fold loose ends flat. Keep hooks, knot ends and panel edges away from skin and moving joints.",25)
    b.start("Transfer   /   Paper first","Find a trial tab seat",
       "Work from the inside of a loose, unfinished print. A, B and C refer to features on its inner lip.")
    b.rect(13,45,77,64,MIST)
    b.poly([[23,81],[31,58],[69,52],[81,76],[71,99],[36,93]],INK,.4,True)
    for x,y,lab in [(23,81,"A"),(69,52,"B"),(71,99,"C")]:
        b.line(x,y,50,73,.28,COOL,True)
        b.circle(x,y,3,COOL,COOL)
        b.txt(x,y+1.15,lab,9,BOLD,WHITE,"center")
    b.circle(50,73,3,RED,RED)
    b.txt(50,74.2,"1",9,BOLD,WHITE,"center")
    b.txt(96,52,"01    Find the three references",11.2,BOLD,COOL)
    b.para(96,60,"Rotate the loose part to match the outline. Use the long axis, cutouts and handedness. The blue rim points are locating references. Hold a straight paper guide across a span between points if needed.",106,10,4.9)
    b.para(96,91,"Lengths AB, AC and BC are straight across the open space. The sketch is a locator for a dry trial.",106,9.6,4.7,SOFT)
    for y,title,copy in [
         (119,"02    Mark a trial center",
          "Locate the red point from A and B, then check C. Hold a flat strip of paper across each reference span. Try a folded paper tab first. The red point shows where to start testing the contact under the trim."),
         (151,"03    Check both edges and the gap",
          f"Edge is distance to the nearest rim on this panel. The {flagged['rim']} red edge entries have less than 3 mm on at least one side. Gap is distance to the nearest bare surface on the listed seat. The CSV also lists its nearest rim."),
         (183,"04    Choose the attachment after a dry fit",
          f"{flagged['thin']} of {mates} sites have under 1 mm of bare separation. Test paper, then the actual tab. Keep hook-and-loop outside narrow stacks. Use a free edge or an outside textile pocket. Keep printed eyes and moving seats free."),
         (215,"05    Preserve the changeover",
          f"Red seat codes identify {flagged['swap']} sites where a variant meets a common part. Capture a prefinished tab in a textile keeper or use a removable cover. Keep the common seat clear. Check the seam with the real textile and label each side.")]:
        b.txt(13,y,title,11,BOLD,RED)
        end=b.para(13,y+6,copy,W-26,9.9,4.7)
        if end>y+30:raise ValueError(title)
    b.txt(13,252,"Check every textile stack off the body before a helper-supported fit.",10,BOLD,SOFT)


def sequence(b):
    b.start("Fit   /   Tool-free assembly","Off-body attachment checks",
            "Prepare the soft parts and prove the release on an empty, supported torso before a worn trial.")
    steps = [
        ("Use printed eyes where provided",
         "For base ties, use the two-hole path in Stitches.pdf for the prefinished 2 mm soft ties. For registered trim, align both printed eyes and use the specified 1 mm soft tie. Fold ends flat on the same backing and hold any blocked route."),
        ("Capture each tab on its own backing",
         "Slip prefinished webbing through an existing textile or printed keeper, then close a removable hook-and-loop wrap on the textile itself. Where needed, use a prefinished pocket that captures the trim at its edges. Leave lace eyes, hinge gaps and sight openings clear."),
        ("Keep the four front peels clear",
         "G53-L/R are the two upper red releases and G54-L/R are the two lower red releases. Keep each grip visible and independent of tabs, travel stops and cords. With a helper catching the shell, test all four in both orders. Confirm each works when its opposite remains attached."),
        ("Fit the removable abdomen and lumbar band",
         "Pick up and seat the upper shell with the G49 carry tabs before fitting the separate abdomen and lumbar band. Remove this band before standard exit. Keep its closure free of the upper shell, front apron and separately adjustable hip belt. Check P16 and P17 seated."),
        ("Keep the three light branches on textile",
         "The chest lamps and USB bank stay on the independent shirt bib. Each palm lead stays on its glove and forearm sleeve. Test removal with power isolated. Remove any soft tab or guide that tethers a shell, slows the four peels or pinches a wire."),
    ]
    for i, (title, copy) in enumerate(steps):
        y = 51+36*i
        b.txt(13,y,title,11.5,BOLD,RED)
        if b.para(13,y+7,copy,W-26,9.8,4.7)>y+33:
            raise ValueError(title)
    b.note(233,"Accept the joint by hand",
           "Flex and gently tug the loose assembly. Check every attachment through intended motion, with the tabs and straps dressed as worn. Use a helper until front release and standard exit both pass.",23)


def supplementary(b, reg, pending, pages):
    kinds = [
        ("Glove tabs", "Use a prefinished wrap-around soft tab on each glove segment. Check knuckle bend and fingertip entry with each part in place. Keep the touch side soft and the tab on a single moving segment.", "digit"),
        ("Trim needing a pocket trial", "These trim pieces have no usable contact in the survey. Trial a removable textile pocket or edge keeper on the listed backing with the loose panels in hand. Hold the trim if the pocket cannot clear the moving seams.", "overlay"),
    ]
    for title, copy, kind in kinds:
        keys = sorted((key for key, item in pending.items() if item["mount"]==kind),
                      key=lambda key: (reg.parts[key].region, key))
        for offset in range(0,len(keys),28):
            b.start("Textile   /   Bench trial",title,copy)
            b.txt(13,48,"Trim",9,BOLD,SOFT)
            b.txt(53,48,"Installed position",9,BOLD,SOFT)
            b.txt(131,48,"Candidate backing" if kind=="overlay" else "Support",9,BOLD,SOFT)
            for i,key in enumerate(keys[offset:offset+28]):
                y = 56+7*i
                if i%2==0:
                    b.rect(13,y-4.5,W-26,6.8,MIST)
                b.txt(16,y,key,9,BOLD,RED)
                b.txt(53,y,reg.parts[key].name,9,BOOK,INK,maxw=74)
                mates=pending[key]["candidateMates"]
                seat=", ".join(mates[:2])+(", more in JSON" if len(mates)>2 else "")
                b.txt(131,y,seat or ("Matching glove segment" if kind=="digit" else "Pocket trial"),
                      8.4,BOOK,SOFT,maxw=72)
                pages[key]=[b.page]


def tabs_without_eyes(reg):
    tabs={}
    for key,data in reg.details.items():
        part=reg.parts[key]
        if part.mount not in ("overlay","digit") or data["ports"] or data["stitches"]:
            continue
        tabs[key]=dict(mount=part.mount, candidateMates=[q.id for q in interface(reg,part)])
    return tabs


def run(destination):
    def read(name, optional=False):
        file=destination/(name+".json")
        if optional and not file.is_file():
            return {}
        return json.loads(file.read_text(encoding="utf-8"))
    manifest=read("manifest")
    revision=manifest["revision"]
    if revision!="C1":
        raise ValueError("Generate a fitted C1 manifest first.")
    atlas=read("Atlas",optional=True)
    atlas_pages=atlas.get("pdf_pages_by_id",{}) if atlas.get("revision")==revision else {}
    plates=read("plates",optional=True)
    printed={p["id"]:p for p in manifest["parts"]}
    plate_ids={p["id"]:q["id"] for q in plates.get("plates",[]) for p in q["parts"]
               if plates.get("manifestRevision")==revision and p["id"] in printed
               and p.get("sha256")==printed[p["id"]].get("sha256")}
    reg=assembly()
    if set(printed)!=set(reg.parts):
        raise ValueError("Refresh the fitted C1 manifest for the current assembly.")
    for key,rec in printed.items():
        obj=reg.parts[key]
        if not np.allclose(rec["bounds"],obj.mesh.bounds,atol=.001,rtol=0):
            raise ValueError("Rebuild geometry first: "+obj.id)
    tabs=tabs_without_eyes(reg)
    stitches=read("Stitches",optional=True)
    if stitches and (stitches.get("revision")!=revision or set(stitches["tabsOnly"])!=set(tabs)):
        raise ValueError("Regenerate Stitches.pdf and Stitches.json from current C1 geometry.")
    survey_rows=survey(reg)
    overlays={key:survey_rows[key] for key,item in tabs.items() if item["mount"]=="overlay"}
    rows=evaluate(reg,overlays)
    pending={key:item for key,item in tabs.items() if key not in rows}
    digit_count=sum(item["mount"]=="digit" for item in pending.values())
    counts=Counter(tag for v in rows.values() for p in v["sites"] for tag in p["flags"])
    print(f"{len(rows)} trim pieces with surveyed seats, {digit_count} glove tabs, {len(pending)-digit_count} pocket trials")
    groups=defaultdict(list)
    pages={}
    tasks=[]
    for area in ZONES:
        keys=sorted((k for k,v in rows.items() if v["area"]==area),
                     key=lambda k:({"Common":0,"43":1,"46":2}[rows[k]["mark"]],k))
        if not keys:continue
        groups[area]=keys
        for start in range(0,len(keys),3):
            subset=keys[start:start+3]
            for key in subset:pages[key]=[4+len(tasks)]
            tasks.append((area,subset))
    assert set(pages)==set(rows)
    b=Book(destination/"Mounting.pdf","C1 tool-free attachment maps","Mark 43 / 46    /    C1    /    Mounting")
    guides(b,rows,groups,pages,digit_count,len(pending)-digit_count)
    sequence(b)
    for area,keys in tasks:
        b.start("Inside view   /   Reference only",area+"    /    "+keys[0],
            "Find the trim by ID. Blue marks locate the trim. Red trial points show where to test a removable textile tab.",
            bookmark=area+"   ·   "+keys[0] if keys[0]==groups[area][0] else False)
        for k,key in enumerate(keys):
            detail(b,key,rows[key],45+k*72,plate_ids.get(key),", ".join(map(str,atlas_pages.get(key,[]))))
    supplementary(b,reg,pending,pages)
    b.save()
    save_json(destination/"Mounting.json",dict(revision=revision,units="mm",pdf_pages_by_id=pages,
              flags=counts,manifest_entries=len(tabs),page_count=b.page,parts=rows,tabsWithoutSeats=pending))
    with (destination/"Mounting.csv").open("w",encoding="utf-8-sig",newline="") as fp:
        writer=csv.writer(fp)
        writer.writerow(["Part","Plate","Page","Site","From A mm","From B mm","From C mm","Rim mm","Mate",
                         "Gap mm","Seat rim mm","Ray mm","X mm","Y mm","Z mm","Check","Trial thickness mm","Result"])
        for key,data in rows.items():
            for p in data["sites"]:
                writer.writerow([key,plate_ids.get(key,""),pages[key][0],p["number"],*p["distances"],p["rim"],p["mate"],
                            p["clearance"],p["otherRim"],p["ray"],*p["xyz"]," ".join(p["flags"]),"",""])
        for key,row in pending.items():
            support="glove tab" if row["mount"]=="digit" else "pocket trial"
            writer.writerow([key,plate_ids.get(key,""),pages[key][0],"",*([""]*4),
                             ", ".join(row["candidateMates"]),*([""]*6),support,"",""])


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--output-dir",type=Path,default=OUT,help="Private fitted directory holding manifest.json")
    destination=cli.parse_args().output_dir.resolve()
    if not destination.is_relative_to(PRIVATE.resolve()):
        cli.error("Use a private fitted directory.")
    run(destination)
