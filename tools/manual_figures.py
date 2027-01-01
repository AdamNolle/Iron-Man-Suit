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
parser.add_argument("--threads",type=int,default=4)
parser.add_argument("--select",nargs="+")
parser.add_argument("--catalog",type=Path,default=HOME/"catalog.json")
parser.add_argument("--scene",type=Path,default=FOLDER/"Study.blend")
parser.add_argument("--output-dir",type=Path,default=DEST)
args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
catalog_path=(ROOT/args.catalog).resolve() if not args.catalog.is_absolute() else args.catalog.resolve()
scene_path=(ROOT/args.scene).resolve() if not args.scene.is_absolute() else args.scene.resolve()
DEST=(ROOT/args.output_dir).resolve() if not args.output_dir.is_absolute() else args.output_dir.resolve()
DEST.mkdir(exist_ok=True,parents=True)
catalog=json.loads(catalog_path.read_text(encoding="utf8"))
assert catalog["demo"]
data={p["id"]:p for p in catalog["parts"]}
bpy.ops.wm.open_mainfile(filepath=str(scene_path),load_ui=False)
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
sc.render.threads_mode="FIXED"
sc.render.threads=max(1,min(4,int(args.threads)))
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
    if not visible:
        raise ValueError(f"Figure {name!r} selected no catalog objects; check its C1 filters.")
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
    cam.data.ortho_scale=max(extent.x,extent.y*size)*1.3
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
    order={"C-C01":0,"C-R03":1,"43-R02":2,"46-R10":2}
    return (0,-order.get(k,0)*22,0)


def shirt_stack(k,p):
    order={"C-R05":0,"C-R06":1,"C-R04":2,"C-R08":3,
           "C-Q01":4,"C-Q02":5,"C-Q05":6,"C-Q09":7}
    return (0,-order.get(k,0)*20,0)


def palm_stack(k,p):
    order={"C-D10-L":0,"C-D11-L":1,"C-D12-L":2,"C-D13-L":3,
           "C-D10-R":0,"C-D11-R":1,"C-D12-R":2,"C-D13-R":3}
    return (0,-order.get(k,0)*18,0)


pod_parts={"C-R04","C-R05","C-R06","C-R08"}
torso=["Chest","Reactor","Entry","Back","Abdomen"]
for mark in ("43","46"):
    plate("chest-"+mark,["Chest","Reactor","Abdomen"],-16,10,mark=mark,size=1.14)
    plate("back-"+mark,["Back","Entry"],168,12,mark=mark,size=1.33)
    plate("helmet-"+mark,["Helmet"],33,4,mark=mark,size=1.0)
plate("fit",["Helmet","Chest","Reactor","Abdomen","Pelvis","Shoulders","Upper arms",
              "Elbows","Forearms","Hands","Thighs","Knees","Shins","Boots"],-9,6,size=1.0)
plate("entry-open",torso,155,24,pose="open",size=1.72,include=lambda k,p:k not in pod_parts)
plate("pickup",torso,25,5,pose="open",size=1.55,include=lambda k,p:
      p["mark"]=="Common" and (p["region"] in ("Chest","Entry","Back","Abdomen") or
      k.startswith(("C-G40","C-G43","C-G46","C-G47","C-G48","C-G49","C-G51","C-G52"))))
plate("carrier",["Chest","Entry","Back","Abdomen"],72,5,size=1.48,
      include=lambda k,p:p["region"] in ("Chest","Entry","Back","Abdomen") and
      (p["region"]=="Entry" or p["mount"] in ("carrier","textile","carry","upper-peel","tear","pull")))
plate("rear-joint",["Entry"],-135,16,side="left",size=1.35,
      include=lambda k,p:k.startswith(("C-G01","C-G02","C-G03","C-G11","C-G12","C-G13",
                                       "C-G31","C-G32","C-G71","C-G72")))
plate("soft-release",["Entry","Pelvis"],35,8,side="left",size=1.26,
      include=lambda k,p:p["region"] in ("Entry","Pelvis"))
plate("reactor",["Reactor","Chest"],63,24,include=lambda k,p:k in ("C-C01","C-R03","43-R02","46-R10"),
      offset=reactor,size=1.72)
plate("shirt-light",["Reactor","Power"],-57,21,include=lambda k,p:k in pod_parts or
      k in ("C-Q01","C-Q02","C-Q05","C-Q09"),offset=shirt_stack,size=1.5)
plate("palm-light",["Hands"],14,7,side="left",size=1.2,
      include=lambda k,p:k in ("C-D10-L","C-D11-L","C-D12-L","C-D13-L"))
plate("helmet-lift",["Helmet"],-55,7,pose="lift",size=1.22)
plate("apron-release",["Pelvis","Abdomen"],25,17,offset=lambda k,p:
      (0,-115,0) if p["movement"]=="access" or k.startswith(("C-P16","C-P17")) else (0,0,0),size=1.72,
      include=lambda k,p:k.startswith(("C-P0","C-P1")) or p["region"]=="Abdomen")
plate("limb",["Shoulders","Upper arms","Elbows","Forearms"],55,9,side="left",size=1.7,roll=83)
plate("palm-stack",["Hands"],61,12,side="left",size=1.8,
      include=lambda k,p:k in ("C-D10-L","C-D11-L","C-D12-L","C-D13-L"),offset=palm_stack)
plate("lacing",["Boots"],47,6,side="left",size=1.1,
      include=lambda k,p:p["mount"] in ("lace","shoe"))
plate("leg",["Thighs","Knees","Shins","Boots"],43,8,side="left",size=1.84,roll=84)
for mark in ("43","46"):
    plate("finish-"+mark,["Helmet","Chest","Reactor","Abdomen","Pelvis","Shoulders","Upper arms",
                          "Elbows","Forearms","Hands","Thighs","Knees","Shins","Boots"],28,5,
          mark=mark,size=1.0)
print("Manual illustrations completed", flush=True)
