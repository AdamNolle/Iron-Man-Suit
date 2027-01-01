"""Build a non-fitted display for the public Pages dashboard.

This entry point uses the same garment solver with an independent layout.
It never reads a fitted profile or scan. Do not substitute workshop exports.
"""
from pathlib import Path
import math
import json
import numpy as np
import trimesh

from assembly import VIEW, movement, finish_form, build_chest, build_back, build_waist, build_helmet, build_arms, build_legs, build_hardware, build_layers, build_banks
from geometry import Registry,COLORS
from arms import digit_layout
from fitting import Fit, ROOT, SIDES
from build import style, drawing, light_armor, scene_export, PROCESS, FILAMENT

DEST=ROOT / "dashboard" / "reference"


class DisplayForm(Fit):
    """A fixed set of design examples. No local fitter or file is consulted."""
    def __init__(self):
        layout=dict(stature=1830,chest_width=400,chest_depth=245,chest_loop=940,chest_full=980,
              waist_width=330,waist_depth=191,waist_loop=832,hip_width=435,hip_depth=285,
              hip_loop=1050,waist_hip=225,head_width=170,head_depth=220,ear_span=190,head_loop=600,
              eye_drop=120,nose_depth=235,jaw_span=145,chin_depth=261,talk_height=300,pupil_distance=64,
              head_height=235,chin_clearance=135,outer_shoulders=490,inseam=840,neck_loop=390)
        for side in SIDES.values():
            keys=dict(ear_drop=180,ear_set=125,arm_flexed=350,forearm_loop=300,wrist_width=75,wrist_depth=50,
                  forearm_peak=65,hand_length=200,palm_width=95,palm_length=110,middle_length=90,
                  ring_length=85,index_length=80,little_length=70,thumb_length=65,thigh_length=450,shin_length=405,
                  knee_height=500,lower_thigh=440,thigh_loop=560,seated_thigh=600,knee_width=125,
                  knee_bent=400,calf_loop=360,calf_peak=165,ankle_loop=235,heel_width=95,instep_height=150,
                  collar_height=125,shoe_length=320,shoe_width=110,toe_height=62,instep_set=145,bend_set=226,
                  arm_relaxed=305,elbow_width=95,elbow_loop=305,knee_loop=380,hand_depth=32,
                  waist_joint=225,upper_arm=360,forearm=280)
            layout.update({f"{k}_{side}":v for k,v in keys.items()})
        self._layout(layout)

    def mesh(self):
        return self.body()


def main():
    DEST.mkdir(exist_ok=True)
    form=DisplayForm()
    reg=finish_form(form)
    scene=trimesh.Scene()
    poses={}
    items=[]
    for p in reg.parts.values():
        scene.add_geometry(drawing(p.mesh,p.finish),node_name=p.id,geom_name=p.id)
        items.append({k:getattr(p,k) for k in ("id","name","mark","side","region","movement","mount","printable","finish")})
        if group := p.mesh.metadata.get("stockGroup"):
            items[-1]["stockGroup"]=group
        if tint := p.mesh.metadata.get("integratedTrimFinish"):
            items[-1]["trimFinish"]=tint
        if fields:=p.mesh.metadata.get("integratedTrimFields"):
            items[-1]["trimFields"]=[dict(finish=tint,mark=mark) for (tint,mark),_ in fields]
        if p.printable:
            from recess import summary
            items[-1]["filament"]=FILAMENT[p.finish]
            feature=reg.details.get(p.id, {})
            if engravings:=summary(feature):items[-1]["details"]=engravings
        if p.movement and p.movement!="cord":
            key=p.movement+("-"+p.side if p.movement=="wing" else "")
            poses[key]=(VIEW@movement(reg,p)@np.linalg.inv(VIEW)).round(8).tolist()
    forms=trimesh.Scene()
    from stance import Stance
    from build import garment_variants
    rig=Stance(form,reg.parts)
    garment_variants(forms,reg,rig,form.mesh())
    from build import open_cords
    raw=ROOT/"build"/"studio"/"demo"/"geometry"
    raw.mkdir(parents=True,exist_ok=True)
    open_cords(reg,raw)
    scene_export(forms,raw/"stock.glb")
    light_armor(scene,reg)
    # Balance by the number of indexed bytes. A single high-detail GLB can
    # exceed the per-file limit even though the entire Pages site fits.
    def geometry_cost(mesh):
        return len(mesh.vertices)*32+len(mesh.faces)*12
    total=sum(geometry_cost(m) for m in scene.geometry.values())
    buckets=[trimesh.Scene() for _ in range(max(4,math.ceil(total/40_000_000)))]
    sizes=[0]*len(buckets)
    for key,mesh in sorted(scene.geometry.items(),key=lambda item:(-geometry_cost(item[1]),item[0])):
        i=int(np.argmin(sizes))
        buckets[i].add_geometry(mesh,node_name=key,geom_name=key)
        sizes[i]+=geometry_cost(mesh)
    files=[]
    for i,chunk in enumerate(buckets,1):
        file=raw/f"shells-{i}.glb"
        scene_export(chunk,file)
        if file.stat().st_size>=48_000_000:
            raise ValueError(f"Rebalance reference meshes before check-in: {file.name}")
        files.append(file.name)
    from belt_access import stills
    # Local render inputs from the synthetic form only. Do not copy the
    # fitted thread chart into the Pages payload or the sample scene.
    from stitches import survey as tie_routes
    _,routes=tie_routes(reg)
    preview=ROOT/"build"/"studio"/"demo"/"swatch.json"
    preview.parent.mkdir(parents=True,exist_ok=True)
    preview.write_text(json.dumps(routes,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    from ribbon_tabs import chart
    data=dict(ribbonTabs=chart(reg),parts=items,meshFiles=files,shapeId=routes["shapeId"],belt=stills(reg),poses=poses,presentation=rig.view(VIEW),colors=COLORS,installation=PROCESS,assets=[],demo=True,revision="C1",fitMethod="tape")
    (raw/"catalog.json").write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    from display_shoes import export_sample
    export_sample()
    print(len(items),"mannequin items")


if __name__=="__main__":
    main()
