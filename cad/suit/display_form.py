"""Build a non-fitted display for the disabled-until-private Pages snapshot.

This entry point never calls Fit, enters private/ or loads any source scans. All
body-like shapes below are elementary solids. Do not substitute workshop exports.
"""
from pathlib import Path
import math
import json
import numpy as np
import trimesh

from assembly import VIEW, movement, finish_form, build_chest, build_back, build_waist, build_helmet, build_arms, build_legs, build_hardware, build_layers, build_banks
from geometry import Registry,COLORS
from arms import digit_layout
from fitting import hand_frame, ROOT, DESIGN, SIDES, transform_matrix
from build import style, drawing, light_armor, scene_export, PROCESS, FILAMENT

DEST=ROOT / "dashboard" / "reference"


class DisplayForm:
    """An arbitrary mannequin. Dimensions are graphic layout controls only."""
    def __init__(self):
        self.a=json.loads(DESIGN.read_text())
        self.scale=1
        self.stature=1817
        self.shoulder_height=1500
        self.notch=1440
        self.arm_root=275
        self.eye=1697
        self.head_y=-12
        self.waist=1150
        self.joint=950
        self.reactor=1330
        self.pivot=(258,155,1260)
        self.growth=25
        self.mm=dict(chest_width=400,chest_depth=260,waist_width=330,waist_depth=210,
              hip_width=410,hip_depth=280,head_width=170,head_depth=220,ear_span=190,
              eye_drop=120,nose_depth=235,chin_depth=261,talk_height=300,pupil_distance=64)
        self.arm_info={}
        self.arm={}
        for sign,side in SIDES.items():
            keys=dict(ear_drop=180,ear_set=125,arm_flexed=350,forearm_loop=300,wrist_width=75,wrist_depth=50,
                  forearm_peak=65,hand_length=200,palm_width=95,palm_length=110,middle_length=90,
                  ring_length=85,index_length=80,little_length=70,thumb_length=65,thigh_length=450,shin_length=405,
                  knee_height=500,lower_thigh=440,thigh_loop=560,seated_thigh=600,knee_width=125,
                  knee_bent=400,calf_loop=360,calf_peak=165,ankle_loop=235,heel_width=95,instep_height=150,
                  collar_height=125,shoe_length=320,shoe_width=110,toe_height=62,instep_set=145,bend_set=226)
            self.mm.update({f"{k}_{side}":v for k,v in keys.items()})
            self.arm_info[side]={"upper_mockup":360,"lower_mockup":280}
            self.arm[sign]=transform_matrix((275*sign,10,1500),math.radians(11),sign)

    def section(self,z,segment="trunk",side=1):
        if segment=="head":return dict(width=195,depth=219)
        if segment=="trunk":return dict(width=320,depth=207)
        return dict(width=float(np.interp(z,[0,180,380,500,820],[100,86,116,121,176])),
                    depth=float(np.interp(z,[0,180,360,500,830],[110,91,124,128,193])),
                    cx=float(np.interp(z,[0,500,850],[151,129,113])),cy=19)

    def _thigh(self,sign):
        """Use the same synthetic leg stations that drive the shell and hip folds."""
        from thigh import Thigh
        proxy=Thigh(self,sign)
        rings=56
        h=np.r_[[-65,-57,-43,-25,-8],np.linspace(0,proxy.length,30),proxy.length+np.array([24,43,59,68])]
        _,rx,ry,cx,cy=proxy.section(h)
        end=np.maximum(-h,h-proxy.length)
        scale=np.sqrt(np.clip(1-(np.maximum(end,0)/69.)**2,.024,1))
        phi=np.arange(rings)*2*np.pi/rings
        xyz=np.vstack([np.c_[sign*(x+w*t*np.cos(phi)),y+d*t*np.sin(phi),np.full(rings,zi+proxy.z0)]
                       for x,y,w,d,zi,t in zip(cx,cy,rx,ry,h,scale)])
        rows=np.arange(len(h)*rings).reshape(len(h),rings)
        f=rows[:-1].ravel()
        g=np.roll(rows[:-1],-1,axis=1).ravel()
        faces=np.vstack((np.c_[f,g,g+rings],np.c_[f,g+rings,f+rings]))
        for row in (rows[0,::-1],rows[-1]):
            faces=np.vstack((faces,np.c_[np.full(rings-2,row[0]),row[1:-1],row[2:]]))
        mesh=trimesh.Trimesh(xyz,faces,process=False)
        if mesh.volume<0:mesh.invert()
        return mesh

    def mesh(self):
        if hasattr(self,"_proxy"):
            return self._proxy.copy()
        shapes=[]
        def append(center,radii,matrix=None):
            piece=trimesh.creation.icosphere(subdivisions=3)
            piece.apply_scale(radii)
            piece.apply_translation(center)
            if matrix is not None:piece.apply_transform(matrix)
            shapes.append(piece)
        append([0,self.head_y,1707],[93,109,110])
        append([0,16,1545],[64,63,135])
        append([0,0,1320],[187,119,236])
        append([0,0,1160],[146,95,229])
        append([0,18,959],[201,135,158])
        append([0,10,1480],[279,92,84])
        for sign in SIDES:
            append([0,0,-155],[63,65,225],self.arm[sign])
            append([0,0,-485],[50,49,195],self.arm[sign])
            hand=hand_frame(self,sign)
            side=SIDES[sign]
            measure=lambda key:self.mm[f"{key}_{side}"]
            wrist=self.arm_info[side]["upper_mockup"]+self.arm_info[side]["lower_mockup"]
            palm=min(measure("palm_length"),measure("hand_length")-measure("middle_length"))
            width=measure("palm_width")
            append([0,-4,-wrist-.53*palm],[.48*width,22,.70*palm],hand)
            for digit,x0,x1,station,diameter in digit_layout(sign):
                length=measure(f"{digit}_length")
                base=np.array([x0*width,0.,-wrist-station*palm+4.5])
                tip=np.array([x1*width,-2.,-wrist-station*palm-length])
                vec=tip-base
                axis=vec/np.linalg.norm(vec)
                field=np.eye(4)
                field[:3,:3]=trimesh.geometry.align_vectors([0,0,1.],axis)[:3,:3]
                field[:3,3]=(tip+base)/2
                append([0,0,0],[diameter*.55,10.5,np.linalg.norm(vec)/2],hand@field)
            shapes.append(self._thigh(sign))
            append([sign*138,19,319],[57,61,249])
            # End the synthetic ankle at the top of the trainer sole.
            append([sign*150,19,110],[46,48,109.5])
        # One continuous undersuit. Resolve the intersections at the neck,
        # hips, knees and glove roots before unwrapping the stretch layer.
        self._proxy=trimesh.boolean.union(shapes,engine="manifold")
        if not self._proxy.is_volume:
            raise ValueError("Synthetic garment lost its closed outer surface")
        return self._proxy.copy()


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
    open_cords(reg,DEST)
    scene_export(forms,DEST/"stock.glb")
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
        file=DEST/f"shells-{i}.glb"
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
    data=dict(ribbonTabs=chart(reg),parts=items,meshFiles=files,shapeId=routes["shapeId"],belt=stills(reg),poses=poses,presentation=rig.view(VIEW),colors=COLORS,installation=PROCESS,assets=[],demo=True,revision="C1")
    (DEST/"catalog.json").write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    print(len(items),"mannequin items")


if __name__=="__main__":
    main()
