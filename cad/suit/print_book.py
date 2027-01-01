"""Build the practical MK3S+ print queue, component register and STL archive.

Requires matching single-object slicer reports and the verified grouped projects.
Do not carry a previous report forward across a geometry revision.
"""
from __future__ import annotations
from collections import Counter
import csv
import json
import hashlib
import math
from zipfile import ZipFile, ZIP_DEFLATED

from fitting import OUT,save_json
from paper import Book, W, BOLD, INK, SOFT, RED, RULE, MIST, BOOK

PRIORITY=["Helmet","Entry","Chest","Reactor","Back","Abdomen","Power","Pelvis",
          "Shoulders","Upper arms","Elbows","Forearms","Hands","Thighs","Knees","Shins","Boots"]
TITLES={"Common":"Shared","43":"Mark 43","46":"Mark 46"}
KEYS={
    "T":"Tall. Check bed motion, clearance above the part and wobble during travel.",
    "F":"The model begins above layer one. Confirm the support base and the first model islands.",
    "E":"Little direct contact. Inspect the brim, support footprint and every first-layer island.",
    "S":"Over 40% support filament. Check how to reach the underside before starting.",
    "V":"An interface may touch a visible face. Review in layers and test cleanup on scrap.",
    "M":"Mechanical fit. Leave the bore, stop, seating face and corresponding joint bare.",
    "L":"Long multi-object plate over 6 h. Consider a smaller job to limit reprint loss.",
    "W":"A slicer warning needs review on the project before printing."
}
MASK={
    "overlay":"Mask the small bonding lands and leading lip. Fit the stand-off dry before coating.",
    "controls":"Leave guide tunnels, eyelets, bosses, stops and cord paths bare.",
    "crown-pivot":"Keep H04 pad footprint, pivot bore and rotating faces bare.",
    "lift-arm":"Keep H10 peel land, pivot bore and thrust faces bare.",
    "brow":"Keep eye and mouth openings free. Mask the two hinge pad locations.",
    "repeater":"Mask the inside, screw seats, cable exits and mating lip.",
    "controller":"Mask the inserts, switch, standoffs, vents, cable entries and grille seat.",
    "reactor":"Keep the light path, lens seats, retaining lips, holes and screw bosses clear.",
    "bib":"Leave bare. Fit only on a separate soft chest bib. No attachment to the shell.",
    "palm":"Keep elastic slots, optical pocket and cable exit bare.",
    "digit":"Keep the soft backing and all crease-side edges clean. Do not bond adjacent scales.",
    "peel":"Mask the pull and release lands. Keep the whole apron removable.",
    "wing":"Mask sling tabs and hinge-side edges. Keep the spine seam open.",
    "rail":"Keep the hinge sweep, guard lip and hardware bare.",
    "lace":"Leave lace attachment points and the flex edge bare.",
    "belt":"Mask belt and suspension contacts. Keep the adjustment tails free."
}


def read(stem):
    return json.loads((OUT/(stem+".json")).read_text(encoding="utf8"))


def hours(seconds):
    n=round(seconds/60)
    return f"{n//60}h {n%60:02d}m"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def warnings(p,stats):
    paths=stats["paths"]
    flags=[]
    if p["printSize"][2]>=150:flags.append("T")
    if paths["firstObjectLayer"]>.21:flags.append("F")
    elif paths["baseModel"][2]<40:flags.append("E")
    if paths["supportFraction"]>.40:flags.append("S")
    if paths.get("interface",{}).get("nearFace"):flags.append("V")
    if p["mount"] in {"lift-arm","crown-pivot","controls","reactor","bib","controller","repeater","palm"}:
        flags.append("M")
    if stats["warnings"]:flags.append("W")
    return flags


def examine():
    manifest,plan,individual,mounts,check=(read(key) for key in ("manifest","plates","slicing","mounts","assembly-check"))
    if manifest["revision"]!=plan["manifestRevision"] or not plan["archive"]:
        raise ValueError("The published plate set and the current export differ")
    parts={p["id"]:p for p in manifest["parts"] if p["printable"]}
    groups=plan["plates"]
    if Counter(a["id"] for q in groups for a in q["parts"])!=Counter(list(parts)):
        raise ValueError("Each printed part needs exactly one project")
    if not individual["orientation"]["preoriented_input"]:
        raise ValueError("Run slice_batch.py --preoriented for comparable checks")
    slices={a["id"]:a for a in individual["parts"] if a["status"]=="estimated"}
    seq=[]
    for n,q in enumerate(sorted(groups,key=lambda x:(list(TITLES).index(x["mark"]),PRIORITY.index(x["region"]),x["sequence"]))):
        if q["status"]!="verified" or q["verifiedPartCount"]!=len(q["parts"]):
            raise ValueError(q["id"])
        for file,digest in (("file","projectSha256"),("preview","previewSha256")):
            if sha(OUT/q[file])!=q[digest]:raise ValueError(q[file])
        q["number"]=n+1
        q["flags"]=set()
        if q.get("warnings"):q["flags"].add("W")
        if q["estimatedSeconds"]>21600 and len(q["parts"])>1:q["flags"].add("L")
        for placement in q["parts"]:
            k=placement["id"]
            row=parts[k]
            if not (placement["sha256"]==row["sha256"]==slices[k]["stl_sha256"]==sha(OUT/row["file"])):
                raise ValueError("Asset mismatch for "+k)
            stats=slices[k]["slice"]
            row.update(measured=stats,mounting=mounts[k],inspection=check["parts"][k],bed=placement,
                       flags=warnings(row,stats),queue=n+1,project=q["id"])
            q["flags"].update(row["flags"])
        q["flags"]=" ".join(k for k in KEYS if k in q["flags"])
        seq.append(q)
    return manifest,plan,seq,parts


def register(ordered,parts,pages):
    rows=[]
    for q in ordered:
        for position in q["parts"]:
            p=parts[position["id"]]
            stats=p["measured"]
            mounts=p["mounting"]
            paths=stats["paths"]
            wall=p["inspection"].get("wall") or {}
            xyz=p["printSize"]
            entry={
                "Order":q["number"],"Project":q["id"],"Print book page":pages[p["id"]][0],
                "Source model":p["id"],"Scope":p["mark"],"Region":p["region"],"Side":p["side"],
                "Name":p["name"],"Finish":p["finish"],"Inspect":" ".join(p["flags"]),
                "STL X mm":xyz[0],"STL Y mm":xyz[1],"STL Z mm":xyz[2],
                "Plate X min mm":position["xMm"],"Plate Y min mm":position["yMm"],"Plate rotation deg":position["yawDeg"],
                "Single slice g":stats["filament_g"],"Single slice hours":round(stats["estimated_seconds"]/3600,4),
                "Support estimate g":stats["support_filament_g_estimate"],
                "First model Z mm":paths["firstObjectLayer"],
                "Direct base bead area mm2":paths["baseModel"][2],
                "Support base bead area mm2":paths["baseSupports"][2],
                "Suspect exterior samples":paths.get("interface",{}).get("nearFace",""),
                "Exterior area mm2":(p.get("paint") or {}).get("outsideArea",""),
                "Painted face bed pct":(p.get("paint") or {}).get("bedPct",""),
                "Sample wall low mm":wall.get("minimum",""),
                "Attachment":mounts["carrier"],"Mates":" / ".join(mounts["mates"]),
                "Nominal median backing mm":mounts.get("gap",""),
                "Pads":len(mounts["pads"]),"Masking":MASK.get(p["mount"],"Mask the attachment pads, rubbing edges and all functional apertures."),
                "Test with":" / ".join(p["inspection"]["neighbors"]),
                "File":p["file"],"SHA256":p["sha256"],
                "Actual g":"","Actual hours":"","Date":"","Fit / finish notes":""}
            rows.append(entry)
    with (OUT/"Print-register.csv").open("w",encoding="utf-8-sig",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    batch=[]
    for p in ordered:
        batch.append({"Order":p["number"],"Plate":p["id"],"Mark":p["mark"],"Area":p["region"],
                      "Pieces":" / ".join(q["id"] for q in p["parts"]),"Review":p["flags"],
                      "Project g":p["filamentGrams"],"Project h":round(p["estimatedSeconds"]/3600,4),
                      "3MF":p["file"],"SHA256":p["projectSha256"],"Start":"","Done":"","Notes":""})
    with (OUT/"Plate-queue.csv").open("w",encoding="utf-8-sig",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=list(batch[0]))
        writer.writeheader()
        writer.writerows(batch)


def summarize(plates):
    grams=sum(q["filamentGrams"] for q in plates)
    seconds=sum(q["estimatedSeconds"] for q in plates)
    return dict(projects=len(plates),pieces=sum(len(q["parts"]) for q in plates),
                grams=round(grams,2),seconds=seconds,rolls=math.ceil(grams*1.1/1000))


def schedule(ordered,plan):
    rows={k:[q for q in ordered if q["mark"]==k] for k in TITLES}
    choices={"Shared set":rows["Common"],"43 additions":rows["43"],"46 additions":rows["46"],
             "Mark 43":rows["Common"]+rows["43"],"Mark 46":rows["Common"]+rows["46"],
             "Both looks":ordered,"Two suits":ordered+rows["Common"],"Two sample beds":plan["extras"]}
    return {k:summarize(group) for k,group in choices.items()}


def front(b,manifest,plan,seq,parts):
    title=schedule(seq,plan)
    b.start("Workshop revision "+manifest["revision"],"Print the shared pieces once",
            "Choose a shared base and one or both panel sets. For two independent suits, make two copies of every Common part. The separate sample kits have their own row.")
    b.rect(13,51,W-26,8,MIST)
    for x,label in [(15,"SCOPE"),(68,"PARTS"),(95,"PLATES"),(128,"PETG"),(163,"TIME"),(190,"ROLLS")]:
        b.txt(x,56.4,label,8.2,BOLD,SOFT)
    for i,(k,v) in enumerate(title.items()):
        y=66+11*i
        if k=="Both looks":b.rect(13,y-7,W-26,10,MIST)
        b.txt(15,y,k,10,BOLD,RED if k=="Both looks" else INK)
        for x,val in [(78,v["pieces"]),(107,v["projects"]),(141,f"{v['grams']/1000:.3f} kg"),
                      (177,f"{v['seconds']/3600:,.1f} h"),(198,v["rolls"] if k!="Two sample beds" else "—")]:
            b.txt(x,y,val,10,BOOK,INK,"right")
        b.line(13,y+3,W-13,y+3,.16,RULE)
    b.para(13,157,"Project estimates include brims and supports. Rolls assume one neutral filament color, 1 kg spools and 10% reserve. Round up again for separate colors. Electricity, setup, drying, cooling, failed plates and sanding are outside the clock totals.",W-26,9.6,4.8,SOFT)
    b.txt(13,182,"Count the grouped queue once",12,BOLD)
    b.para(13,190,"Plate-queue.csv gives one row per project. Print-register.csv gives one row per part, with single-object estimates, interfaces, dimensions, finish and attachments. Never add the two reports together.",W-26,9.8,4.7,SOFT)
    b.note(213,"Fit first, then print one region",
           "Settle the paper templates, real shoe, belt adjustment, exit and visor fit. Check the first raw region with its neighbors and release. Bench-test every change. Work in small batches until the physical assembly passes.",31)
    b.txt(13,254,"Companions   /   Fit-check.pdf     Sections.pdf     Labels.pdf     Atlas.pdf     Finish.pdf",9.2,BOLD,SOFT)

    b.start("01   /   Process","Open the 3MF as a project",
            "Use the saved parameters as a starting point. Clean the plate for your actual filament and sheet. Check the filament manufacturer’s recommendations first.")
    for i,(title,note) in enumerate([
        ("Start with the small beds","Open fit-calibration-kit.3mf and finish-test-kit.3mf from cad/finish. Confirm rail hardware, snap and bond clearances, the color stack and cured gauge. Repeat on each new sheet or material if results change."),
        ("Check the machine","Choose Original Prusa i3 MK3S & MK3S+, 0.4 mm nozzle, 0.20mm QUALITY @MK3 and Generic PETG. Use a compatible textured or satin sheet and the correct first-layer calibration. Keep PETG off bare smooth PEI."),
        ("Preserve the prepared layout","Load as a project. Keep scale at 100%, snug supports on and a 3 mm brim. Retain the saved rotations and positions. If you move a piece or change its supports, slice and review it as a new job."),
        ("Read the layer preview","Check that the brim and every support stay on the sheet. Step through the first model islands, internal supports, holes, top walls and last layer. Reject disconnected islands, fragile towers or trapped supports."),
        ("Run a witnessed trial","Clear sheet travel, confirm the correct profile and supervise the first layer. Stop for lifting, support motion, extrusion loss or a collision. Let the sheet cool before removing the print. Never force a hot part."),
        ("Sort before sanding","Attach a matching bin label before removing supports. Clip with eye protection away from finished edges. Check wall continuity against a light, inspect fastener seats, then dry fit. Keep scrap for glue trials.")
    ]):
        y=55+33.5*i
        b.txt(13,y,f"{i+1:02d}",10.5,BOLD,RED)
        b.txt(27,y,title,11.6,BOLD)
        b.para(27,y+6.3,note,W-41,9.65,4.65,SOFT)
        b.line(13,y+26,W-13,y+26,.22,RULE)
    b.start("02   /   Queue key","Inspect before committing",
            "The flags summarize individual slices. A packed plate can change its brim, support or start layer. Inspect the final packed preview for every job.")
    for i,(code,text) in enumerate(KEYS.items()):
        count=sum(code in p["flags"] for p in parts.values()) if code!="L" else sum("L" in p["flags"] for p in seq)
        y=57+14.4*i
        b.txt(14,y,code,11,BOLD,RED)
        b.txt(38,y,f"{count}"+(" beds" if code=="L" else ""),9.7,BOLD,SOFT,"right")
        b.para(42,y,text,W-56,9.8,4.5)
        b.line(13,y+7,W-13,y+7,.17,RULE)
    b.note(170,"Screening rules","Tall starts at 150 mm. Little direct contact means under 40 mm² of model bead coverage at layer one. V flags a support-interface sample within 0.61 mm of the exterior. These are review prompts, not acceptance limits.",28)
    b.txt(13,209,"Hold these surfaces bare",12,BOLD)
    b.para(13,217,"Mask clip rails, bores, pads, mating lips, bearings, cable entries, optical surfaces and vents. A decimal-millimeter overlay gap may only accept a thin bond film. Check the stand-off at each orange attachment site. Keep adjacent pieces independently serviceable.",W-26,9.8,4.8,SOFT)
    b.txt(13,244,"Use the next pages as a queue. Tick only after a successful print and a visual check.",10.2,BOLD,RED)


def queue(b,seq,parts):
    pages={}
    for scope,label in TITLES.items():
        group=[q for q in seq if q["mark"]==scope]
        for start in range(0,len(group),5):
            jobs=group[start:start+5]
            page=b.start(f"{label}   /   Batch {start//5+1:02d}",label+f"   ·   plates {jobs[0]['number']:03d}–{jobs[-1]['number']:03d}",
                         "Open the matching 3MF project. IDs refer to the physical labels. Review codes are on page 3. Use the lines beneath each job for the actual duration and any rework.")
            for i,q in enumerate(jobs):
                y=48+41.6*i
                b.line(13,y,W-13,y,.25,RULE)
                b.image(str(OUT/q["preview"]),13,y+2,43,36)
                b.txt(59,y+7,f"{q['number']:03d}",9.7,BOLD,RED)
                b.txt(70,y+7,q["id"],10.8,BOLD,INK,maxw=80)
                b.txt(192,y+7,f"{q['filamentGrams']:.1f} g   /   {hours(q['estimatedSeconds'])}",9.7,BOLD,INK,"right")
                b.rect(196,y+3.4,4.2,4.2,None,SOFT)
                listing="    ".join(row["id"] for row in q["parts"])
                b.para(59,y+14,listing,139,9.5,4.7,SOFT)
                for row in q["parts"]:pages[row["id"]]=[page]
                tallest=max(p["sizeMm"][2] for p in q["parts"])
                b.txt(59,y+25,"Peak Z   "+f"{tallest:.1f} mm",9.2,BOOK,SOFT)
                b.txt(107,y+25,("Review     "+q["flags"]) if q["flags"] else "Review preview",9.1,BOLD,RED)
                b.txt(59,y+34,"Actual",8.5,BOOK,SOFT)
                b.line(72,y+34,97,y+34)
                b.txt(101,y+34,"Notes",8.5,BOOK,SOFT)
                b.line(114,y+34,200,y+34)
    return pages


def archive(parts):
    temp=OUT/"Parts.zip.tmp"
    with ZipFile(temp,"w",compression=ZIP_DEFLATED,compresslevel=6) as z:
        for key,p in sorted(parts.items()):
            f=OUT/p["file"]
            if not f.resolve().is_relative_to((OUT/"Print").resolve()) or f.stem!=key or f.suffix!=".stl":
                raise ValueError(f"Unexpected STL path for {key}")
            z.write(f,p["file"])
        for name in ["catalog.csv","Print-register.csv","Plate-queue.csv","Print-plan.pdf"]:
            z.write(OUT/name,name)
    with ZipFile(temp) as z:
        if z.testzip() or len(z.infolist())!=len(parts)+4:raise ValueError("Incomplete STL transfer set")
        for p in parts.values():
            if hashlib.sha256(z.read(p["file"])).hexdigest()!=p["sha256"]:
                raise ValueError(p["id"])
    temp.replace(OUT/"Parts.zip")


def main():
    manifest,plan,seq,parts=examine()
    b=Book(OUT/"Print-plan.pdf","MK3S+ · production queue","Mark 43 / 46    •    MK3S+")
    front(b,manifest,plan,seq,parts)
    pages=queue(b,seq,parts)
    b.save()
    if set(pages)!=set(parts):raise ValueError("Missing project page")
    register(seq,parts,pages)
    data=dict(revision=manifest["revision"],pdf_pages_by_id=pages,
              totals=schedule(seq,plan),flags=KEYS,order=[q["id"] for q in seq])
    save_json(OUT/"Print-plan.json",data)
    archive(parts)
    print(json.dumps(data["totals"]))


if __name__=="__main__":main()
