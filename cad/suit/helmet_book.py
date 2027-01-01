"""Paper head-form trial for the removable two-part helmet."""
from types import SimpleNamespace

import numpy as np
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene

from assembly import VIEW, shape_id
from draft import render
from geometry import COLORS, MARKS
from helmet_entry import groups, REAR, PULLS
from paper import Book, BOLD, BOOK, INK, RED, COOL, RULE, SOFT, W


def picture(reg, mark, angle, frame, dummy, yaw=80., close=False):
    nape, cap, rest = groups(reg, mark, angle)
    xyz,tri,inks = [],[],[]
    offset=0

    def include(m,ink,delta):
        nonlocal offset
        xyz.append(np.asarray(m.vertices+delta,dtype="f"))
        tri.append(np.asarray(m.faces+offset,dtype="i"))
        inks.append(np.full(len(m.faces),list(COLORS).index(ink),dtype="i"))
        offset+=len(m.vertices)

    for collection,place in ((rest,[0.,0.,0.]),(nape,frame["nape"]),(cap,frame["cap"])):
        if place is None:
            continue
        shift=np.linalg.solve(VIEW[:3,:3],place)
        for k,m in collection.items():
            p=reg.parts[k]
            if (p.printable or p.id=="C-H29") and m.bounds[1,2] > reg.fit.eye-365.:
                include(m,p.finish,shift)
    include(dummy,"Matte",np.zeros(3))
    scene=EmbreeScene()
    faces=np.concatenate(tri)
    model=TriangleMesh(scene,vertices=np.concatenate(xyz),indices=faces)
    # Choose scales so both the fixed head and the lifted chin are visible.
    if close:
        window=([0.,reg.fit.head_y-45.,reg.fit.eye+45.],572.,452.) if angle else (
                [0.,reg.fit.head_y+36.,reg.fit.eye-8.],470.,370.)
    else:
        back=0. if frame["nape"] is None else -1000*frame["nape"][2]
        forward=1000*frame["cap"][2] if frame["cap"] else 0.
        up=1000*(frame["cap"] or frame["nape"])[1]
        height=466.+.98*up
        window=([0.,reg.fit.head_y-12.+.48*(back-forward),reg.fit.eye-39.+.52*up],
                height*4/3,height)
    return render((scene,model,None,faces,np.concatenate(inks)),window,
                  SimpleNamespace(size=772,pitch=3.5),yaw)


def positions(b,reg,report,head):
    b.start("01 / Two modules","Lift the front shell first",
        "Mark 46 on the head form. Each view uses the fitted parts at one step of the sweep. The matte shape is the fixture. Both eye packs are out. Leave the jaw attached.")
    labels=["Support the front cap","Grip H20 tab and lift",
            "Bring the jaw forward","Set the cap aside",
            "Draw the nape back and up","Clear the collar and ears"]
    for i,(label,frame) in enumerate(zip(labels,report["views"]["frames"])):
        x,y=17.+96.*(i%2),48.+69.*(i//2)
        b.image(picture(reg,"46",0.,frame,head),x,y,80.,60.)
        b.txt(x,y+65.2,f"{i+1:02}",9.8,BOLD,RED)
        b.txt(x+8.,y+65.2,label,9.5,BOLD,INK,maxw=75.)


def vector(b,x,y,dx,dz,color):
    scale=57./np.hypot(dx,dz)
    top=np.array([x+dx*scale,y-dz*scale])
    v=np.array([dx,-dz])/np.hypot(dx,dz)
    n=np.array([-v[1],v[0]])
    b.line(x,y,top[0],y,.27,RULE,True)
    b.line(top[0],y,*top,.27,RULE,True)
    b.line(x,y,*top,.76,color)
    b.circle(x,y,1.15,color,color)
    b.poly([top,top-4*v+n*1.45,top-4*v-n*1.45],color,.2,True,color)
    b.txt(x+dx*scale*.5,y+5.1,f"{abs(dx)} mm",9,BOLD,color,"center")
    b.txt(top[0]+np.sign(dx)*4.,(y+top[1])*.5+1.8,f"{dz} mm",9,BOLD,color,
          "left" if dx>0 else "right")


def evidence(b,result):
    b.start("02 / Sweep evidence","Guide each pull on the bench",
      "Side view, face to the left. Copy the direction on a cardboard fixture. The long arrows describe the whole clearance check. They do not prescribe how far the wearer must reach.")
    b.txt(13,56,"01   /   CAP    •    FORWARD AND UP",10,BOLD,COOL)
    b.txt(110,56,"02   /   NAPE    •    BACK AND UP",10,BOLD,RED)
    vector(b,91.,111.,*PULLS["cap"][0][1:],COOL)
    vector(b,116.,111.,*PULLS["nape"][0][1:],RED)
    b.txt(82,83,"50°",15,BOLD,COOL)
    b.txt(124,89,"25°",15,BOLD,RED)
    b.para(13,126,"Peel both tabs. Support the sides and bring the jaw forward while lifting. Keep both temples level. A vertical lift can catch.",87.,9.6,4.6)
    b.para(110,126,"With the cap off, draw H01 back and up on its soft pad. Keep both halves together and clear the edge of B40.",89.,9.6,4.6)
    cols=[13.,46.,82.,127.,173.]
    for x,label in zip(cols,["MARK","MODULE","VISOR","NOMINAL GAP","LOWEST GAP"]):
        b.txt(x,152,label,8.4,BOLD,SOFT)
    b.line(13,155,W-13,155,.36,INK)
    y=161.
    for mark in MARKS:
        for name in ("cap","nape"):
            for tilt in (0.,result["visorStop"]):
                cases=[t for t in result["tests"] if t["mark"]==mark and t["stage"]==name and t["visor"]==tilt]
                if len(cases)!=3 or not all(t["passed"] for t in cases):
                    raise ValueError("Incomplete helmet sweep")
                main=next(t for t in cases if t["probe"]==0)
                row=(mark,name.title(),f"{tilt:g}°",f"{main['minimum']:.2f} mm",
                     f"{min(t['minimum'] for t in cases):.2f} mm")
                for x,value in zip(cols,row):
                    b.txt(x,y,value,9.6,BOOK,INK)
                b.line(13,y+2.1,W-13,y+2.1,.15,RULE)
                y+=7.5
    b.note(223,"Recheck after padding and finishing",
      "Each row checks its nominal path and two nearby alternatives, including a small sideways offset. The gap is the closest point over each full translation. Other angles, fabric, hair, hands, paint, loading and retention still need separate checks.",32)


def assembly_page(b,reg,report,head):
    b.start("03 / Fitting order","Build a breakaway paper mock-up",
        "Keep the helmet separate from the collar. Use a head form for this trial. Lay out a temporary H20 fabric tab, rear pad, two nape side tabs, and paper patterns for H01, H02, and H03.")
    b.image(picture(reg,"43",0.,report["views"]["frames"][1],head,143.,True),13.,48.,83.,66.)
    b.image(picture(reg,"43",report["visorStop"],report["views"]["frames"][0],head,64.,True),111.,48.,83.,66.)
    b.txt(13,119,"Mark 43    /    H01 pair above the collar",9.6,BOLD,INK)
    b.txt(111,119,"Mark 43    /    Visor supported by hand",9.6,BOLD,INK)
    rows=[
        ("Fit the nape first",
         "Test both H01 halves on a soft skullcap with a broad rear pad. Fit it forward and down. Keep the center flexible. Leave the vent slots, ears and entire neck clear. No chin strap."),
        ("Keep the display inserts out",
         "Remove all six H16, H17 and H18 pieces. Check both openings. Support the front shell by its sides. Bring it back and down on the reverse of arrow 1. Stop if either edge catches."),
        ("Mock up H20 tab and nape peels",
         "H29 is a nonprinted envelope at the H20 lower lip. For the reach trial, grip the near edge, 14 mm from the pad center. Mock up the short fabric neck and pad on the bench; attachment and retention remain unverified. Keep nape peel ends by the cheeks and clear of hearing openings and the hinge."),
        ("Practice the power-off exit",
         "Support the shell and peel both ends. Use page 1. Repeat with a helper on either side. Reject snagging, pressure, a shifting liner or a missed tab. Never lever against the jaw or neck.")]
    for i,(label,detail) in enumerate(rows):
        y=130.+24.*i
        b.txt(13,y,str(i+1).zfill(2),10.5,BOLD,RED)
        b.txt(23,y,label,10.5,BOLD,INK)
        end=b.para(23,y+5.,detail,W-37,9.4,4.2)
        if end>y+22.:raise ValueError("Helmet notes overrun")
    b.note(226,"No wear approval",
       "The pad and release tabs are a proposed interface. Prove retention, sight, ventilation, hearing, reach, and immediate assisted removal on the fixture. Keep the helmet off until an adult has verified the physical checks.",30.)


def build(reg,report,out):
    if not report["passed"] or report["shapeId"]!=shape_id(reg):
        raise ValueError("Hold helmet guide for a complete matched pair of tests")
    b=Book(out,"C1    /    Helmet removal","C1  /  Helmet removal")
    form=reg.fit.mesh() if report["synthetic"] else reg.fit.body()
    rows=form.triangles[:,:,2].max(axis=1)>reg.fit.eye-364.
    head=form.submesh([np.flatnonzero(rows)],append=True,repair=False)
    positions(b,reg,report,head)
    evidence(b,report)
    assembly_page(b,reg,report,head)
    b.save()
