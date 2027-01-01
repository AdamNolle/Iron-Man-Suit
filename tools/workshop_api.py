"""Loopback-only access to the fitted assembly and progress for each component.

The static Pages build never imports Python. Do not expose a filesystem directory.
"""
from __future__ import annotations
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
from threading import Lock
from urllib.parse import unquote, urlsplit

if __package__:
    from .shoe_view import overlay
    from .fit_evidence import summarize, helmet_path, standing_belt_path
else:
    from shoe_view import overlay
    from fit_evidence import summarize, helmet_path, standing_belt_path

# Explicit local review mode keeps in-progress geometry separate from the
# verified print package. A single local build log survives every export.
REVIEW_ROOT = {"1": "SurfaceReview", "detail": "MicroReview", "studio": "UpdatedReview", "coverage": "CoverageReview", "contour": "ContourReview", "precision": "PrecisionReview", "flex": "FlexReview", "bench": "BenchReview", "returns": "ReturnReview", "fascia": "FasciaReview", "exit": "ExitReview", "support": "SupportReview", "contourfit": "ContourFitReview", "atelier": "AtelierReview", "lustre": "LustreReview", "alloy": "AlloyReview", "aster": "AsterReview", "figure": "FigureReview", "arc": "ArcReview", "forge": "ForgeReview", "foundry": "FoundryReview", "detail2": "DetailReview"}.get(os.environ.get("SUIT_REVIEW_MODE"))
REVIEW = bool(REVIEW_ROOT)
WORKSHOP = Path(__file__).resolve().parents[1] / "private" / (REVIEW_ROOT or "Workshop")


def log_path():
    return (WORKSHOP.with_name("Workshop") if REVIEW else WORKSHOP) / "progress.json"

ASSETS = {
    "Coverage.pdf", "Finish-masks.pdf", "Finish-masks.zip", "Torso-Templates.pdf", "Torso-Templates.zip",
    "Cameras.json", "Belt.pdf", "Shoes.pdf", "Visor.pdf", "Chest-cutoff.pdf", "Hand-controls.pdf", "Helmet-entry.pdf",
    *(f"{view}-{mark}.webp" for view in ("Reactor","Yoke","Hinge","Cuff","Glove","Waist","Knee","Boot") for mark in ("43","46")),
    *(f"{view}-{mark}.webp" for view in ("Stage", "StageHelmet", "StagePortrait", "StageRear", "Studio", "Portrait", "Helmet", "Rear", "ChestDetail", "BackDetail", "Side") for mark in ("43","46")),
    *(f"Thumbs-{i}.webp" for i in range(16)),
    "forms.glb", "armor.glb", "cords.glb", "SuitAssembly.f3d", "Stitches.pdf", "Fit-sources.pdf",
    "Patterns.pdf", "Patterns.zip", "Light-and-trim.pdf", "Reflectors.svg", "Plates.zip", "Print-register.csv",
    "catalog.csv", "Labels.pdf", "Harness.pdf", "Atlas.pdf", "Sections.pdf", "Finish.pdf",
    "Carrier.pdf", "Carrier.csv", "Mounting.pdf", "Mounting.csv", "Weighing.pdf", "Weighing.csv", "Clearances.csv", "Plate-queue.csv", "Reach.pdf",
    "Fit-check.pdf", "Print-plan.pdf", "Workshop.blend", "Parts.zip",
    "Front-43.webp", "Front-46.webp", "Back-43.webp", "Back-46.webp",
    "Entry-43.webp", "Entry-46.webp", "Lift-43.webp", "Lift-46.webp",
}
# Offer only fitting documents from this review. Restrict manufacturing files
# to the production workspace until the whole assembly has been re-sliced.
def review_document(name, manifest=None):
    paired={"Coverage.pdf", "Patterns.pdf", "Patterns.zip",
            "Finish-masks.pdf", "Finish-masks.zip", "Torso-Templates.pdf", "Torso-Templates.zip"}
    if name not in paired | {"Belt.pdf","Shoes.pdf","Visor.pdf","Light-and-trim.pdf","Fit-sources.pdf",
                             "Stitches.pdf","Hand-controls.pdf","Helmet-entry.pdf"}:
        return False
    current=WORKSHOP/"manifest.json"
    document=WORKSHOP/name
    if not current.is_file() or not document.is_file():
        return False
    if document.stat().st_mtime_ns < current.stat().st_mtime_ns:
        return False
    if name in paired:
        try:
            shape=(manifest or load("manifest.json", {})).get("shapeId")
            report=load(Path(name).stem+".json", {})
        except (OSError, ValueError):
            return False
        return bool(shape and isinstance(report,dict) and report.get("shapeId")==shape)
    return True


STATES = ("pending", "made", "checked", "installed")
FINISH_STEPS = ("raw","smoothed","primed","color","cured","skip")
LOCK = Lock()


def load(name, default=None):
    try:
        path=log_path() if name=="progress.json" else WORKSHOP/name
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def records():
    manifest=load("manifest.json",{})
    trial=overlay(WORKSHOP,manifest,review=REVIEW) or {}
    return {p["id"]:p for p in manifest.get("parts",[])+trial.get("addedParts",[]) if
            isinstance(p.get("id"),str) and re.fullmatch(r"(?:C|43|46)-[A-Z0-9]+(?:-[LR])?",p["id"])}


def plate_index():
    plates=load("plates.json",{}).get("plates",[])
    return {p["id"]:p for p in plates if re.fullmatch(r"[A-Za-z0-9_-]+",p.get("id",""))}


def public_view(manifest,report):
    metrics = {p["id"]:p for p in report.get("parts", []) if p.get("status")=="estimated"}
    payload = {k:manifest[k] for k in ("version","revision","colors","installation","poses","opening","visor")}
    for key in ("presentation", "ribbonTabs", "fitMethod"):
        if key in manifest:
            payload[key]=manifest[key]
    safe=[]
    # A draft can change under the same revision label during a rebuild.
    history = {}
    def reviewed(filename):
        if filename in history:
            return history[filename]
        path=WORKSHOP/filename
        data=load(filename,{})
        if not data or not path.is_file():
            return {}
        if REVIEW and path.stat().st_mtime_ns < (WORKSHOP/'manifest.json').stat().st_mtime_ns:
            # The grip sweep can finish before the parallel mesh export.
            # Require the newer linked-shoulder report and completion stamp
            # from the same registry before accepting that earlier result.
            if filename!="Cap-reach.json" or not manifest.get("shapeId"):
                return {}
            stamp=reviewed("review-visor.json")
            linked=reviewed("Cap-links.json")
            if not (stamp.get("state")=="finished" and stamp.get("group")=="visor"
                    and all(item.get("shapeId")==manifest["shapeId"] for item in (data,stamp,linked))):
                return {}
        if data.get("shapeId") and data["shapeId"]!=manifest.get("shapeId"):
            return {}
        history[filename]=data
        return data
    index=reviewed("Thumbs.json")
    if index.get("grid")==10 and index.get("parts")==sorted(p["id"] for p in manifest["parts"]):
        payload["alternateThumbs"]=index.get("mark46",{})
    if proof:=summarize(manifest,reviewed):
        payload["evidence"]=proof
    mounts=reviewed("mounts.json")
    qa=reviewed("assembly-check.json")
    checks=qa.get("parts",{})
    entry=reviewed("entry.json")
    if entry.get("passed") and entry.get("revision")==manifest["revision"] and entry.get("frames"):
        payload["approach"]={k:entry[k] for k in ("regions","onShirt","frames")}
    helmet=reviewed("Helmet-entry.json")
    if (manifest.get("shapeId") and helmet.get("shapeId")==manifest["shapeId"]
            and not helmet.get("coarse") and helmet.get("revision")==manifest["revision"]
            and (path:=helmet_path(helmet))):
        payload["helmet"]=path
    belt=reviewed("belt.json")
    if (manifest.get("shapeId") and belt.get("shapeId")==manifest["shapeId"] and
            belt.get("revision")==manifest["revision"] and (path:=standing_belt_path(belt))):
        payload["belt"]=path
    # Only expose the seven demonstrated positions for a current, complete
    # fitted assembly. Keep all coordinates on the loopback server.
    if trial:=reviewed("Cap-reach.json"):
        rows=trial.get("trials",{})
        expected={m+"-"+s for m in ("43","46") for s in ("left","right")}
        if (trial.get("passed") and trial.get("revision")==manifest["revision"]
                and (not manifest.get("shapeId") or manifest["shapeId"]==trial.get("shapeId"))
                and set(rows)==expected and all(row.get("passed") and row.get("links")
                and len(row.get("views",[]))==7 for row in rows.values())):
            payload["grips"]={k:{f:row[f] for f in ("links","views","samples","closest")}
                              for k,row in rows.items()}
    patterns=reviewed("Patterns.json")
    sheets=patterns.get("pdf_pages_by_id",{})
    masks={item["parent"]:[{k:j[k] for k in ("finish","mark","kind","page","grade")} for j in item["passes"]]
           for item in reviewed("Finish-masks.json").get("parts",[])}
    omitted={e["id"] for e in patterns.get("skipped",[]) if isinstance(e,dict) and "id" in e}
    books = {}
    for name, field in (("Atlas", "atlasPages"), ("Stitches", "stitchPages"), ("Mounting", "mountPages"), ("Light-and-trim", "lightPages"), ("Sections", "sectionPages"), ("Print-plan", "printPages"), ("Reach-index", "reachPages")):
        book = reviewed(name + ".json")
        if book.get("revision", manifest["revision"]) == manifest["revision"]:
            books[field] = book.get("pdf_pages_by_id", {})
    mounting = reviewed("Mounting.json")
    if mounting.get("revision") == manifest["revision"]:
        mounting=mounting.get("parts",{})
    else:
        mounting={}
    study = reviewed("Clearances.json")
    motion = {}
    if study.get("manifestRevision") == manifest["revision"]:
        for pair in study.get("rows", []):
            fields = {k:pair[k] for k in ("study","unit","marks","minGapMm","atMin","risk","interface")}
            for a,b in (("idA","idB"),("idB","idA")):
                motion.setdefault(pair[a], []).append(dict(fields, partner=pair[b]))
    reach={} if REVIEW else load("reach.json",{})
    controls={}
    for mark,rows in reach.items():
        for trial in rows:
            if trial["case"]=="plain":
                summary={key:trial[key] for key in ("hand","stroke","cord","flags")}
                if "ears" in trial: summary["fingers"]=trial["ears"]["gap"]
                controls.setdefault(trial["id"],{}).setdefault(mark,[]).append(summary)
    plates={} if REVIEW else plate_index()
    indexes={row["id"]:(q,row) for q in plates.values() for row in q.get("parts",[])}
    station_sets=[*qa.get("sweeps",{}).values(),*qa.get("mobility",{}).values()]
    payload["qa"]=dict(sampled=sum(len(v["samples"]) for v in station_sets),
                       entry=len(entry.get("samples",[])),entryGap=entry.get("smallest",{}),
                       status=qa.get("restAndMechanisms"),pulls={key:v["travel"] for key,v in qa.get("pulls",{}).items()},
                       standFree=entry.get("passed"),backing=qa.get("mountingPads"),plates=len(plates))
    for p in manifest["parts"]:
        row={k:v for k,v in p.items() if k not in {"printPose","bounds","file","sha256","volume"}}
        m=metrics.get(p["id"])
        if m and m.get("stl_sha256")==p.get("sha256"):
            row["grams"]=m["slice"]["filament_g"]
            row["seconds"]=m["slice"]["estimated_seconds"]
            row["support"]=m["slice"].get("support_filament_g_estimate")
            row["warnings"]=len(m["slice"].get("warnings",[]))
            row["paths"]=m["slice"].get("paths")
        for field,lookup in books.items():
            if pages := lookup.get(p["id"]):
                row[field] = [pages] if isinstance(pages, int) else pages
        if details := mounting.get(p["id"]):
            row["sites"]=[{k:site[k] for k in ("mate","clearance","flags","number","rim","otherRim")} for site in details["sites"]]
        if p["id"] in controls:
            row["controls"]=controls[p["id"]]
        if p["id"] in motion:
            row["motion"] = sorted(motion[p["id"]], key=lambda pair: (
                pair["risk"] == "intended-contact-check", pair["minGapMm"]))
        if p["id"] in sheets:
            row["pages"]=sheets[p["id"]]
        if p["id"] in masks:
            row["masks"]=masks[p["id"]]
        if p["id"] in omitted:
            row["distorted"]=True
        if p["id"] in indexes:
            q,placed=indexes[p["id"]]
            if (placed.get("sha256")==p.get("sha256") and q.get("status")=="verified"
                and q.get("file")=="Plates/"+q["id"]+".3mf" and q.get("preview")=="Plates/"+q["id"]+".png"):
                row["plate"]={k:q[k] for k in ("id","file","preview","estimatedSeconds","filamentGrams","status","warnings","region","mark") if k in q}
        if p["id"] in mounts:
            row.update(mounts[p["id"]])
        row["check"]=checks.get(p["id"],{})
        safe.append(row)
    payload["parts"]=safe
    available = {name for name in ASSETS if (WORKSHOP/name).is_file()}
    # Withhold entire bundles during a re-export if any geometry hasn't been resliced.
    if not all(not p["printable"] or p.get("plate") for p in safe):
        available.difference_update(("Plates.zip","Parts.zip","Print-plan.pdf","Print-register.csv","Plate-queue.csv"))
    if REVIEW:
        payload["review"]=True
        available={name for name in available if name=="Cameras.json" or name.endswith((".webp",".glb")) or review_document(name,manifest)}
    if trial := overlay(WORKSHOP,manifest,review=REVIEW):
        payload["footwear"]=trial
        available.update(trial["assets"])
    payload["assets"]=sorted(available)
    return payload


class WorkshopRoutes:
    def reply_json(self,payload,status=200):
        body=json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        if self.command!="HEAD":
            self.wfile.write(body)

    def handle_workshop(self):
        path=unquote(urlsplit(self.path).path)
        if path!="/api/assembly" and path!="/api/progress" and not path.startswith("/workshop/"):
            return False
        if not self.local_origin():
            self.send_error(403,"Open the workbench directly on this computer.")
            return True
        try:
            if path=="/api/assembly":
                manifest=load("manifest.json")
                if not manifest:
                    self.reply_json({"available":False})
                else:
                    self.reply_json(public_view(manifest,load("slicing.json",{})))
            elif path=="/api/progress":
                self.reply_json(load("progress.json",{"parts":{},"version":1}))
            else:
                name=path.removeprefix("/workshop/")
                if name.startswith("Footwear/"):
                    trial=overlay(WORKSHOP,load("manifest.json",{}),review=REVIEW) or {}
                    if name not in trial.get("assets",[]):
                        self.send_error(404)
                        return True
                    file=WORKSHOP/name
                elif REVIEW and name!="Cameras.json" and not (name in ASSETS and (name.endswith((".webp",".glb")) or review_document(name))):
                    self.send_error(404)
                    return True
                elif name in ASSETS:
                    file=WORKSHOP/name
                elif re.fullmatch(r"Plates/[a-zA-Z0-9_-]+\.(?:3mf|png)",name):
                    plate=plate_index().get(Path(name).stem,{})
                    if name not in (plate.get("file"),plate.get("preview")):
                        self.send_error(404)
                        return True
                    file=WORKSHOP/name
                elif name.startswith("piece/") and name.endswith(".stl"):
                    part=records().get(name[6:-4])
                    if not part or part.get("optional") or not part["printable"] or part["mark"] not in {"Common","43","46"}:
                        self.send_error(404)
                        return True
                    file=WORKSHOP/"Print"/part["mark"]/(part["id"]+".stl")
                else:
                    self.send_error(404)
                    return True
                if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(WORKSHOP.resolve()):
                    self.send_error(404)
                    return True
                with file.open("rb") as handle:
                    self.send_response(200)
                    mime={".glb":"model/gltf-binary",".stl":"model/stl",".3mf":"model/3mf"}.get(
                          file.suffix,mimetypes.guess_type(file.name)[0] or "application/octet-stream")
                    self.send_header("Content-Type",mime)
                    self.send_header("Content-Length",str(file.stat().st_size))
                    if file.suffix in {".csv",".svg",".stl",".blend",".zip",".3mf"}:
                        self.send_header("Content-Disposition",f'attachment; filename="{file.name}"')
                    self.end_headers()
                    if self.command!="HEAD":
                        shutil.copyfileobj(handle,self.wfile,1024*256)
        except (BrokenPipeError,ConnectionAbortedError,ConnectionResetError):
            return True
        except (KeyError,ValueError,OSError):
            self.reply_json({"error":"The workshop data could not be read."},503)
        return True

    def local_origin(self):
        if not self.loopback_host():
            return False
        origin=self.headers.get("Origin")
        expected="http://"+self.headers.get("Host","")
        return (not origin or origin==expected) and self.headers.get("Sec-Fetch-Site","none") in ("same-origin","none")

    def do_POST(self):
        # Never accept form posts or cross-origin writes. The sole write target is a local JSON log.
        if (not self.local_origin() or self.headers.get("Origin")!="http://"+self.headers.get("Host","")
            or self.headers.get_content_type()!="application/json" or self.headers.get("X-Workshop")!="1"):
            self.send_error(403)
            return
        if self.path!="/api/progress":
            self.send_error(404)
            return
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 1<=length<=8192:
                raise ValueError
            item=json.loads(self.rfile.read(length))
            if not isinstance(item,dict):
                raise ValueError
            key=item["id"]
            state=item["state"]
            note=item.get("note","")
            part=records().get(key)
            if (not part or state not in STATES or not isinstance(note,str) or len(note)>800
                or item.get("finish","raw") not in FINISH_STEPS
                or type(item.get("revision")) is not int):
                raise ValueError
            with LOCK:
                entries=load("progress.json",{"parts":{},"version":1})
                previous=entries["parts"].get(key,{})
                if previous.get("revision",0)!=item["revision"]:
                    self.reply_json({"error":"This piece changed in another window. Reload before saving."},409)
                    return
                coat=item.get("finish",previous.get("finish","raw"))
                result=dict(state=state,note=note,finish=coat,revision=item["revision"]+1,updated=self.now())
                entries["parts"][key]=result
                self.save_data(log_path(),entries)
            self.reply_json(result)
        except (TypeError,KeyError,ValueError):
            self.reply_json({"error":"Check the piece ID, status or note."},400)
        except OSError:
            self.reply_json({"error":"Unable to save local progress."},503)
