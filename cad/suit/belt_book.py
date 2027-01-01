"""Private C1 belt map, removal positions, fold gauges and fitting record.

Use the same recorded transforms as the web viewer. The figures show rigid
unloaded positions. No prediction of fit, forces or comfort is made.
"""
from pathlib import Path
import argparse
import json
import math

import numpy as np
import shapely

from assembly import VIEW, assembly
from belt_access import section, stills
from fitting import PRIVATE, OUT
from geometry import BOTH, MARKS
from paper import Book, INK, SOFT, RED, COOL, GOLD, WHITE, RULE, MIST, PINK, BOLD, BOOK, TITLE, W


GROUPS = {
    "apron": (RED, "#F5C6B8"),
    "bridge": (COOL, "#C3E2E8"),
    "flap": (GOLD, "#EFD8A9"),
    "back": (INK, "#D6D7D3"),
}


def arrow(b, start, end, colour=RED):
    delta = np.subtract(end,start)
    if np.linalg.norm(delta)<2:return
    axis=delta/np.linalg.norm(delta)
    normal=np.array([-axis[1],axis[0]])
    tip=np.asarray(end)
    b.line(*start,*end,.52,colour)
    b.poly([tip-3*axis+1.25*normal,tip,tip-3*axis-1.25*normal],colour,.47)


def outlines(mesh, plan):
    """Perimeter of the front-facing triangles projected onto a drawing plane."""
    axes=(0,1) if plan else (0,2)
    facing=mesh.face_normals[:,2]>.0001 if plan else mesh.face_normals[:,1]<-.0001
    xy=mesh.vertices[:,axes][mesh.faces[facing]]
    panels=shapely.polygons(xy)
    intact=panels[shapely.area(panels)>.00005]
    footprint=shapely.union_all(intact,grid_size=.015).simplify(.25,preserve_topology=True)
    return [np.asarray(piece.exterior.coords) for piece in shapely.get_parts(footprint)
            if piece.geom_type=="Polygon" and piece.area>.12]


class Map:
    def __init__(self,reg,trial):
        self.parts=[p for p in reg.parts.values() if p.region=="Pelvis" and p.mark in (BOTH,"46")]
        self.frames=trial["views"]["frames"]
        if trial["views"]!=stills(reg):
            raise ValueError("The belt locations have changed. Repeat belt_access.py")
        self.z=reg.fit.waist
        self.shapes={}
        self.axes=trial["axes"]
        self.inv=np.linalg.inv(VIEW)

    def draw(self,b,origin,ratio,index,plan=True,ghost=False):
        frame=self.frames[index]
        # World -Y is in front, drawn at the lower edge in plan views.
        def paper(pts):
            xy=pts if plan else pts-[0,self.z-170]
            return origin+xy*[ratio,-ratio]
        def order(p):
            v=p.mesh.bounds.mean(axis=0)
            return (p.id[2:5] in ("P16","P17"),v[2] if plan else -v[1])
        grips={}
        for p in sorted(self.parts,key=order):
            if p.id in frame["hidden"]:continue
            if ghost and p.id in self.frames[index+1]["hidden"]:continue
            key=(p.id,plan)
            if key not in self.shapes:self.shapes[key]=outlines(p.mesh,plan)
            color,fill=GROUPS[section(p)]
            if ghost:color,fill=RULE,None
            matrix=frame["position"].get(p.id)
            if matrix is not None:
                if not plan:raise ValueError("Elevation uses the assembled position")
                matrix=self.inv@np.array(matrix)@VIEW
            for path in self.shapes[key]:
                if matrix is not None:path=path@matrix[:2,:2].T+matrix[:2,3]
                b.poly(paper(path),color,.23,True,fill,dash=ghost)
            if p.id[2:5] in ("P16","P17"):
                grips[p.id]=paper(p.mesh.bounds[:,[0,2]].mean(axis=0))
        return grips


def first(b,diagram):
    b.start("Belt  /  01", "The two releases",
            "Mark 43 and Mark 46 share the same releases. Red marks the lift-off apron. Blue marks the front belt. Ochre shows the two side folds. Gray marks the rear. The diagram shows the Mark 46 trim.")
    grips=diagram.draw(b,np.array([W/2,86]),.275,0,plan=False)
    for ident,pt in grips.items():
        label=ident[2:5]
        sign=1 if pt[0]>W/2 else -1
        x=pt[0]+sign*(15 if label=="P16" else 13)
        y=pt[1]-(16 if label=="P16" else 11)
        b.line(*pt,x,y,.3,INK)
        b.circle(*pt,1.15,INK,WHITE,.38)
        b.txt(x,y-2,label,9.4,BOLD,INK,"center")
    b.txt(13,129,"WEARER RIGHT",8.5,BOLD,SOFT)
    b.txt(W/2,129,"FRONT ELEVATION   /   GUIDE ONLY",8.5,BOLD,SOFT,"center")
    b.txt(W-13,129,"WEARER LEFT",8.5,BOLD,SOFT,"right")
    b.line(13,133,W-13,133)
    areas=[(139,"P16    Standing access",RED,
            "Fit P01, P09 and their trims on a removable fabric bib. Fold the two 12 mm P19 ends through P16 and park them flat on the bib. Place the matching peel pads on the belt bridge. Leave the base-layer fly clear. Take off gloves if needed. Support the bib and peel both grips to take it straight off."),
           (179,"P17    Full belt removal",COOL,
            "Use two separate 50 mm P1 soft sections. Mount the bridge and front hip scales on one. Mount the seat, flanks and P17 releases on the other. Thread each 25 mm P20 end through P17. Mate each peel to the front section. Keep 150 mm of adjustment per side in soft keepers. Fold only on cloth beside P08.")]
    for y,title,color,text in areas:
        b.txt(13,y+4,title,14,TITLE,color)
        b.para(13,y+11,text,W-26,10.4,4.85)
    b.note(222,"Keep each release independent",
        "Keep the P1 belt clear of the abdominal band, thigh supports, carrier and all wires. No cord, tie or rigid bridge may cross a peel or a fold. Use Reach.pdf to check both hands. If the loose parts cannot be controlled, stop and get help.",32)


def positions(b,diagram,report):
    b.start("Belt  /  02","Standing removal sequence",
        "Use the six Belt removal positions on the local dashboard. Switch off the lights and clear the hands. Practice with paper first, with a second person supporting the loose sections. All plan views share the same scale.")
    front=report['forwardMm']
    rear=report['rearMm']
    angle=report['flapDegrees']
    drop=report['lowerMm']
    phases=[
        ("Start", "Keep both feet planted. Support the front. Find both P16 pulls by feel."),
        ("Apron", f"Peel both P16 ends. Move the apron {front} mm forward. Stop here for standing fly access."),
        ("Front",f"Hold the rear. Peel both P17 ends and carry the front section {front} mm forward."),
        ("Open",f"Set the front aside. Bend each fabric return out {angle}° beside P08. Keep the plates rigid."),
        ("Lower",f"Hold both folds open. Drop the whole rear {drop} mm vertically. The plan view stays the same."),
        ("Off", f"Move the rear section back {rear} mm. Set it down or hand it off. Never sit on a hard belt panel.")]
    for i,(name,copy) in enumerate(phases):
        x=13+(i%2)*97
        y=48+i//2*68
        b.rect(x,y,92,46,MIST)
        origin=np.array([x+46,y+23])
        if i in (1,2):origin[1]-=7
        if i==5:origin[1]+=10
        scale=.061
        if i in (1,2,3,5):diagram.draw(b,origin,scale,i-1,ghost=True)
        diagram.draw(b,origin,scale,i)
        if i in (1,2):arrow(b,[x+67,y+25],[x+67,y+39],COOL if i==2 else RED)
        if i==3:
            for sign in (-1,1):
                arrow(b,origin+[sign*15,9],origin+[sign*27,5],GOLD)
        if i==4:
            b.txt(x+46,y+40,f"{drop} mm down",8.4,BOLD,COOL,"center")
        if i==5:arrow(b,[x+72,y+33],[x+72,y+11],INK)
        b.txt(x+3,y+6,str(i+1).zfill(2),9,BOLD,RED)
        b.txt(x+89,y+6,name,10.5,BOLD,INK,"right")
        end=b.para(x,y+51,copy,91,9.15,4.1)
        if end>y+68:raise ValueError("Reduce copy at "+name)
    b.txt(W/2,255,"TOP VIEW   /   FRONT TOWARD THE BOTTOM   /   DASHES SHOW THE PREVIOUS POSITION",8.3,BOLD,SOFT,"center")


def gauges(b,report):
    angle=report["flapDegrees"]
    drop=report["lowerMm"]
    b.start("Belt  /  03","Check the fold on paper",
        "Print at 100% and verify the 100 mm scale. Work on a table. These are angle and travel references for a loose mock-up. Never use a ruler against the wearer.",scale=True)
    for i,(side,sign) in enumerate([("LEFT",1),("RIGHT",-1)]):
        x=W/2+sign*45
        pole=np.array([x-sign*18,63])
        b.txt(x,54,"WEARER "+side,9,BOLD,SOFT,"center")
        t=np.linspace(0,math.radians(angle),42)
        lines=np.c_[sign*np.sin(t),np.cos(t)]
        b.line(*pole,*(pole+lines[0]*83),.5,INK)
        b.line(*pole,*(pole+lines[-1]*83),.65,RED)
        b.poly(pole+70*lines,RED,.35)
        b.circle(*pole,1.9,INK,WHITE,.34)
        b.cross(*pole,RED,3)
        b.txt(x,62,"P08",9.2,BOLD,INK,"center")
        b.txt(x,128,f"{angle}°",15,TITLE,RED,"center")
        b.txt(pole[0],152,"Rest",9,BOLD,INK,"center")
        b.txt((pole+83*lines[-1])[0],146,"Open",9,BOLD,RED,"center")
    b.para(13,166,"Center the forward end of the P08 outline on the cross. Follow a line on the paper flap from the black ray to the red one. The soft fold needs slack. A taut band will pull the other side inward.",W-26,10.1,4.8)
    b.line(13,184,W-13,184)
    y=194
    b.line(17,y,57,y,.5,INK)
    b.line(17,y+drop,57,y+drop,.55,COOL)
    arrow(b,[37,y+1],[37,y+drop-1],COOL)
    b.txt(66,y+2,"Vertical drop   /   "+str(drop)+" mm",11,BOLD,COOL)
    b.para(66,y+9,"Start level. Slide the paper edge down to the blue line before pulling the back straight away.",W-79,9.7,4.55)
    b.line(27,229,177,229,.45,INK)
    for i in range(16):
        x=27+10*i
        b.line(x,229,x,229-(4 if i%5==0 else 2),.32)
        if i%5==0:b.txt(x,235,str(10*i),8.5,BOLD,INK,"center")
    b.txt(W/2,245,"Leave at least 150 mm per side for adjustment. Secure both loose ends separately.",10,BOLD,RED,"center",maxw=W-26)


def hip_fit(b,reg,report):
    hip=report["thigh"]
    b.start("Belt  /  04","Where the belt needs space",
            "Leave the belt adjustable. Trace the step on a bench first. These are simulated gaps with no load. Choose a comfortable step with an adult helper. Never try to reproduce a test angle.")
    b.txt(13,52,"Flexible coverage",12,BOLD,RED)
    for i,(rear,title) in enumerate([(False,"Front   /   YF01–06"),(True,"Rear   /   YR01–05")]):
        origin=np.array([60.+i*96.,68.])
        for p in reg.parts.values():
            if not p.id.startswith("C-YR" if rear else "C-YF"):continue
            finish=("#A82C23","#F7BDAE") if p.finish=="Crimson" else ("#73241D","#DD9088")
            for path in outlines(p.mesh,False):
                view=path-[0,reg.fit.joint]
                b.poly(origin+view*[(-1. if rear else 1.)*.224,-.224],finish[0],.28,True,finish[1])
        b.txt(origin[0],124,title,10.2,BOLD,INK,"center")
    b.para(13,133,"Match the red folds on a single stretch layer. The fly and seat must open without pulling either leg. Keep the thigh support separate from P11. Leave the fabric free to gather below the hard lip and keep rigid paint off the cloth.",W-26,9.7,4.55)
    b.line(13,149,W-13,149)
    b.txt(13,158,"Closest approach in the step study",11.6,BOLD,RED)
    b.txt(W-13,158,"0–"+str(hip["throughDegrees"])+"°   /   mm",9.2,BOLD,SOFT,"right")
    for x,txt in [(13,"Model"),(76,"43 left"),(110,"43 right"),(144,"46 left"),(178,"46 right")]:
        b.txt(x,166,txt,9.2,BOLD,SOFT)
    for i,(key,caption) in enumerate([("standingLoop","Standing loop"),("largerLoop","Larger loop"),("tailoring","Pleats against belt")]):
        y=174+9*i
        b.txt(13,y,caption,10.1,BOLD)
        for j,tag in enumerate(["43-left","43-right","46-left","46-right"]):
            closest=hip["trials"][tag][key]["minimum"]
            b.txt(76+34*j,y,f'{closest["gap"]:.1f}',10.5,BOLD,COOL)
    b.para(13,202,"Both loop profiles use tape measurements without padding or growth. The larger profile uses the greater of the standing and seated thigh loops. The pleats follow one leg in this test. Material can bunch under a rigid lip.",W-26,9.5,4.45,SOFT)
    b.check(13,222,"P09, P11 and P18 stay clear of the thighs during a short supported step.",188)
    b.check(13,231,"The fabric recovers without rolling the belt or trapping a fold.",188)
    b.para(13,241,"Remove the full belt before sitting. If the belt rides up, traps a fold or catches a thigh, stand still and stop the test. Change the paper edges first.",W-26,10.,4.65,RED,BOLD)


def signoff(b,report):
    b.start("Belt  /  05","Fit and release record",
            "Use one copy per wearer and setup. Keep completed sheets private. Repeat after a change in size, clothing, finish or load. Clear the paper and empty-carrier trials before adding printed parts.")
    b.txt(13,53,"Mark     43   /   46",10.4,BOLD)
    b.txt(85,53,"Date",10.4,BOLD)
    b.line(95,53,130,53)
    b.txt(140,53,"Adult helper",10.4,BOLD)
    b.line(165,53,W-13,53)
    for i,(text,unit) in enumerate([
        ("Standing loop over the base layer at the marked waist","mm"),
        ("Seated waist in the same layer, all belt parts removed","mm"),
        ("Final soft section lengths measured separately after fitting","mm"),
        ("Adjustment still available on the wearer’s left and right","mm")]):
        y=64+9*i
        b.txt(13,y,text,10)
        b.line(135,y,193,y)
        b.txt(196,y,unit,9,BOLD,SOFT)
    b.line(13,98,W-13,98)
    for i,text in enumerate([
        "The shirt, fly and both thigh supports stay in place after all belt parts come off.",
        "I can find both P16 pulls by touch and reseat the apron without trapping fabric.",
        "I can hold the belt with the other hand while releasing each P17 end.",
        "I can clear the rear panel and put it down without twisting or losing balance.",
        "The unloaded paper version clears both thighs, the chair and the seat edge.",
        "I can remove the entire suit promptly if a release jams, with adult help available.",
        "I repeated removal standing with lights off, first bare-handed and then gloved."
    ]):
        b.check(13,108+8*i,text,189)
    b.txt(13,170,"Where it caught, where it shifted and what to change",10.6,BOLD)
    b.line(13,181,W-13,181)
    b.line(13,191,W-13,191)
    b.txt(13,201,"Digital study",12,BOLD,RED)
    seat=report["seated"]
    b.txt(13,208,"Configuration",9.5,BOLD,SOFT)
    for i,mark in enumerate(MARKS):b.txt(102+i*49,208,"Mark "+mark,9.5,BOLD,SOFT)
    for i,(key,label) in enumerate([("complete","Belt and apron"),("apronOff","Apron off"),("beltOff","Whole belt off")]):
        y=215+i*6
        b.txt(13,y,label,9.9)
        for j,mark in enumerate(MARKS):
            hit=seat["states"][key][mark]["first"]
            t=f"First contact {hit['angle']}°" if hit else "No modeled contact"
            b.txt(102+j*49,y,t,9.3,BOLD,RED if hit else COOL)
    count=sum(len(phase["samples"]) for phase in report["removal"].values())
    b.para(13,235,
        f"{count} standing removal positions and {len(seat['samples'])} coupled leg positions. Angles come from the model. They do not set a safe bend limit. Seat, balance, tissue motion, grip, stretch and the ability to handle loose panels still require a supported physical trial. Stop on pressure, pain or resistance.",W-26,9.6,4.6,SOFT)


def build(reg,report,file):
    if report["coarse"] or not report["passed"] or not report["bodyTested"]:
        raise ValueError("A full standing and belt-off sweep is required for this sheet")
    book=Book(file,"Belt fitting and removal","C1    /    Belt and fly")
    diagram=Map(reg,report)
    first(book,diagram)
    positions(book,diagram,report)
    gauges(book,report)
    hip_fit(book,reg,report)
    signoff(book,report)
    book.save()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=OUT)
    args=parser.parse_args()
    if not args.out.resolve().is_relative_to(PRIVATE.resolve()):
        parser.error("Use a private output directory")
    build(assembly(),json.loads((args.out/"belt.json").read_text("utf8")),args.out/"Belt.pdf")
