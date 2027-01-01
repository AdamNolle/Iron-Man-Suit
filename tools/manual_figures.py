"""Static workshop illustrations from the synthetic Blender model only.

Run in Blender after blender_workshop.py --demo. Detachments below illustrate
assembly order. They never modify any authored geometry or the saved file.
"""
from pathlib import Path
import argparse
import json
import math
import sys
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/"dashboard"/"reference"
FOLDER=ROOT/"build"/"studio"/"demo"
DEST=ROOT/"build"/"studio"/"guide"
DEST.mkdir(exist_ok=True,parents=True)
parser=argparse.ArgumentParser()
parser.add_argument("--draft",action="store_true")
parser.add_argument("--samples",type=int,default=32)
parser.add_argument("--select",nargs="+")
args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
catalog=json.loads((HOME/"catalog.json").read_text(encoding="utf8"))
assert catalog["demo"]
data={p["id"]:p for p in catalog["parts"]}
bpy.ops.wm.open_mainfile(filepath=str(FOLDER/"Study.blend"),load_ui=False)
sc=bpy.context.scene
items={q["Inventory"]:q for q in bpy.data.objects if q.get("Inventory")}
opened={q.name.split()[0]:q for q in bpy.data.objects if q.name.endswith(" open")}
assert "Reference" not in bpy.data.objects and set(data)==set(items)
for col in bpy.data.collections:
    col.hide_render=(col.name=="Fit form")
    col.hide_viewport=col.hide_render
original={key:obj.matrix_basis.copy() for key,obj in items.items()}
controls=[q for q in bpy.data.objects if "Open angle in degrees" in q]
sc.cycles.samples=6 if args.draft else args.samples
sc.render.image_settings.file_format="WEBP"
sc.render.image_settings.quality=96
sc.render.use_persistent_data=True
cam=sc.camera
if sc.cycles.device=="GPU":
    prefs=bpy.context.preferences.addons["cycles"].preferences
    prefs.get_devices()
    for q in prefs.devices:q.use=q.type!="CPU"


def plate(name,regions,azimuth=0,elev=8,*,side="",mark="46",size=1.42,pose="",
          include=None,offset=None,roll=0):
    if args.select and name not in args.select:return
    for control in controls:
        brow=control.name.startswith("Lift")
        value=control["Open angle in degrees"] if (brow and pose=="lift") or (not brow and pose=="open") else 0
        control.rotation_euler[0 if brow else 2]=math.radians(value)
    visible=[]
    for q in opened.values():q.hide_render=True
    for k,obj in items.items():
        obj.matrix_basis=original[k]
        p=data[k]
        show=(p["region"] in regions and p["mark"] in ("Common",mark) and
                 (not side or p["side"] in (side,"")) and (include is None or include(k,p)))
        obj.hide_render=not show
        if not show:continue
        if pose=="open" and p["movement"]=="cord":
            obj.hide_render=True
            obj=opened[k]
            obj.hide_render=False
        if offset:
            obj.location+=Vector(offset(k,p))*.001
        visible.append(obj)
    bpy.context.view_layer.update()
    # Tight framing uses actual transformed vertices. Do not assume a bounding box
    # stays axis aligned after either a hinge motion or a camera tilt.
    az,el=map(math.radians,(azimuth,elev))
    axis=Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))
    orientation=(-axis).to_track_quat("-Z","Y")
    if roll:
        from mathutils import Quaternion
        orientation=orientation@Quaternion((0,0,1),math.radians(roll))
    inv=orientation.inverted().to_matrix()
    positions=[inv@(o.matrix_world@v.co) for o in visible for v in o.data.vertices]
    lt=Vector([min(p[i] for p in positions) for i in range(3)])
    rb=Vector([max(p[i] for p in positions) for i in range(3)])
    extent=rb-lt
    target=orientation@((lt+rb)*.5)
    cam.location=target+axis*4
    cam.rotation_euler=orientation.to_euler()
    cam.data.ortho_scale=max(extent.x,extent.y*size)*1.085
    sc.render.resolution_x=int((450 if args.draft else 1280)*min(1.35,size))
    sc.render.resolution_y=round(sc.render.resolution_x/size)
    bpy.context.view_layer.update()
    from bpy_extras.object_utils import world_to_camera_view
    pins={}
    for obj in visible:
        mid=sum([Vector(coord) for coord in obj.bound_box],Vector())/8
        u,v,_=world_to_camera_view(sc,cam,obj.matrix_world@mid)
        pins[obj.name]=[round(u,5),round(1-v,5)]
    (DEST/(name+".json")).write_text(json.dumps(pins), encoding="utf8")
    sc.render.filepath=str(DEST/(name+".webp"))
    print(f"GUIDE {name}   {len(visible)} objects",flush=True)
    bpy.ops.render.render(write_still=True)


def reactor(k,p):
    code=k.split("-")[1]
    order={"C01":0,"R01":1,"R04":2,"R03":3,"R02":4,
           "R21":5,"R22":5,"R23":5,"R11":6,"R10":7}
    return (0,-order.get(code,0)*30,0)


def cassette(k,p):
    tag=k.split("-")[1]
    return (0,0,0) if tag in ("Q01","Q04") else (0,0,80)


def spread(k,p):
    code=k.split("-")[1]
    return ((-8 if "A" in code else 8),(0 if "10" in code else -26),(-10 if code.endswith("1") else 10))


pod_parts=("C-R04","C-R05","C-R06","C-R07","C-R71","C-R72","C-R73")
torso=["Chest","Reactor","Entry","Back","Abdomen"]
for mark in ("43","46"):
    plate("chest-"+mark,["Chest","Reactor","Abdomen"],-16,10,mark=mark,size=1.14)
    plate("back-"+mark,["Back","Entry"],168,12,mark=mark,size=1.33)
    plate("helmet-"+mark,["Helmet"],33,4,mark=mark,size=1.0)
plate("entry",torso,155,24,pose="open",size=1.72,include=lambda k,p:k not in pod_parts)
plate("bird",torso,180,68,pose="open",size=1.83,include=lambda k,p:k not in pod_parts)
plate("carry",torso,29,6,include=lambda k,p:p["mark"]=="Common",size=1.27)
plate("controls",["Entry","Chest"],-34,3,include=lambda k,p:p["mark"]=="Common" and
      p["mount"] in ("carrier","squeeze","tear","cord","controls","rail","bridge"),size=1.65)
plate("hinge",["Entry"],-136,17,side="right",include=lambda k,p:p["mount"] in ("rail","bolts","controls") and
      k[2:5]!="G44",size=1.38,roll=86)
plate("reactor",["Reactor","Chest"],63,24,include=lambda k,p:k=="C-C01" or
       (p["region"]=="Reactor" and p["mount"]!="bolts" and k not in pod_parts),offset=reactor,size=1.87)
plate("pod",["Reactor"],-57,21,include=lambda k,p:k in pod_parts,size=1.74,
      offset=lambda k,p:(0,-{"C-R05":0,"C-R04":28,"C-R07":52,"C-R06":74}.get(k,92),0))
plate("tunnel",["Reactor","Chest"],-77,9,include=lambda k,p:k=="C-C01" or p["region"]=="Reactor",size=1.22)
plate("lamp",["Reactor"],10,14,size=1.24,include=lambda k,p:k in pod_parts)
plate("pod-back",["Reactor"],36,-47,size=1.34,include=lambda k,p:k=="C-R05")
plate("helmet-lift",["Helmet"],-55,7,pose="lift",size=1.2)
plate("brow",["Helmet"],115,21,side="left",pose="lift",include=lambda k,p:
       p["mount"] in ("lift-arm","crown-pivot","bolts") or k.startswith("C-H04") or k=="46-H10",size=1.6)
plate("apron",["Pelvis","Power"],25,17,pose="apron",offset=lambda k,p:
      (0,-180,0) if p["movement"]=="access" else (0,0,0),size=1.9)
plate("seat",["Pelvis","Power"],-152,14,size=1.75)
plate("arm",["Shoulders","Upper arms","Elbows","Forearms"],55,9,side="left",size=1.86,roll=83)
plate("arm-in",["Shoulders","Upper arms","Elbows","Forearms"],-105,7,side="left",size=1.86,roll=78)
plate("hand",["Hands"],167,7,side="left",size=1.08)
plate("palm",["Hands"],14,7,side="left",size=1.08)
plate("legs",["Thighs","Knees","Shins","Boots"],43,8,side="left",size=1.91,roll=84)
plate("thigh",["Thighs"],-9,14,side="left",include=lambda k,p:k.startswith("46-T10") or k.startswith("46-T11"),offset=spread,size=1.15)
plate("knee",["Knees","Shins"],41,12,side="left",size=1.3,roll=84)
plate("foot",["Boots"],56,14,side="left",size=1.5)
plate("power",["Power"],8,18,size=1.84)
plate("controller",["Power"],76,21,size=1.64,include=lambda k,p:k in ("C-Q01","C-Q02","C-Q03","C-Q04"),offset=cassette)
plate("repeater",["Upper arms"],8,15,side="left",size=1.3,include=lambda k,p:k.startswith("C-X0"),
    offset=lambda k,p:{"C-X02-L":(33,-34,0),"C-X03-L":(15,-15,0)}.get(k,(0,0,0)))
plate("release",["Entry"],30,4,side="left",size=1.1,include=lambda k,p:
        k.startswith(("C-G51","C-G52","C-G53","C-G54","C-G6")))
plate("side",["Entry","Back","Chest","Abdomen","Reactor"],70,3,side="left",size=1.11)
plate("detached",["Pelvis"],44,19,side="left",size=1.34,include=lambda k,p:
        k.startswith(("C-P0","C-P1")),offset=lambda k,p:(0,-150,0) if p["movement"]=="access" else (0,0,0))
plate("palm-layers",["Hands"],61,12,side="left",size=1.8,include=lambda k,p:k.startswith("C-D1"),
    offset=lambda k,p:(0,-{"C-D10-L":0,"C-D13-L":12,"C-D12-L":26,"C-D11-L":42}[k],0))
plate("power-button",["Power"],-21,12,include=lambda k,p:k in ("C-Q05","C-Q06","C-Q07","C-Q08"),size=1.3)
plate("arm-43",["Shoulders","Upper arms","Elbows","Forearms"],55,9,side="left",mark="43",size=1.86,roll=83)
plate("legs-43",["Thighs","Knees","Shins","Boots"],43,8,side="left",mark="43",size=1.91,roll=84)
plate("wing",["Back","Entry"],138,15,side="left",pose="open",size=1.11,include=lambda k,p:p["movement"]=="wing" or k.startswith(("C-G01","C-G1","C-G3")))
print("Manual illustrations completed", flush=True)
