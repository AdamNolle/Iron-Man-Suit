"""Create full-size bench gauges and the traceable measurement recheck packet."""
from __future__ import annotations

from argparse import ArgumentParser
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import trimesh
import shapely
from shapely.affinity import scale as scale_shape
from PIL import Image

from assembly import assembly, movement
from controls import route
from entry import ANCHOR, HOLD, START, grip_path
from fitting import PRIVATE, OUT, SIDES
from geometry import BOTH, MARKS
from hardware import hand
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
            "C1 paper-first fitting for both marks. Use the workbook to set the fit. Scan estimates and CAD allowances stay separate.",scale=True)
    b.note(51,"Print one sheet first",
           "Use US Letter at actual size. Disable Fit, Shrink and borderless expansion. Measure the 100 mm scale in both directions. Reprint if either is off by more than 0.5 mm.",25)
    b.line(16,86,16,186,.34,INK)
    for k in range(11):b.line(16,86+10*k,20 if k%5==0 else 18.5,86+10*k,.22,INK)
    b.txt(13,192,"100 mm",8,BOLD)
    for i,(title,note) in enumerate([
        ("01   Check the fitting record","Keep the original workbook. Record repeat readings on the base layer in a separate copy. Hold the seated waist size open until measured again."),
        ("02   Make the paper and soft trials","Check shoulder, arm and ankle sheets before printing armor or joint samples. Trace head, hands and shoes. Check sight, breath, hearing and seated reach in the open paper torso."),
        ("03   Try the tool-free closures","Use card and removable fabric first. With a helper, rehearse the folded carry tabs and four front peels on a padded dummy. Then check the small printed joint gauges by hand."),
        ("04   Fit one raw region at a time","Check motion and removal with both neighboring pieces. Keep ports, sliding faces and outlines free of finish. Repeat the hand-release checks after finishing.")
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
    b.note(235,"Hold the seated waist size","Keep the hip belt adjustable with usable tails. Resolve the shoulder and arm landmarks before fixing cuff and elbow positions.",21)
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
    b.para(13,166,"Both trial segments use the workbook directly. Use the scan to compare body shape. The neutral display registers the wrist to the two workbook lengths. Confirm both landmarks and shoulder placement on paper before printing.",W-26,9.5,4.8,SOFT)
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


def tape_contours(b, fit):
    """Quarter sections compare two interpretations without changing any fit value."""
    from scipy.optimize import brentq
    from fitting import ellipse_length
    notes = {
        "Chest":("Use the full-inhale loop and the width and depth at the same height. Confirm the shirt light and both front releases have room.", "Breathe in fully"),
        "Waist":("Check at one marked level. Keep the belt adjustable. Record a new full seated circumference separately on the fitting record.", "Stand, then sit"),
        "Hips":("Check the fullest level over the intended base layer. Remove loose shorts first. Check the seat transfer again after the belt is off.", "Level the tape"),
    }
    for r in fit.report()["sections"]:
        name=r["part"]
        if name not in notes:continue
        data,advice=notes[name]
        width,depth,loop=r["width"],r["depth"],r["tape"]
        alt=brentq(lambda w:ellipse_length(w,depth)-loop,1.,loop) if ellipse_length(1.,depth)<loop else None
        y0,x0=252.,21.
        large=max(width,alt or 0.)/2
        span=depth/2
        scale=1. if large<=232.8 and span<=158. else min(.5,224./large,155./span)
        size="1 : 1" if scale==1 else f"{100*scale:.1f}%"
        b.start("02   /   Quarter sections     "+size,"",scale=True,bookmark=name+" quarter section")
        b.txt(W-13,32,name+" check",18,BOLD,INK,"right",maxw=85)
        b.para(120,40,"One quarter of the section. Depth runs to the right. Half-width runs up the vertical axis.",W-133,9.5,4.6,SOFT)
        b.txt(120,61,advice,10,BOLD,RED)
        b.para(120,67,data,W-133,9.2,4.25,SOFT)
        b.line(x0,y0,x0,y0-scale*large,.28,INK)
        b.line(x0,y0,x0+scale*span,y0,.28,INK)
        for q in np.arange(0,scale*large+.01,10):
            b.line(x0-2,y0-q,x0+2,y0-q,.18,INK)
        for q in np.arange(0,scale*span+.01,10):
            b.line(x0+q,y0-2,x0+q,y0+2,.18,INK)
        angles=np.linspace(0,np.pi/2,181)
        for value,color,dash in [(width,INK,False),(alt,RED,True)]:
            if value is None:continue
            x=x0+scale*span*np.sin(angles)
            y=y0-scale*value/2*np.cos(angles)
            b.poly(np.c_[x,y],color,.52,dash=dash)
            b.circle(x0,y[0],1.3,color,WHITE,.4)
        b.txt(31,154,"FULL MEASUREMENTS   /   mm",9.2,BOLD,SOFT)
        b.line(31,163,40,163,.55,INK)
        b.txt(43,164,"Recorded spans",10.5,BOLD,INK)
        b.txt(31,172,f"Width {width:.1f}   /   depth {depth:.1f}",9.4,BOOK,INK)
        b.txt(31,179,f"Ellipse {r['ellipse']:.1f}",9.4,BOOK,INK)
        b.line(31,188,40,188,.55,RED,True)
        b.txt(43,189,"Same depth and tape",10.5,BOLD,RED)
        b.txt(31,197,f"Recorded loop {loop:.1f}",9.4,BOOK,INK)
        b.txt(31,204,(f"Implied width {alt:.1f}" if alt is not None else "Check the recorded depth"),9.4,BOOK,INK)
        b.para(31,216,"An ellipse is a comparison only. These lines exclude ease, padding and rigid parts. Keep both readings until the repeat fitting.",77,9.4,4.6,SOFT)
        b.txt(31,244,"CHECK AGAIN     ______________________",8.1,BOLD,SOFT)


def face_trials(b,reg,vis):
    f=reg.fit
    m=f.mm
    for mark in MARKS:
        mesh=reg.parts[mark+"-H10"].mesh
        front=silhouette(mesh,[0,2],[0,0,f.eye])
        # Never scale the drawing or clip the 100 mm ruler.
        eye_y=137.5
        x0,z0,x1,z1=front.bounds
        if x0+W/2<8 or W/2-x1<8 or eye_y-z1<39 or eye_y-z0>260:
            raise ValueError("Tile the eye template. Never scale it to fit Letter.")
        b.start("03   /   Front sight   /   1 : 1",f"Mark {mark}  ·  visor sight trial",
                "Cut card at 100%. Red crosses mark pupils. No glasses. Keep clear of eyes. Omit H16–H18.",scale=True)
        center=np.array([W/2,eye_y])
        show_shape(b,front,center)
        b.line(center[0],46,center[0],252,.15,SOFT,True)
        b.line(12,eye_y,W-12,eye_y,.15,SOFT,True)
        for sign,side in SIDES.items():
            x=W/2+sign*m["pupil_distance"]/2
            b.cross(x,eye_y,RED,2.8)
            b.circle(x,eye_y,1.3,RED)
            b.txt(x,eye_y+24,"Wearer "+side,8,BOLD,RED,"center")
        b.txt(13,236,"MASK DOWN",8.7,BOLD,RED)
        b.txt(13,241,"Stationary photos",8.8,BOOK,INK)
        b.txt(13,246,"only",8.8,BOOK,INK)
        b.txt(W-13,236,"PUPIL SPACING",8.7,BOLD,COOL,"right")
        b.txt(W-13,241,num(m["pupil_distance"])+" mm",10,BOOK,INK,"right")
    b.start("04   /   Sight   /   Angular plots","Check sight before walking",
        "Each chart shows ideal ray paths through the modeled helmet. Horizontal angles run left to right. Vertical angles run down to up. The cross is the forward direction.")
    b.note(50,"Use the faceplate down only for stationary photos",
           "Remove both complete H16–H18 sets before fitting. Leave sight openings empty and unlit. Remove the faceplate before moving. Take off the helmet if it limits vision, hearing or breathing.",24)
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


def ear_trials(b,reg):
    """Plot true side projections against two measured rear and crown datums."""
    from helmet import head_envelope
    f=reg.fit
    m=f.mm
    rear=head_envelope(f)[1]-f.a["head_liner"]
    crown=f.eye+m["eye_drop"]
    records={}
    for side in SIDES.values():
        tag=side[0].upper()
        origin=np.array([36.,41.])
        outline={}
        for code in ("H02","H05"):
            mesh=reg.parts[f"C-{code}-{tag}"].mesh
            shape=silhouette(mesh,[1,2],[0.,rear,crown])
            outline[code]=scale_shape(shape,xfact=-1.,yfact=-1.,origin=(0.,0.))
        rail=outline["H02"]
        holes=[shapely.Polygon(loop) for p in shapely.get_parts(rail)
               if isinstance(p,shapely.Polygon) for loop in p.interiors]
        port=max(holes,key=lambda p:p.area)
        # Keep every projected opening. This is only a straight ray through
        # the two print layers. Actual sound, trim and hair need a bench test.
        openings=port.difference(outline["H05"])
        drop=m["ear_drop_"+side]
        inset=m["ear_set_"+side]
        target=shapely.Point(inset,drop)
        shift=target.distance(port.centroid)
        if not port.contains(target) or openings.is_empty or openings.area<1.:
            raise ValueError("Reposition "+side+" acoustic grille for the measured ear center")
        records[side]=dict(portCenterOffsetMm=round(shift,3),openProjectionMm2=round(openings.area,2),
                           nearestUncoveredRayMm=round(openings.distance(target),3),
                           verticalOffsetFromEyeMm=round(drop-m["eye_drop"],2))
        b.start("03 / Sound path / "+side,side.capitalize()+" temple and ear",
                "Trace on the bench at 100%. The same orientation applies on both sides. Front is to the right.",scale=True)
        x,y=origin
        here=origin+[inset,drop]
        eye=y+m["eye_drop"]
        if here[0]>W-34 or here[1]>234:
            raise ValueError("Tile the temple target at full size for the new landmarks")
        b.begin_clip(13,40,W-26,214)
        for p in shapely.get_parts(rail):
            if p.area>.25:
                b.poly(origin+np.asarray(p.exterior.coords),RULE,.28,True,MIST)
        b.poly(origin+np.asarray(port.exterior.coords),RED,.42,True,WHITE)
        for p in shapely.get_parts(openings):
            if isinstance(p,shapely.Polygon) and p.area>.5:
                b.poly(origin+np.asarray(p.exterior.coords),COOL,.18,True,COOL)
        for p in shapely.get_parts(outline["H05"]):
            if p.area>1.:
                b.poly(origin+np.asarray(p.exterior.coords),INK,.24,True)
        b.line(x,y,W-13,y,.24,INK)
        b.line(x,y,x,249,.24,INK)
        b.line(x,eye,W-13,eye,.24,SOFT,True)
        b.line(x,here[1],here[0]-4,here[1],.25,RED,True)
        b.line(here[0],y,here[0],here[1]-4,.25,RED,True)
        b.cross(*here,RED,4,.42)
        b.circle(*here,2.8,RED,None,.25)
        for i in range(10,201,10):
            b.line(x-2.2 if i%50==0 else x-1,y+i,x+1,y+i,.19,INK)
            if i%50==0:
                b.txt(x-4,y+i+.8,i,8,BOOK,SOFT,"right")
            if i<=160:b.line(x+i,y,x+i,y+(2.2 if i%50==0 else 1.),.2,INK)
        b.end_clip()
        b.txt(x,49,"CROWN",8,BOLD,INK)
        b.txt(x+4,eye-2,"Eye line",8.5,BOLD,INK)
        b.txt(16,56,"Back",8.4,BOLD,INK)
        b.txt(16,60,"plane",8.4,BOLD,INK)
        b.rect(43,57,101,80,WHITE,RULE,.18)
        b.txt(47,64,"Check the two landmarks",11,BOLD,INK)
        b.txt(47,71,f"Crown to eye line   {m['eye_drop']:.1f} mm",9,BOOK,SOFT)
        b.txt(47,77,f"Crown to ear center   {drop:.1f} mm",9,BOLD,RED)
        b.txt(47,83,f"Back plane to ear center   {inset:.1f} mm",9,BOLD,RED)
        b.para(47,92,"Use the same level crown and rear planes as the workbook. Mark the ear center again on paper with an adult helper. Check both diagrams separately.",91,9.1,4.6)
        b.para(47,117,"The cross marks the tape target. The red oval is the H02 port. Blue shows the straight openings through H05.",91,9.1,4.6,COOL)
        b.rect(42,eye+4,73,39,WHITE)
        b.txt(45,eye+10,"Measured again in mm",9.6,BOLD,INK)
        for i,label in enumerate(("From crown","From rear","Eye to ear")):
            by=eye+18+8*i
            b.txt(45,by,label,8.8,BOOK,INK)
            b.line(76,by+1,109,by+1,.22,RULE)
        b.rect(42,here[1]+4,73,31,WHITE)
        b.para(45,here[1]+9,"Keep fabric and wires clear. Check speech and awareness with the helmet off first. Stop if sound is muffled or the shell presses on an ear.",67,8.9,4.3,INK)
    return records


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
            tag=("Top " if row==0 else "Bottom ")+("left" if col==0 else "right")
            b.start("05   /   Head band   /   "+tag,"Head section  ·  "+tag,
                    "Arrange the four tiles by position and align their crosses. Blue is the scan, charcoal is the shared shell and red is the closed Mark 46 plate. Front is down.",scale=True)
            center=np.array([173.-col*130,193.-row*136])
            y0=49
            # A2 and B2 extend to the inner registration marks at x = 43.
            x0=17
            b.begin_clip(x0,y0,W-34,201)
            b.poly(center+skull,COOL,.42,True)
            for p in reg.parts.values():
                if p.region!="Helmet" or p.mark=="43" or p.mount=="display":continue
                slice_lines(b,p.mesh,[0,1],datum,2,0,center,RED if p.movement=="visor" else INK,.34)
            b.line(center[0],y0,center[0],249,.16,SOFT,True)
            b.line(x0,center[1],W-x0,center[1],.16,SOFT,True)
            for a,d in [(0,0),(0,90),(0,-90),(-83,0),(83,0)]:
                b.cross(*(center+[a,d]),RED,3)
                b.circle(*(center+[a,d]),2.1,RED,None,.17)
            b.end_clip()
            b.txt(23,244,tag,12,BOLD,RED)
            b.txt(W-17,252,"Eye line + 22 mm   /   Trace the shell, then mock up the padded inner face.",8.3,BOOK,SOFT,"right")
    b.start("06   /   Brow joint   /   1 : 1","Printed brow and peel pads",
            "Shared left profiles shown. Check the right side independently. Use the printed pin and fork on a loose bench sample after the paper fit.",scale=True)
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
    b.txt(86,130,"H33   /   printed hand pin",9,BOLD,RED)
    b.txt(86,136,"H34   /   tethered side-loading fork",9,BOLD,RED)
    b.txt(86,140,"Side profiles, front toward left",8.7,BOOK,SOFT)
    b.txt(13,157,"H33 and H34 at the left pivot",12,BOLD)
    side=np.array([54.,178.])
    face=np.array([138.,178.])
    for code,color,fill in [("C-H33-L",INK,MIST),("C-H34-L",RED,PINK)]:
        mesh=reg.parts[code].mesh
        show_shape(b,silhouette(mesh,[0,2],origin),side,(color,fill))
        show_shape(b,silhouette(mesh,[1,2],origin),face,(color,fill))
    b.txt(49,191,"Axial profile",8.7,BOOK,SOFT)
    b.txt(125,191,"End profile",8.7,BOOK,SOFT)
    b.para(13,200,"Mate fixed H31 and moving H32. Slide the smooth H33 journal in from outboard. Seat H34 from the side into its neck and secure the fork's soft tether. Check the full hand lift on both sides and verify the faceplate peels free with the hinge assembled.",W-26,9.8,4.7)
    b.note(229,"Support the mask by hand","The lift has no stay. Wear no glasses for this fit. Remove the faceplate before moving, and keep its sight openings and manual peel points clear.",25)


def shoulder_sheets(b,reg):
    f=reg.fit
    extent=f.arm_root+105
    stride=170
    first=-extent
    tiles=int(np.ceil((2*extent-18)/stride))
    sample=[p for p in reg.parts.values() if p.region=="Shoulders" and p.mark in (BOTH,"46")]
    for tile in range(tiles):
        lower=first+tile*stride
        x0=16-lower
        y0=130
        b.start("07   /   Trial shoulder   /   1 : 1",f"Shoulder line  ·  {tile+1} of {tiles}",
                "Join the crosses on the printed sheets. Mark the same shoulder-joint landmarks in the workbook and on the wearer. Use this paper check before printing armor.",scale=True)
        b.begin_clip(13,50,W-26,155)
        for p in sample:
            shape=silhouette(p.mesh,[0,2],[0,0,f.shoulder_height])
            color=COOL if p.mark==BOTH else INK
            show_shape(b,shape,np.array([x0,y0]),(color,None),min_area=1.5)
        b.line(13,y0,W-13,y0,.24,RED,True)
        b.line(x0,50,x0,205,.2,RULE,True)
        if lower<=0<=lower+188:
            b.txt(x0,72,"BODY CENTER",8.4,BOLD,RED,"center")
        for sign,side in SIDES.items():
            tape=sign*f.shoulder
            root=f.arm[sign][0,3]
            for coord,dy,label,color in ((tape,-11,"Tape landmark",RED),(root,12,"Trial axis",COOL)):
                x=x0+coord
                if 25<=x<=W-25:
                    b.cross(x,y0,color,3.1)
                    b.line(x,y0,x,y0+dy*.72,.22,color)
                    b.txt(x,y0+dy,label,8.4,BOLD,color,"center")
        for j in (tile,tile+1):
            if 0<j<tiles:
                x=x0+first+j*stride+8
                for y in (72,172):b.cross(x,y,SOFT,2.8)
                b.txt(x,180,f"Join {j}",8.4,BOLD,SOFT,"center")
        b.end_clip()
        b.para(13,218,"Hold the open paper band over the base layer. Mark the outer shoulder and the moving joint separately. Raise and lower each arm before fixing where the shell floats. Copy any revised measurement to a new workbook copy.",W-26,9.6,4.7,SOFT)
        b.txt(13,247,"Rechecked shoulder span _____________    Left rise _____________    Right rise _____________",9.4,BOLD)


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
            for i in range(start,int(min(start+208,wrist+1)),10):
                y=y0+i-start
                b.line(16,y,26 if i%50==0 else 21,y,.2,SOFT)
                if i%50==0:b.txt(28,y+1.2,i,7.9,BOOK,SOFT)
            for tag in ("U01","U10","E01","F01","F10"):
                prefix=("46" if tag in ("U10","F10") else "C")+"-"+tag
                for p in reg.parts.values():
                    if not p.id.startswith(prefix) or p.side != side:
                        continue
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
                b.para(57,115,"Shade shows the provisional center gap between O03 and O01. Follow the shoe bend. Keep straps and overlay pieces clear of the tread.",99,9.4,5.2,SOFT)


def thigh_checks(b,reg):
    """Trace the two tape loops independently from the shell allowance."""
    from thigh import Thigh
    f=reg.fit
    b.start("10 A   /   Tape and leg profile","Thigh fit without the shorts",
            "Recheck both legs over the intended base layer. Use the hip and knee creases to repeat the same tape locations. Keep the tape level and loose enough to move.")
    b.note(52,"What determines the contour",
           "The standing form blends the lower and upper loops. The shell uses the larger upper loop from standing or sitting. Only the uncovered knee locates the stance. The trouser edge in the original scan does not size any thigh panel.",30)
    for idx,(sign,side) in enumerate(SIDES.items()):
        q=Thigh(f,sign)
        y=93+idx*53
        b.txt(13,y,side.title()+" thigh",12,BOLD,RED)
        b.txt(202,y,f"Seated loop   {num(f.mm['seated_thigh_'+side])} mm",10,BOOK,SOFT,"right")
        b.rect(13,y+4,W-26,8,MIST)
        for x,tag in [(15,"STATION"),(46,"ABOVE KNEE"),(83,"STANDING"),(117,"FORM W × D"),(161,"SHELL W × D")]:
            b.txt(x,y+9.4,tag,8.3,BOLD,SOFT)
        for j,(tag,distance,loop) in enumerate([("Lower",q.station_low,q.lower),("Upper",q.station_high,q.standing)]):
            h=q.length*distance
            def spans(shell):
                _,a,d,_,_=q.section(h,shell)
                return f"{2*a:.1f} × {2*d:.1f}"
            for x,label in [(15,tag),(46,num(h)),(83,num(loop)),(117,spans(False)),(161,spans(True))]:
                b.txt(x,y+19+j*9,label,9.6,BOOK,INK)
            b.line(13,y+22+j*9,202,y+22+j*9,.16,RULE)
        b.txt(14,y+39,"Repeat lower ___________      Standing upper ___________     Seated upper ___________  mm",9,BOOK)
    b.para(13,195,f"These station heights and the ellipse proportions are estimates. The shell column includes {q.ease:g} mm per side for movement and growth before local trim and rail offsets. The original worksheet values stay separate.",W-26,9.5,4.6,SOFT)
    b.note(218,"Check the crease in motion",
           "Use the upper and middle thigh templates in Sections.pdf with a flexible paper mock-up. Have an adult watch the inside seam through a short step. Check sitting in the base layer first. Stop if an edge catches, pinches or pulls the belt.",34)


def entry_cards(b,reg,span):
    f=reg.fit
    tiles=int(np.ceil(span/165))
    for i in range(tiles):
        start=i*165
        b.start("11   /   Open back   /   1 : 1",f"Moving leaves  ·  {i+1} of {tiles}",
                "Join the sheets by their crosses. Trace separate movable leaf edges. Use soft support and a helper for the opening trial.",scale=True)
        x0=25-start
        y=119
        b.begin_clip(13,56,W-26,117)
        b.rect(x0-16,62,16,102,PINK)
        b.rect(x0+span,62,16,102,PINK)
        for k in (0,span):b.line(x0+k,62,x0+k,164,.66,RED)
        b.line(x0-13,y,x0+span+12,y,.24,INK)
        for k in range(0,int(span),5):
            x=x0+k
            b.line(x,y,x,y-(8 if not k%50 else 4 if not k%10 else 2),.19,SOFT)
            if not k%50:b.txt(x,y+7,k,8.4,BOLD,INK,"center")
        for k in range(1,tiles):
            x=x0+165*k+5
            for h in (69,159):b.cross(x,h,COOL,3.2)
            b.txt(x,83,f"Join {k}",8,BOLD,COOL,"center")
        b.line(x0+span/2,76,x0+span/2,149,.22,RED,True)
        b.txt(x0+span/2,74,"MIDPLANE",8.4,BOLD,RED,"center")
        b.end_clip()
        b.txt(13,181,f"Open leaves  /  {span:.2f} mm at {f.a['rear_open_degrees']}°",13,BOLD)
        b.para(13,190,"This is the modeled horizontal separation of the moving leaves. Check the real passage again with soft guards, slack, chest bib and both side supports in place.",W-26,10,5,SOFT)
        b.txt(13,214,"After guards __________    After bib and padding __________    Smallest actual passage __________",9.5,BOLD)
        b.note(226,"Keep the opening free","Test a slow approach and reverse removal without power. Keep the leaves at their intended open setting. Examine every pinch point and the four front peel paths.",25)


def printed_rear(b):
    b.start("12   /   Rear joints   /   1 : 1","Printed rear parts and gauge",
            "The lower stile outlines are half scale. The fit gauge and pin are actual size. After the paper trial, test the printed pin and gauge by hand on the bench.",scale=True)
    entries=[
        ("G01","gate-foot",(39,112),"Fixed lower fork and two integral posts",154),
        ("G02","wing-foot",(112,112),"Moving lower leaf and horn eyes",154),
        ("G03 / G13","gate-splice",(151,91),"Fixed and moving alignment sleeves",129),
        ("G31 / G32","pin",(165,176),"Drop-in flags with soft keepers",207),
    ]
    for tag,file,org,caption,y in entries:
        lower=file in ("gate-foot","wing-foot")
        coords=np.array([0,0,-86]) if lower else np.zeros(3)
        shape=silhouette(hand(file),[0,2],coords)
        if lower:shape=scale_shape(shape,xfact=.5,yfact=.5,origin=(0,0))
        show_shape(b,shape,np.array(org),(COOL,MIST) if file=="wing-foot" else (INK,MIST))
        b.txt(org[0],y,tag,9,BOLD,RED)
        b.para(org[0],y+5,caption,min(51,W-13-org[0]),8.5,4.0,SOFT)
    gauge=hand("pin-gauge")
    gauge_datum=(gauge.bounds[0]+gauge.bounds[1])/2
    show_shape(b,silhouette(gauge,[0,1],gauge_datum),np.array([45,222]))
    b.txt(16,237,"Pin gauge bores  /  6.5, 6.7, 6.9 mm",8.5,BOLD,INK)
    b.para(78,224,"Use G11 fixed and G12 moving at the top. Join each upper and lower pair with its sleeve. Drop in each printed flag and tether it through its tie port. The fabric backing carries the assembly.",124,9.4,4.4,SOFT)
    b.txt(13,252,"Confirm every pin moves and withdraws by hand before it is installed.",9.1,BOLD,RED)


def pull_routes(b,reg):
    f=reg.fit
    for opening in (True,False):
        label="OPEN" if opening else "CLOSE"
        b.start("13   /   Rear pulls   /   1 : 1",label+" cord  ·  wearer left",
                "Plan view from above. Rear points up. Mirror the installed route on the right. The red and blue lines share the same smooth fixed post.",scale=True)
        x0,y0=108,143
        pulls=[route(f,opening,angle) for angle in (0,f.a["rear_open_degrees"])]
        post=np.array([42.,42.] if opening else [-42.,-48.])
        b.begin_clip(13,49,W-26,147)
        b.line(x0-84,y0,x0+59,y0,.21,RULE)
        b.line(x0,y0-87,x0,y0+52,.17,RULE,True)
        b.circle(x0,y0,3,INK,MIST)
        b.cross(x0,y0,INK,5)
        spot=post*[1,-1]+[x0,y0]
        b.circle(*spot,5.5,INK,MIST)
        for pull,color in zip(pulls,(RED,COOL)):
            end=pull.cord[0,:2]*[1,-1]+[x0,y0]
            b.line(x0,y0,*end,.4,color,True)
            b.circle(*end,1.4,color,WHITE)
            b.poly(pull.cord[:,:2]*[1,-1]+[x0,y0],color,.49)
        b.poly(pulls[0].sleeve[:,:2]*[1,-1]+[x0,y0],INK,.75)
        b.end_clip()
        b.txt(15,56,"LEAF CLOSED",8.5,BOLD,RED)
        b.txt(15,63,"LEAF OPEN",8.5,BOLD,COOL)
        b.txt(15,70,"DASH / HORN OFFSET",8.5,BOLD,SOFT)
        b.txt(118,150,"Hinge axis",8.5,BOLD,INK)
        travel=abs(pulls[1].length-pulls[0].length)
        sleeve=np.linalg.norm(np.diff(pulls[0].sleeve,axis=0),axis=1).sum()
        b.txt(13,205,f"Modeled stroke {travel:.1f} mm    /    Sleeve path {sleeve:.1f} mm",11.2,BOLD,RED)
        tab="ribbed G51 with its lower G02 eye" if opening else "smooth G52 with its upper G02 eye"
        b.para(13,214,f"Thread the {tab}. Follow the dedicated smooth post and guide molded into G01. Keep the two cords on separate paths. Fit the soft return housing and keeper clear of the flags and moving fabric.",W-26,9.6,4.7)
        b.note(232,"Check real draw and return","Pull each side by hand with the shell supported. Confirm the other cord returns freely. Keep its folded slack away from both front peels.",24)


def carry_and_peels(b,reg):
    b.start("14   /   Stand-free carry","G49 supports the carry tab",
            "Both hands lift the broad folded fabric cradle during the paper trial. The marked path is a guide for the helper to check from outside the suit.")
    b.rect(13,49,108,105,MIST,RULE)
    b.txt(17,56,"WEARER LEFT / TOP VIEW / 1:4",8.6,BOLD,SOFT)
    base=np.array([43.,118.])
    b.cross(*base,RED,3)
    b.txt(base[0]-1,base[1]+8,"G47 exit",8.6,BOLD,RED,"center")
    stations=np.array([START,300,180,70,0])
    path=(grip_path(stations,1)-ANCHOR)[:,:2]*[.25,-.25]+base
    for x,y in path:b.line(*base,x,y,.2,RULE,True)
    b.poly(path,COOL,.65)
    for i,(x,y) in enumerate(path,1):
        b.circle(x,y,.95,COOL,WHITE)
        b.txt(x+2,y-2,i,8.5,BOLD,COOL)
    b.para(17,139,"The straight grip radius is 180 mm from the textile exit in the spatial model. The plan projection foreshortens it.",100,8.7,4.2,SOFT)
    b.txt(130,58,"Set both carry ends",11.4,BOLD,RED)
    b.para(130,66,"Stow each G49 outside its G47 when idle. Draw the 25 mm continuous soft cradle from both low exits and fold the tabs through the grips. Hold the folded fabric itself with bare hands.",71,9.7,4.7)
    b.para(130,103,"Keep each hand free to let go. Leave the tab ends open and keep them off the open and close cords. Hold the two sides level as the helper checks the approach.",71,9.7,4.7)
    b.para(13,167,"Start with an empty padded torso in the intended open position. Rehearse both hands taking the folded cradle, the draw forward, and the seat of the shoulder supports. Confirm control before closing the leaves. Reverse the path once with the helper ready to take the shell.",W-26,10,4.9)
    b.note(213,"No wrist loops","Use open fabric grips. Check the real lifted weight and both hands' clearance with a helper. Stop if the shell tilts, the hand path binds or a strap tightens across an arm.",36)

    b.start("15   /   Front and apron controls","Find the four front peels",
            "Front elevation from the fitted assembly. G53 and G54 are the four torso-release ends. Use P16 for standing access. Remove the belt before sitting.")
    b.rect(13,49,W-26,113,MIST,RULE)
    origin=np.array([W/2,104.])
    f=reg.fit
    for code,colour in (("G53",RED),("G54",RED),("P16",COOL),("P17",GOLD)):
        for suffix in ("L","R"):
            part=reg.parts[f"C-{code}-{suffix}"]
            x,_,z=part.mesh.bounds.mean(axis=0)
            point=origin+np.array([x,-(z-f.waist)])*.30
            b.circle(*point,2.2,colour,colour)
            side=1 if suffix=="L" else -1
            if code=="P17":
                b.txt(point[0]-side*4,point[1]+1,f"{code}-{suffix}",8.8,BOLD,colour,
                      "right" if side>0 else "left")
            else:
                b.txt(point[0]+side*4,point[1]+1,f"{code}-{suffix}",8.8,BOLD,colour,
                      "left" if side>0 else "right")
    b.line(W/2,52,W/2,160,.2,RULE,True)
    b.txt(17,57,"WEARER RIGHT",8.2,BOLD,SOFT)
    b.txt(W-17,57,"WEARER LEFT",8.2,BOLD,SOFT,"right")
    b.para(13,173,"With a helper supporting the shell, peel both upper G53 ends and both lower G54 ends. Try either side first on the dummy. Free the front independently of the rear pulls and all wiring.",W-26,9.8,4.7)
    b.para(13,194,"Stand with support. Peel P16 for fly access. Before sitting, release both P17 ends and take off the front and rear belt sections as shown in Belt.pdf. Keep both tails adjustable until the seated waist is remeasured.",W-26,9.8,4.7)
    b.note(222,"Leave the grip ends in reach","Keep free ends visible and clear of the chest bib and hip overlap. Park the carry tabs at G47 and keep wires on the bib and sleeves. Repeat the whole release with power isolated.",29)


def optics_sheet(b,reg):
    b.start("16   /   Optics   /   1 : 1","Printed optics and independent bib",
            "Compare the printed translucent discs to the true-size outlines. Verify the mating seats by hand. The garment carries the plug-in lights.",scale=True)
    part=reg.parts["C-R03"]
    diameter=float(part.mesh.extents[0])
    thick=float(part.mesh.extents[1])
    b.circle(53,90,diameter/2,INK,MIST)
    b.cross(53,90,COOL)
    b.txt(53,128,f"C-R03  /  Ø{diameter:.1f} × {thick:.1f} mm",9.4,BOLD,INK,"center")
    for j,side in enumerate(("L","R")):
        part=reg.parts[f"C-D12-{side}"]
        shell=part.mesh.copy().apply_transform(part.mesh.metadata["print_datum"])
        d=float(shell.extents[0])
        x=124+j*48
        b.circle(x,90,d/2,INK,MIST)
        b.cross(x,90,COOL)
        b.txt(x,111,f"D12-{side}  /  Ø{d:.1f}",9,BOLD,INK,"center")
    b.txt(13,148,"Chest",11,BOLD,RED)
    b.para(13,156,"Seat C-R03 inside C-C01. Twist in the round 43-R02 or trapezoid 46-R10 bezel, then fit its hand-removable keeper. The two Meteor emitters C-R04 and C-R08 stay in the separate C-R05 bib tray under C-R06.",W-26,9.8,4.7)
    b.txt(13,183,"Palms",11,BOLD,RED)
    b.para(13,191,"Slide the factory lamp into D10 with the plug end toward the wrist. Seat D12 from the back of detached D11, then lower the stack. The D10 perimeter lands should support the disc before it can press the emitter.",W-26,9.8,4.7)
    b.note(221,"Wearer-side power and optics check","Use the C1 Harness and Light-and-trim sheets for plug handling and optical fitting. Keep the bib entirely separate from the rigid shell. Unplug the bank before handling a module.",30)


def mechanics(b,reg,span):
    entry_cards(b,reg,span)
    printed_rear(b)
    pull_routes(b,reg)
    carry_and_peels(b,reg)
    optics_sheet(b,reg)


def record(b,reg,cells):
    groups=defaultdict(list)
    for key,row in cells.items():
        groups[row["sheet"]].append((key,row))
    for name,entries in groups.items():
        for start in range(0,len(entries),22):
            sub=entries[start:start+22]
            b.start("17   /   Fitting log",name+("  ·  continued" if start else ""),
                    "These are the original recorded measurements. Use the two blank columns for independent readings. Date and sign each sheet before updating a separate workbook copy.")
            b.rect(13,50,W-26,8,MIST)
            for x,label in zip([14,32,122,150,179],["CELL","DESCRIPTION","ORIGINAL","CHECK 1","CHECK 2"]):
                b.txt(x,55.4,label,8.4,BOLD,SOFT)
            for i,(key,row) in enumerate(sub):
                y=64+8*i
                v=reg.fit.mm.get(key)
                b.txt(14,y,row["address"],9,BOLD,RED)
                b.txt(32,y,row["label"],9.5,BOOK,INK,maxw=86)
                display="No glasses" if key.startswith("frame_") else num(v)
                b.txt(141,y,display,9.4,BOLD,INK if v and not key.startswith("frame_") else SOFT,"right",22)
                b.line(148,y+.3,172,y+.3)
                b.line(177,y+.3,201,y+.3)
                b.line(13,y+2.25,143,y+2.25,.13,RULE)
            b.txt(13,248,"Date _________________________   Checked by ________________________________   In mm",9.6,BOOK,SOFT)
    b.start("18   /   Decision record","Release the next stage",
            "A completed digital check says where to try the mock-up. Advance only after the actual wearer and helper can repeat the corresponding check without distress or obstruction.")
    for i,(label,checks) in enumerate([
        ("Paper and fabric",["Repeat shoulder, arm, hand and ankle checks. Mark all crease positions on the base layer.",
             "Fit the belt standing. Take it off and remeasure the seated waist over the base layer.",
             "Check breathing, sight, hearing, scalp pressure and peel-away mask removal."]),
        ("Carry and manual release",["Test the folded G49 carry cradle and the open leaves on a padded dummy with a helper.",
             "Peel both upper G53 and both lower G54 ends. Repeat starting at each side.",
             "Isolate lighting. Simulate a jam only on the dummy. Keep every exit clear of slack."]),
        ("First raw region",["Fit a single region and its neighbors. Mark contact, inspect straps and retest while moving.",
             "Test P16 and P17 standing. Take off the whole hip belt before checking seat clearance.",
             "Test finish coupons, clips, hole card and seam gauge. Keep interfaces and vents bare."]),
        ("After finishing",["Confirm every coating is cured. Recheck printed retainers, motion and the four peels.",
             "Bench test lighting and cutoff. Repeat release with full outfit, gloves and a spotter.",
             "Stop for heat, pressure, snagging or lost sight. Keep an adult spotter present."])
    ]):
        y=56+47*i
        b.txt(13,y,label,12.5,BOLD,RED)
        for j,item in enumerate(checks):b.check(13,y+9+8.7*j,item,189)
        b.line(13,y+36,W-13,y+36)
    b.txt(13,249,"Next section ____________________________    Witness ________________________    Date __________",9.6,BOOK)


def packet(reg,cells,vis,destination):
    span=open_span(reg)
    vis["revision"]="C1"
    b=Book(destination/"Fit-check.pdf","Mark 43 and 46 · C1 paper fitting","Mark 43 / 46    /    C1 paper fitting")
    preflight(b,reg,span,cells)
    tape_contours(b,reg.fit)
    face_trials(b,reg,vis)
    vis["earProjection"]=ear_trials(b,reg)
    helmet_sections(b,reg)
    shoulder_sheets(b,reg)
    extremities(b,reg)
    thigh_checks(b,reg)
    mechanics(b,reg,span)
    record(b,reg,cells)
    b.save()
    (destination/"visibility.json").write_text(json.dumps(vis,separators=(",",":"))+"\n",encoding="utf-8")


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--output-dir",type=Path,default=OUT,help="Ignored fitting output folder")
    cli.add_argument("--cells",type=Path,default=PRIVATE/"cell-map.json",help="Real worksheet cell-map JSON")
    args=cli.parse_args()
    destination=args.output_dir.resolve()
    if not destination.is_relative_to(PRIVATE.resolve()):cli.error("Use a private output folder.")
    reg=assembly()
    cells=json.loads(args.cells.read_text(encoding="utf-8-sig"))
    packet(reg,cells,inspect(reg),destination)


if __name__=="__main__":
    main()
