"""Generate the private C1 soft carrier fitting guide and textile order schedule."""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "suit"))

from assembly import assembly, movement
from controls import frame, route
from entry import ANCHOR, HOLD, PHASES, grip_path
from escape import pitch, section
from fitting import OUT, PRIVATE, SIDES
from paper import Book, W, BOLD, BOOK, INK, SOFT, MIST, RULE, RED, PINK, COOL, GOLD, WHITE
from reach import controls as reach_controls
from stitches import Geometry


@dataclass(frozen=True)
class Blank:
    code: str
    side: str
    name: str
    qty: int
    material: str
    width: float | None
    reference: float | None
    reserve: float | None
    note: str

    @property
    def candidate(self):
        if self.reference is None:
            return None
        return 5*math.ceil((self.reference+(self.reserve or 0))/5)


@dataclass(frozen=True)
class Pull:
    code: str
    opening: bool
    cord: tuple
    sleeve: np.ndarray
    tail: np.ndarray
    tab_eye: np.ndarray
    stroke: float
    active: float
    sleeve_length: float
    tail_length: float
    hand_draw: float


@dataclass
class Side:
    letter: str
    sign: int
    part: dict
    riser: np.ndarray
    return_path: np.ndarray
    carry: np.ndarray
    stops: tuple
    stop_span: float
    pulls: list
    blanks: list
    keeper: np.ndarray
    pair: int


def poly_length(points):
    return float(np.linalg.norm(np.diff(np.asarray(points),axis=0),axis=1).sum())


def transform(matrix, points):
    return np.asarray(points) @ matrix[:3,:3].T + matrix[:3,3]


def center(part):
    return part.mesh.bounds.mean(axis=0)


def nearest(part, point):
    vv = part.mesh.vertices
    return vv[np.argmin(np.linalg.norm(vv-point,axis=1))]


def keeper_run(reg, sign, riser):
    """Use the top hard eyes and the adjacent stationary R1 segment.

    Pass build_side's riser unchanged. Stations 2 and 3 are its shoulder
    root and G43 landing. Check the route and the real ribbon in the mock-up.
    """
    letter = "L" if sign > 0 else "R"
    part = f"C-G40-{letter}"
    ports = reg.details[part]["ports"]
    if not ports:
        raise ValueError(f"{part} needs a verified clear upper lacing pair")
    geometry = Geometry(reg)
    options = [(i, geometry.eyes(part, row)) for i, row in enumerate(ports, 1)]
    index, eyes = max(options, key=lambda option: np.mean([eye.innermost[2] for eye in option[1]]))
    attach = np.mean([eye.innermost for eye in eyes], axis=0)
    shoulder_root, g43_landing = np.asarray(riser[2:4])
    span = shoulder_root - g43_landing
    along = np.dot(attach-g43_landing, span)/np.dot(span, span)
    fraction = float(np.clip(along-.075, .16, .78))
    receiver = g43_landing + span*fraction
    inset = attach-np.array([7.*sign,0.,0.])
    route = np.asarray((attach,inset,receiver))
    guided = float(np.linalg.norm(np.diff(route,axis=0),axis=1).sum())
    return guided, index, route


def build_side(reg, sign):
    f = reg.fit
    letter = SIDES[sign][0].upper()
    codes = ("C02","C04","C05","G01","G02","G03","G11","G12","G13","G31","G32",
             "G40","G43","G44","G46","G47","G49","G57","G62","G65","G51","G52","G53","G54","P16","P17","B03")
    p = {code:reg.parts[f"C-{code}-{letter}"] for code in codes}
    targets = {r.code:r for r in reach_controls(reg,sign,"43")}
    rear = frame(f,sign)
    g43 = p["G43"].mesh.bounds
    # Cloth route stations use exposed mesh landmarks. Check textile surface routing by string.
    fore = nearest(p["G43"],[sign*210,g43[0,1],g43[1,2]-22])
    low = nearest(p["G43"],[sign*218,g43[0,1]+15,g43[0,2]+19])
    root = np.array((sign*(f.shoulder-22),13.,f.shoulder_height+8.))
    yoke = nearest(p["C05"],root+[0,-45,0])
    # C05 is on the removable chest. Its outline locates the shoulder only.
    riser = np.array([targets["G53"].point,yoke,root,fore,transform(rear,[15.5,-6,43])])
    return_path = np.array([targets["G54"].point,low,center(p["G43"]),transform(rear,[15.5,-6,-43])])
    slot = ANCHOR*[sign,1,1]+[0,0,f.waist]
    inner = nearest(p["G43"],slot)
    parked = center(p["G49"])
    carry = np.array([inner,slot,parked])
    stop_fixed = transform(rear,[-15,-55,48])
    stop_moving = transform(rear,[-72,0,48])
    angles = np.linspace(0,f.a["rear_open_degrees"],49)
    stops = tuple(transform(movement(reg,p["G02"],angle),stop_moving) for angle in angles)
    stop_span = max(float(np.linalg.norm(x-stop_fixed)) for x in stops)
    if not np.isclose(np.linalg.norm(stops[-1]-stop_fixed),stop_span,atol=.001):
        raise ValueError(f"Open stop candidate no longer has its longest span at the end ({letter}).")

    def blank(code,name,qty,material,width,reference,reserve,note):
        return Blank(code,letter,name,qty,material,width,reference,reserve,note)

    captures = max(p[c].mesh.extents[1] for c in ("G03","G13"))*2+24
    guard_height = p["G44"].mesh.extents[2]
    k4,pair,keeper_path=keeper_run(reg,sign,riser)
    blanks = [
        blank("R1","Padded shoulder riser",1,"Low-stretch polyester webbing",50,poly_length(riser),150,
              "One per G43. Allow 2 x 40 turns and 70 adjustment. Broad removable padding over shoulder."),
        blank("R2","Red upper peel tongue",1,"Red polyester and matched fabric closure",50,
              poly_length((center(p["G53"]),nearest(p["C04"],center(p["G53"]))))+60,75,
              "Provisional 60 contact. Allow 2 x 25 turns and a 25 free fold. Measure overlap and loaded peel by hand."),
        blank("R3","Stationary lower sling",1,"Low-stretch polyester webbing",25,poly_length(return_path),140,
              "Allow 2 x 40 turns and 60 adjustment. Ends at its own G43 and G54 landing."),
        blank("R4","Fixed stile capture ties",4,"Finished soft braided ties",2,captures,95,
              "Four separate ties at G01/G11 and G03. Wrap around the soft support, then use printed slots."),
        blank("R5","Moving stile capture ties",4,"Finished soft braided ties",2,captures,95,
              "Four separate ties at G02/G12 and G13 on the moving liner. Keep clear of barrel and horn."),
        blank("R6","Red lower peel tongue",1,"Red polyester and matched fabric closure",25,
              poly_length((center(p["G54"]),nearest(p["C04"],center(p["G54"]))))+50,75,
              "Provisional 50 contact. Allow 2 x 25 turns and a 25 free fold. Operates before G53."),
        blank("R7","Opening travel stop",1,"Low-stretch polyester webbing",25,stop_span,150,
              "Allow 2 x 45 turns and 60 adjustment. Fix length only after actual opening stops on a supported dummy."),
        blank("R8","Continuous carry strip",1,"Low-stretch polyester webbing",25,poly_length(carry[:2])+HOLD,125,
              "Allow 50 captive anchor, 50 folded hand end and 25 trial slack. Keep the grip open to let go."),
        blank("G1","Flexible hinge guard",1,"Finished fabric with soft liner",85,guard_height,35,
              "Start with a paper pattern. One edge captures to stationary G43. Other edge freely overlaps moving leaf."),
        blank("K1","Flag tether",2,"Finished soft braided ties",2,45,75,
              "Join each G31/G32 flag eye to its fixed capture. Keep the travel gaps open."),
        blank("K2","Parked-tail keepers",5,"Prefinished soft elastic loops",25,60,20,
              "Two cord tails, one carry tail and two webbing adjustments. Leave four red peel tabs exposed."),
        blank("K3","Shoulder pad sleeve",1,"Ready-made padded textile sleeve",75,poly_length(riser[1:3]),25,
              "Keep removable, broad and supported. Confirm length with wearer, clear throat and armhole."),
        blank("K4","G40 upper keeper",1,"Prefinished soft flat strap",20,k4,70,
              f"Two 25 mm turns and 20 mm adjustment. Fit behind upper G40 pair {pair} on its own G43 and R1."),
        blank("K5","G62 rib keeper",1,"Prefinished soft flat strap",25,p["G65"].mesh.metadata["span"],70,
              "G65 length between folds plus two 25 mm turns and 20 mm adjustment. Separate braid at each finished eye."),
        blank("G43","Padded side sling panel",1,"Prefinished textile with soft lining",g43[1,1]-g43[0,1]+30,
              g43[1,2]-g43[0,2],30,"Side view bounding blank. Paper-fit curved outline, four capture lands and broad return on the same module."),
    ]
    pulls = []
    for opening in (True,False):
        code, grip = ("G71","G51") if opening else ("G72","G52")
        sample = [route(f,opening,angle) for angle in angles]
        parked_route = sample[0]
        travel = [r.length for r in sample]
        static = poly_length(parked_route.sleeve)
        tail = parked_route.lead_to_tab+parked_route.extra_stock
        pulls.append(Pull(code,opening,tuple(transform(rear,np.vstack((r.horn,r.cord))) for r in (sample[0],sample[-1])),
                          transform(rear,parked_route.sleeve),transform(rear,np.vstack((parked_route.tail,parked_route.loop))),
                          transform(rear,parked_route.loop[0]),max(travel)-min(travel),max(travel),static,tail,targets[grip].stroke))
        blanks.extend((blank(code,"OPEN cord" if opening else "CLOSE cord",1,"Finished low-stretch braid",2,
                             max(travel)+static+tail,130,"Two 40 mm tie ends and 50 setup reserve. Guide and handle remain on G43 side."),
                       blank(code+"S","OPEN guide" if opening else "CLOSE guide",1,"Smooth prefinished textile guide sleeve",None,
                             static,40,"Two 20 mm fabric end returns. Size mouth for 2 mm braid to slide. Keep throat outside the hinge.")))
    return Side(letter,sign,p,riser,return_path,carry,(stop_fixed,stops[0],stops[-1]),stop_span,pulls,blanks,keeper_path,pair)


def shared_blanks(reg, mark):
    f = reg.fit
    front=np.vstack([p.mesh.bounds for p in reg.parts.values() if section(p)=="chest" and p.id.startswith("C-C")])
    span=np.ptp(front,axis=0)
    instructions = [
        Blank("FC","Common","Removable front backing",1,"Prefinished low-stretch textile",float(span[0]+40),
              float(span[2]),40,"Flat front reference blank. Verify paper contours, optical opening and four chest-side tongues."),
        Blank("A1","Band","Removable abdomen/lumbar carrier",1,"Prefinished adjustable soft band",50,
              f.mm["waist_loop"],200,"Standing tape plus trial overlap only. Order after paper and string route; keep both ends adjustable."),
        Blank("P1","Belt","Front and rear hip belt",2,"Two prefinished soft belt sections",50,None,None,
              "Size each section separately. Keep 150 mm per side free to adjust. Hold final length and see Belt.pdf."),
    ]
    for code, title, width in (("P16","Apron peel folds",12),("P17","Hip belt peel folds",25)):
        instructions.append(Blank(code,"Both",title,2,"Red or tactile finished textile",width,75,55,
                                  "Verify at actual grip and soft landing. Keep apron, hip belt and floating band independent."))
    parts = [p for p in reg.parts.values() if p.mark in ("Common",mark) and
             (section(p) in ("chest","side") or p.region=="Abdomen" or p.id.startswith("C-A3"))]
    base = sum(len(reg.details.get(p.id,{}).get("ports",[])) for p in parts)
    trim = sum(len(reg.details.get(p.id,{}).get("stitches",[])) for p in parts)
    # The C-C01 socket is created in Lights.scad with four separate lacing pairs.
    # Its machined solid has no UV chart, so these do not appear in reg.details.
    instructions.extend((
        Blank(f"B-{mark}",mark,"Base lacing ties",base+4,"Soft factory-finished ties",2,150,50,
              "One tie, two ends per pair. Includes four C-C01 pairs. Check Stitches.pdf and any HOLD calls."),
        Blank(f"S-{mark}",mark,"Registered trim ties",trim,"Soft factory-finished ties",1,150,0,
              "One 1 mm strand per registered trim pair. Seat both eyes by hand. Use soft tabs for other trim."),
    ))
    return instructions


def projector(points, axes, rect, scale=None):
    xy = np.asarray(points)[:,axes]*[1,-1]
    lo,hi = xy.min(axis=0),xy.max(axis=0)
    x,y,w,h = rect
    if scale is None:
        divisor=max(1,math.ceil(float(np.max((hi-lo)/[w,h]))))
        scale=1/divisor
    def project(points):
        return (np.asarray(points)[...,axes]*[1,-1]-(lo+hi)/2)*scale+[x+w/2,y+h/2]
    return project,scale


def outline(b, part, project, color=SOFT, fill=None, pose=None):
    pts=part.mesh.vertices
    if pose is not None:
        pts=transform(pose,pts)
    xy=project(pts)
    try:
        hull=ConvexHull(xy)
    except ValueError:
        return
    b.poly(xy[hull.vertices],color,.28,close=True,fill=fill)


def dot(b, project, point, text, color, delta=(0,-5)):
    x,y=project(point)
    b.circle(x,y,1.25,color,WHITE,.3)
    b.txt(x+delta[0],y+delta[1],text,8.3,BOLD,color,"center")


def scale_bar(b, scale, x, y):
    b.line(x,y,x+100*scale,y,.55,INK)
    b.line(x,y-1.2,x,y+1.2,.3,INK)
    b.line(x+100*scale,y-1.2,x+100*scale,y+1.2,.3,INK)
    b.txt(x+100*scale+3,y+1,"100 mm model span",8.3,BOLD,SOFT)


def list_steps(b, rows, y=52, step=35):
    for j,(title,copy) in enumerate(rows):
        pos=y+j*step
        b.txt(13,pos,title,11.5,BOLD,RED)
        end=b.para(13,pos+7,copy,W-26,9.8,4.65)
        if end>pos+step-2:
            raise ValueError("Text does not fit: "+title)


def introduction(b):
    b.start("01 / First assembly","Three separate torso sections",
            "Build the removable front and the two side assemblies on a padded dummy. Keep the rear opening and each release seam free.")
    list_steps(b,[
        ("Front shell","Lace chest yokes C02 and side carriers C04 to their own removable front backing. Use the four existing C-C01 socket lace pairs and keep the passive optics clear. The powered lamp bib and bank stay with the wearer."),
        ("Left and right G43 side assemblies","Use one prefinished padded textile sling per side behind G40. One broad 50 mm riser bears each shoulder and one 25 mm sling stabilizes the lower side. Keep shoulder support off the throat. Leave the rear gap open between assemblies."),
        ("Only the four peels join sections","Thread the chest-side red tongues through G53 and G54. Their matching soft landing faces stay on the corresponding side. Arrange the closure so ordinary support draws along the overlap and the free end peels forward."),
        ("Separate lower band","Lace the abdominal and lumbar scales to their own earlier-fitted soft backing. Put on this band before pickup. Leave it on until you have backed out. Keep the P16 apron and adjustable P17 hip belt independent."),
        ("Use factory-finished or made-to-length soft goods","Order finished lengths after an open paper and string trial. Use soft tabs, printed eyes and removable fabric-on-fabric closures. Keep loose tails parked on their own backing and keep every red peel reachable."),
    ],y=54,step=35)
    b.note(231,"Check the joints before putting them on",
           "Lift an empty assembly with a helper. Test with representative printed mass on a padded dummy, then with a helper on the wearer. This packet measures geometry and lays out fabric. It supplies no load or release-force rating.",25)


def shoulder_page(b, reg, sides):
    b.start("02 / Chest and peels","Shoulders carry the load",
            "Front elevation of the fitted C1 common chest. Blue is the tentative shoulder route and gold is the lower soft sling. The chest can lift straight forward.")
    points=np.vstack([reg.parts["C-C01"].mesh.vertices,*[s.riser for s in sides],
                      *[s.return_path for s in sides],*[s.part["C05"].mesh.vertices for s in sides]])
    project,scale=projector(points,[0,2],(20,49,176,103))
    for key in ("C-C01",*[s.part[code].id for s in sides for code in ("C02","C04","C05","G40")]):
        outline(b,reg.parts[key],project,RULE,MIST)
    for s in sides:
        b.poly(project(s.riser),COOL,.9)
        b.poly(project(s.return_path),GOLD,.8)
        for code,dy in (("G53",5),("G54",6)):
            dot(b,project,center(s.part[code]),f"{code}-{s.letter}",RED,(0,dy))
    scale_bar(b,scale,17,159)
    list_steps(b,[
        ("Upper pair  /  R1 and R2 through G53","Lay the 50 mm shoulder riser flat over a removable pad. Step its front end to the G53 soft landing. The loose soft tongue and red grip stay with the removable C04 chest backing."),
        ("Lower pair  /  R3 and R6 through G54","Lay the 25 mm underarm sling independent of the upper riser. Its red peel stays with the chest. Keep fabric clear of the front of the rib shell, armpit, both rear pulls and nearby apron."),
    ],y=173,step=32)
    b.note(235,"Prove separation off-body",
           "Park each side's fabric on its own backing. Peel both lower and both upper tabs with the chest supported. Ensure C05, padding and every tail clear as one assembly moves straight forward.",23)


def keeper_page(b, reg, sides):
    b.start("03 / Sling support","Stabilize the underarm returns",
            "The K4 strips steady the top of each G40. R1 supports the weight. Keep each keeper, its receiver and both ends of its tie on the same side of the opening.",scale=True)
    for j,side in enumerate(sides):
        x=13+j*98
        p=side.part
        rail=side.riser[2:4]
        k=side.keeper
        pts=np.vstack([rail,k,p["G40"].mesh.vertices,p["G43"].mesh.vertices])
        project,scale=projector(pts,[1,2],(x+5,55,80,63))
        b.rect(x,47,92,81,None,RULE)
        b.txt(x+4,53,SIDES[side.sign].upper()+"   /   SIDE VIEW",8.6,BOLD,INK)
        outline(b,p["G43"],project,COOL,MIST)
        outline(b,p["G40"],project,INK)
        b.poly(project(rail),COOL,1.05)
        b.poly(project(k),RED,.85)
        dot(b,project,k[0],f"Pair {side.pair}",RED,(8,5))
        dot(b,project,k[-1],"R1",COOL,(-7,-2))
        trial=next(row for row in side.blanks if row.code=="K4")
        b.txt(x+4,124,f"Guided {trial.reference:.1f} mm    /    trial {trial.candidate:.0f} mm",9.3,BOLD,INK)
    b.rect(13,135,100,20,MIST,INK)
    b.line(38,135,38,155,.24,RED,True)
    b.line(88,135,88,155,.24,RED,True)
    b.txt(63,146,"100 × 20 mm",10,BOLD,INK,"center")
    b.para(119,139,"Full-size width gauge. Dashed lines show a 25 mm turn at each end. Check with a ruler.",W-132,9.3,4.7,SOFT)
    list_steps(b,[
        ("K4 to G40   /   2 mm braid","Mark the highest clear eye pair from Stitches.pdf. Pass a short tie through both ports and the keeper's finished loop. Start the strip 7 mm inboard of the inner rims. Park the ends under the padded lining."),
        ("K4 to R1   /   fabric receiver","From G43, start about two fifths of the way up the same shoulder riser. Use a soft pocket behind the closure. Allow two 25 mm turns and 20 mm for adjustment. Take up loose fabric without squeezing the arm."),
        ("Check on a supported mock-up","Lift the arm forward and out to the side. Cycle G71 and G72, then separate the modules with the four red releases free. Stop if K4 shifts, catches a guide, crosses a joint or tightens around the arm."),
    ],y=167,step=31)


def rib_page(b, sides):
    b.start("03 / Rib keepers","Fit each K5 between its shells",
            "G65 is the finished 25 mm fabric inside G62. Both attachments stay with the same side. Do not tie the keeper into the chest or the moving leaf.",scale=True)
    for j,s in enumerate(sides):
        x=13+j*98
        p=s.part
        info=p["G65"].mesh.metadata
        path=np.asarray(info["stations"])
        trial=next(item for item in s.blanks if item.code=="K5")
        other=int(info["pair40"])
        if other==s.pair:
            raise ValueError("K5 conflicts with the K4 receiver")
        points=np.vstack([p[k].mesh.vertices for k in ("G62","G65","G40")])
        project,scale=projector(points,[1,2],(x+4,54,84,59))
        b.rect(x,47,92,83,None,RULE)
        b.txt(x+4,53,SIDES[s.sign].upper()+" / LOOKING OUT",8.6,BOLD,INK)
        outline(b,p["G40"],project,COOL,MIST)
        outline(b,p["G62"],project,SOFT)
        outline(b,p["G65"],project,RED,PINK)
        b.poly(project(path),RED,.57)
        dot(b,project,path[0],f"G62 / {info['pair62']}",RED,(11,7))
        dot(b,project,path[-1],f"G40 / {other}",COOL,(-16,-5))
        b.txt(x+4,119,f"Fold to fold    {trial.reference:.1f} mm",9.3,BOLD,INK)
        b.txt(x+4,125,f"Blank with reserve    {trial.candidate:.0f} mm",9.3,BOLD,INK)
    b.rect(13,136,100,25,MIST,INK)
    b.line(38,136,38,161,.35,RED,True)
    b.line(88,136,88,161,.35,RED,True)
    b.txt(63,150,"100 × 25 mm",10,BOLD,INK,"center")
    b.para(119,140,"Full-size gauge. Allow two 25 mm returns and 20 mm for fitting. Use ready-finished soft eyes.",W-132,9.25,4.6,SOFT)
    list_steps(b,[
        ("1   Locate the two lacing pairs","Pair numbers match Stitches.pdf. Bring the G62 tie out on its inside. Bring the forward upper G40 tie out on the outside. Use separate 2 mm factory-finished braid loops."),
        ("2   Fit the short strap","Start 8 mm inside G62. Land 11 mm outside G40 and 6 mm up. Roll the web about 9° to clear both panels. Capture the two finished eyes with those ties. Fit the rest of G62 on the same soft backing. Keep the knot away from the body."),
        ("3   Release with the strap installed","Check the empty shell, then a supported dummy. The front must still come straight forward. If the keeper drags across C04, binds the arm, slips or rubs, stop and refit before adding any load."),
    ],y=171,step=30)


def rear_page(b, reg, side):
    b.start("03 / Fixed and moving sides","Build each rear module",
            "Outside view of the wearer-left joint. Match the right side to its own part IDs. Blue shows the fixed textile route and gold identifies the moving mate and its trial stop.")
    p=side.part
    pts=np.vstack([p[c].mesh.vertices for c in ("G11","G01","G02","G12","G43","G44","G47")])
    project,scale=projector(pts,[1,2],(29,51,157,100))
    for c in ("G43","G47","G44","G11","G01","G03","G02","G12","G13"):
        outline(b,p[c],project,GOLD if c in ("G02","G12","G13") else COOL if c=="G43" else RULE,
                MIST if c=="G43" else None)
    a,closed,_=side.stops
    b.poly(project([a,closed]),GOLD,.85)
    for code,delta in (("G43",(-4,3)),("G47",(-9,11)),("G32",(16,-4)),("G31",(15,1)),
                       ("G03",(13,5)),("G01",(3,9))):
        dot(b,project,center(p[code]),code,COOL if code=="G43" else INK,delta)
    scale_bar(b,scale,17,157)
    list_steps(b,[
        ("Fixed fork and moving leaf","Fit G01 and G11 into the G03 fixed sleeve. Fit G02 and G12 into G13 on the leaf. Align the existing slots. Use R4 and R5 narrow ties into separate broad textile supports, clear of barrels and the lower horn."),
        ("Pins, guard and stop","Drop G31 and G32 through the paired journals. Use one short K1 tether per flag on its fixed side. Fit G44 and a soft G1 overlap on the stationary sling. R7 limits opening between fixed and moving backing with the leaf supported."),
        ("Keep the straps serviceable","Pass ties through existing printed eyes in Stitches.pdf. Keep each decorative fin and fairing on its assigned panel or soft pocket. Keep guard tails, ties and openings separate from the guide mouths and all red grips."),
    ],y=169,step=29)


def pull_page(b, reg, side, opening):
    pull=next(row for row in side.pulls if row.opening==opening)
    p=side.part
    title="OPEN   /   ribbed G51" if opening else "CLOSE   /   smooth G52"
    b.start("04 / Fixed guide paths",title,
            "Wearer-left plan view from above, with rear at the top. Mirror the installed path on the right. Red is the closed-leaf run and blue is the fully opened run.")
    pts=np.vstack([*pull.cord,pull.sleeve,pull.tail,p["G43"].mesh.vertices])
    project,scale=projector(pts,[0,1],(24,50,161,122))
    outline(b,p["G43"],project,RULE,MIST)
    outline(b,p["G01"],project,RULE)
    for pts,color in zip(pull.cord,(RED,COOL)):
        b.poly(project(pts),color,.8)
        q=project(pts[0])
        b.circle(*q,1.05,color,WHITE)
    b.poly(project(pull.sleeve),INK,1.1)
    b.poly(project(pull.tail),GOLD,.65,dash=True)
    dot(b,project,pull.sleeve[0],"FIXED MOUTH",INK,(17,-2))
    dot(b,project,pull.tab_eye,"G51" if opening else "G52",GOLD,(-10,0))
    scale_bar(b,scale,17,172)
    b.txt(13,189,f"Modeled change {pull.stroke:.1f} mm  /  guide {pull.sleeve_length:.1f} mm  /  hand draw {pull.hand_draw:.1f} mm",11,BOLD,RED)
    horn="lower" if opening else "upper"
    b.para(13,198,f"Pass {pull.code} through the {horn} G02 eye, around its G01 post and into its separate soft sleeve on G43. End the sleeve short of the tab. Thread out through the lower tab hole and back through the upper. Secure behind the tab. Park the loose braid in its own pocket beside G57.",W-26,9.8,4.75)
    b.note(230,"Check draw and pay-out",
           "Support the joint and pull the tab through full open and closed motion. Let the other line pay out freely. Check for a snag, sharp bend or cord lifting off a post. The soft R7 stop sets the opening limit.",25)


def pickup_page(b, reg, side):
    b.start("05 / Carry the textile","Deploy both G49 carry ends",
            "Wearer-left top view from above. The line starts on G43, comes through the G47 slot and ends at the folded free grip on the planned pickup path.")
    waist=reg.fit.waist
    anchor=np.array([0,0,waist])
    back=np.array([z for _,z in PHASES[:-1]])
    grip=grip_path(back,side.sign)+anchor
    points=np.vstack((side.carry,grip,side.part["G47"].mesh.vertices,side.part["G43"].mesh.vertices))
    project,scale=projector(points,[0,1],(23,52,144,101))
    outline(b,side.part["G43"],project,RULE,MIST)
    outline(b,side.part["G47"],project,SOFT)
    b.poly(project(side.carry[:2]),COOL,1)
    for i,q in enumerate(grip,1):
        b.poly(project((side.carry[1],q)),GOLD,.4,dash=True)
        dot(b,project,q,str(i),RED,(2,-4 if i<3 else 5))
    dot(b,project,side.carry[0],"G43",COOL,(-6,7))
    dot(b,project,side.carry[1],"G47",SOFT,(0,-7))
    scale_bar(b,scale,17,158)
    b.txt(203,158,"1 Approach   /   2 Draw   /   3 Seat",8.8,BOLD,SOFT,"right")
    b.para(13,170,f"One continuous 25 mm prefinished strip per side. Anchor to its own textile G43, feed one flat thickness through G47, then fold the free end through G49. The pickup picture keeps the hand grip {HOLD:.0f} mm from the slot datum in space.",W-26,9.8,4.7)
    b.para(13,190,"Grip the folded webbing itself. Keep both bare hands free to let go and keep the folds away from the two rear cords. Lift the bare torso with the leaves open. Move forward into the shoulder supports, then settle and stow each end at its own G47.",W-26,9.8,4.7)
    b.note(223,"Use helper support for the first full trial",
           "Wear the light bib, shoulder pads and abdominal band first. Leave helmet, shoulder caps, arm shells and belt off. Rehearse backing out before using either closing cord.",29)
def escape_page(b, reg, sides, study):
    b.start("06 / Jammed rear","Four peels free the torso",
            "Plan view of the front and side separation. Side modules include G43, all rear guides and the associated wing. The shirt bib remains on the wearer.")
    yaw=study["armRaise"]
    travel=study["peelTravel"]
    front=reg.parts["C-C01"]
    marks=[center(front),*[center(s.part["G43"]) for s in sides]]
    moves=[marks[0]+[0,-travel,0],marks[1]+[sides[0].sign*travel,0,0],marks[2]+[sides[1].sign*travel,0,0]]
    project,scale=projector(np.vstack((marks,moves)),[0,1],(20,52,176,91))
    outline(b,front,project,RED,PINK)
    for side in sides:
        outline(b,side.part["G43"],project,COOL,MIST)
        outline(b,side.part["G44"],project,RULE)
    for i,(a,z) in enumerate(zip(marks,moves)):
        color=RED if not i else COOL
        u,v=project((a,z))
        b.poly([u,v],color,.75)
        direction=(v-u)/np.linalg.norm(v-u)
        across=direction[[1,0]]*[-1,1]
        b.poly([v-direction*5+across*2,v,v-direction*5-across*2],color,.75)
        b.txt(*(v-direction*12+across*4),("FRONT" if not i else f"{sides[i-1].letter} SIDE"),8.5,BOLD,color,"center")
    right=sides[1]
    shoulder=reg.fit.arm[right.sign][:3,3]
    elbow=shoulder-[0,0,reg.fit.arm_info[SIDES[right.sign]]["upper_mockup"]]
    raised=transform(pitch(reg.fit,right.sign,yaw),elbow)
    pose,pose_scale=projector([shoulder,elbow,raised],[1,2],(138,94,58,34))
    b.rect(131,88,71,52,MIST)
    b.poly(pose([shoulder,elbow]),RULE,.7)
    b.poly(pose([shoulder,raised]),COOL,.8)
    b.circle(*pose(shoulder),1.2,COOL,WHITE)
    b.txt(134,93,f"ARM FORWARD   /   {yaw} DEGREES",7.9,BOLD,COOL)
    scale_bar(b,pose_scale,134,136)
    scale_bar(b,scale,17,149)
    list_steps(b,[
        ("1   Peel both lower red G54 grips","Let each lower tongue come completely loose. The apron P16, hip belt P17 and abdomen band have their own soft closures. Keep them out of the front path."),
        ("2   Peel both upper red G53 grips","Support the chest as its upper connections release. Bring the chest straight forward and free of the bib. Rear cords and the light plugs play no part in releasing the shell."),
        (f"3   Raise arms forward, about {yaw} degrees","Part the left and right modules horizontally to the sides. Their wings, G43 slings, guards, handles G51/G52 and lines G71/G72 travel with them."),
    ],y=161,step=29)
    b.note(235,"Rehearse with the wing jammed",
           "Test on a padded dummy with both leaf positions varied, then with a helper and the lights isolated. Keep the pull and arm paths free of the release tabs and all loose leads.",23)


def cell(value):
    return "" if value is None else (f"{value:.1f}".rstrip("0").rstrip(".") if isinstance(value,float) else str(value))


def cut_page(b, title, items):
    b.start("07 / Finished goods order",title,
            "Candidate stock lengths only. Compare with a string on the fitted dummy with pads and guards fitted. Give the supplier your final finished length and end treatment.")
    b.rect(13,46,W-26,7,MIST)
    for x,word in ((15,"ID"),(34,"PART"),(116,"QTY"),(137,"WIDTH"),(156,"ROUTE"),(180,"ORDER TRIAL")):
        b.txt(x,50.5,word,8.1,BOLD,SOFT)
    for j,record in enumerate(items):
        y=58+j*8.9
        b.txt(15,y,record.code,8.7,BOLD,RED)
        b.txt(34,y,record.name,9.4,BOOK,INK,maxw=76)
        for x,value in ((127,record.qty),(151,record.width),(173,record.reference),(201,record.candidate)):
            b.txt(x,y,cell(value),9.1,BOOK,INK,"right")
        b.line(13,y+2.4,W-13,y+2.4,.17,RULE)
    y=62+len(items)*8.9
    b.para(13,y,"All widths and lengths are millimeters. Reserve covers named folds, terminations or setup slack. Use the CSV for material, reserve and actual fit notes. Choose the tie rows for the mark being built. Record finished size after the physical trial.",W-26,9.4,4.6,SOFT)


def accept(b, reg, study):
    b.start("08 / Bench then assisted fit","Test the completed assembly",
            "Finish each off-body test before the first worn trial. Record the actual materials, settings, mass and result privately.")
    list_steps(b,[
        ("Gauge the printed parts and every fabric pass","Seat both flag pins by hand. Inspect both styles of pull and tie eyes for sharp edges. Curve the cloth around the finished guard and fully seat each working fold. Use the printed holes and drawings in Stitches.pdf."),
        ("Support the assembled torso","Place representative torso mass on the actual side pads and joints on a padded dummy. Lift by the two open fabric grips, checking stretch, slips, torn textile, tilting or hardware cracks. Pull each guide and release separately."),
        ("Check all red peels under the assembled load","With the dummy supported, test both lower grips before the upper grips. Confirm each front seam clears fully before moving the chest. Part each side with the arms forward. Repeat with one wing obstructed and both obstructed."),
        ("Rehearse the standard exit","Remove the helmet, arm armor and belt. Open both leaves with support. Redeploy G49 on both sides. Reverse pickup. Remove the band only after backing out. All wiring stays on the undersuit."),
        ("Repeat for both marks with a helper","Check standing and seated breath, throat and underarm room, bare hand grip and exit. Stop if actual textile pinches, bridges a seam, shifts on the shoulder or makes a release hard to reach."),
    ],y=54,step=33)
    b.txt(13,227,"Mark 43 outcome ________________________    Mark 46 outcome ________________________",9.5,BOLD,INK)
    b.txt(13,239,"Mass and date __________________________    Helper and rework _________________________",9.5,BOLD,INK)
    b.para(13,250,f"The CAD study sampled {len(study['stops'])} matching wing angles. Fabric snag, mixed angles, strap strength and force need physical checks.",W-26,9.1,4.3,SOFT)


def write_schedule(path, rows):
    with path.open("w",encoding="utf-8-sig",newline="") as stream:
        out=csv.writer(stream)
        out.writerow(("ID","Applies to","Function","Quantity","Finished soft material","Width mm","Reference route mm",
                      "Allowance mm","Provisional order length mm","String fit mm","Final finished mm","Notes"))
        for row in rows:
            out.writerow((row.code,row.side,row.name,row.qty,row.material,cell(row.width),cell(row.reference),
                          cell(row.reserve),cell(row.candidate),"","",row.note))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=OUT,help="Private output directory")
    args=parser.parse_args()
    destination=args.output.resolve()
    if not destination.is_relative_to(PRIVATE.resolve()):
        parser.error("Use a private output directory.")
    destination.mkdir(parents=True,exist_ok=True)
    reg=assembly()
    def source(stem):
        return json.loads((OUT/(stem+".json")).read_text(encoding="utf-8"))
    manifest,study,entry=source("manifest"),source("escape"),source("entry")
    if any(x["revision"]!="C1" for x in (manifest,study,entry)) or not study["passed"] or not entry["passed"]:
        raise ValueError("Refresh the C1 manifest and the detailed entry/escape studies first.")
    sides=[build_side(reg,s) for s in SIDES]
    fitted={x["id"]:x for x in manifest["parts"]}
    for side in sides:
        for part in side.part.values():
            if not np.allclose(part.mesh.bounds,fitted[part.id]["bounds"],rtol=0,atol=.001):
                raise ValueError("Fitted export is stale for "+part.id)
    if not math.isclose(entry["hold"],HOLD) or not math.isclose(entry["opening"],reg.fit.a["rear_open_degrees"]):
        raise ValueError("Entry study disagrees with the fitted opening geometry.")
    fixed=shared_blanks(reg,"43")
    fixed.extend(row for row in shared_blanks(reg,"46") if row.side=="46")
    b=Book(destination/"Carrier.pdf","C1 soft torso carrier","Mark 43 / 46   /   C1 soft torso carrier")
    introduction(b)
    shoulder_page(b,reg,sides)
    rear_page(b,reg,sides[0])
    keeper_page(b,reg,sides)
    rib_page(b,sides)
    for opening in (True,False):
        pull_page(b,reg,sides[0],opening)
    pickup_page(b,reg,sides[0])
    escape_page(b,reg,sides,study)
    for side in sides:
        cut_page(b,f"{SIDES[side.sign].title()} side finished lengths",side.blanks)
    cut_page(b,"Band, belt and base ties",fixed)
    accept(b,reg,study)
    b.save()
    write_schedule(destination/"Carrier.csv",[*[row for side in sides for row in side.blanks],*fixed])
    print(f"Wrote C1 Carrier.pdf ({b.page} pages) and Carrier.csv.")


if __name__=="__main__":
    main()
