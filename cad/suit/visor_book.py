"""Private hand-to-visor and moving shoulder fit sheet. Geometry comes from Cap-reach."""

from types import SimpleNamespace

import numpy as np
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

from assembly import VIEW
from draft import render
from geometry import COLORS, BOTH, MARKS
from paper import Book, BOLD, BOOK, INK, RED, GOLD, COOL, RULE, WHITE, SOFT, MIST, W
from reach import VISOR_LIFT, VISOR_PICKUP, VISOR_PEEL, VISOR_STATION
from stitches import Geometry


def pose_picture(reg, mark, row, frame, sign, close=False):
    xyz, tri, inks, n = [], [], [], 0
    inv=np.linalg.inv(VIEW)
    placed={k:inv@np.array(m)@VIEW for k,m in frame["links"].items()}
    for p in reg.parts.values():
        if not p.printable or p.mount=="display" or p.mark not in (mark,BOTH):
            continue
        key=row["links"].get(p.id)
        pts=p.mesh.vertices
        if key:
            transform=placed[key]
            pts=pts@transform[:3,:3].T+transform[:3,3]
        if pts[:,2].max()<reg.fit.eye-(475 if close else 1040):
            continue
        xyz.append(pts.astype("f"))
        tri.append((p.mesh.faces+n).astype("i"))
        inks.append(np.full(len(p.mesh.faces),list(COLORS).index(p.finish),dtype="i"))
        n+=len(pts)
    s=EmbreeScene()
    ids=np.concatenate(tri)
    tree=TriangleMesh(s,vertices=np.concatenate(xyz),indices=ids)
    scene=(s,tree,None,ids,np.concatenate(inks))
    if close:
        window=([sign*72,-100,reg.fit.eye-135],640,480)
    else:
        window=([sign*100,-90,reg.fit.eye-296],1200,900)
    return render(scene,window,SimpleNamespace(size=704,pitch=5),sign*(32 if close else 23))


def movement_page(b,reg,trials):
    b.start("01 / Motion", "Find the grip without raising the shoulder",
            "Mark 46, left arm. These drawings follow the actual printed parts at six points in the trial. The fabric and display inserts are hidden. Try one side at a time.")
    row=trials["trials"]["46-left"]
    names=[(0,"Settle the cap on its saddle"),(2,"Let the elbow move out"),(3,"Bend without shrugging"),
           (4,"Approach with the thumb open"),(5,"Pinch the tab against the index"),
           (6,f"Start the first {VISOR_LIFT}° of lift")]
    for i,(index,text) in enumerate(names):
        x=13+96*(i%2)
        y=48+69*(i//2)
        frame=row["views"][index]
        pic=pose_picture(reg,"46",row,frame,1,index>=5)
        # Equal aspect, centered. Inset framing on the last two images.
        b.image(pic,x+5.5,y,80,60)
        b.txt(x+5.5,y+65,f"{i+1:02}",9,BOLD,RED)
        b.txt(x+14,y+65,text,9.3,BOLD,INK,maxw=72)


def tab_page(b,reg,trials):
    b.start("02 / Faceplate", "Two short peels on the moving rim",
            "Fit the tabs to the removable faceplate carrier. Keep them independent from the stationary chin, both eyes, the neck opening and every escape line.",scale=True)
    for col,(mark,hand,sign) in enumerate([("43","right",-1),("46","left",1)]):
        row=trials["trials"][f"{mark}-{hand}"]
        x=13+96*col
        image=pose_picture(reg,mark,row,row["views"][5],sign,True)
        b.image(image,x,48,92,69)
        b.txt(x,123,f"MARK {mark}   /   {hand.upper()} HAND",9,BOLD,SOFT)
    b.txt(13,135,"01   /   Paper layout at actual size",11,BOLD,INK)
    b.rect(13,140,94,50,MIST)
    b.line(16,155,104,155,.38,INK)
    b.line(60,143,60,187,.24,SOFT,True)
    b.txt(60,149,"H10   /   LOWER EDGE",8,BOLD,INK,"center")
    for sign in (1,-1):
        x=60+sign*VISOR_STATION
        b.rect(x-6,155,12,VISOR_PEEL,WHITE,RED)
        b.line(x,155,x,155+VISOR_PEEL,.25,RED,True)
        b.txt(x,185,f"{VISOR_STATION:g} mm",8.1,BOLD,RED,"center")
    b.para(114,147,f"Fold a smooth fabric end over the lower edge. Place its middle {VISOR_STATION:g} mm to either side of the centerline. Start with a flat 12 mm wide end. Leave {VISOR_PEEL:g} mm free beyond the rim. Round both corners.",86,9.7,4.55)
    b.para(114,174,"The pattern shows the exposed tab only. Include the return needed to catch the soft carrier by hand. Do not make finger loops.",86,9.5,4.4,SOFT)
    b.txt(13,202,"02   /   Check the real hand",11,BOLD,INK)
    b.para(13,209,f"Approach along the tab for {VISOR_PICKUP:g} mm. Keep the soft thumb pad free to touch the side of the index. Let go if the cuff pushes on the forearm or the wrist needs to twist. Repeat on the other side. Neither hand should need to steer the shoulder cap.",W-26,9.9,4.55)
    b.note(226,"Bench display eyes come out first",
           "Set both three-piece H16, H17 and H18 display stacks aside. A helper should be able to remove the whole faceplate immediately. Check the full lift by hand on a head form. Remove the faceplate before walking.",28)


def site_drawing(b,geo,end,x,y,tone):
    k=end["part"]
    _,_,uv,loops=geo.loops(k)
    frame=uv[loops[-1][1]]
    # Preserve UV orientation and both through holes in every pair.
    lo,hi=frame.min(axis=0),frame.max(axis=0)
    scale=min(79/max(hi[0]-lo[0],1),30/max(hi[1]-lo[1],1))
    def onto(pts):
        return (np.asarray(pts)-(lo+hi)*.5)*[scale,-scale]+[x+45,y+25]
    b.rect(x,y,90,49,MIST)
    b.txt(x+4,y+5.6,k,8.9,BOLD,INK)
    b.txt(x+86,y+5.6,"SITE "+str(end["site"])+"   /   "+end["face"].upper(),8.2,BOLD,tone,"right")
    for _,ids in loops:
        b.poly(onto(uv[ids]),SOFT,.19,close=True)
    pair=geo.reg.details[k]["ports"][end["site"]-1]
    first,second=[onto(eye.center_uv) for eye in geo.eyes(k,pair)]
    b.line(*first,*second,.57,tone)
    b.circle(*second,1.05,tone,WHITE,.37)
    b.circle(*first,1.27,tone,tone,.25)
    b.circle(*first,2.1,tone,None,.28)
    b.txt(x+45,y+46,"●  guide eye      ○  mate",8.1,BOLD,tone,"center")


def location_page(b,geo,evidence,mark):
    b.start(("03" if mark=="43" else "04")+" / Guide positions",f"Mark {mark}   /   Attach the floating cap",
            "Match the labels to Stitches. Each outline shows the flat pattern from the same chart, with the selected pair in color. The filled eye marks the guide. The two eyes still share the original lace.")
    for i,side in enumerate(("left","right")):
        b.txt(13+96*i,49,side.upper()+" ARM",10.5,BOLD,INK)
        rows=evidence["paths"][mark+"-"+side]["routes"]
        for j,(name,tone) in enumerate([("Front",COOL),("Rear",RED)]):
            route=rows[name]
            x=13+96*i
            y=53+103*j
            for n,end in enumerate(route["ends"]):
                site_drawing(b,geo,end,x,y+50*n,tone)
            b.txt(x+88,y+46,name.upper(),7.7,BOLD,tone,"right")


def ranges(b,evidence,trials):
    b.start("05 / Free span", "Allow the cap to travel",
            "Free span runs between the guide exits. The front and rear belong to the same arm. Add the end turns, closure and textile take-up only after checking a loose string on the mock-up.")
    b.txt(13,52,"01   /   Between exit centers",11,BOLD,INK)
    b.txt(W-13,52,"DIMENSIONS IN MM",8,BOLD,SOFT,"right")
    headers=["Mark / side","Guide","Short","Long","Change","Hard gap","Body gap"]
    for j,(x,t) in enumerate(zip([13,53,96,120,146,174,201],headers)):
        b.txt(x,60,t,9.1,BOLD,SOFT,"left" if j<2 else "right")
    for i,(key,t) in enumerate(evidence["paths"].items()):
        for j,(name,v) in enumerate(t["routes"].items()):
            y=68+(i*2+j)*7.9
            if not j:
                b.line(13,y-5,W-13,y-5,.22,RULE)
            b.txt(13,y,key.replace("-","   /   ").upper(),9.2,BOLD,INK)
            b.txt(53,y,name,9.2,BOLD,COOL if name=="Front" else RED)
            for x,k in zip([96,120,146,174,201],["minimum","maximum","excursion","minimumHard","minimumBody"]):
                b.txt(x,y,f'{v[k]:.2f}',9.3,BOOK,INK,"right")
    b.para(13,133,"Gaps run from the line center to the nearest sampled rigid part or body estimate. Subtract half the finished link thickness. Folded fabric, attachment turns and loose ends still need a physical check.",W-26,9.1,4.3,SOFT)
    b.txt(13,150,"02   /   Cap return",11,BOLD,INK)
    b.txt(W-13,150,"MARK 46   /   LEFT SIDE",8,BOLD,SOFT,"right")
    for j,(name,route) in enumerate(evidence["paths"]["46-left"]["routes"].items()):
        left=34
        base=186+j*32
        b.txt(13,base-12,name,9.6,BOLD,COOL if not j else RED)
        length=np.array([v["length"] for v in route["samples"]])
        ys=base-2-(length-length.min())*21/max(1,np.ptp(length))
        b.rect(left,base-25,143,25,MIST)
        b.poly(np.c_[np.linspace(left,left+143,len(length)),ys],COOL if not j else RED,.58)
        b.txt(181,base-20,f"{length.max():.1f} mm",8.5,BOOK,SOFT)
        b.txt(181,base-1,f"{length.min():.1f} mm",8.5,BOOK,SOFT)
    b.txt(34,224,"Rest",8.6,BOLD,SOFT)
    b.txt(105.5,224,"Arm raising",8.6,BOLD,SOFT,"center")
    b.txt(177,224,"Grip and lift",8.6,BOLD,SOFT,"right")
    check=list(trials["trials"].values())
    low=min(check,key=lambda t:t["closest"]["gap"])["closest"]
    b.note(231,"The smallest margin is between two printed parts",
           f'Across {len(check)} sequences of {check[0]["samples"]} positions the closest printed pair was {low["a"]} and {low["b"]} at {low["gap"]:.2f} mm. Check it after priming and again in finish. A pass here does not prove the shoulder is comfortable.',26)


def assembly_page(b,evidence):
    b.start("06 / Assembly", "Keep the support on the sleeve",
        "Perform this first with the cap supported on a padded form. Leave all electronics disconnected. A capable adult needs to hold the assembly and be able to remove it immediately during fit trials.")
    routes=[p["routes"] for p in evidence["paths"].values()]
    front=int(np.ceil(max(r["Front"]["maximum"] for r in routes)/5))*5+10
    rear=int(np.ceil(max(r["Rear"]["maximum"] for r in routes)/5))*5+10
    notes=[
        ("Support the weight",
         "Keep S40 on its own wide padded shirt saddle. Float the S01–S05 cap and its matching trim on a separate flexible backing over it. The overlap needs to slip on a burgundy stretch sleeve. Support the cap throughout the first setup."),
        ("Catch the existing lace",
         "Lay a finished soft loop under the original two-eye lace at each marked guide. Do not pack a doubled cord through an occupied hole. Bring the guide center 4.5 mm clear of the face shown on the map. Pad the turns. Check that all four guides lie flat."),
        ("Measure on string",
         f"Route on the same side from the arm exterior to the cap interior. Mark the shortest and longest free spans. For the first supported trial allow at least {front} mm of adjustable front reach and {rear} mm at the rear. These are starting reaches. Measure each finished end separately."),
        ("Thread the two replaceable links",
         "Try a 2 mm soft elastic with a loose reserve in each flat sleeve. Keep the moving bundle within 4 mm overall. Use peelable ends on the outside upper arm, hooks facing away from the skin. No line connects to the neck, torso, other arm or escape cords."),
        ("Check each motion slowly",
         "Watch the cap at rest, quarter, half and three-quarter raise and pickup. It should follow, clear the collar, then return by itself. The reserve must stay loose. Try both hands again with the finished glove. Never stretch to reach a test pose or use the visor to lift the cap."),
        ("Practise removal",
         "Support the cap. Use the opposite hand to peel the two outboard ends. Slide the links out and lift the cap clear. The main torso must come away without touching either link. Repeat unpowered with an adult ready to intervene before attempting solo operation.")]
    for i,(title,info) in enumerate(notes):
        y=51+29*i
        b.txt(13,y,f"{i+1:02}",10,BOLD,RED)
        b.txt(25,y,title,11,BOLD,INK)
        end=b.para(25,y+5.8,info,W-38,9.5,4.45)
        if end>y+26:
            raise ValueError("Text overflow in visor assembly")
    b.note(225,"Hold the build if anything catches",
         "Stop on pain, pressure, restricted breathing or vision, a tab that is hard to find, a shifting saddle, cord rub, a trapped edge or a tight reserve. Comfort, forces, release and actual fabric travel remain unverified. Recheck the entire escape sequence after any change.",32)


def build(reg,trials,evidence,out):
    if not (trials["passed"] and evidence["passed"]):
        raise ValueError("Unresolved motion or link checks. Withholding the hand-fit guide.")
    b=Book(out,"Floating shoulder and faceplate • C1","C1  /  Hand to visor")
    movement_page(b,reg,trials)
    tab_page(b,reg,trials)
    geo=Geometry(reg)
    for mark in MARKS:
        location_page(b,geo,evidence,mark)
    ranges(b,evidence,trials)
    assembly_page(b,evidence)
    b.save()
