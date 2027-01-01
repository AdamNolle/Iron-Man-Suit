"""Create full-size bench gauges and the traceable measurement recheck packet."""
from __future__ import annotations

import json
from collections import defaultdict

import numpy as np
import trimesh
import shapely
from PIL import Image

from assembly import assembly, movement
from controls import route
from fitting import PRIVATE, OUT, SIDES
from geometry import MARKS
from hardware import RAIL
from paper import Book, W, INK, RED, COOL, GOLD, RULE, BOOK, BOLD, SOFT, MIST, PINK, WHITE
from visibility import inspect


def num(n):
    if n is None:
        return "Open"
    return f"{n:.4f}".rstrip("0").rstrip(".")


def silhouette(mesh,axes,datum):
    # Project actual triangles. Retain the apertures and ignore projected edge slivers.
    verts=mesh.vertices-np.asarray(datum)
    triangles=verts[:,axes][mesh.faces]
    shapes=shapely.polygons(triangles)
    shapes=shapes[shapely.area(shapes)>1e-7]
    return shapely.union_all(shapes,grid_size=.001)


def show_shape(book,shape,origin,colors=(INK,MIST),direction=(1,-1),min_area=.5):
    for poly in shapely.get_parts(shape):
        if poly.area<min_area:continue
        book.poly(origin+np.array(poly.exterior.coords)*direction,colors[0],.27,True,colors[1])
        for hole in poly.interiors:
            if shapely.Polygon(hole).area<min_area:continue
            book.poly(origin+np.array(hole.coords)*direction,colors[0],.34,True,WHITE)


def slice_lines(book,mesh,axes,datum,line_axis,offset,origin,color,t=.27):
    normal=np.eye(3)[line_axis]
    lines=trimesh.intersections.mesh_plane(mesh,normal,np.asarray(datum)+normal*offset)
    for l in lines:
        p=origin+(l-datum)[:,axes]*[1,-1]
        book.line(*p[0],*p[1],t,color)


def open_span(reg):
    edges=[]
    for sign,side in SIDES.items():
        edges.append(min((p.mesh.copy().apply_transform(movement(reg,p))).vertices[:,0].min()
                         if sign>0 else -(p.mesh.copy().apply_transform(movement(reg,p))).vertices[:,0].max()
                         for p in reg.parts.values() if p.movement=="wing" and p.side==side))
    return sum(edges)


def preflight(b,reg,span,cells):
    f=reg.fit
    m=f.mm
    report=f.report()
    b.start("00   /   First fitting","Start with a paper fitting",
            "Both marks use the same provisional body and openings. These bench sheets keep recorded dimensions, scan estimates and design allowances separate.",scale=True)
    b.note(51,"Print one sheet first",
           "Use US Letter at actual size. Disable Fit, Shrink and borderless expansion. Measure the 100 mm scale in both directions. Reprint if either is off by more than 0.5 mm.",25)
    b.line(16,86,16,186,.34,INK)
    for k in range(11):b.line(16,86+10*k,20 if k%5==0 else 18.5,86+10*k,.22,INK)
    b.txt(13,192,"100 mm",8,BOLD)
    for i,(title,note) in enumerate([
        ("01   Check the fitting record","Update conflicting values in a new copy of the workbook. Keep the original. Record a second reading with the actual base layer, then repeat while moving."),
        ("02   Make soft trials","Trace the head, arms, hands and shoes. Build an open cardboard torso. Check sight, breathing, hearing, seated access and quick removal before printing wearable sections."),
        ("03   Try the hinges and releases","Use the small MK3S+ samples first. Take measurements from the purchased hardware. Test an empty, securely anchored stand and a loaded dummy with a helper."),
        ("04   Commit one region at a time","Complete one raw section, move through its useful range, remove it, then check both neighbors. Resolve rubs before painting. Recheck every joint after the coating cures.")
    ]):
        y=89+i*30
        b.txt(31,y,title,12,BOLD)
        b.para(31,y+6.4,note,W-45,10,4.8,SOFT)
    share=100*report["estimated_vertices"]/report["reference_vertices"]
    b.note(211,"Why the shell is provisional",
           f"Scaled the smooth Y-up scan by {f.scale_scan:.5f}. Its color coding marks about {share:.1f}% of vertices as estimated. The neutral arm pose and head centering are derived. A gap check cannot validate real padding, cords, joint centers, comfort or release.",31)
    b.txt(13,251,"Fitting date _____________________   Checked by ______________________   Revision ___________",9.6,BOOK,SOFT)
    b.start("01   /   Recheck","Measurements to resolve",
            "Values on the left are from the original workbook. Add rechecks on the right. Blank eyewear fields are intentional for this build.")
    rows=[
        ("waist_seated",f"Standing waist {num(m['waist_loop'])}. Remeasure the entire seated loop over the base layer."),
        ("shoulder_span",f"Shoulder tip to tip, joint landmarks. The rig uses {2*f.shoulder:.1f} pending confirmation."),
        ("upper_arm_left","Shoulder pivot to elbow center, outside the relaxed upper arm."),
        ("upper_arm_right","Repeat on the other side. Mark the same joint centers first."),
        ("forearm_left","Elbow center to wrist crease. Compare the two segments to the total reach."),
        ("forearm_right","Use matching landmarks. Verify straight and bent elbows."),
        ("ankle_width_left","Across both ankle bones. Check shoe collar clearance separately."),
        ("ankle_width_right","Use a pair of parallel cards for the outside width."),
        ("chin_depth",f"Back to nose {num(m['nose_depth'])}. Use the same rear reference plane for the chin."),
        ("talk_height",f"Closed height {num(m['head_height'])}. Check crown to chin while speaking."),
        ("palm_length_left",f"Hand {num(m['hand_length_left'])}, middle finger {num(m['middle_length_left'])}. Confirm the crease used."),
        ("front_waist",f"Back {num(m['back_waist'])}, side {num(m['side_waist_left'])}. Mark one waist level on all four sides."),
        ("ankle_height_left","Check the ankle landmark barefoot and again standing in the actual trainers.")
    ]
    b.rect(13,49,W-26,8,MIST)
    for x,title in [(15,"CELL"),(34,"WORKBOOK FIELD"),(92,"READING"),(113,"CHECK"),(136,"CONFIRM")]:
        b.txt(x,54.4,title,8.2,BOLD,SOFT)
    for i,(k,detail) in enumerate(rows):
        y=62+13.3*i
        c=cells[k]
        b.txt(15,y,c["sheet"][:2]+" / "+c["address"],8.4,BOLD,RED,maxw=18)
        b.txt(34,y,c["label"],9.1,BOLD,INK,maxw=55)
        b.txt(110,y,num(m.get(k)),9.4,BOLD,INK,"right")
        b.line(114,y+.25,132,y+.25)
        b.para(136,y-1.1,detail,65,8.1,3.5,SOFT)
        b.line(13,y+8.9,W-13,y+8.9,.17,RULE)
    b.note(235,"Do not size from the seated waist cell","Keep the belt independently adjustable. Resolve arm segments before choosing permanent cuff and elbow positions.",21)
    b.start("02   /   Cross-check","Tape, shape and scan",
            "Compare like levels in the same posture. Scan hulls are convex outlines from narrow height bands. A tape can follow softer tissue and different contours.")
    labels=["Zone","Tape","W × D","Ellipse","Scan W × D","Scan hull","Est. pts*"]
    xx=[15,43,64,101,125,161,184]
    b.rect(13,51,W-26,9,MIST)
    for x,label in zip(xx,labels):b.txt(x,57,label,8.8,BOLD,SOFT)
    for i,r in enumerate(report["sections"]):
        y=68+12*i
        s=r["scan"]
        values=[r["part"],num(r["tape"]),f"{r['width']:.1f} × {r['depth']:.1f}",f"{r['ellipse']:.1f}",
                f"{s['width']:.1f} × {s['depth']:.1f}",f"{s['hull']:.1f}",f"{s['estimated_pct']:.0f}%"]
        for x,val in zip(xx,values):b.txt(x,y,val,9.2,BOOK)
        b.line(13,y+4,W-13,y+4,.2,RULE)
    b.para(13,116,"* Fraction of vertices marked estimated in the scan band. The chest row uses the full-breath tape. Ellipse uses the recorded width and depth. Review large differences before fitting.",W-26,9.3,4.5,SOFT)
    b.txt(13,138,"Joint spacing used for the paper trial",13,BOLD)
    for i,side in enumerate(SIDES.values()):
        a=f.arm_info[side]
        b.txt(13,148+i*8,side.title(),10,BOLD)
        b.txt(36,148+i*8,f"Sheet sum  {a['reported_segment_sum']}       Scan proxy  {a['scan_shoulder_to_wrist_proxy']:.1f}       Trial  {a['upper_mockup']} + {a['lower_mockup']}",10,BOOK)
    b.para(13,166,"The wrist proxy subtracts hand length from the measured reach of the scan. The paper elbow splits that length in the proportion of the sheet segments. It does not establish joint locations.",W-26,9.5,4.8,SOFT)
    b.txt(13,188,"Allowances used in CAD",13,BOLD)
    for i,(title,keys) in enumerate([
        ("Shell / trim",["shell","detail"]),("Liner / ear",["head_liner","ear_gap"]),
        ("Crown / face / jaw",["crown_gap","face_gap","jaw_gap"]),("Torso gap / growth",["torso_gap","torso_growth"]),
        ("Limb gap / growth",["limb_gap","limb_growth"]),("Shoe gap / sole rise",["shoe_gap","sole_rise"])]):
        x=13+(i%2)*99
        y=198+(i//2)*9
        b.txt(x,y,title,9.5,BOLD)
        b.txt(x+85,y," / ".join(num(f.a[k]) for k in keys),10,BOOK,COOL,"right")
        b.line(x,y+3,x+85,y+3)
    b.note(230,"Design inputs only",f"These allowances are separate from the source tape. They vary by station and do not guarantee minimum clearance. The nominal span between moving leaves is {span:.2f} mm before soft guards.",25)


def face_trials(b,reg,vis):
    f=reg.fit
    m=f.mm
    for mark in MARKS:
        mesh=reg.parts[mark+"-H10"].mesh
        front=silhouette(mesh,[0,2],[0,0,f.eye])
        if front.bounds[2]-front.bounds[0]>W-21:raise ValueError("Face trial exceeds Letter width")
        b.start("03   /   Front sight   /   1 : 1",f"Mark {mark}  ·  eye and mouth trial",
                "Flat front projection. Cut the outline and openings in thin card. Red crosses are the provisional pupil centers. Hold in front of the face without touching the eyes.",scale=True)
        center=np.array([W/2,128.])
        show_shape(b,front,center)
        b.line(center[0],46,center[0],252,.15,SOFT,True)
        b.line(12,128,W-12,128,.15,SOFT,True)
        for sign,side in SIDES.items():
            x=W/2+sign*m["pupil_distance"]/2
            b.cross(x,128,RED,2.8)
            b.circle(x,128,1.3,RED)
            b.txt(x,150,"Wearer "+side,8,BOLD,RED,"center")
        b.txt(13,236,"MASK DOWN",8.7,BOLD,RED)
        b.txt(13,241,"Stationary photos",8.8,BOOK,INK)
        b.txt(13,246,"only",8.8,BOOK,INK)
        b.txt(W-13,236,"PUPIL SPACING",8.7,BOLD,COOL,"right")
        b.txt(W-13,241,num(m["pupil_distance"])+" mm",10,BOOK,INK,"right")
    b.start("04   /   Sight   /   Angular plots","Check sight before walking",
        "Each chart shows ideal ray paths through the modeled helmet. Horizontal angles run left to right. Vertical angles run down to up. The cross is the forward direction.")
    b.note(50,"Use the faceplate down only for stationary photos",
           "Remove the faceplate before moving. If the helmet limits sight, hearing or ventilation, take it off too. Keep the eye holes unlit, open and free of mesh. The hand-held lift has no stay.",24)
    palette=np.array([[231,225,216],[219,182,119],[102,155,176],[24,83,100]],dtype=np.uint8)
    for i,mark in enumerate(MARKS):
        y=87+67*i
        b.txt(13,y,"Mark "+mark,13,BOLD)
        for j,(state,caption) in enumerate([("down","Closed"),("lifted","Held up"),("off","Mask removed")]):
            x=13+65*j
            v=vis["marks"][mark][state]
            pixels=palette[np.array(v["bins"])[::-1]]
            image=Image.fromarray(pixels).resize((855,605),Image.Resampling.NEAREST)
            b.image(image,x,y+4,59,42)
            b.cross(x+29.5,y+25,WHITE,2.,.4)
            b.txt(x,y+51,caption,9.5,BOLD)
            vert=v["both"]["vertical"]
            text=f"Both eyes  {vert[0]}° to +{vert[1]}° vertical" if vert else "Forward ray blocked"
            b.txt(x,y+56,text,8.6,BOOK,SOFT)
    for i,name in enumerate(["Blocked","One eye","Both eyes","Both with offsets"]):
        x=13+i*47
        b.rect(x,219,4,4,"#%02x%02x%02x"%tuple(palette[i]))
        b.txt(x+6,222.2,name,8.8,BOOK)
    b.para(13,232,"Probes start near the scan face at workbook pupil spacing. Grid spans ±85° horizontal and ±60° vertical in 1° steps. Dark blue also clears each separate ±5 mm height or depth offset. Results exclude liner pressure, eyelashes, head movement and actual visual ability.",W-26,9.5,4.6,SOFT)
    b.txt(13,253,"Review with a spotter in a clear space. Keep both hands available to take the helmet off.",9.7,BOLD,RED)


def helmet_sections(b,reg):
    f=reg.fit
    level=f.eye+22.
    datum=np.array([0.,f.head_y,level])
    cross=f.body().section(plane_normal=[0,0,1],plane_origin=datum)
    if not cross:raise ValueError("Missing head section")
    contours=[np.array(x) for x in cross.discrete if np.max(abs(x[:,0]))<145]
    skull=max(contours,key=len)
    skull=(skull-datum)[:,:2]*[1,-1]
    # At this station, display the right and left sides each on two sheets.
    # Four quadrants meet at X=0, Y=head center. Both seams have a 16 mm overlap.
    for row in range(2):
        for col in range(2):
            tag=f"{'AB'[row]}{col+1}"
            b.start("05   /   Head band   /   "+tag,"Head section  ·  "+tag,
                    "Arrange A1 and A2 above B1 and B2. Align the crosses in both seams. Blue is the scan, charcoal is the shared shell and red is the closed Mark 46 plate. Front is down.",scale=True)
            center=np.array([173.-col*130,193.-row*136])
            y0=49
            # A2 and B2 extend to the inner registration marks at x = 43.
            x0=17
            b.begin_clip(x0,y0,W-34,201)
            b.poly(center+skull,COOL,.42,True)
            for p in reg.parts.values():
                if p.region!="Helmet" or p.mark=="43":continue
                slice_lines(b,p.mesh,[0,1],datum,2,0,center,RED if p.movement=="visor" else INK,.34)
            b.line(center[0],y0,center[0],249,.16,SOFT,True)
            b.line(x0,center[1],W-x0,center[1],.16,SOFT,True)
            for a,d in [(0,0),(0,90),(0,-90),(-83,0),(83,0)]:
                b.cross(*(center+[a,d]),RED,3)
                b.circle(*(center+[a,d]),2.1,RED,None,.17)
            b.end_clip()
            b.txt(23,244,tag,12,BOLD,RED)
            b.txt(W-17,252,"Eye line + 22 mm   /   Trace the shell, then mock up the padded inner face.",8.3,BOOK,SOFT,"right")
    b.start("06   /   Brow hardware   /   1 : 1","Brow hinge and peel pads",
            "Both suits use the same supports. The left assembly is shown. Mirror the right. Use a straight 3 mm alignment rod on the bench, then remove it and fit two short axles.",scale=True)
    origin=np.asarray(reg.visor_axis)
    for c,angle in enumerate([0,f.a["visor_open_degrees"]]):
        base=np.array([46+110*c,86.])
        b.txt(13+c*100,56,"Closed" if not angle else f"Hand lift   /   {angle}°",11,BOLD)
        for code in ["C-H31-L","C-H32-L"]:
            piece=reg.parts[code]
            h=piece.mesh.copy().apply_transform(movement(reg,piece,angle))
            show_shape(b,silhouette(h,[1,2],origin),base,(INK,MIST) if "31" in code else (COOL,"#DAE8EB"))
        b.cross(*base,RED,3.8)
        b.line(base[0]-8,base[1],base[0]+7,base[1],.18,RED,True)
    b.txt(86,118,"H31   /   fixed to H04",9,BOLD)
    b.txt(86,124,"H32   /   detachable H10 seat",9,BOLD,COOL)
    b.txt(86,130,"H33   /   two separate M3 × 20 pivots",9,BOLD,RED)
    b.txt(86,140,"Side profiles, front toward left",8.7,BOOK,SOFT)
    b.txt(13,166,"Axial stack at the brow centerline",12,BOLD)
    for sign in SIDES:
        for a,d,col in [(8,15,INK),(15.05,15.55,GOLD),(15.6,22.6,COOL),(4,8,SOFT),(22.6,25.1,SOFT)]:
            x=W/2+sign*a
            b.rect(min(x,W/2+sign*d),177,d-a,7,col)
    b.line(W/2-30,180.5,W/2+30,180.5,.27,RED,True)
    b.cross(W/2,180.5,RED,7)
    b.txt(13,180,"Wearer right",9,BOOK,SOFT)
    b.txt(W-13,180,"Wearer left",9,BOOK,SOFT,"right")
    b.para(13,196,"At each side, insert the head from outboard. Stack the 7 mm moving link, 0.5 mm nylon thrust washer and 7 mm fixed cheek. Retain with a low-profile M3 locknut. A 0.6 mm modeled space accepts the washer. The pads face opposite directions.",W-26,9.8,4.7)
    b.para(13,215,"Place the fixed seat across X = 8 to 28 mm from center, from 8 below to 8 above the pivot. Moving seat spans 3 to 22.6 mm from center, 43 to 65 below the pivot. Keep the fitted pad stack compliant. Verify both leaves release together.",W-26,9.8,4.7)
    b.note(232,"No positive latch","Cap the threads. Hold the mask as you lift or peel it. Remove it before moving. If it binds, stop and refit the mock-up. Never use the alignment rod on a person.",23)


def extremities(b,reg):
    f=reg.fit
    for sign,side in SIDES.items():
        info=f.arm_info[side]
        upper,lower=(info[k] for k in ("upper_mockup","lower_mockup"))
        wrist=upper+lower
        divisions=int(np.ceil(wrist/184.))
        for tile in range(divisions):
            start=tile*184
            end=min(wrist,start+201)
            b.start("07   /   Trial arm   /   1 : 1",f"{side.title()} arm  ·  {tile+1} of {divisions}",
                    f"Provisional joint map. Join matching crosses, then check directly over the sleeve. The red line follows the trial axis. Shoulder to elbow {upper} mm. Elbow to wrist {lower} mm.",scale=True)
            x0,y0=103,52
            b.begin_clip(13,y0-2,W-26,205)
            for i in range(start,min(start+208,wrist+1),10):
                y=y0+i-start
                b.line(16,y,26 if i%50==0 else 21,y,.2,SOFT)
                if i%50==0:b.txt(28,y+1.2,i,7.9,BOOK,SOFT)
            for tag in ("U01","U10","E01","F01","F10"):
                key=("46" if tag in ("U10","F10") else "C")+"-"+tag+"-"+side[0].upper()
                if key not in reg.parts:continue
                p=reg.parts[key]
                mesh=p.mesh.copy().apply_transform(np.linalg.inv(f.arm[sign]))
                shape=silhouette(mesh,[0,2],[0,0,0])
                show_shape(b,shape,[x0,y0-start],(COOL if tag[0]=="E" else INK,None),(sign,-1))
            b.line(x0,y0,x0,y0+end-start,.26,RED,True)
            for h,label in [(0,"Shoulder"),(upper,"Elbow"),(wrist,"Wrist crease")]:
                if start<=h<=end:
                    y=y0+h-start
                    b.line(47,y,188,y,.4,RED)
                    b.circle(x0,y,3,RED)
                    b.txt(50,y+5,f"{label}   {h} mm",9.4,BOLD,RED)
            for pos in [start+8,start+192]:
                if (start==0 and pos==8) or pos+5>=wrist:continue
                for x in [45,168]:b.cross(x,y0+pos-start,COOL,2.5)
                b.txt(79,y0+pos-start+1.25,f"Join {pos}",8.4,BOLD,COOL,"center")
            b.end_clip()
            if tile==divisions-1:
                top=y0+(wrist-start)+15
                if top<221:
                    b.note(top,"Report the joints as worn","Mark shoulder, elbow and wrist independently. Keep elbow and wrist creases free. Repeat in a bent pose. The contours are projections, not cutting patterns.",25)
    for sign,side in SIDES.items():
        m=lambda k:f.mm[k+"_"+side]
        label=side[0].upper()
        info=f.arm_info[side]
        wrist=info["upper_mockup"]+info["lower_mockup"]
        b.start("08   /   Hand trace   /   1 : 1",f"{side.title()} hand  ·  crease check",
                "Palm down, fingers toward the title. Trace the actual hand. Mark every bend and the thumb web.",scale=True)
        x0,y0=W/2,251.
        b.line(15,y0,W-15,y0,.26,RED)
        b.line(x0,41,x0,y0,.14,RULE,True)
        b.txt(16,248,"WRIST",8,BOLD,RED)
        b.txt(W-16,248,"TRACE BOTH SIDES",8,BOLD,RED,"right")
        for p in reg.parts.values():
            if p.side!=side or p.region!="Hands" or p.mount not in ("hand","digit"):continue
            mesh=p.mesh.copy().apply_transform(np.linalg.inv(f.arm[sign]))
            shape=silhouette(mesh,[0,2],[0,0,-wrist])
            show_shape(b,shape,[x0,y0],(COOL,MIST),(sign,1))
            if p.mount=="digit":
                x,z=shape.centroid.coords[0]
                b.txt(x0+x*sign,y0+z+1.3,p.id.split("-")[1],7.6,BOLD,COOL,"center")
        b.txt(13,54,"OVERALL",8,BOLD,SOFT)
        b.txt(13,59,f"{num(m('hand_length'))} mm",9,BOOK)
        b.txt(13,66,"WIDTH",8,BOLD,SOFT)
        b.txt(13,71,f"{num(m('palm_width'))} mm",9,BOOK)
        b.para(13,195,"Shift or omit any scale crossing a crease. Keep the tips, thumb web and gripping surfaces clear.",38,8.9,4.4,SOFT)
    for sign,side in SIDES.items():
        get=lambda k:f.mm[k+"_"+side]
        ankle=get("knee_height")-get("shin_length")
        b.start("09   /   Ankle   /   1 : 1",side.title()+" ankle  ·  width trial",
                "Set the shoe on a level surface. Bring two parallel cards to the widest points of the ankle or collar at the same level. Measure between their inside faces without squeezing.",scale=True)
        x0=W/2
        for n in range(19):
            x=x0+(n-9)*10
            b.line(x,54,x,180,.18,RULE)
            if n%2==1:b.txt(x,186,abs(n-9)*10,8,BOOK,SOFT,"center")
        for n in range(13):
            y=59+n*10
            b.line(x0-90,y,x0+90,y,.18,RULE)
        b.line(x0,54,x0,180,.25,COOL,True)
        b.txt(x0,63,"CENTERLINE",8.8,BOLD,COOL,"center")
        b.txt(x0,174,"PLACE EACH CARD ON A VERTICAL LINE",8.5,BOLD,COOL,"center")
        b.para(13,197,f"Sheet knee height minus shin length is {num(ankle)} mm. Recorded ankle height in shoes is {num(get('ankle_height'))} mm. Different baselines can shift the shin termination. Measure the worn crease directly.",W-26,9.5,4.7,SOFT)
        b.txt(13,219,"Ankle width in shoe _________     Collar width _________     Flexed shin-to-collar gap _________",9.6,BOLD)
        b.note(229,"Leave the ankle free","Use the ankle wrap only after a paper flex test. Avoid rigid connections between shoe and shin. Move the foot up, down and to each side, then test toe bend with a spotter.",25)
        length=get("shoe_length")
        width=get("shoe_width")
        crease=get("bend_set")
        peak=get("instep_set")
        for n,tag in enumerate(("heel","toe")):
            start=0 if not n else 148
            b.start("10   /   Trainer   /   1 : 1",f"{side.title()} shoe  ·  {tag}",
                "Set the toe toward the title. Match the 168 mm registration marks. Trace the real outsole with the heel at zero. Confirm the flex band while wearing the actual trainer.",scale=True)
            y0=249+start
            b.begin_clip(13,50,W-26,206)
            for mm in range(0,int(length)+1,10):
                y=y0-mm
                b.line(14,y,23 if mm%50==0 else 19,y,.2,INK)
                if not mm%50:b.txt(25,y+1.3,mm,8.2,BOOK,SOFT)
            b.line(x0,y0-length,x0,y0,.22,SOFT,True)
            for dx in (-width/2,width/2):b.line(x0+dx,y0-length,x0+dx,y0,.23,RULE,True)
            b.rect(x0-72,y0-crease-7,144,22,PINK)
            for mm,cap in [(0,"Heel  /  0"),(length,"Toe"),(crease,"Bend"),(peak,"Peak")]:
                y=y0-mm
                b.line(x0-72,y,x0+72,y,.3,RED)
                b.txt(x0-71,y-2.2,cap+("   "+num(mm)+" mm" if mm else ""),9,BOLD,RED)
            for x in (x0-75,x0+75):
                b.cross(x,y0-168,COOL,3)
            b.txt(x0,y0-168-2,"Join 168",8.5,BOLD,COOL,"center")
            b.end_clip()
            if not n:
                b.para(57,151,f"Measured width  {num(width)} mm\nHeel width  {num(get('heel_width'))} mm\nProvisional sole rise  {num(f.a['sole_rise'])} mm",102,9.4,5.4,SOFT)
            else:
                b.para(57,115,"Shade shows the provisional center gap between O03 and O01. Follow the shoe bend. Keep elastic, adhesive and armor off all tread.",99,9.4,5.2,SOFT)


def mechanics(b,reg,span):
    f=reg.fit
    for i in range(3):
        start=i*165
        b.start("11   /   Open back   /   1 : 1",f"Moving leaves  ·  {i+1} of 3",
                "Join the three sheets horizontally on both pairs of crosses. Trace to board and cut two separate movable card edges. Never put a rigid closed template over a person.",scale=True)
        x0=25-start
        y=119
        b.begin_clip(13,56,W-26,117)
        b.rect(x0-16,62,16,102,PINK)
        b.rect(x0+span,62,16,102,PINK)
        for k in [0,span]:
            b.line(x0+k,62,x0+k,164,.66,RED)
        b.line(x0-13,y,x0+span+12,y,.24,INK)
        for k in range(0,int(span),5):
            x=x0+k
            b.line(x,y,x,y-(8 if not k%50 else 4 if not k%10 else 2),.19,SOFT)
            if not k%50:b.txt(x,y+7,k,8.4,BOLD,INK,"center")
        for k in [165,330]:
            for h in [69,159]:
                b.cross(x0+k,h,COOL,3.8)
                b.circle(x0+k,h,2.4,COOL)
            b.txt(x0+k,83,f"Join {k}",8,BOLD,COOL,"center")
        b.line(x0+span/2,76,x0+span/2,149,.22,RED,True)
        b.txt(x0+span/2,74,"MIDPLANE",8.4,BOLD,RED,"center")
        b.txt(x0+span-3,y+7,f"{span:.2f}",8.4,BOLD,RED,"right")
        b.end_clip()
        b.txt(13,181,f"Open leaves   {span:.2f} mm   /   {f.a['rear_open_degrees']}°",13,BOLD)
        b.para(13,190,"This is the minimum horizontal separation between the moving left and right assemblies, including the screw envelopes. It excludes fixed hardware, wearer motion and anything soft. It is not the usable width of a complete doorway.",W-26,10,5,SOFT)
        b.txt(13,214,"After guards __________     After pads __________     Smallest actual passage __________",9.6,BOLD)
        b.note(225,"Try the entry motion in soft materials first","Keep the rear open. Tape cards to flexible supports at the actual heights. With a spotter and no power, test the shoulder path, a slow turn, a stop midway and the front emergency release.",26)

    metal=trimesh.load_mesh(RAIL)
    bb=metal.bounds
    outline=silhouette(metal,[0,1],bb[0])
    if not np.allclose(metal.extents[:2],[25,300]):raise ValueError("A1 orientation changed")
    for i in range(2):
        d=i*140
        b.start("12   /   A1   /   1 : 1","Rail template  ·  "+("lower half" if not i else "upper half"),
                "Use the Fusion A1 drawing as the manufacturing reference. Match the overlap crosses. Paper and the printed jig are checks only. Confirm every hole against the hinges in hand.",scale=True)
        x0=51.
        y0=244+d
        b.begin_clip(13,55,W-26,198)
        show_shape(b,outline,[x0,y0])
        for h in (12,32,46.5375,81.4625,218.5375,253.4625):
            b.cross(x0+12.4625,y0-h,RED,2.8)
            b.line(x0+25,y0-h,90,y0-h,.16,SOFT)
            b.txt(92,y0-h+1.15,num(h),9.3,BOLD,RED)
        for h in (150,278):
            b.cross(x0+12.5,y0-h,COOL,2.7)
            b.txt(80,y0-h+1.2,f"Slot  {h}",9.2,BOLD,COOL)
        for h in [145,175]:
            b.cross(x0-10,y0-h,RED,3.2)
            b.txt(x0-15,y0-h+1.2,num(h),8.5,BOOK,RED,"right")
        b.end_clip()
        b.txt(116,67,"4 identical strips",13,BOLD)
        b.para(116,76,"300 × 25 × 3 mm aluminum. Round the outside corners R3.5 and ease all cut edges, holes and slots before threading webbing.",82,9.6,4.7,SOFT)
        b.txt(116,111,"6 × Ø4.5 mm",11,BOLD)
        b.para(116,118,"Hole row 12.4625 mm from the barrel-side edge. All Y stations rise from the control end. Place a 5 mm gap from the hinge axis to the nearest rail edge.",82,9.5,4.7,SOFT)
        b.txt(116,156,"2 × 4.8 × 28 mm",11,BOLD)
        b.para(116,163,"Slots are centered across the 25 mm strip. Thread 25 mm tongues. Reject any part that cuts, pinches or permanently creases the webbing.",82,9.5,4.7,SOFT)
        b.para(116,199,"The 12 and 32 holes are at the bottom. Stationary G01 sits outboard and moving G02 sits toward the spine. Mirror on the opposite side.",81,9.5,4.7,SOFT)
        b.txt(116,237,"Verify 34.925 mm leaf pitch.",9.6,BOLD,RED)

    for opening in (True,False):
        label="Open" if opening else "Close"
        b.start("13   /   Actuation   /   1 : 1",label+" line  ·  wearer left",
                "Plan view from above. The top of this drawing points toward the back. Mirror across the center of the suit for the right door. Use the diagram to mark a bench fixture.",scale=True)
        x0,y0=112,141
        pulls=[route(f,opening,angle) for angle in [0,f.a["rear_open_degrees"]]]
        center=[42,42] if opening else [-42,-48]
        b.begin_clip(13,49,W-26,190)
        b.line(x0-84,y0,x0+59,y0,.27,RULE)
        b.line(x0,y0-87,x0,y0+87,.17,RULE,True)
        b.circle(x0,y0,4.35,INK,MIST)
        b.cross(x0,y0,INK,6)
        b.circle(x0+center[0],y0-center[1],5.5,INK,MIST)
        b.circle(x0+center[0],y0-center[1],2.3,INK)
        for p,col in zip(pulls,(RED,COOL)):
            eye=p.cord[0,:2]
            end=eye*[1,-1]+[x0,y0]
            b.line(x0,y0,*end,.5,col,True)
            b.circle(*end,1.35,col,WHITE)
            pts=p.cord[:,:2]*[1,-1]+[x0,y0]
            b.poly(pts,col,.48)
        b.poly(pulls[0].sleeve[:,:2]*[1,-1]+[x0,y0],INK,.78)
        b.end_clip()
        b.txt(15,60,"LEAF AT ZERO",8.6,BOLD,RED)
        b.txt(15,67,"LEAF AT FULL OPEN",8.6,BOLD,COOL)
        b.txt(15,74,"DASH   /   ARM",8.6,BOLD,SOFT)
        b.txt(15,81,"Sleeve continues off sheet",8.4,BOOK,SOFT)
        b.txt(120,149,"Hinge axis",8.6,BOLD,INK)
        b.txt(15,203,"LOWER TRACK" if opening else "UPPER TRACK",8.6,BOLD,SOFT)
        travel=abs(pulls[1].length-pulls[0].length)
        b.txt(15,210,f"Stroke  {travel:.2f} mm",13,BOLD,RED)
        sleeve=np.linalg.norm(np.diff(pulls[0].sleeve,axis=0),axis=1).sum()
        b.txt(15,217,f"Sleeve  ≈ {sleeve:.1f} mm",9.6,BOOK)
        b.para(15,225,f"Roller center ({center[0]}, {center[1]}) from the axis. Roller OD 11, bore 4.6. Use {'G05 / G07 and the ribbed G51' if opening else 'G06 / G08 and the smooth G52'}.",68,8.9,4.1,SOFT)
        b.para(132,197,f"Allow {np.linalg.norm(pulls[0].tail[-1]-pulls[0].tail[0])+6:.1f} mm from sleeve to parked tab. Use the carrier cut list. Give the other line full return travel. Guard every lead and pocket the slack separately.",67,9.1,4.5,SOFT)

    b.start("14   /   Light covers   /   1 : 1","Opal sheet and face insert",
            "Cut only from the verified sheet stock. Check the actual pocket and a scrap sample before cutting all pieces. Opal material is 2 mm thick. Keep mating and optical faces bare.",scale=True)
    b.circle(50,90,27.5,INK,MIST)
    b.cross(50,90,COOL)
    b.txt(50,126,"C-R03   /   Ø55   /   1 piece",9.6,BOLD,INK,"center")
    for j in range(2):
        b.circle(126+43*j,90,13,INK,MIST)
        b.cross(126+43*j,90,COOL)
    b.txt(149,112,"C-D12   /   Ø26   /   2 pieces",9.5,BOLD,INK,"center")
    p=reg.parts["46-R11"]
    shape=silhouette(p.mesh,[0,2],[0,0,f.reactor])
    show_shape(b,shape,[50,173])
    b.cross(50,173,COOL)
    b.txt(50,206,"46-R11   /   1 piece",9.5,BOLD,INK,"center")
    b.txt(96,147,"One shared ring",12,BOLD)
    b.para(96,156,"The round opal disc remains on both marks. The trapezoid is an additional mask insert, used only on Mark 46. Face its wider edge up. Attach only at the outer lip and leave the service fasteners accessible.",100,9.8,4.8,SOFT)
    b.note(222,"Bench test with a diffuser installed","Verify cable clearance, retention, brightness and temperature off the body. Separate the power bank before opening a module. Do not shine a bare LED array into anyone’s eyes.",27)


def record(b,reg,cells):
    groups=defaultdict(list)
    for key,row in cells.items():
        groups[row["sheet"]].append((key,row))
    for name,entries in groups.items():
        for start in range(0,len(entries),22):
            sub=entries[start:start+22]
            b.start("15   /   Fitting log",name+("  ·  continued" if start else ""),
                    "These are the original recorded measurements. Use the two blank columns for independent readings. Date and sign each sheet before updating a separate workbook copy.")
            b.rect(13,50,W-26,8,MIST)
            for x,label in zip([14,32,122,150,179],["CELL","DESCRIPTION","ORIGINAL","CHECK 1","CHECK 2"]):
                b.txt(x,55.4,label,8.4,BOLD,SOFT)
            for i,(key,row) in enumerate(sub):
                y=64+8*i
                v=reg.fit.mm.get(key)
                b.txt(14,y,row["address"],9,BOLD,RED)
                b.txt(32,y,row["label"],9.5,BOOK,INK,maxw=86)
                b.txt(141,y,num(v) if v or not key.startswith("frame_") else "No glasses",9.4,BOLD,INK if v else SOFT,"right",22)
                b.line(148,y+.3,172,y+.3)
                b.line(177,y+.3,201,y+.3)
                b.line(13,y+2.25,143,y+2.25,.13,RULE)
            b.txt(13,248,"Date _________________________   Checked by ________________________________   In mm",9.6,BOOK,SOFT)
    b.start("16   /   Decision record","Release the next stage",
            "A completed digital check says where to try the mock-up. Advance only after the actual wearer and helper can repeat the corresponding check without distress or obstruction.")
    for i,(label,checks) in enumerate([
        ("Paper and fabric",["Repeat shoulder, arm, hand and ankle checks. Mark all crease positions on the base layer.",
             "Fit the adjustable belt standing and seated. Reserve its tails until the waist is remeasured.",
             "Check breathing, sight, hearing, scalp pressure and peel-away mask removal."]),
        ("Stand and manual release",["Test the empty, anchored stand and both doors under dummy load. Cover every pinch point.",
             "Use a helper for first wear. Try each red escape pull with the other hand occupied.",
             "Repeat with power disconnected and a simulated jam on a dummy. Exit clear of loose cable."]),
        ("First raw region",["Fit a single region and its neighbors. Mark contact, inspect straps and retest while moving.",
             "Check the front apron independently. Remove the hip belt and power before a seated trial.",
             "Test finish coupons, clips, hole card and seam gauge. Keep interfaces and vents bare."]),
        ("After finishing",["Confirm every coating is fully cured. Recheck fasteners, motion, fit and manual release.",
             "Bench test lighting and cutoff. Repeat release with full outfit, gloves and a spotter.",
             "Stop for poor visibility, discomfort, heat or snagging. Use a helper until release is reliable."])
    ]):
        y=56+47*i
        b.txt(13,y,label,12.5,BOLD,RED)
        for j,item in enumerate(checks):b.check(13,y+9+8.7*j,item,189)
        b.line(13,y+36,W-13,y+36)
    b.txt(13,249,"Next section ____________________________    Witness ________________________    Date __________",9.6,BOOK)


def main():
    reg=assembly()
    cells=json.loads((PRIVATE/"cell-map.json").read_text(encoding="utf8"))
    span=open_span(reg)
    vis=inspect(reg)
    (OUT/"visibility.json").write_text(json.dumps(vis,separators=(",",":")),encoding="utf8")
    b=Book(OUT/"Fit-check.pdf","Mark 43 and 46 · Local paper fitting","Mark 43 / 46    •    Paper fitting")
    preflight(b,reg,span,cells)
    face_trials(b,reg,vis)
    helmet_sections(b,reg)
    extremities(b,reg)
    mechanics(b,reg,span)
    record(b,reg,cells)
    b.save()


if __name__=="__main__":
    main()
