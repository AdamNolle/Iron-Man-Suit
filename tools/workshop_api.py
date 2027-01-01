"""Loopback-only access to the fitted assembly and progress for each component.

The static Pages build never imports Python. Do not expose a filesystem directory.
"""
from __future__ import annotations
import json
import mimetypes
from pathlib import Path
import re
import shutil
from threading import Lock
from urllib.parse import unquote, urlsplit

WORKSHOP = Path(__file__).resolve().parents[1] / "private" / "Workshop"
ASSETS = {
    "forms.glb", "armor.glb", "cords.glb", "Dock.glb", "Dock.Mark43.glb", "Dock.Mark46.glb",
    "Patterns.pdf", "Patterns.zip", "Light-and-trim.pdf", "Reflectors.svg", "Dock.csv", "Plates.zip", "Print-register.csv",
    "catalog.csv", "Labels.pdf", "Harness.pdf", "Atlas.pdf", "Sections.pdf", "Finish.pdf",
    "Carrier.pdf", "Carrier.csv", "Mounting.pdf", "Mounting.csv", "Weighing.pdf", "Weighing.csv", "Clearances.csv", "Plate-queue.csv", "Reach.pdf",
    "Fit-check.pdf", "Print-plan.pdf", "Workshop.blend", "Parts.zip",
    "Front-43.webp", "Front-46.webp", "Back-43.webp", "Back-46.webp",
    "Entry-43.webp", "Entry-46.webp", "Lift-43.webp", "Lift-46.webp",
}
STATES = ("pending", "made", "checked", "installed")
FINISH_STEPS = ("raw","smoothed","primed","color","cured","skip")
LOCK = Lock()


def load(name, default=None):
    try:
        return json.loads((WORKSHOP / name).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def records():
    manifest=load("manifest.json",{})
    return {p["id"]:p for p in manifest.get("parts",[]) if
            isinstance(p.get("id"),str) and re.fullmatch(r"(?:C|43|46)-[A-Z0-9]+(?:-[LR])?",p["id"])}


def plate_index():
    plates=load("plates.json",{}).get("plates",[])
    return {p["id"]:p for p in plates if re.fullmatch(r"[A-Za-z0-9_-]+",p.get("id",""))}


def public_view(manifest,report):
    metrics = {p["id"]:p for p in report.get("parts", []) if p.get("status")=="estimated"}
    payload = {k:manifest[k] for k in ("version","revision","colors","installation","poses","opening","visor")}
    safe=[]
    mounts=load("mounts.json",{})
    qa=load("assembly-check.json",{})
    checks=qa.get("parts",{})
    entry=load("entry.json",{})
    dock=load("Dock.json",{})
    if entry and dock.get("passed") and (WORKSHOP/"Dock.glb").is_file():
        payload["approach"]={k:entry[k] for k in ("regions","start","setback","drop","armStudyDegrees")}
        payload["approach"]["onShirt"]=entry.get("onShirt",[])
    patterns=load("Patterns.json",{})
    sheets=patterns.get("pdf_pages_by_id",{})
    omitted={e["id"] for e in patterns.get("skipped",[]) if isinstance(e,dict) and "id" in e}
    books = {}
    for name, field in (("Atlas", "atlasPages"), ("Mounting", "mountPages"), ("Light-and-trim", "lightPages"), ("Sections", "sectionPages"), ("Print-plan", "printPages"), ("Reach-index", "reachPages")):
        book = load(name + ".json", {})
        if book.get("revision", manifest["revision"]) == manifest["revision"]:
            books[field] = book.get("pdf_pages_by_id", {})
    mounting = load("Mounting.json", {})
    if mounting.get("revision") == manifest["revision"]:
        mounting=mounting.get("parts",{})
    else:
        mounting={}
    study = load("Clearances.json", {})
    motion = {}
    if study.get("manifestRevision") == manifest["revision"]:
        for pair in study.get("rows", []):
            fields = {k:pair[k] for k in ("study","unit","marks","minGapMm","atMin","risk","interface")}
            for a,b in (("idA","idB"),("idB","idA")):
                motion.setdefault(pair[a], []).append(dict(fields, partner=pair[b]))
    reach=load("reach.json",{})
    controls={}
    for mark,rows in reach.items():
        for trial in rows:
            if trial["case"]=="plain":
                summary={key:trial[key] for key in ("hand","stroke","cord","flags")}
                if "ears" in trial: summary["fingers"]=trial["ears"]["gap"]
                controls.setdefault(trial["id"],{}).setdefault(mark,[]).append(summary)
    plates=plate_index()
    indexes={row["id"]:(q,row) for q in plates.values() for row in q.get("parts",[])}
    station_sets=[*qa.get("sweeps",{}).values(),*qa.get("mobility",{}).values()]
    payload["qa"]=dict(sampled=sum(len(v["samples"]) for v in station_sets),
                       entry=len(entry.get("samples",[])),entryGap=entry.get("smallest",{}),
                       status=qa.get("restAndMechanisms"),pulls={key:v["travel"] for key,v in qa.get("pulls",{}).items()},
                       dock=dock.get("passed"),backing=qa.get("mountingPads"),plates=len(plates))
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
                row[field] = pages
        if details := mounting.get(p["id"]):
            row["sites"]=[{k:site[k] for k in ("mate","clearance","flags","number","rim","otherRim")} for site in details["sites"]]
        if p["id"] in controls:
            row["controls"]=controls[p["id"]]
        if p["id"] in motion:
            row["motion"] = sorted(motion[p["id"]], key=lambda pair: (
                pair["risk"] == "intended-contact-check", pair["minGapMm"]))
        if p["id"] in sheets:
            row["pages"]=sheets[p["id"]]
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
                if name in ASSETS:
                    file=WORKSHOP/name
                elif re.fullmatch(r"Plates/[a-zA-Z0-9_-]+\.(?:3mf|png)",name):
                    plate=plate_index().get(Path(name).stem,{})
                    if name not in (plate.get("file"),plate.get("preview")):
                        self.send_error(404)
                        return True
                    file=WORKSHOP/name
                elif name.startswith("piece/") and name.endswith(".stl"):
                    part=records().get(name[6:-4])
                    if not part or not part["printable"] or part["mark"] not in {"Common","43","46"}:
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
                self.save_data(WORKSHOP/"progress.json",entries)
            self.reply_json(result)
        except (TypeError,KeyError,ValueError):
            self.reply_json({"error":"Check the piece ID, status or note."},400)
        except OSError:
            self.reply_json({"error":"Unable to save local progress."},503)
