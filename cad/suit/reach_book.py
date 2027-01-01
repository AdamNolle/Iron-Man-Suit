"""Print the local control locations, reach checks and independent release trials."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

from assembly import assembly
from fitting import OUT,save_json
from paper import Book, W, BOLD, BOOK, INK, RED, SOFT, RULE, COOL, GOLD, MIST, WHITE, PINK
from reach import VISOR_PEEL, VISOR_PICKUP, VISOR_LIFT

def image_hull(book,part,xy,fill=MIST,col=RULE):
    points=xy(part.mesh.vertices)
    book.poly(points[ConvexHull(points).vertices],col,.22,True,fill)

def layout(book,reg,checks):
    book.start("01  /  Release map","Find the controls by touch",
        "Front elevation at 1:4. Transfer the centers onto a scrap carrier with temporary thread. Use a helper to support the weight. The drawing shows nominal parked controls. Check release forces separately.")
    xy=lambda a: np.c_[108+a[:,0]/4,49+(reg.fit.waist+218-a[:,2])/4]
    book.txt(13,51,"WEARER RIGHT",8.7,BOLD,SOFT)
    book.txt(W-13,51,"WEARER LEFT",8.7,BOLD,SOFT,"right")
    items=reg.parts
    for key in ("C-A03","C-A02","C-A01","C-P01","C-P02","C-P03","C-G46-L","C-G46-R","C-G47-L","C-G47-R"):
        if key in items:image_hull(book,items[key],xy)
    for lr in ("L","R"):
        for base in ("P04","P05","P11"):
            image_hull(book,items[f"C-{base}-{lr}"],xy)
    book.line(108,56,108,177,.23,SOFT,True)
    book.line(20,103.5,196,103.5,.15,SOFT,True)
    sequence=[("G53","R",RED,"Upper"),("G54","P",RED,"Peel"),("G51","O",GOLD,"Open"),
              ("G52","C",INK,"Close"),("P16","F",COOL,"Fly"),("P17","B",COOL,"Belt"),
              ("G49","T",INK,"Carry")]
    for j,(code,letter,color,label) in enumerate(sequence):
        ids=["C-"+code+"-"+s for s in ("L","R")]
        for key in ids:
            part=items[key]
            image_hull(book,part,xy,MIST,color)
            x,y=xy(part.mesh.bounds).mean(axis=0)
            book.circle(x,y,3.1,color,color)
            book.txt(x,y+1.05,letter,8.5,BOLD,WHITE,"center")
        x=17+j%4*47
        y=187+j//4*10
        book.circle(x,y-1,3,color,color)
        book.txt(x,y,letter,8.7,BOLD,WHITE,"center")
        book.txt(x+5,y,label+" · "+code,9.1,BOLD,INK)
    book.txt(13,208,"DASHED LINES   /   CENTER AND WAIST DATUM",8.1,BOLD,SOFT)
    book.line(150,207,175,207,.55)
    for x in (150,175):book.line(x,205.5,x,208.5,.3,INK)
    book.txt(178,208,"100 mm",8.3,BOLD)
    book.note(217,"Emergency route · independent of power and rear pulls",
        "Support the torso. Peel both lower P tabs and both upper R tabs. Move the front forward. Raise arms forward, let each side escape outward. Test on a dummy with a jammed door first. Never rely on a cord or voice command to escape.",37)


def templates(book):
    book.start("02  /  Paper   /   1:1","Match the four front grips",
        "Print at actual size. Match the scale line below and place the raw prints over the outlines. Thread only finished soft webbing. Check the raised lip with gloves.",scale=True)
    from hardware import hand
    for i,(name,key,label,web) in enumerate((("peel-50-chest","G53","Upper peel",50),("peel-25-chest","G54","Lower peel",25),
                                              ("peel-12","P16","Apron",12),("peel-25","P17","Belt",25))):
        x=60+94*(i%2)
        y=79+60*(i//2)
        grip=hand(name)
        w=int(round(grip.extents[0]))
        def rings(level):
            cut=grip.section(plane_origin=[0,0,level],plane_normal=[0,0,1])
            points=[np.c_[x+a[:,0],y-a[:,1]] for a in cut.discrete]
            return sorted(points,key=lambda path:-abs(np.sum(np.diff(path[:,1])*path[:-1,0])))
        # Actual STL sections through the base and the raised finger stop.
        # Preserve both real slot profiles and the shallow chevrons.
        for j,path in enumerate(rings(1.25)):
            book.poly(path,RULE,.15,True,WHITE if j else MIST)
        for path in rings(3.05):
            book.poly(path,SOFT,.12,True)
        for path in rings(3.44):
            book.poly(path,RED,.14,True,RED)
        book.txt(x,y-21,key+"  /  "+label,11,BOLD,INK,"center")
        book.txt(x,y+22,f"{w} × 32     •     {web} mm web",9.5,BOOK,SOFT,"center")
    book.txt(13,178,"WEAR THE TAIL FLAT",10,BOLD,RED)
    book.para(13,185,"Bring the end up through one slot and down the other. Leave a flat 25 mm grip beyond the raised lip on the shoulder, lower and belt releases. Keep the apron pull short and accessible at its bottom edge. Cover stiff edges with the soft backing.",W-26,10,4.7)
    book.note(211,"Feel the difference",
              "G53 has one broad raised rail. G54 has two short rails. Both red grips free the chest. The black P17 stays at the belt. Never wrap a cord or web end around a wrist, finger or neck. Replace frayed tabs.",34)


def audit(book,mark,data):
    book.start("03  /  Numerical study",f"Mark {mark} · reach trials",
        "Each cell shows the smallest sampled free gap in mm for a proposed elbow path. A dash means the hand cannot reach that target in this pose family. Test every release on a paper rig.")
    cols=(13,45,92,111,132,156,181)
    for pos,name in zip(cols,("ID","ACTION","HAND","BASE","INSET","SLEEVE","BEND")):
        book.txt(pos,53,name,8.6,BOLD,SOFT)
    for i in range(0,len(data),3):
        a,b,c=data[i:i+3]
        y=62+i//3*8.75
        if i//3==9:book.line(13,y-5,W-13,y-5,.35,INK)
        if not (i//3)%2:book.rect(13,y-4.8,W-26,7.8,MIST)
        name=a["id"]
        for x,v in zip(cols,[name,a["title"],a["hand"].title()]):
            book.txt(x+.6,y,v,9.1,BOOK,INK)
        for x,test in zip(cols[3:6],[a,b,c]):
            label=("—" if "span" in test["flags"] else "Test") if test["flags"] else f"{test['gap']:.1f}"
            book.txt(x+.6,y,label,9.2,BOLD,RED if test["flags"] else INK)
        book.txt(cols[-1]+.5,y,"—" if a["flags"] else f"{a['maxAngle']:.1f}°",9.1,BOOK)
    book.para(13,224,"Base uses the CAD shoulder. Inset uses a narrower provisional shoulder axis. Sleeve adds clearance for arm armor at the CAD shoulder. Bend is the base case’s largest elbow angle. Samples use fitted, provisional segments.",W-26,9.2,4.3,SOFT)
    book.para(13,242,"H10 uses a separate thumb-and-index study. See the visor page for the rim location, initial lift and paper test. Check each battery plug separately with the lights off.",W-26,9.2,4.3,RED,BOLD)


def stroke_page(book,reg,items):
    book.start("04  /  Cord travel","Mark the hand stroke",
        "Plan each OPEN and CLOSE path independently. Hand travel exceeds the cord change because the pull direction is angled. The numbers are geometric starting points for a non-stretch line.")
    for n,code in enumerate(("G51","G52")):
        row=next(r for r in items if r["code"]==code and r["hand"]=="left" and r["case"]=="plain")
        top=52+n*78
        color=GOLD if n==0 else COOL
        book.txt(13,top,code+"   /   "+row["title"],13,BOLD,color)
        book.txt(13,top+8,"Pull path in plan view   /   Left shown   /   Mirror for right   /   1:2",9,BOOK,SOFT)
        point=np.array([48,top+15])
        delta=np.array(row["grip"][-1])-row["grip"][0]
        end=point+delta[:2]*[.5,-.5]
        book.line(*point,*end,.8,color)
        book.circle(*point,3,color,WHITE,.6)
        book.circle(*end,3,color,color)
        book.txt(point[0]-5,point[1]+1,"Park",9,BOOK,SOFT,"right")
        book.txt(end[0]+5,end[1]+1,"Pull",9,BOOK)
        book.line(96,top+12,96,top+63,.2,RULE)
        for i,(name,value) in enumerate([
            ("Change at the horn",f"{row['cord']:.2f} mm"),("Trial hand travel",f"{row['stroke']:.1f} mm"),
            ("Outboard",f"{delta[0]:.1f} mm"),("Forward",f"{-delta[1]:.1f} mm")]):
            y=top+20+9*i
            book.txt(103,y,name,10,BOOK)
            book.txt(W-14,y,value,10,BOLD,INK,"right")
        book.txt(103,top+60,"Measured travel  __________________",9.4,BOOK,SOFT)
    book.note(203,"Let the return line run freely",
        "Use a different keeper for each loose end. With the torso supported on a dummy, pull one side at a time with the opposite line free to pay out. Check the fabric guards. Let the webbing stop limit travel. Keep the line and fabric unloaded at the stop. Test both directions. Recheck release access after adding pads.",34)
    book.para(13,245,"The model shows parked pulls. The lead may bow as the wearer takes up the free end. Use a string mock-up to check line rub, force and actual stroke before selecting finished lengths.",W-26,9.6,4.4,SOFT)


def visor_page(book, reg, checks):
    book.start("05  /  Visor pickup", "Pinch the lower faceplate rim",
        "Find both short flat ends with the head neutral. The peel belongs to the moving H10 only. Leave the stationary chin guard clear.")
    trials = {mark: [row for row in rows if row["code"] == "H10"] for mark, rows in checks.items()}
    mark = "46"
    row = next(item for item in trials[mark] if item["hand"] == "left" and item["case"] == "plain")
    rim = np.array(row["start"])
    contact = np.array(row["contact"])
    face = reg.parts[mark + "-H10"].mesh.vertices
    chin = reg.parts["C-H20"].mesh.vertices

    book.rect(13,52,89,70,MIST)
    book.rect(109,52,W-122,70,MIST)
    book.txt(17,59,"FRONT  /  MARK 46",9,BOLD,SOFT)
    book.txt(113,59,"SIDE  /  LEFT HAND",9,BOLD,SOFT)
    book.txt(17,117,"One end about 20 mm each side of center",8.3,BOOK,SOFT,maxw=81)
    book.txt(113,117,"Red peel  /  Blue thumb and index",8.3,BOOK,SOFT)

    def front(points):
        return np.c_[57 + points[:, 0] / 2.7, 100 - (points[:, 2] - rim[2]) / 2.7]

    def side(points):
        return np.c_[167 + (points[:, 1] - rim[1]) / 2.7, 94 - (points[:, 2] - rim[2]) / 2.7]

    def silhouette(points, project, fill, edge):
        if len(points) > 2:
            xy = project(points)
            book.poly(xy[ConvexHull(xy).vertices], edge, .28, True, fill)

    book.begin_clip(17,63,81,49)
    low = face[(abs(face[:, 0]) < 105) & (face[:, 2] < rim[2] + 125)]
    silhouette(low, front, "#E8CA97", GOLD)
    low = chin[(abs(chin[:, 0]) < 106) & (chin[:, 2] < rim[2] + 20)]
    silhouette(low, front, PINK, RED)
    book.line(57,66,57,111,.25,SOFT,True)
    for hand in ("right", "left"):
        candidate = next(item for item in trials[mark] if item["hand"] == hand)
        xx, yy = front(np.array([candidate["start"]]))[0]
        book.circle(xx, yy, 1.45, RED, WHITE, .55)
    book.end_clip()

    book.begin_clip(112,63,W-127,49)
    face_band = face[(abs(face[:, 0] - rim[0]) < 7) & (face[:, 2] < rim[2] + 82)]
    chin_band = chin[(abs(chin[:, 0] - rim[0]) < 10) & (chin[:, 2] < rim[2] + 26)]
    silhouette(face_band, side, "#E8CA97", GOLD)
    silhouette(chin_band, side, PINK, RED)
    book.poly(side(np.array([rim, contact])),RED,1.05)
    book.circle(*side(np.array([contact]))[0],1.5,RED,WHITE,.55)
    if not row["flags"]:
        station = next(i for i, p in enumerate(row["grip"]) if np.allclose(p, contact, atol=.03))
        fingers = np.array(row["digits"][station])
        for chain in ((0,1,2,3,4),(0,5,6,7)):
            book.poly(side(fingers[list(chain)]),COOL,1.0)
        book.poly(side(np.array(row["grip"][:station+1])),COOL,.35,dash=True)
        book.poly(side(np.array(row["grip"][station:])),GOLD,.45,dash=True)
    book.end_clip()

    book.txt(13,134,"Sampled gap through first lift",11,BOLD,INK)
    headers = ((13,"MARK"),(48,"HAND"),(95,"BASE"),(132,"INSET"),(169,"SLEEVE"))
    for x, label in headers:
        book.txt(x,142,label,8.7,BOLD,SOFT)
    line = 149
    for mark, samples in trials.items():
        for hand in ("right", "left"):
            selected = [row for row in samples if row["hand"] == hand]
            book.line(13,line-4,W-13,line-4,.2,RULE)
            book.txt(13,line,mark,9.7,BOLD,INK)
            book.txt(48,line,hand.title(),9.6,BOOK,INK)
            for (x,_), sample in zip(headers[2:], selected):
                failed = bool(sample["flags"])
                book.txt(x,line,"Hold" if failed else f"{sample['gap']:.1f} mm",9.6,BOLD,RED if failed else COOL)
            line += 7.5

    book.para(13,184,f"Trial each end at the circled lower rim station. Lay a finished soft {VISOR_PEEL:g} mm free end flat forward from the rim, with the tip exposed. Pinch it between thumb and index, bring the mask off its rest, then support the panel as it lifts. Check each hand and each glove on the bench before wearing the helmet.",W-26,9.5,4.6)
    book.note(207,"Test the short end on a supported dummy",
        f"The model samples a {VISOR_PICKUP:g} mm local approach and follows the first {VISOR_LIFT}° about the brow hinge. Record grip security, the pull force and chin clearance during the whole lift. Keep tabs away from the eye slots. If either short end is difficult to find or pinch, hold the helmet build at the bench.",30)
    book.para(13,244,"The sampled envelope translates a fixed hand roll with simplified pads. Check the fabric, the initial trip to the face, force and full lift separately with a helper.",W-26,9.15,4.3,SOFT)


def checklist(book,checks):
    book.start("06  /  Assisted trial","Prove the way out first",
        "Use a helper and an unloaded mock-up. Test the soft releases again under representative weight on a dummy. Never deliberately jam a worn assembly. Stop for any pain, pressure, heat, dizziness, snag or loss of vision.")
    y=54
    for group,items in [
        ("On the bench",[
            "All four grips match the outlines and peel cleanly, bare and gloved.",
            "Every red pull stays visible and clears guards, LEDs, wires and the moving leaves.",
            "With an immobile rear leaf on a dummy, front releases still free the torso."]),
        ("Supported, unpowered fitting",[
            "I can work the ribbed and smooth tabs, with the return paying out freely.",
            "I can peel both lower and both upper red tabs without looking.",
            "I can lift either apron fold, pull the panel away and reach the base-layer fly.",
            "I can remove the full belt while standing with all three lights off.",
            "Either hand finds the short H10 peel and can lift the faceplate."]),
        ("Repeat on both marks",[
            "Try the same checks with the final padding and the real headset, still unpowered.",
            "Repeat after paint and under expected costume weight. No helper action or tools needed.",
            "A helper can also find all four front releases without any instruction from the wearer."])]:
        book.txt(13,y,group,12,BOLD,RED)
        y+=8
        for item in items:
            book.check(13,y,item,188)
            y+=7.7
        y+=5
    book.txt(13,190,"FITTING DATE  ______________________        WITNESS  _______________________        MARK   43    /    46",8.9,BOLD,SOFT)
    book.line(13,202,W-13,202,.2,RULE)
    book.para(13,210,"How to read the study",W-26,10.5,5,INK,BOLD)
    book.para(13,217,"The body-control study tries elbow directions at 5° increments, with hand stations at most 10 mm apart. Balls along the links sample distances to suit surfaces. The trial bend limit is 125° with and without shells. The 3 mm reserve is a design choice. Fit, force and shoulder seats need physical tests. The visor study uses a separate digit model.",W-26,9.2,4.25,SOFT)
    book.para(13,243,"Confirm G51 by touch on its ribs and G52 on its smooth face. Keep four short red front peels distinct from both cord pulls. Repeat with sleeves and gloves, under supervision.",W-26,9.3,4.25,COOL,BOLD)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args = parser.parse_args()
    directory = args.output_dir
    reg=assembly()
    checks=json.loads((directory/"reach.json").read_bytes())
    book=Book(directory/"Reach.pdf","Solo control mock-up","Mark 43 / 46    •    Reach & release")
    layout(book,reg,checks)
    templates(book)
    for mark,data in checks.items():audit(book,mark,data)
    stroke_page(book,reg,checks["46"])
    visor_page(book,reg,checks)
    checklist(book,checks)
    book.save()
    pages=defaultdict(set)
    for number,(mark,rows) in enumerate(checks.items(),start=3):
        for r in rows:
            where=pages[r["id"]]
            where.add(number)
            if r["code"]!="H10":where.add(1)
            if r["code"] in ("G53","G54","P16","P17"):where.add(2)
            if r["code"] in ("G51","G52"):where.add(5)
            if r["code"] == "H10":where.update((6,7))
    save_json(directory/"Reach-index.json",dict(pdf_pages_by_id={k:sorted(v)for k,v in pages.items()}))

if __name__=="__main__":main()
