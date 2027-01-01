"""Measure visible outer layers on finished workbench exports, in millimeters.

The head is a fixture. A continuous fabric surface is a design assumption,
not evidence of protection. Empty display inserts stay out of every test.
"""
import argparse
from collections import Counter
import gc
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
from scipy import ndimage
import trimesh
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

from fitting import OUT, save_json
from geometry import BOTH, MARKS
from paper import Book, W, INK, BOLD, BOOK, SOFT, RULE, RED, GOLD, COOL, MIST

TINT = ("#FFFFFF", "#952930", "#286C75", "#E0A441", "#363D48")
NAMES = ("Empty", "Printed", "Attached soft parts", "Base garment", "Head form")
ANG = (0,90,180,270)
HEAD = 4
BASE = 3
PITCH = 1.5


def read_glb(path):
    scene=trimesh.load_scene(path,process=False)
    indexed={}
    for name in scene.graph.nodes_geometry:
        transform,key=scene.graph[name]
        mesh=scene.geometry[key]
        indexed[name]=(np.asarray(trimesh.transform_points(mesh.vertices,transform),dtype=np.float32),
                       np.asarray(mesh.faces,dtype=np.int32))
    return indexed


def project_set(manifest,armor,bodies,mark,mode):
    pose=manifest["presentation"]
    neutral=mode=="neutral"
    hide_mask=mode=="walking"
    form="Neutral" if neutral else "Stance"
    xyz=[]
    triangles=[]
    sources=[]
    keys=["base"]
    codes=[BASE]
    n=0
    def add(pair, source, mat=None):
        nonlocal n
        v,f=pair
        if mat is not None:
            v=trimesh.transform_points(v,np.asarray(mat))
        xyz.append(np.asarray(v*1000,dtype=np.float32))
        triangles.append(f+n)
        sources.append(np.full(len(f),source,dtype=np.int16))
        n+=len(v)
    add(bodies[form],0)
    lower=9999.
    for p in manifest["parts"]:
        key=p["id"]
        if p["mark"] not in (mark,BOTH) or p["mount"]=="display":
            continue
        if hide_mask and p["movement"]=="visor" and p["mount"]!="lift-arm":
            continue
        sample=armor[key]
        align=None
        if not neutral:
            if "Cloth_"+key in bodies:
                sample=bodies["Cloth_"+key]
            elif key in pose["groups"]:
                align=pose["matrices"][pose["groups"][key]]
        add(sample,len(keys),align)
        if p["region"]=="Helmet":
            lower=min(lower,float(xyz[-1][:,1].min()))
        keys.append(key)
        codes.append(1 if p["printable"] else 2)
    scene=EmbreeScene()
    pts=np.vstack(xyz)
    ids=np.vstack(triangles)
    tree=TriangleMesh(scene,vertices=pts,indices=ids)
    return SimpleNamespace(scene=scene,tree=tree,source=np.concatenate(sources),keys=keys,
                           code=np.asarray(codes,dtype=np.uint8),chin=lower,vertices=pts,faces=ids)


def project(model, angle):
    theta=np.deg2rad(angle)
    eye=np.array([np.sin(theta),0.,np.cos(theta)],dtype="f")
    across=np.array([np.cos(theta),0.,-np.sin(theta)],dtype="f")
    y=np.arange(2025,-76,-PITCH,dtype="f")
    h=np.arange(-525,526,PITCH,dtype="f")
    origins=np.tile(eye*2000,(len(y),len(h),1))+h[None,:,None]*across
    origins[:,:,1]=y[:,None]
    rays=origins.reshape(-1,3)
    hits=model.scene.run(rays,np.broadcast_to(-eye,rays.shape).copy(),output=1)
    idx=hits["primID"]
    live=idx>=0
    keys=np.zeros(len(live),np.int16)
    keys[live]=model.source[idx[live]]
    ink=model.code[keys]
    ink[~live]=0
    base=ink==BASE
    heights=rays[base,1]
    lateral=rays[base,0]-hits["tfar"][base]*eye[0]
    # Count exposed head-form surfaces separately. This is a geometric
    # window around the helmet, not a quantified eyesight or airflow test.
    ink[base]=np.where((heights>=model.chin)&(np.abs(lateral)<152.),HEAD,BASE)
    ink=ink.reshape(len(y),len(h))
    keys=keys.reshape(ink.shape)
    if np.any(ink[:,[0,-1]]) or np.any(ink[[0,-1],:]):
        raise ValueError("Coverage projection is clipped")
    counts=np.bincount(ink.ravel(),minlength=5)[1:]
    if not counts[0] or not counts[2]:
        raise ValueError("Missing hard or garment layer in projection")
    # Label a patch by a real adjacent part, never by guessing anatomy
    # from a flat image. Ignore isolated pixels for the location list only.
    cc,num=ndimage.label(ink==BASE)
    area=np.bincount(cc.ravel())
    regions=ndimage.find_objects(cc)
    patches=[]
    for i in np.argsort(-area[1:])[:12]+1:
        if area[i]<30:
            continue
        r,c=regions[i-1]
        window=(slice(r.start-1,r.stop+1),slice(c.start-1,c.stop+1))
        patch=(cc[window]==i)
        ring=ndimage.binary_dilation(patch)&~patch
        edge=keys[window][ring]
        touches=Counter(model.keys[k] for k in edge if k)
        patches.append(dict(pixels=int(area[i]),at=[k for k,count in touches.most_common(4)]))
    data=dict(yaw=angle,pixelCounts=counts.tolist(),percent=(100*counts/counts.sum()).round(3).tolist(),
              largest=patches)
    palette=np.array([list(bytes.fromhex(rgb[1:])) for rgb in TINT],dtype="uint8")
    return data,Image.fromarray(palette[ink])


def add_page(b,mark,mode,views,pics):
    labels={"neutral":"Upright","relaxed":"Relaxed hands","walking":"Faceplate removed"}
    b.start("Mark "+mark+"    /    "+labels[mode],"Where the stretch layer shows",
        "Four views of the assembled surfaces. Gold shows where only the base garment covers the form. Charcoal marks head-form openings. Real skin coverage and motion still need a supervised fit check.")
    for i,name in enumerate(NAMES[1:],1):
        x=13+(i-1)*48
        b.rect(x,49,3.7,3.7,TINT[i])
        b.txt(x+5.5,52.1,name,9.3,BOLD,INK,maxw=41)
    for i,yaw in enumerate(ANG):
        x=12.7+i*48
        pic=pics[yaw]
        b.image(pic,x,58,46,92)
        b.txt(x+23,156,["Front","Left","Back","Right"][i],10,BOLD,INK,"center")
    b.line(13,162,W-13,162,.26,RULE)
    b.txt(13,169,"Visible share by direction",11,BOLD,INK)
    for x,label in zip((78,106,132,162),("PRINT","SOFT","BASE","HEAD FORM")):
        b.txt(x,169,label,8.2,BOLD,SOFT)
    for i,row in enumerate(v for v in views if v["yaw"] in ANG):
        y0=177+i*8.
        b.txt(13,y0,["Front","Left","Back","Right"][i],9.6,BOOK,INK)
        for x,v in zip((78,106,132,162),row["percent"]):
            b.txt(x,y0,f"{v:.1f}%",9.8,BOLD,INK)
        b.line(13,y0+2.5,W-13,y0+2.5,.16,RULE)
    b.txt(13,213,"Inspect the largest exposed fabric areas first",11,BOLD,INK)
    for i,row in enumerate(v for v in views if v["yaw"] in ANG):
        y0=220+i*6.3
        b.txt(13,y0,["Front","Left","Back","Right"][i],9.3,BOLD,SOFT)
        ids=list(dict.fromkeys(k for q in row["largest"][:4] for k in q["at"][:2]))
        b.txt(40,y0,"   /   ".join(ids[:7]) or "No adjacent panel",9.2,BOOK,INK,maxw=159)
    b.para(13,248,"Projected area at 1.5 mm spacing. Figures include the sole and shell edges. The four shares describe this viewing angle only. Leave breathing, sight, hearing and escape routes open.",W-26,9.2,4.2,SOFT)


def method(b):
    b.start("07 / Physical checks","Check the overlaps in motion",
        "Use washable witness marks on the actual soft layers. Stop at the first pinch, visible skin, change in breathing, slipping tab or hanging edge. Keep hard parts off until the paper checks pass.")
    rows=[
        ("Base layer and waist","Start in an opaque long-sleeved top, high-rise leggings, gloves, socks and the intended trainers. At rest, mark the overlap of each cuff and hem. Check under both arms, the back of the waist and the seat as he turns and reaches. Keep the front access path independent."),
        ("Neck and face","Use the collar mock-up with the helmet on a separate form. Never bridge the neck to the helmet. Keep both sight slots, vents and sound ports open. Nothing crosses the mouth or nose. Test with an adult and keep a separate method of removal."),
        ("Shoulder, elbow and hand","Try the paper arm by itself. Check the cap, sleeve, thumb web and every finger while bending the elbow and opening the hand. A base-only patch can use a flexible fold. A rigid bridge across a crease can trap the limb."),
        ("Hips, knees and lower legs","Check the flexible hip returns in a supported short step. Watch both sides of the knee and behind the calf. Confirm that the upper calf fold can shorten. Remove the front apron and both belt sections before any seated check."),
        ("Feet and emergency access","A trainer supplies the tread. Check the collar gather with the next sheet, then check toe flex, heel lift and the sides of both ankles on a bench. Repeat the power-off removal test. A helper must be able to release every piece immediately.")]
    for i,(name,body) in enumerate(rows):
        y=54+i*34
        b.txt(13,y,f"{i+1:02}",10.6,BOLD,RED)
        b.txt(24,y,name,11.,BOLD,INK)
        end=b.para(24,y+6.,body,W-38,9.8,4.55)
        if end>y+32: raise ValueError("Coverage notes overflow")
    b.note(226,"What the picture cannot show",
           "Each view uses the nearest modeled surface along parallel rays. The base is continuous by design. Skin exposure, light through a seam, compression, fit, hair and garment migration require real samples.",30.)


def cuff(b):
    b.start("08 / Fabric gauge","Check the ankle folds at full size",
        "A travel gauge for a soft swatch. Print at actual size and verify the ruler below. Use the top edge as zero. These lengths are for the model’s sliding hem and do not replace a shoe pattern.",scale=True)
    for x,name,end,travel in ((13.,"Instep  /  O15",80.,44.),(111.,"Achilles  /  O16",84.,37.)):
        b.txt(x,55,name,11.,BOLD,INK)
        y=65.
        b.rect(x,y,42.,end,MIST,RULE)
        b.line(x,y,x+42.,y,.65,INK)
        b.txt(x+45.,y+1.5,"Fixed top",9.7,BOLD,INK)
        for j in range(15,int(end),15):
            b.line(x,y+j,x+42,y+j,.23,SOFT,True)
        b.line(x,y+end-travel,x+42.,y+end-travel,.65,RED)
        b.txt(x+45.,y+end-travel+1.5,"Gathered",9.6,BOLD,RED)
        b.line(x,y+end-30,x+42.,y+end-30,.45,COOL)
        b.txt(x+45.,y+end-30+1.5,"Roll",9.6,BOLD,COOL)
        b.line(x,y+end,x+42.,y+end,.65,INK)
        b.txt(x+45.,y+end+1.5,"Rest",9.6,BOLD,INK)
        b.txt(x,158,f"{travel:.0f} mm required gather",10.1,BOLD,RED)
    b.para(13,170,"Hold a piece of the actual fabric against one gauge. Match the top and rest lines. Accordion folds are shown at 15 mm centers. Bring the lower edge toward the red line without moving the top. Repeat to the blue heel-roll line. Test both legs independently.",W-26,10,4.8)
    b.check(13,194,"Both samples gather without bunching against a hard edge or touching the skin with a hard point.")
    b.check(13,204,"The fabric returns freely. It never enters a lace path, catches the shoe, or reaches the ground.")
    b.check(13,214,"Nothing ties the shin cuff to the trainer. Each piece can come off separately.")
    b.note(223,"Hold if the material slips or binds",
           "These marks describe vertical travel in a simplified model. Real folds have thickness, friction and recovery. Use a soft underlayer, keep the opening unrestrained and stop if the physical swatch cannot reproduce the motion.",32.)


def run(path):
    manifest=json.loads((path/"manifest.json").read_bytes())
    armor=read_glb(path/"armor.glb")
    bodies=read_glb(path/"forms.glb")
    if set(armor)!={p["id"] for p in manifest["parts"]}:
        raise ValueError("The part list and the fitted surfaces differ")
    result=dict(shapeId=manifest["shapeId"],revision=manifest["revision"],pitchMm=PITCH,
                categories=NAMES[1:],insertSets="removed",physicalTrial="hold",sets={})
    book=Book(path/"Coverage.pdf","C1  /  Coverage and fabric travel","C1  /  Coverage")
    for mark in MARKS:
        for mode in ("neutral","relaxed","walking"):
            model=project_set(manifest,armor,bodies,mark,mode)
            rows,pics=[],{}
            for yaw in range(0,360,30):
                row,img=project(model,yaw)
                if yaw in ANG:
                    pics[yaw]=img
                rows.append(row)
            key=f"{mark}-{mode}"
            result["sets"][key]=rows
            add_page(book,mark,mode,rows,pics)
            print(key,"base visible range",min(r["percent"][2] for r in rows),
                  max(r["percent"][2] for r in rows),flush=True)
            del model
            gc.collect()
    method(book)
    cuff(book)
    book.save()
    save_json(path/"Coverage.json",result)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",type=Path,default=OUT)
    run(parser.parse_args().folder)
