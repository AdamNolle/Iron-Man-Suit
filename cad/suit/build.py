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

from assembly import VIEW, assembly, movement
from fitting import OUT, PRIVATE, ROOT, save_json
from geometry import BOTH, COLORS, MARKS
from paintable import prepare,print_metrics

PROCESS = {
    "squeeze": "Stock 50 mm emergency buckle. Sew the red surround behind both ears. Keep thumb and finger access clear with the assembly loaded.",
    "tear": "Red peel end of R6. Anchor it to the lower side restraint only. Pull forward to open. Do not attach to the rear cords.",
    "hip-release": "25 mm belt buckle. Place above P05 on each side with both ears clear. Retain at least 150 mm of adjustable tail per side.",
    "bolts": "Confirm the marked thread and complete stack on the coupon. Check head, washer, nut or insert seating. Cover exposed ends and recheck adjacent moving pieces.",
    "cord": "Route inside a sewn channel. The ribbed tab opens and the smooth tab closes. Check both tails and guards on a stand through every position.",
    "repeater": "Use a removable pocket over the outside of the biceps cuff. Cushion both cable tunnels and keep the nearby disconnect accessible.",
    "carrier": "Attach to the removable front carrier with padded, sewn tabs. Leave both side releases clear.",
    "bridge": "Keep the central opening clear. Only light passes from the textile bib to the unpowered outer shell.",
    "bib": "Keep the lamp on its own padded shirt bib. Leave it bare and trial the full entry and rescue motion with all cables on the wearer.",
    "window": "Cut a 49 mm disc from 1 mm clear plastic. Round its edges. Seat it inside R06 without touching the LED ring.",
    "overlay": "Check the bare gap with paper. Use a thin removable keeper where a variant meets a shared piece. Never bridge a moving joint.",
    "wing": "Mount on the matching rear half with a removable textile backing. Keep the hinge axis and centre seam clear.",
    "flex": "Fix only to the individual fabric band. Leave the adjacent scale free to slide during a bend.",
    "peel": "Keep on the lift-off front apron only. The release tab and fly must be reachable with either hand.",
    "belt": "Fit to the separate quick-release belt. Test a seated transfer with seat plates detached.",
    "cap": "Attach to the padded cap carrier. Keep ear, mouth and rear vents open. No rigid neck closure.",
    "brow": "Use the peel-away visor arms. Check sight and test the complete lift on a stand. Hold by hand or remove.",
    "crown-pivot": "Bed against H04 on a compliant pad. Align both axles with the jig and leave the pivot faces bare.",
    "lift-arm": "Fit the curved seat to H10 with a peel-away pad. Check the bore, shoulder gap and release with the mask in hand.",
    "float": "Hang from independent elastic tabs. Test the adjacent joint through its full useful range.",
    "cuff": "Strap the open-backed cuff over the base layer. Pad edges and leave room for a relaxed and flexed limb.",
    "hand": "Use the open palm strap and a short wrist keeper. Keep every knuckle and fingertip free.",
    "digit": "Match the paper finger tracing. Use separate soft breakaway tabs, leaving each joint clear.",
    "thigh": "Hang from a detachable thigh suspender. Check seated thigh size before committing either side.",
    "lace": "Thread soft tabs through the trainer laces. Leave a gap at the measured toe crease and all tread exposed.",
    "reactor": "Unpowered front optics. Align with the shirt lamp across an open air gap. Keep the fasteners and rear opening clear.",
    "diffuser": "Cut from 2 mm opal sheet and ease the edges. Verify the retention lip before installing electronics.",
    "lighting": "Follow the KiCad A0 assembly and bench checks. Verify polarity with power disconnected.",
    "palm": "Use the short elastic strap and removable cable. Confirm relaxed grip and unassisted release.",
    "rail": "Use the A1 rail drawing and pilot jig. Verify actual hinge pitch. Protect all exposed edges and pins.",
    "controls": "Install on the bench with captive rollers, guarded cords and both mechanical travel stops.",
    "controller": "Assemble the A0 carrier in the belt tray. Protect cable exits and keep the USB port accessible.",
    "power": "Seat the intact USB pack in its separate quick-release pouch. Keep the master switch in reach.",
    "textile": "Trace on paper, then cut from soft webbing, foam or fabric. Adjust on the base layer before sewing.",
    "shoe": "Reference for the bought trainer. Verify the real outline, flex line and sole height in hand.",
}


def drawing(mesh,finish):
    # Split high-angle edges before exporting normals so narrow cut edges stay crisp.
    poly=trimesh.graph.smooth_shade(mesh,angle=np.deg2rad(36),facet_minarea=None)
    return style(poly,finish)


def style(mesh,finish):
    mesh.metadata.clear()
    mesh.apply_transform(VIEW)
    color=list(bytes.fromhex(COLORS[finish]))+[255]
    matte = finish in {"Liner","Carbon","Matte","Amber"}
    material = trimesh.visual.material.PBRMaterial(name=finish,baseColorFactor=color,
                  metallicFactor=.12 if matte else .68,roughnessFactor=.60 if matte else .28)
    mesh.visual = trimesh.visual.TextureVisuals(material=material)
    return mesh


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
    ready,info = prepare(p.mesh)
    # The controller has flat manufacturer-specified bases. Keep the floor and insert faces planar.
    if "print_datum" in p.mesh.metadata or p.id in {"C-Q01","C-Q02","C-Q03"}:
        from hardware import rotate
        direction = p.mesh.metadata.get("print_datum",rotate(-90,[1,0,0]) @ rotate(-49,[0,0,1])).copy()
        if p.id=="C-Q02":
            direction=rotate(180,[1,0,0]) @ direction
        ready=p.mesh.copy().apply_transform(direction)
        delta = -np.r_[ready.bounds.mean(axis=0)[:2],ready.bounds[0,2]]
        ready.apply_translation(delta)
        direction[:3,3]+=delta
        info["transform_original_to_print"]=direction.tolist()
        info["extents_mm"]={a:float(b) for a,b in zip("xyz",ready.extents)}
        info["bed_fit"]=bool(np.all(ready.extents<=[236,196,203]))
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


def export(reg,out=OUT,*,prints=True,models=True):
    out.mkdir(parents=True,exist_ok=True)
    save_json(out/"fit-review.json",reg.fit.report())
    actions = out/"orientations.json"
    choices = json.loads(actions.read_bytes()).get("parts", {}) if actions.exists() and prints else {}
    catalog,scene,poses=[],trimesh.Scene(),{}
    t=time.monotonic()
    failures=[]
    for n,p in enumerate(reg.parts.values()):
        row=dict(id=p.id,name=p.name,region=p.region,mark=p.mark,side=p.side,finish=p.finish,
                 mount=p.mount,movement=p.movement,printable=p.printable,
                 bounds=p.mesh.bounds.round(3).tolist(),
                 volume=round(float(p.mesh.volume),2) if p.printable else None)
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
        scene_export(scene,out/"armor.glb")
        open_cords(reg,out)
        from entry import entry_arm
        body_scene = trimesh.Scene()
        for obj,mesh in (("Neutral",reg.fit.body()),("Approach",entry_arm(reg.fit)),("Reference",
                          trimesh.Trimesh(reg.fit.raw.copy(),reg.fit.faces.copy(),process=False))):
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
            writer.writerow(["ID","Item","Set","Side","Region","Finish","Method","STL","Instructions"])
            for p in catalog:
                writer.writerow([p["id"],p["name"],p["mark"],p["side"],p["region"],p["finish"],
                                 "Print" if p["printable"] else "Cut or buy",p.get("file",""),PROCESS[p["mount"]]])
        save_json(out/"manifest.json",dict(version=1,units="mm",revision="B4",parts=catalog,counts=dict(counts),
                  colors=COLORS,installation=PROCESS,poses=poses,opening=reg.fit.a["rear_open_degrees"],
                  visor=reg.fit.a["visor_open_degrees"]))
    return catalog


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan",type=Path)
    parser.add_argument("--fit",type=Path)
    parser.add_argument("--views-only",action="store_true",help="Refresh the private GLBs only")
    parser.add_argument("--stl-only",action="store_true",help="Export private STLs without touching the GLBs")
    opts=parser.parse_args()
    export(assembly(opts.scan,opts.fit),prints=not opts.views_only,models=not opts.stl_only)
