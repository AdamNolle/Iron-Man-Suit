"""Export a private, articulated workshop catalog from the filled form and reference mesh."""
import argparse
import csv
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import time

import numpy as np
import trimesh

from assembly import VIEW, assembly, movement, shape_id
from fitting import OUT, PRIVATE, ROOT, save_json
from geometry import BOTH, COLORS, MARKS
from paintable import prepare,print_metrics

FILAMENT = {
    "Scarlet": "Red",
    "Crimson": "Red",
    "Garnet": "Red",
    "Gold": "Gold",
    "Champagne": "Gold",
    "Pewter": "Silver",
    "Steel": "Silver",
    "Carbon": "Black",
    "Liner": "Black",
    "Matte": "Black",
    "Amber": "Gold",
    "Ice": "Translucent"
}

PROCESS = {
    "display": "Empty helmet only. Tab H16 to the front and H17 to the back of H18. Seat H18 behind detached H10 on soft tabs. Lift out both H16–H18 sets toward the inside before fitting. No lamps.",
    "carry": "Feed the 25 mm carry tab out of the low G47 slot. Double it through the G49 grip. Support the webbing itself. Park in the outside pocket, well away from both cord leads.",
    "upper-peel": "Center the red grip on the free end of the 50 mm shoulder patch. Pull forward to peel in an emergency. Test without power.",
    "tear": "Thread the lower 25 mm textile return through both grip slots. Keep it completely independent of the door pulls.",
    "hip-release": "Lead the free 25 mm tail through the belt grip. Preserve 150 mm of adjustment per side. Peel off the hip group before sitting.",
    "gate-pin": "Align the three knuckles, insert the flag pin from above and tether its head to the small port on the stationary fork. Test freedom before fitting the guard.",
    "hand-pin": "Assemble H31 and H32 on the bench. Slide the smooth H33 journal in from outside. Fit the keeper from the side and tether the fork tail. Lift by hand.",
    "pull": "Thread the 2 mm lead through the two ports. Secure a short stopper behind the grip. Ribbed opens and smooth closes. Never wrap a hand or neck.",
    "cord": "Keep each lead in a separate soft guide. Tie the lower line to OPEN and the upper line to CLOSE. Hand-cycle both before dressing.",
    "rib-strap": "Join the foremost G62 pair to the low front G40 pair on the same side using K5. Keep K4 separate. Follow the carrier guide and test chest release.",
    "side-sling": "Lace this panel only to the padded G43 side sling. Leave both red peels free. Check the pull leads, arm lift and lateral separation.",
    "carrier": "Lace the shell to the padded front carrier through its paired ports. Check both shoulder and lower releases.",
    "bridge": "Seat the translucent disc in the socket. Insert the selected face 32° clockwise from upright. Turn back to upright. Tie the two upper ports. Keep lugs bare.",
    "bib": "Slide the two light bars into separate channels. Fit the keyed guard and thread the soft ties. Keep the bib and all power leads on the wearer.",
    "overlay": "Dry-fit on the marked backing. Use low-profile precut removable tabs on clean, bare lands. Trap larger returns on the same textile backing. Keep all joints clear.",
    "wing": "Use the separate rear half liner and soft laces. Keep the hinge ports and spinal opening free. Put an individual stop strap on each leaf.",
    "flex": "Attach to its own textile band. Leave the next scale free to slide.",
    "peel": "Fit only to the removable front apron. Test the base layer fly and each pull with the opposite hand.",
    "belt": "Fit to the independent adjustable hip belt. While standing, release P16, then P17. Take off the front and rear belt sections before sitting.",
    "cap": "Tie to the padded removable cap. Keep hearing, eye and airway openings clear. No rigid neck closure.",
    "brow": "Fit the removable faceplate on the bench. Check sight with a helper. Support the visor by hand or take it off. Remove before walking.",
    "crown-pivot": "Seat against H04 on a removable soft pad. Align both pivot axes. Leave the bores, shafts and seats bare.",
    "lift-arm": "Locate on H10 with a peelable pad. Confirm easy removal before any head fitting.",
    "shirt-pad": "Fit S40/S41 on the padded shirt shoulder. Lace the S46 panel to its own backing on the side of the shirt, below and behind the armhole. Keep all three clear of the arm, door, neck and chest peels.",
    "float": "Use independent soft tabs, allowing free travel of both adjacent pieces through the required motion.",
    "cuff": "Lace the open cuff to a soft sleeve. Pad contact edges. Check full motion with the adjacent joints.",
    "hand": "Use the open palm strap and a short wrist keeper. Leave every knuckle and fingertip free.",
    "digit": "Use a 4 mm ribbon through both slots. Capture the ends on one removable dorsal tab. Keep the pad and creases free. Never wrap a finger.",
    "thigh": "Hang from an independent soft thigh support. Check the seated position with the outer belt off.",
    "spat": "Lace each ankle cover to the outside of O12 before fitting. Keep the fastenings away from the ankle bone, shin edge and inside of the shoe.",
    "toe-knit": "Use a soft ribbed stretch gusset on the trainer. Fold it at the natural toe break. Nothing rigid joins the toe group to the instep.",
    "lace": "Tie only to the trainer upper. Clear the toe crease and leave all tread exposed.",
    "reactor": "Use the same captured disc on both marks. Align the tabs, insert and turn 32° counterclockwise. Tie off at the top.",
    "diffuser": "Use translucent PETG with a clean sheet. Keep unpainted, check the stepped seat and trial the lamp before wearing.",
    "lighting": "Install the ready-made Light My Bricks module only after a bench test. Use matching cables. Separate garment and glove branches.",
    "palm": "Seat the tilted pocket on a padded fabric cradle with its connector toward the cuff. Capture the lens under the keyed bezel. Check thumb clearance before plugging in.",
    "rail": "Seat the printed leaves in their keyed sleeves. Locate with soft straps. Align both pivot pins, cover pinch points and check free motion.",
    "cell": "Fit the intact module and fasten it with soft ties. Keep the plug end accessible. Remove the battery before charging.",
    "power": "Keep the power leads on the soft layers. Test the reachable plug and the isolated branch before closing the armor.",
    "web-end": "Part of the existing garment web. Thread up through the high slot and back through the low slot. Leave 25 mm beyond G53, G54 and P17. Stop the P16 web at its grip. Keep every tail free.",
    "textile": "Use flexible garment trim or an undersuit band. Test the edges and motion with the actual garment.",
    "shoe": "Trainer reference only. Check the shoe outline, flex line and sole height on the real footwear."
}


def drawing(mesh,finish):
    # The export keeps the actual triangle corners. Only the reflection
    # normals are discontinuous at engravings, rolled edges and port bores.
    from polish import polish
    return style(polish(mesh),finish)


def style(mesh,finish):
    if "webUV" in mesh.metadata:
        from garment import web_dressing
        mesh.visual=web_dressing(mesh)
        mesh.metadata.clear()
        return mesh.apply_transform(VIEW)
    mesh.metadata.clear()
    mesh.apply_transform(VIEW)
    color=list(bytes.fromhex(COLORS[finish]))+[255]
    matte = finish in {"Liner","Carbon","Matte","Amber"}
    material = trimesh.visual.material.PBRMaterial(name=finish,baseColorFactor=color,
                  metallicFactor=.12 if matte else .68,roughnessFactor=.60 if matte else .28)
    mesh.visual = trimesh.visual.TextureVisuals(material=material)
    return mesh


def light_armor(scene,reg):
    # Independent ambient light per mark, using the indexed triangles of
    # this build only. No scan data is baked into either geometry file.
    from surface_light import bake
    bake(scene,{p.id:p.mark for p in reg.parts.values()},samples=30)


def scene_export(scene,dest):
    data = trimesh.exchange.gltf.export_glb(scene,include_normals=True)
    dest.write_bytes(data)
    print(f"{dest.name}  {len(scene.geometry)} meshes  {len(data)/1e6:.2f} MB",flush=True)


def selected_pose(p, info, ready, choice):
    """Replay a single tested transform only against the exact untouched source STL."""
    original = ready.export(file_type="stl")
    if not choice or choice.get("prior") != hashlib.sha256(original).hexdigest():
        return ready, original, False
    if "uv_faces" not in p.mesh.metadata or "print_datum" in p.mesh.metadata:
        raise ValueError("Selected orientation requires a panel with no fixed datum")
    matrix = np.asarray(choice["pose"], dtype=float)
    rotation = matrix[:3, :3]
    if (matrix.shape != (4, 4) or not np.isfinite(matrix).all() or
            not np.allclose(matrix[3], [0, 0, 0, 1], atol=1e-9) or
            not np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-9, rtol=1e-9) or
            abs(np.linalg.det(rotation) - 1) > 1e-9):
        raise ValueError("Print orientation must be a rigid transform")
    chosen = p.mesh.copy().apply_transform(matrix)
    data = chosen.export(file_type="stl")
    if (hashlib.sha256(data).hexdigest() != choice["sha256"] or
            np.any(chosen.extents > [236.0001,196.0001,203.0001]) or
            abs(chosen.bounds[0,2]) > .0001 or
            np.any(np.abs(chosen.bounds.mean(axis=0)[:2]) > .0001)):
        raise ValueError("Orientation differs from the verified candidate")
    if print_metrics(p.mesh, matrix)["bedPct"] > 0:
        raise ValueError("New print pose puts paint on bed")
    info["transform_original_to_print"] = matrix.tolist()
    return chosen, data, True


def save_print(p,path,choice=None):
    if "print_datum" in p.mesh.metadata:
        info={}
        direction = p.mesh.metadata["print_datum"].copy()
        ready=p.mesh.copy().apply_transform(direction)
        delta = -np.r_[ready.bounds.mean(axis=0)[:2],ready.bounds[0,2]]
        ready.apply_translation(delta)
        direction[:3,3]+=delta
        info["transform_original_to_print"]=direction.tolist()
        info["extents_mm"]={a:float(b) for a,b in zip("xyz",ready.extents)}
        info["bed_fit"]=bool(np.all(ready.extents<=[236,196,203]))
    else:
        ready,info = prepare(p.mesh)
    if not info["bed_fit"]:
        raise ValueError(f"Split required in {p.id} {ready.extents}")
    ready,data,optimized=selected_pose(p,info,ready,choice)
    reopened=trimesh.load_mesh(io.BytesIO(data),file_type="stl")
    if (not reopened.is_volume or reopened.body_count!=1 or not np.isfinite(reopened.volume)
        or not np.allclose(reopened.extents,ready.extents,atol=.0003)
        or abs(reopened.volume-p.mesh.volume)>max(.06,p.mesh.volume*.00015)):
        raise ValueError(f"STL round-trip failed on {p.id} {reopened.body_count=} {reopened.is_volume=}")
    path.parent.mkdir(parents=True,exist_ok=True)
    digest=hashlib.sha256(data).hexdigest()
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        path.write_bytes(data)
    from toolpath import remember
    remember(ready,digest)
    return dict(sha256=digest,optimized=optimized,size=[round(v,3) for v in reopened.extents],bedFit=info["bed_fit"],
                pose=np.round(info["transform_original_to_print"],9).tolist())


def open_cords(reg,out):
    from controls import cord_mesh
    scene=trimesh.Scene()
    for p in reg.parts.values():
        if p.movement!="cord":continue
        mesh=cord_mesh(reg.fit,p,reg.fit.a["rear_open_degrees"])
        scene.add_geometry(drawing(mesh,p.finish),node_name=p.id,geom_name=p.id)
    scene_export(scene,out/"cords.glb")


def garment_variants(scene,reg,rig,neutral):
    """Export two stills of the garment. Only flexible sectors change shape."""
    from garment import dressed
    from glove_layer import complete_gloves
    neutral=trimesh.util.concatenate([neutral,*complete_gloves(reg)])
    add=scene.add_geometry
    mesh=rig.model(neutral)
    add(dressed(mesh,reg.fit,VIEW,neutral),node_name="Stance",geom_name="Stance")
    for p in reg.parts.values():
        if rig.is_draped(p):
            key="Cloth_"+p.id
            add(drawing(rig.drape(p),p.finish),node_name=key,geom_name=key)
    add(dressed(neutral,reg.fit,VIEW),node_name="Neutral",geom_name="Neutral")


def export(reg,out=OUT,*,prints=True,models=True):
    out.mkdir(parents=True,exist_ok=True)
    save_json(out/"fit-review.json",reg.fit.report())
    save_json(out/"Sew-lines.json",reg.details or {})
    actions = out/"orientations.json"
    choices = json.loads(actions.read_bytes()).get("parts", {}) if actions.exists() and prints else {}
    from stance import Stance
    rig=Stance(reg.fit,reg.parts)
    catalog,scene,poses=[],trimesh.Scene(),{}
    t=time.monotonic()
    failures=[]
    for n,p in enumerate(reg.parts.values()):
        row=dict(id=p.id,name=p.name,region=p.region,mark=p.mark,side=p.side,finish=p.finish,
                 mount=p.mount,movement=p.movement,printable=p.printable,
                 bounds=p.mesh.bounds.round(3).tolist(),
                 volume=round(float(p.mesh.volume),2) if p.printable else None)
        if group := p.mesh.metadata.get("stockGroup"):
            row["stockGroup"]=group
        if decoration := p.mesh.metadata.get("textileDecoration"):
            row["textileDecoration"]=dict(decoration,host=p.mesh.metadata["host"])
        if tint := p.mesh.metadata.get("integratedTrimFinish"):
            row["trimFinish"]=tint
        if fields:=p.mesh.metadata.get("integratedTrimFields"):
            row["trimFields"]=[dict(finish=tint,mark=mark) for (tint,mark),_ in fields]
        if p.printable:
            row["filament"]=FILAMENT[p.finish]
            if p.id in (reg.details or {}):
                from recess import summary
                feature=reg.details[p.id]
                row["details"]=dict(recessMm=feature["depth"],reliefMm=feature["raised"],eyeletPairs=len(feature["ports"]),
                                    vents=len(feature["vents"]),reveal=feature["groove"],
                                    stitches=[q["other"] for q in feature["stitches"]],
                                    landings=[q["other"] for q in feature["landings"]],**summary(feature))
        if p.mount not in PROCESS:
            raise KeyError(f"Instructions missing for {p.id} {p.mount}")
        if p.movement and p.movement!="cord":
            key = p.movement + ("-"+p.side if p.movement=="wing" else "")
            poses[key]=np.round(VIEW@movement(reg,p)@np.linalg.inv(VIEW),9).tolist()
        if p.printable and prints:
            filename=f"Print/{p.mark}/{p.id}.stl"
            try:
                info=save_print(p,out/filename,choices.get(p.id))
                if info["optimized"]: row["optimized"]=True
                row.update(file=filename,printSize=info["size"],sha256=info["sha256"])
                row["printPose"]=info["pose"]
                row["paint"]=print_metrics(p.mesh,np.asarray(info["pose"]))
            except Exception as exc:
                failures.append(str(exc))
                print("REVIEW",p.id,str(exc),flush=True)
        catalog.append(row)
        if models:
            scene.add_geometry(drawing(p.mesh,p.finish),node_name=p.id,geom_name=p.id)
        if n and n%50==0:
            print(n,"processed in",round(time.monotonic()-t,1),"s",flush=True)
    if models:
        light_armor(scene,reg)
        scene_export(scene,out/"armor.glb")
        open_cords(reg,out)
        from entry import entry_arm,PHASES
        body_scene = trimesh.Scene()
        garment_variants(body_scene,reg,rig,reg.fit.body().simplify_quadric_decimation(face_count=124000))
        for obj,mesh in (*((name,entry_arm(reg.fit,y)) for name,y in PHASES[:3]),("Reference",
                          trimesh.Trimesh(reg.fit.reference.copy(),reg.fit.faces.copy(),process=False))):
            proxy=mesh.simplify_quadric_decimation(face_count=82000)
            body_scene.add_geometry(style(proxy,"Matte"),node_name=obj,geom_name=obj)
        scene_export(body_scene,out/"forms.glb")
    counts=Counter(p.mark for p in reg.parts.values() if p.printable)
    print("Instances",len(catalog),"printable",dict(counts))
    if failures:
        raise RuntimeError("Resolve before publishing a manifest: "+repr(failures))
    if prints:
        with (out/"catalog.csv").open("w",encoding="utf-8-sig",newline="") as handle:
            writer=csv.writer(handle)
            writer.writerow(["ID","Item","Set","Side","Region","Finish","Method","PETG color","STL","Instructions","Stock group"])
            for p in catalog:
                writer.writerow([p["id"],p["name"],p["mark"],p["side"],p["region"],p["finish"],
                                 "Print" if p["printable"] else "Garment or electronics",p.get("filament",""),p.get("file",""),PROCESS[p["mount"]],p.get("stockGroup","")])
        from ribbon_tabs import chart
        save_json(out/"manifest.json",dict(ribbonTabs=chart(reg),version=1,units="mm",revision="C1",fitMethod="tape",shapeId=shape_id(reg),parts=catalog,counts=dict(counts),
                  colors=COLORS,installation=PROCESS,poses=poses,presentation=rig.view(VIEW),opening=reg.fit.a["rear_open_degrees"],
                  visor=reg.fit.a["visor_open_degrees"]))
    return catalog


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination",type=Path,default=OUT)
    parser.add_argument("--scan",type=Path)
    parser.add_argument("--fit",type=Path)
    parser.add_argument("--views-only",action="store_true",help="Refresh the private GLBs only")
    parser.add_argument("--stl-only",action="store_true",help="Export private STLs without touching the GLBs")
    opts=parser.parse_args()
    if not opts.destination.resolve().is_relative_to(PRIVATE.resolve()):
        parser.error("Use a private output directory for fitted exports.")
    export(assembly(opts.scan,opts.fit),out=opts.destination,prints=not opts.views_only,models=not opts.stl_only)
