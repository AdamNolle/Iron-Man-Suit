"""Build the practical MK3S+ print queue, component register and STL archive.

Requires matching single-object slicer reports and the verified grouped projects.
Do not carry a previous report forward across a geometry revision.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from io import BytesIO
from pathlib import Path
import csv
import json
import hashlib
import math
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree

from fitting import OUT,save_json
from paper import Book, W, BOLD, INK, SOFT, RED, RULE, MIST, BOOK

ROOT = Path(__file__).resolve().parents[2]
EXTRAS = {"finish-test-kit": ROOT/"cad/finish/parts", "fit-calibration-kit": ROOT/"cad/hand/gauges"}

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
    "overlay":"Bare underside land, leading lip and all overlaps. Keep each lace and textile keeper accessible.",
    "crown-pivot":"Bare H04 saddle seat, pivot bore and rotating faces.",
    "lift-arm":"Bare H10 peel seat, pivot bore and both end faces.",
    "hand-pin":"Leave the H33 journal and neck and the H34 fork and tether hole bare.",
    "brow":"Bare peel seats and moving lip. Keep eye and mouth openings entirely clear.",
    "bridge":"Bare C-C01 twist slots, stop, lens rim and light path.",
    "reactor":"Bare bayonet lugs, stop, light path and lens seat.",
    "diffuser":"Leave the entire optical part bare, including the rim.",
    "bib":"Bare lamp rails, guard fit, cable exits and textile openings on the independent shirt bib.",
    "palm":"Bare lamp slot, peripheral stops, guard tab, diffuser seat and wrist cable exit.",
    "cell":"Bare strap slots, module clips and plug clearance. Keep the bank and dock removable.",
    "digit":"Bare textile wrap contact and all crease-side edges. Keep each scale independent.",
    "peel":"Bare release slots, apron mating edges and peel lands.",
    "upper-peel":"Bare slots, grip and fold path on each upper release.",
    "tear":"Bare slots, grip and fold path on each lower release.",
    "hip-release":"Bare thumb grip, belt slot and adjustment path.",
    "wing":"Bare textile support, hinge-side edges and spine overlap.",
    "rail":"Bare hinge bores, sleeve fit, molded posts and horn eyes. Keep the guard overlap free.",
    "gate-pin":"Leave the full pin, flag seat and textile keeper opening bare.",
    "pull":"Bare cord eye, exit slot and the full ribbed or smooth grip.",
    "carry":"Bare tab passage, ribbed grip and fit against G47.",
    "flex":"Bare sliding edges, textile slots and overlap of the removable band.",
    "lace":"Bare lace path and flex edge. Keep protective shoe contact clear.",
    "belt":"Bare belt slots and suspension contacts. Keep the adjustment tails free."
}


def read(stem):
    return json.loads((OUT/(stem+".json")).read_text(encoding="utf8"))


def hours(seconds):
    n=round(seconds/60)
    return f"{n//60}h {n%60:02d}m"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mask_for(part):
    notes=MASK.get(part["mount"],"Bare textile contact, sliding edges and any closure slot.")
    if any(part["lace"][key] for key in ("base","trim","receiver")):
        notes+=" Leave both mouths of every lace eye and the tying strip bare."
    return notes


def verify_project(data, plate):
    if hashlib.sha256(data).hexdigest()!=plate["projectSha256"]:
        raise ValueError("Project hash disagrees for "+plate["id"])
    with ZipFile(BytesIO(data)) as z:
        png=z.read("Metadata/thumbnail.png")
        if hashlib.sha256(png).hexdigest()!=plate["previewSha256"]:
            raise ValueError("Embedded thumbnail disagrees for "+plate["id"])
        model=ElementTree.fromstring(z.read("Metadata/Slic3r_PE_model.config"))
        names=[obj.find("metadata[@key='name']").get("value") for obj in model.findall("object")]
        if names!=[row["id"] for row in plate["parts"]]:
            raise ValueError("Project object order disagrees for "+plate["id"])
        profile=z.read("Metadata/Slic3r_PE.config")
        return png,hashlib.sha256(profile).hexdigest()


def warnings(p,stats):
    paths=stats["paths"]
    flags=[]
    if p["printSize"][2]>=150:flags.append("T")
    if paths["firstObjectLayer"]>.21:flags.append("F")
    elif paths["baseModel"][2]<40:flags.append("E")
    if paths["supportFraction"]>.40:flags.append("S")
    if paths.get("interface",{}).get("nearFace"):flags.append("V")
    if p["mount"] in {"lift-arm","crown-pivot","hand-pin","gate-pin","rail","carry","pull","upper-peel",
                      "tear","hip-release","bridge","reactor","diffuser","bib","palm","cell","peel"}:
        flags.append("M")
    if stats["warnings"]:flags.append("W")
    return flags


def check_project(plate, data, digest):
    lo,hi=plate["gcodeBoundsMm"]
    if (plate["status"]!="verified" or plate["verifiedPartCount"]!=len(plate["parts"])
            or any(not 0<=a<=b<=limit for a,b,limit in zip(lo,hi,(250,210,210),strict=True))):
        raise ValueError("Unverified project or out-of-bounds toolpath: "+plate["id"])
    png,profile_hash=verify_project(data,plate)
    if profile_hash!=digest:
        raise ValueError("Embedded profile disagrees for "+plate["id"])
    return png


def examine():
    manifest,plan,individual,lace,stitches=(read(key) for key in ("manifest","plates","slicing","Sew-lines","Stitches"))
    if manifest["revision"]!="C1" or plan["manifestRevision"]!=manifest["revision"] or plan["archive"]!="Plates.zip":
        raise ValueError("The published plate set and the current export differ")
    if stitches["revision"]!=manifest["revision"]:
        raise ValueError("Generate the current Stitches report first.")
    mounts=read("Mounting") if (OUT/"Mounting.json").is_file() else {}
    contacts=mounts.get("parts",{})
    if mounts and (mounts["revision"]!=manifest["revision"] or not set(contacts)<=set(stitches["tabsOnly"])):
        raise ValueError("Refresh the soft-tab maps against the current Stitches report.")
    parts={p["id"]:p for p in manifest["parts"] if p["printable"]}
    groups=plan["plates"]
    if Counter(a["id"] for q in groups for a in q["parts"])!=Counter(list(parts)):
        raise ValueError("Each printed part needs exactly one project")
    if not individual["orientation"]["preoriented_input"]:
        raise ValueError("Run slice_batch.py --preoriented for comparable checks")
    expected_profiles={"printer":plan["printer"]["name"],"print":plan["profile"]["print"],
                       "material":plan["profile"]["material"],"support_style":plan["profile"]["supportStyle"],
                       "brim_mm":plan["printer"]["brimMm"],"supports":True}
    if any(individual["profiles"].get(key)!=value for key,value in expected_profiles.items()):
        raise ValueError("Use the published plate profile for the single-part comparison slices.")
    slices={a["id"]:a for a in individual["parts"] if a["status"]=="estimated"}
    if set(slices)!=set(parts):
        raise ValueError("Every printed part needs a current single-part estimate.")
    digest=plan["profile"]["sha256"]
    seq=[]
    def sort_key(q):
        return list(TITLES).index(q["mark"]), PRIORITY.index(q["region"]), q["filament"], q["sequence"]
    with ZipFile(OUT/plan["archive"]) as zipped:
        wanted=["plates.json",*(q[key] for q in groups for key in ("file","preview"))]
        if Counter(zipped.namelist())!=Counter(wanted) or zipped.read("plates.json")!=(OUT/"plates.json").read_bytes():
            raise ValueError("Packed plates archive does not match its published index")
        for q in groups:
            if any(q[key]!=f"Plates/{q['id']}.{ext}" for key,ext in (("file","3mf"),("preview","png"))):
                raise ValueError("Unexpected published plate path: "+q["id"])
            data=(OUT/q["file"]).read_bytes()
            png=check_project(q,data,digest)
            if data!=zipped.read(q["file"]) or png!=zipped.read(q["preview"]) or png!=(OUT/q["preview"]).read_bytes():
                raise ValueError("Archived project or thumbnail disagrees: "+q["id"])
    if {q["id"] for q in plan["extras"]}!=EXTRAS.keys() or len(plan["extras"])!=len(EXTRAS):
        raise ValueError("Missing a generic C1 sample project.")
    for q in plan["extras"]:
        if q["file"]!=f"cad/finish/{q['id']}.3mf":
            raise ValueError("Unexpected sample project path.")
        source=EXTRAS[q["id"]]
        if {p["id"]:p["sha256"] for p in q["parts"]}!={p.stem:sha(p) for p in source.glob("*.stl")}:
            raise ValueError("Source sample pieces disagree for "+q["id"])
        q["thumbnail"]=check_project(q,(ROOT/q["file"]).read_bytes(),digest)
    for n,q in enumerate(sorted(groups,key=sort_key)):
        q["number"]=n+1
        q["flags"]=set()
        if q.get("warnings"):q["flags"].add("W")
        if q["estimatedSeconds"]>21600 and len(q["parts"])>1:q["flags"].add("L")
        for placement in q["parts"]:
            k=placement["id"]
            row=parts[k]
            if not (placement["sha256"]==row["sha256"]==slices[k]["stl_sha256"]==sha(OUT/row["file"])):
                raise ValueError("Asset mismatch for "+k)
            if any(q[field]!=row[field] for field in ("region","filament","mark")):
                raise ValueError("Mixed plate scope or filament for "+k)
            features=lace.get(k,{})
            counts={"base":len(features.get("ports",[])),"trim":len(features.get("stitches",[])),
                    "receiver":len(features.get("landings",[]))}
            if any(counts[key]!=len(stitches[field].get(k,[])) for key,field in
                   (("base","base"),("trim","trims"),("receiver","receiving"))):
                raise ValueError("Stitches report differs from fitted cutout count for "+k)
            mates={item["other"] for kind in ("stitches","landings") for item in features.get(kind,[])}
            mates.update(stitches["tabsOnly"].get(k,{}).get("candidateMates",[]))
            stats=slices[k]["slice"]
            row.update(measured=stats,lace=counts,mates=sorted(mates),textileSites=len(contacts.get(k,{}).get("sites",[])),
                       flags=warnings(row,stats))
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
            paths=stats["paths"]
            xyz=p["printSize"]
            entry={
                "Order":q["number"],"Project":q["id"],"Print book page":pages[p["id"]][0],
                "Source model":p["id"],"Scope":p["mark"],"Region":p["region"],"Side":p["side"],
                "Name":p["name"],"Finish":p["finish"],"Filament":p["filament"],"Inspect":" ".join(p["flags"]),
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
                "Mount":p["mount"],"Mates":" / ".join(p["mates"]),
                "Base lace pairs":p["lace"]["base"],"Trim lace pairs":p["lace"]["trim"],
                "Receiving lace pairs":p["lace"]["receiver"],"Soft-tab trial sites":p["textileSites"],
                "Masking":mask_for(p),
                "File":p["file"],"SHA256":p["sha256"],
                "Actual g":"","Actual hours":"","Date":"","Fit / finish notes":""}
            rows.append(entry)
    with (OUT/"Print-register.csv").open("w",encoding="utf-8-sig",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    batch=[]
    for p in ordered:
        batch.append({"Order":p["number"],"Plate":p["id"],"Mark":p["mark"],"Area":p["region"],"Filament":p["filament"],
                      "Pieces":" / ".join(q["id"] for q in p["parts"]),"Review":p["flags"],
                      "Project g":p["filamentGrams"],"Project h":round(p["estimatedSeconds"]/3600,4),
                      "3MF":p["file"],"SHA256":p["projectSha256"],"Start":"","Done":"","Notes":""})
    with (OUT/"Plate-queue.csv").open("w",encoding="utf-8-sig",newline="") as file:
        writer=csv.DictWriter(file,fieldnames=list(batch[0]))
        writer.writeheader()
        writer.writerows(batch)


def summarize(plates):
    by_color=defaultdict(float)
    for q in plates:
        by_color[q["filament"]]+=q["filamentGrams"]
    grams=sum(by_color.values())
    seconds=sum(q["estimatedSeconds"] for q in plates)
    return dict(projects=len(plates),pieces=sum(len(q["parts"]) for q in plates),
                grams=round(grams,2),seconds=seconds,rolls=sum(math.ceil(g*1.1/1000) for g in by_color.values()),
                grams_by_color={key:round(value,2) for key,value in sorted(by_color.items())})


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
    b.para(13,157,"Project estimates include brims and supports. Rolls round up each assigned color using 1 kg spools and 10% reserve. Use the per-color totals in Print-plan.json when buying. Setup, drying, cooling and reprints are outside the clock totals.",W-26,9.6,4.8,SOFT)
    b.txt(13,182,"Count the grouped queue once",12,BOLD)
    b.para(13,190,"Plate-queue.csv gives one row per project. Print-register.csv gives one row per part, with single-object estimates, interfaces, dimensions, finish and attachments. Never add the two reports together.",W-26,9.8,4.7,SOFT)
    b.note(213,"Fit first, then print one region",
           "Settle the paper templates, real shoe, belt adjustment, exit and visor fit. Check the first raw region with its neighbors and release. Bench-test every change. Work in small batches until the physical assembly passes.",31)
    b.txt(13,254,"Companions   /   Fit-check.pdf     Stitches.pdf     Mounting.pdf     Light-and-trim.pdf",9.2,BOLD,SOFT)

    b.start("01   /   Process","Open the 3MF as a project",
            "Use the saved parameters as a starting point. Clean the plate for your actual filament and sheet. Check the filament manufacturer’s recommendations first.")
    for i,(title,note) in enumerate([
        ("Fit on paper and print the gauges first","Check the shoulder, arm and ankle templates, standing belt release and helmet sight openings. After that, print the hand-assembly gauge bed on page 4. Use the optional finish bed if you want to compare the raw color and coating."),
        ("Match the MK3S+ sheet and nozzle","Use the 0.4 mm nozzle, 0.20mm QUALITY @MK3 and Generic PETG. Pick the matching calibrated textured or satin sheet. Wipe a cool sheet per Prusa instructions. Dry the filament as directed by its maker if it pops or strings heavily."),
        ("Preserve scale and placement","Load the 3MF as a project. Keep scale at 100%, snug supports and the 3 mm brim. Match the listed spool color. Changes to layout, nozzle, temperatures or supports need a fresh slice and preview."),
        ("Inspect the sliced layers","Check every first island, brim, support tower, wall, functional hole and last layer. Look for support trapped in the bores, twist slots and lamp trays. Hold a job whose support cannot come away without damaging the fit."),
        ("Watch the first layer and cool the sheet","Clear the full bed travel and supervise the start. Stop for lift, moving supports, flow loss or collision. Let the steel sheet cool, then flex it gently away from the printer to free the part."),
        ("Open and assemble the print by hand","Sort by part ID before separating parts. Peel away brim and reachable supports by hand after cooling. Hold a part that cannot cleanly release or has rough fit surfaces. Check walls and dry-fit captive hardware and lacing by hand.")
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
    b.para(13,217,"Use the part-specific masking column in Print-register.csv before optional coating. Keep lace eyes, stop faces, textile keepers, cord paths, ports and optical parts bare. Leave narrow trim stacks as printed and route textile around a free edge where specified in Mounting.pdf.",W-26,9.8,4.8,SOFT)
    b.txt(13,244,"Use the next pages as a queue. Tick only after a successful print and a visual check.",10.2,BOLD,RED)


def samples(b,plan):
    b.start("03   /   Sample beds","Prove the joints first",
            "Both projects are in cad/finish and included in Parts.zip. Each bed uses one spool of PETG. The color swatches depict part IDs and placement.")
    notes={
        "fit-calibration-kit":("Hand-assembly gauge kit",
            "Try the printed gate pin in the three bore sizes. Verify the brow pin and side-loading keeper in the yoke. Pass real ties through its eyes, then test lug entry and twist in the matching socket sector. Inspect the lift-off path and reject a pair that binds or needs force."),
        "finish-test-kit":("Optional finish test kit",
            "Compare crimson, metallic and control tiles with the matching PETG. Use the clearance gauge and blade to check a bare fit and again after an optional coating has fully cured. Keep wear surfaces bare and refit by hand. Use the printed color if you skip finishing.")
    }
    for i,q in enumerate(sorted(plan["extras"],key=lambda row: row["id"]=="finish-test-kit")):
        y=53+101*i
        title,copy=notes[q["id"]]
        b.line(13,y,W-13,y,.25,RULE)
        b.txt(13,y+8,title,13,BOLD,RED)
        b.txt(W-13,y+8,f"{q['filament']} PETG  /  {q['filamentGrams']:.1f} g  /  {hours(q['estimatedSeconds'])}",9.5,BOLD,INK,"right")
        b.image(BytesIO(q["thumbnail"]),13,y+17,79,72)
        b.txt(98,y+24,Path(q["file"]).name,9.8,BOLD)
        b.para(98,y+31,copy,W-111,9.6,4.7)
        b.para(98,y+65,numbered(q["parts"]),W-111,8.9,4.5,SOFT)


def numbered(items):
    return "    ".join(f"{index} {part['id']}" for index,part in enumerate(items,1))


def queue(b,seq):
    pages={}
    for scope,label in TITLES.items():
        group=[q for q in seq if q["mark"]==scope]
        for start in range(0,len(group),5):
            jobs=group[start:start+5]
            page=b.start(f"{label}   /   Batch {start//5+1:02d}",label+f"   ·   plates {jobs[0]['number']:03d}–{jobs[-1]['number']:03d}",
                         "Open the matching 3MF project. The colored outlines identify placement. Review codes are on page 3. Record the actual time and any rework.")
            for i,q in enumerate(jobs):
                y=48+41.6*i
                b.line(13,y,W-13,y,.25,RULE)
                b.image(str(OUT/q["preview"]),13,y+2,43,36)
                b.txt(59,y+7,f"{q['number']:03d}",9.7,BOLD,RED)
                b.txt(70,y+7,q["id"],10.8,BOLD,INK,maxw=80)
                b.txt(192,y+7,f"{q['filamentGrams']:.1f} g   /   {hours(q['estimatedSeconds'])}",9.7,BOLD,INK,"right")
                b.rect(196,y+3.4,4.2,4.2,None,SOFT)
                end=b.para(59,y+14,numbered(q["parts"]),139,9.5,4.7,SOFT)
                if end>y+24:
                    raise ValueError("Part legend needs more space for "+q["id"])
                for row in q["parts"]:pages[row["id"]]=[page]
                tallest=max(p["sizeMm"][2] for p in q["parts"])
                b.txt(59,y+25,f"{q['filament']} PETG  /  Z {tallest:.1f} mm",9.2,BOOK,SOFT)
                b.txt(139,y+25,("Review  "+q["flags"]) if q["flags"] else "Review preview",9.1,BOLD,RED)
                b.txt(59,y+34,"Actual",8.5,BOOK,SOFT)
                b.line(72,y+34,97,y+34)
                b.txt(101,y+34,"Notes",8.5,BOOK,SOFT)
                b.line(114,y+34,200,y+34)
    return pages


def archive(parts,extras):
    temp=OUT/"Parts.zip.tmp"
    reports=["catalog.csv","Print-register.csv","Plate-queue.csv","Print-plan.pdf","Print-plan.json"]
    with ZipFile(temp,"w",compression=ZIP_DEFLATED,compresslevel=6) as z:
        for key,p in sorted(parts.items()):
            f=OUT/p["file"]
            if not f.resolve().is_relative_to((OUT/"Print").resolve()) or f.stem!=key or f.suffix!=".stl":
                raise ValueError(f"Unexpected STL path for {key}")
            z.write(f,p["file"])
        for name in reports:
            z.write(OUT/name,name)
        for q in extras:
            z.write(ROOT/q["file"],q["file"])
    with ZipFile(temp) as z:
        wanted=[p["file"] for p in parts.values()]+reports+[p["file"] for p in extras]
        if z.testzip() or Counter(z.namelist())!=Counter(wanted):raise ValueError("Incomplete STL transfer set")
        for p in parts.values():
            if hashlib.sha256(z.read(p["file"])).hexdigest()!=p["sha256"]:
                raise ValueError(p["id"])
        for q in extras:
            verify_project(z.read(q["file"]),q)
    temp.replace(OUT/"Parts.zip")


def main():
    manifest,plan,seq,parts=examine()
    b=Book(OUT/"Print-plan.pdf","MK3S+ · production queue","Mark 43 / 46    •    MK3S+")
    front(b,manifest,plan,seq,parts)
    samples(b,plan)
    pages=queue(b,seq)
    b.save()
    if set(pages)!=set(parts):raise ValueError("Missing project page")
    register(seq,parts,pages)
    data=dict(revision=manifest["revision"],pdf_pages_by_id=pages,sample_page=4,
              totals=schedule(seq,plan),flags=KEYS,order=[q["id"] for q in seq])
    save_json(OUT/"Print-plan.json",data)
    archive(parts,plan["extras"])
    print(json.dumps(data["totals"]))


if __name__=="__main__":main()
