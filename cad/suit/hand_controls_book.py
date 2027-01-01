"""Illustrated local setup sheets for the hand-control witness module."""
import numpy as np
from PIL import Image, ImageDraw
import trimesh

from fitting import transform_matrix
from geometry import BOTH
from paper import BOLD, BOOK, COOL, GOLD, INK, MIST, PINK, RED, RULE, SOFT, W, WHITE, Book


COLORS = {
    "Crimson": "#ad4540", "Scarlet": "#ae3934", "Garnet": "#783a43",
    "Carbon": "#464b4c", "Matte": "#534c49", "Gold": "#b98c49",
    "Steel": "#7d9091", "Pewter": "#84898c", "Ice": "#acd4da",
}
TAB = "#c58d46"
PICK = "#215e79"
CANVAS = "#f4f1ea"


def neutral_world(reg, matrix):
    z = [0., 0., reg.fit.waist]
    return transform_matrix(z) @ np.asarray(matrix) @ transform_matrix(-np.asarray(z))


def station_zero(case):
    return next((row for row in case["stations"] if row["stationMm"] == 0.
                 and "palmTransform" in row), None)


def pose_items(reg, case):
    sample = station_zero(case)
    if sample is None:
        return []
    palm = neutral_world(reg, sample["palmTransform"])
    digits = {k:neutral_world(reg, m) for k,m in case["gripDigits"].items()}
    meshes = []
    for item in reg.parts.values():
        if (item.region != "Hands" or item.side != case["hand"]
                or item.mark not in (BOTH, case["mark"])):
            continue
        key = item.mesh.metadata.get("digitLink", item.id.split("-")[1])
        matrix = palm @ digits[key] if key in digits else palm
        meshes.append((item.mesh.copy().apply_transform(matrix), COLORS.get(item.finish, "#725166")))
    return meshes


def camera(case):
    out = np.asarray(case["outward"])
    tangent = np.cross([0., 0., 1.], out)
    sign = 1. if case["hand"] == "left" else -1.
    if abs(out[2]) > .86:
        viewer = np.array([.59*sign, -1., .34])
    else:
        viewer = .94 * out + .83 * sign * tangent + [0., 0., .28]
    viewer /= np.linalg.norm(viewer)
    u = np.cross([0., 0., 1.], viewer)
    u /= np.linalg.norm(u)
    return viewer, u, np.cross(viewer, u)


def arrow(draw, frm, to):
    frm, to = np.asarray(frm), np.asarray(to)
    unit = (to - frm) / max(float(np.linalg.norm(to - frm)), .01)
    left = np.array([-unit[1], unit[0]])
    head = 11.
    draw.line([tuple(frm), tuple(to)], fill=PICK, width=5)
    draw.polygon([tuple(to), tuple(to-head*unit+5.*left), tuple(to-head*unit-5.*left)], fill=PICK)


def image(reg, case, size=(730, 570)):
    origin = np.asarray([0., 0., reg.fit.waist])
    contact = np.asarray(case["targetMm"]) + origin
    out = np.asarray(case["outward"])
    viewer, u, v = camera(case)
    shown = pose_items(reg, case)
    hand_count = len(shown)
    if case["control"] == "CUT":
        for key in ("C-Q01", "C-Q02", "C-Q05", "C-R05", "C-R06"):
            part = reg.parts[key]
            shown.append((part.mesh, COLORS.get(part.finish, "#827a70")))
        frame = np.eye(4)
        frame[:3,:3] = np.asarray(case["plugHeadAxes"])
        frame[:3,3] = np.asarray(case["plugHeadCenterMm"]) + origin
        shown.append((trimesh.creation.box((18., 29., 12.)).apply_transform(frame), TAB))
        center = contact + out * 7. + np.array([0., 0., 5.])
    else:
        for key in (case["controlId"], case["releaseWebId"]):
            part = reg.parts[key]
            shown.append((part.mesh, TAB if key==case["releaseWebId"] else "#844441"))
        center = contact + out * 20. + np.array([0., 0., 2.])
    zoom = size[0] / (159. if case["control"]=="CUT" else 144.)

    def project(vertices):
        relative = np.asarray(vertices) - center
        return np.stack((size[0]*.53 + zoom*(relative@u), size[1]*.54 - zoom*(relative@v)), axis=1)

    canvas=Image.new("RGB", size, CANVAS)
    draw=ImageDraw.Draw(canvas,"RGBA")
    render=[]
    for index,(mesh,tone) in enumerate(shown):
        alpha=133 if case["control"]!="CUT" and index<hand_count else 255
        flat=project(mesh.vertices)
        face2d=flat[mesh.faces]
        finite=(face2d.max(axis=1)>=-2).all(axis=1)&(face2d.min(axis=1)<=np.asarray(size)+2).all(axis=1)
        if not finite.any():
            continue
        depths=(mesh.triangles_center[finite]-center)@viewer
        norm=mesh.face_normals[finite]
        lit=np.clip(.74+.26*(norm@(.77*viewer+.24*v-.15*u)),.62,1.04)
        shade=np.frombuffer(bytes.fromhex(tone[1:]),dtype=np.uint8)
        data=np.clip(shade*lit[:,None],0,255).astype(np.uint8)
        for depth, p, d in zip(depths,face2d[finite],data):
            render.append((depth,p,(*d,alpha)))
    for _, points, tone in sorted(render, key=lambda item:item[0]):
        draw.polygon([tuple(a) for a in points],fill=tone)
    start=project(contact[None])[0]
    finish=project((contact+out*28.)[None])[0]
    arrow(draw,start,finish)
    x,y=start
    draw.ellipse((x-8,y-8,x+8,y+8),fill="#fff7e9",outline=PICK,width=3)
    return canvas


def table_header(book, y, columns):
    book.rect(13,y-5.7,W-26,8.1,MIST)
    for x,value in columns:
        book.txt(x,y,value,9,BOLD,INK)


def case_margin(row):
    return "Hold" if not row["passed"] else f"{row['nearest']['gapMm']:.2f} mm"


def red_page(book, reg, report):
    book.start("01 / Red peels","Hook the lower and upper peels",
               "The translucent glove shows the hook position. Use the free textile edge with the index pad and keep the thumb open.")
    reports=report["controls"]
    y=54
    for ii,kind in enumerate(("G54","G53")):
        data=next(d for d in reports if d["mark"]=="43" and d["hand"]=="left" and d["control"]==kind)
        x=13+ii*97.5
        label="Lower red peel" if kind=="G54" else "Upper red peel"
        book.txt(x,y,f"{kind}   /   {label}",11,BOLD,RED)
        book.image(image(reg,data),x,y+4,92.,72.)
        book.txt(x+3,y+81,f"Ring marks the {data['releaseWebId']} free edge.",8.7,BOOK,SOFT)
    table_header(book,145,((16,"SHELL"),(49,"LOWER LEFT / RIGHT"),(123,"UPPER LEFT / RIGHT")))
    for i,mark in enumerate(("43","46")):
        at=156+10*i
        book.txt(16,at,f"Mark {mark}",9.4,BOLD,INK)
        for j,kind in enumerate(("G54","G53")):
            margins=[case_margin(next(d for d in reports if d["mark"]==mark and
                                     d["hand"]==side and d["control"]==kind)) for side in ("left","right")]
            book.txt((49,123)[j],at," / ".join(margins),9.4,BOOK,INK)
        book.line(13,at+3,W-13,at+3,.20,RULE)
    book.note(176,"Lower pair first",
              "With a helper supporting the chest and power disconnected, hook both G54 webs first, then "
              "both G53 webs. Draw the supported front straight away. The diagrams show the left-side "
              "contact position. Mirror it for the right side.",31.)
    book.note(215,"Practice the approach on the mock-up",
              "The checks begin with the hook already formed 25 mm ahead of the web. Arm travel from rest, "
              "opening the fingers, pressure and peel force remain physical trials. Stop at bind or strain.",29.)


def plug_page(book, reg, report):
    book.start("02 / Exposed chest plug","Withdraw the USB plug by its head",
               "Backup trial with the front peeled away and the light bib supported. Use the right hand from the marked alignment.")
    data=[d for d in report["controls"] if d["control"]=="CUT"]
    book.image(image(reg,data[0],(800,620)),13,52,116,90)
    book.rect(135,52,W-148,90,MIST)
    book.txt(140,62,"EXPOSED USB HEAD",9,BOLD,COOL,maxw=W-157)
    book.para(140,72,"The dot marks the molded head. Follow the arrow along the socket axis.",
              W-158,9.5,4.6,INK)
    book.para(140,99,"The plug gauge is 18 × 12 × 29 mm. Measure the actual part before the dead test.",
              W-158,9.5,4.6,INK)
    book.para(140,124,"The checked withdrawal is 20 mm.",W-158,9.4,4.6,SOFT)
    table_header(book,151,((16,"SHELL"),(59,"RIGHT GLOVE"),(116,"APPROACH / WITHDRAWAL")))
    for i,row in enumerate(data):
        y=162.+10.*i
        book.txt(16,y,"Mark "+row["mark"],9.4,BOLD,INK)
        book.txt(59,y,case_margin(row),9.4,BOOK,INK)
        book.txt(116,y,f"{row['approachMm']:.0f} mm / {row['modeledStrokeMm']:.0f} mm",9.4,BOOK,INK)
        book.line(13,y+3,W-13,y+3,.20,RULE)
    book.note(184,"Test the real unplugging grip",
              "Support the bank with the other hand or a helper. With power disconnected, grip the molded "
              "head and draw it along the port axis. Keep slack on the soft bib and leave the lamps and "
              "leads with the wearer as the front comes away.",32.)
    book.note(224,"Check the release before powered wear",
              "The model covers the right hand at the cleared bib. A gloved test from normal standing, a "
              "closed-front cutoff, actual plug force and body clearance through the whole approach remain "
              "pending.",27.)


def bench_page(book, reg, report):
    book.start("03 / Glove bench","Thread, curl and check the reach",
               "Thread the flat ribbon before the first glove trial. Use a dead bank and confirm the four peel positions.")
    form=report["forms"]["fitted"]
    fixtures=("C-D51-L","C-D53-L","C-D83-L")
    for i,key in enumerate(fixtures):
        x=14+i*64.
        book.rect(x,49,61,69,MIST)
        book.txt(x+30.5,58,key,10,BOLD,INK,"center")
        p=reg.parts[key].mesh.metadata["outline"]
        lo_x,lo_y,hi_x,hi_y=p.bounds
        zoom=min(37/(hi_x-lo_x),48/(hi_y-lo_y))
        xy=np.array([x+30.5,89.])
        center=np.array([(hi_x+lo_x)/2,(hi_y+lo_y)/2])

        def chart(vertices):
            return (np.asarray(vertices) - center) * np.array([zoom,-zoom]) + xy

        book.poly(chart(p.exterior.coords),RED,.3,True,PINK)
        for loop in p.interiors:
            book.poly(chart(loop.coords),COOL,.3,True,WHITE)
        slots=form["ribbons"]["plates"][key]["slots"]
        if len(slots)==2:
            a,b=map(chart,[r["uv"] for r in slots])
            book.line(a[0],a[1],b[0],b[1],.7,GOLD)
            for mouth in (a,b):
                book.circle(mouth[0],mouth[1],1.,GOLD,GOLD,.25)
    book.para(14,128,"Thread out through the first slot and back under the second. "
              "Keep both ends on the same removable dorsal tab and leave the finger pad open. "
              "The charts illustrate the ribbon route.",W-28,9.6,4.6,SOFT)
    table_header(book,151,((16,"FORM"),(56,"RIBBON SLOTS"),(115,"FINGER AND WRIST SCREEN")))
    for i,(label,row) in enumerate(report["forms"].items()):
        y=163.+10.*i
        pairs=row["ribbons"]["plates"].values()
        count=sum(len(q["slots"]) for q in pairs)
        book.txt(16,y,label.title(),9.4,BOOK,INK)
        book.txt(56,y,f"{count} / 56   at 4.05 × 0.76 mm",9.4,BOOK,INK)
        okay=all(not m["contacts"] for m in row["motion"].values()) and not row["adjacent"]["intersections"]
        book.txt(115,y,"Clear at sampled positions" if okay else "Check recorded contacts",
                 9.4,BOOK,INK)
        book.line(13,y+3,W-13,y+3,.20,RULE)
    book.check(15,193,"Ribbon threads by hand and releases cleanly.")
    book.check(15,205,"Glove opens and closes without rubbing or trapping a pad.")
    book.check(15,217,"All four red peels and the exposed chest plug are accessible.")
    book.note(228,"Keep the paper trial with the actual glove",
              "Confirm comfort, full hand lift-off, movement in the real cloth and slack at both wrist plugs. "
              "Pause on contact, restricted movement or loose fabric near a release.",25.)


def build(reg, report, path):
    stamp=report["shapeId"][:10].upper()
    book=Book(path,"Hand controls and release setup","C1 hand controls",
              footer=f"LOCAL FITTING   /   SHAPE {stamp}   /   DIMENSIONS IN MM")
    red_page(book,reg,report)
    plug_page(book,reg,report)
    bench_page(book,reg,report)
    book.save()
