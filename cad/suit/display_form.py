"""Build a non-fitted display for the disabled-until-private Pages snapshot.

This entry point never calls Fit, enters private/ or loads any source scans. All
body-like shapes below are elementary solids. Do not substitute workshop exports.
"""
from pathlib import Path
import math
import json
import numpy as np
import trimesh

from assembly import VIEW, movement, build_chest, build_back, build_waist, build_helmet, build_arms, build_legs, build_hardware, build_layers
from geometry import Registry,COLORS
from fitting import ROOT, DESIGN, SIDES, transform_matrix
from build import style, drawing, scene_export, PROCESS

DEST=ROOT / "dashboard" / "reference"


class DisplayForm:
    """An arbitrary mannequin. Dimensions are graphic layout controls only."""
    def __init__(self):
        self.a=json.loads(DESIGN.read_text())
        self.scale=1
        self.eye=1670
        self.head_y=0
        self.waist=1150
        self.joint=950
        self.reactor=1330
        self.pivot=(258,155,1260)
        self.growth=25
        self.mm=dict(chest_width=400,chest_depth=260,waist_width=330,waist_depth=210,
              hip_width=410,hip_depth=280,head_width=170,head_depth=220,ear_span=190,
              eye_drop=120,nose_depth=235,chin_depth=261,talk_height=280,pupil_distance=64)
        self.arm_info={}
        self.arm={}
        for sign,side in SIDES.items():
            keys=dict(ear_drop=180,ear_set=125,arm_flexed=350,forearm_loop=300,wrist_width=75,wrist_depth=50,
                  forearm_peak=65,hand_length=200,palm_width=95,palm_length=110,middle_length=90,
                  ring_length=85,index_length=80,little_length=70,thumb_length=65,thigh_length=450,shin_length=405,
                  knee_height=500,lower_thigh=440,thigh_loop=560,seated_thigh=600,knee_width=125,
                  knee_bent=400,calf_loop=360,calf_peak=165,ankle_loop=235,heel_width=95,instep_height=150,
                  collar_height=125,shoe_length=305,shoe_width=110,toe_height=70,instep_set=145,bend_set=230)
            self.mm.update({f"{k}_{side}":v for k,v in keys.items()})
            self.arm_info[side]={"upper_mockup":295,"lower_mockup":230}
            self.arm[sign]=transform_matrix((275*sign,10,1500),math.radians(10),sign)

    def section(self,z,segment="trunk",side=1):
        if segment=="head":return dict(width=195,depth=219)
        if segment=="trunk":return dict(width=320,depth=207)
        return dict(width=float(np.interp(z,[0,180,380,500,820],[100,86,116,121,176])),
                    depth=float(np.interp(z,[0,180,360,500,830],[110,91,124,128,193])),
                    cx=float(np.interp(z,[0,500,850],[151,129,113])),cy=19)

    def mesh(self):
        shapes=[]
        def append(center,radii,matrix=None):
            piece=trimesh.creation.icosphere(subdivisions=3)
            piece.apply_scale(radii)
            piece.apply_translation(center)
            if matrix is not None:piece.apply_transform(matrix)
            shapes.append(piece)
        append([0,0,1680],[93,109,110])
        append([0,32,1545],[68,73,135])
        append([0,0,1320],[187,119,236])
        append([0,0,1160],[146,95,229])
        append([0,18,959],[201,135,158])
        append([0,10,1480],[279,92,84])
        for sign in SIDES:
            append([0,0,-120],[63,65,200],self.arm[sign])
            append([0,0,-384],[50,49,200],self.arm[sign])
            append([0,0,-584],[43,23,86],self.arm[sign])
            for x,z in [(-56,-628),(-30,-683),(0,-690),(30,-683),(59,-627)]:
                append([x,0,z],[12,13,41],self.arm[sign])
            append([sign*122,19,748],[87,101,292])
            append([sign*138,19,319],[57,61,249])
            append([sign*150,19,105],[46,48,114])
        return trimesh.util.concatenate(shapes)


def main():
    DEST.mkdir(exist_ok=True)
    form=DisplayForm()
    reg=Registry(form)
    for fn in (build_chest,build_back,build_waist,build_helmet,build_arms,build_legs,build_hardware,build_layers):
        fn(reg)
    scene=trimesh.Scene()
    poses={}
    items=[]
    for p in reg.parts.values():
        scene.add_geometry(drawing(p.mesh,p.finish),node_name=p.id,geom_name=p.id)
        items.append({k:getattr(p,k) for k in ("id","name","mark","side","region","movement","mount","printable","finish")})
        if p.movement and p.movement!="cord":
            key=p.movement+("-"+p.side if p.movement=="wing" else "")
            poses[key]=(VIEW@movement(reg,p)@np.linalg.inv(VIEW)).round(8).tolist()
    forms=trimesh.Scene()
    forms.add_geometry(style(form.mesh(),"Matte"),node_name="Neutral",geom_name="Neutral")
    from build import open_cords
    open_cords(reg,DEST)
    scene_export(forms,DEST/"stock.glb")
    scene_export(scene,DEST/"shells.glb")
    data=dict(parts=items,poses=poses,colors=COLORS,installation=PROCESS,assets=[],demo=True,revision="B4")
    (DEST/"catalog.json").write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    print(len(items),"mannequin items")


if __name__=="__main__":
    main()
