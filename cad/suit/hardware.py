"""C1 hand assembly. Only the separate light bars, power and textiles are stock."""
import math
import numpy as np
import trimesh

from fitting import hand_frame, ROOT, SIDES, transform_matrix
from geometry import circle
from shirt_layout import SHIRT_LIGHT


def hand(name):
    return trimesh.load_mesh(ROOT/"cad"/"hand"/"parts"/(name+".stl"))


def rounded_box(x,y,z,r,center=(0,0,0)):
    # A soft-cornered box with local z as thickness direction.
    outline = np.vstack([circle(sx*(x/2-r),sy*(y/2-r),r,24)
                         for sx in (-1,1) for sy in (-1,1)])
    from shapely.geometry import MultiPoint
    return trimesh.creation.extrude_polygon(MultiPoint(outline).convex_hull, z,
                engine="earcut").apply_translation((center[0],center[1],center[2]-z/2))


def rotate(degrees,axis):
    return trimesh.transformations.rotation_matrix(math.radians(degrees),axis)


def layered(reg,code,label,finish,name,height=0,*,invert=False,mount=None):
    local=hand(name).apply_translation((0,0,height))
    mesh=reg.add(code,label,finish,local,mount=mount)
    # Preserve handedness for non-symmetric parts. Local XY is the designed build face.
    datum=np.linalg.inv(reg.matrix)
    if np.linalg.det(datum[:3,:3])<0:
        datum[0]*=-1
    if invert:datum=rotate(180,[1,0,0])@datum
    mesh.metadata["print_datum"]=datum


def palm_mount(f, sign, side):
    """Place the whole palm pod on a shallow taped fabric pocket."""
    arm=f.arm_info[side]
    wrist=arm["upper_mockup"]+arm["lower_mockup"]
    palm=min(f.mm["palm_length_"+side],f.mm["hand_length_"+side]-f.mm["middle_length_"+side])
    width=f.mm["palm_width_"+side]
    depth=max(34.,.50*f.mm["wrist_depth_"+side]+12.5)
    offset=(-.0105*width,-depth,-wrist-.600*palm)
    # Small pocket cant follows the palm heel. The tray, guard, lens and
    # stock lamp move as one block and the existing strap holes still thread.
    cant=rotate(8,[1,0,0])@rotate(7,[0,0,1])
    seat=transform_matrix((0,0,-11.))
    return hand_frame(f,sign)@transform_matrix(offset)@cant@rotate(90,[1,0,0])@seat


def build_hardware(reg):
    face=rotate(90,[1,0,0])
    f=reg.fit
    mount=transform_matrix((0,reg.reactor_y,f.reactor)) @ face
    reg.group("Reactor",matrix=mount,mount="reactor")
    layered(reg,"R03","Translucent chest lens · Ø56.8","Ice","disc",13.2,invert=True,mount="diffuser")
    for mark,key,name,part in [("43","R02","Round twist bezel","round"),("46","R10","Round port · trapezoidal twist bezel","trap")]:
        reg.group("Reactor",mark,matrix=mount,mount="reactor")
        layered(reg,key,name,"Pewter",part,15.15)
    # Independent shirt and glove lighting. The passive chest still comes away
    # as an unpowered unit with the sleeve and bib plugs connected.
    pod=mount @ transform_matrix((0,0,3.2-f.a["shirt_light_recess"]))
    reg.group("Reactor",matrix=pod,mount="bib")
    layered(reg,"R05","Two-lamp slide tray","Matte","bib")
    layered(reg,"R06","Keyed light guard","Matte","bib-guard",10)
    for key,y in [("R04",6.775),("R08",-6.775)]:
        reg.add(key,"Meteor Micro White · bib","Ice",rounded_box(23.8,8,6.4,.35,(0,y,6.0)),
                mount="lighting",printable=False)
    for sign,side in SIDES.items():
        placement=palm_mount(f,sign,side)
        reg.group("Hands",sign=sign,matrix=placement,mount="palm")
        layered(reg,"D10","Open palm sled","Garnet","palm")
        layered(reg,"D11","Keyed palm bezel","Pewter","palm-guard",10.2)
        layered(reg,"D12","Translucent palm lens · Ø26","Ice","palm-disc",10.3,mount="diffuser")
        reg.add("D13","Meteor Micro White · palm","Ice",rounded_box(8,23.8,6.4,.35,(0,0,6.0)),
                mount="lighting",printable=False)
        rear_mechanism(reg,sign)


def rear_mechanism(reg,sign):
    from controls import build_pulls,frame
    build_pulls(reg,sign)
    mount=frame(reg.fit,sign)
    for code,label,source,move,offset in [
        ("G01","Lower fork and twin smooth guides","gate-foot","",0),
        ("G02","Moving lower leaf and integral pull arm","wing-foot","wing",0),
        ("G03","Fixed alignment sleeve","gate-splice","",0),
        ("G13","Moving alignment sleeve","wing-splice","wing",0),
        ("G11","Upper fork","gate-top","",0),
        ("G12","Moving upper leaf","wing-top","wing",0),
        ("G31","Flag pin · lower","pin","",-86),
        ("G32","Flag pin · upper","pin","",86)]:
        is_pin=source=="pin"
        reg.group("Entry",sign=sign,matrix=mount,move=move,mount="gate-pin" if is_pin else "rail")
        mesh=reg.add(code,label,"Pewter" if is_pin else ("Gold" if move else "Steel"),
                     hand(source).apply_translation((0,0,offset)))
        if source.endswith("splice"):
            mesh.metadata["print_datum"]=np.eye(4)
        elif source!="gate-foot":
            mesh.metadata["print_datum"]=rotate(90,[1,0,0])
