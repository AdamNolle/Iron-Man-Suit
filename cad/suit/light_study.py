"""Check the independent shirt light and print its fitting and reflector templates.

Rays show geometrical obstruction, not luminance, glare or temperature. All
private diagrams are for measuring a first article. No connection joins the
wearer's lamp to the hard outer torso.
"""
import json
from pathlib import Path
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
from shapely import Polygon
from shapely.affinity import translate
from shapely.geometry.polygon import orient

from fitting import OUT, save_json
from geometry import BOTH, MARKS
from assembly import assembly
from hardware import SHIRT_LIGHT
from entry import shirt_envelope
from check_assembly import solid
from patterns import flatten_part
from paper import Book, W, INK, COOL, GOLD, SOFT, RED, RULE, MIST, WHITE, TITLE, BOLD, BOOK


def film(part):
    pat=flatten_part(part,exterior=True)
    if pat.metrics["overlap_pct"]>.01 or pat.metrics["flipped_triangles"] or pat.metrics["edge_abs_p95_pct"]>3:
        raise ValueError("Excessive distortion at "+part.id)
    if len(pat.loops)!=1:raise ValueError("Unexpected hole on "+part.id)
    # Positive signed area in the flattened chart corresponds to the winding
    # of the stored triangles. Check actual exterior, including the reflected side.
    n=len(pat.points)
    v=part.mesh.vertices
    tri=v[n:2*n][pat.faces]
    sense=np.sign(np.median(np.einsum("ij,ij->i",np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),
                         (v[n:2*n]-v[:n])[pat.faces[:,0]])))
    loop=pat.points[pat.loops[0]]*[1,-sense]
    poly=orient(Polygon(loop),sign=1).buffer(-.4)
    assert poly.geom_type=="Polygon" and poly.is_valid and poly.area>10
    x0,y0,x1,y1=poly.bounds
    if max(x1-x0,y1-y0)>23:raise ValueError("Film tile exceeds layout "+part.id)
    return translate(poly,-(x0+x1)/2,-(y0+y1)/2),pat.metrics["edge_abs_p95_pct"]


def optical(reg):
    """Trace the ring's nominal centers to the first diffuser.

    The Mark 46 mask lies beyond the diffuser. Sample the actual centered
    aperture as an orthographic footprint, without modeling scattering.
    """
    p=reg.parts
    c=np.array([0.,reg.reactor_y-3.2,reg.fit.reactor])
    ring=np.array(p["C-R04"].mesh.bounds)
    emit_y=ring[0,1]
    a=np.arange(16)*np.pi/8
    emitters=c+np.column_stack((19.05*np.cos(a),a*0,19.05*np.sin(a)))
    emitters[:,1]=emit_y
    rear_y=float(p["C-R03"].mesh.bounds[1,1])
    guard=RayMeshIntersector(p["C-R06"].mesh)
    shell=RayMeshIntersector(trimesh.util.concatenate([p[k].mesh for k in ("C-R01","C-C01")]))
    samples={}
    clear_profiles={}
    for mark in MARKS:
        # Shoot normal sight lines through each variant's true rigid mask.
        # Test only the projected window and a small edge inset.
        visible=RayMeshIntersector(trimesh.util.concatenate([p[k].mesh for k in
                      (["C-R02"] if mark=="43" else ["C-R02","46-R10"])]))
        pts=np.array([[x,rear_y,c[2]+z] for z in np.arange(-24,25,2)
                      for x in np.arange(-24,25,2) if x*x+z*z<=24**2])
        rays=np.tile([0.,-1.,0.],(len(pts),1))
        to=pts[~visible.intersects_any(pts,rays)]
        assert len(to)>200
        samples[mark]=to
        clear_profiles[mark]=[[(round(float(v),2)) for v in (t[0],t[2]-c[2])] for t in to]
    nominal={}
    cases=[]
    for dx in (-10,-5,0,5,10):
        for dz in (-10,-5,0,5,10):
            off=np.array([dx,0.,dz])
            run={"dx":dx,"dz":dz}
            directions=np.tile([0.,-1.,0.],(16,1))
            run["centers"]=int(np.count_nonzero(~shell.intersects_any(emitters+off,directions)))
            for mark,to in samples.items():
                starts=np.tile(emitters,(len(to),1))
                vectors=np.repeat(to,16,axis=0)-(starts+off)
                blocked=guard.intersects_any(starts,vectors)|shell.intersects_any(starts+off,vectors)
                hits=(~blocked).reshape((-1,16)).sum(axis=1)
                run[mark]=dict(points=len(hits),fewest=int(hits.min()),mean=round(float(hits.mean()),2),
                     unlit=int((hits==0).sum()))
                if dx==0 and dz==0:nominal[mark]=hits.tolist()
            cases.append(run)
    return dict(ledRadiusMm=19.05,lampToDiffuserMm=round(float(emit_y-rear_y),2),
                rays=16*len(cases)*sum(len(v) for v in samples.values()),
                samples=clear_profiles,nominal=nominal,cases=cases)


def clothing(reg):
    lamp=solid(shirt_envelope(reg))
    body=solid(reg.fit.body())
    # Check additional closed-front offset trials on the nearest rigid parts.
    common=[p for p in reg.parts.values() if p.id not in SHIRT_LIGHT and p.region in ("Chest","Reactor","Abdomen")]
    front={mark:solid(trimesh.util.concatenate([p.mesh for p in common if p.mark in (BOTH,mark)])) for mark in MARKS}
    result=[]
    for x in (-10,-5,0,5,10):
        for dz in (-10,-5,0,5,10):
            for back in (-5,0,5):
                q=lamp.translate([x,back,dz])
                distances={mark:round(float(q.min_gap(t,24)),2) for mark,t in front.items()}
                result.append(dict(x=x,z=dz,back=back,skin=round(float(q.min_gap(body,20)),2),**distances))
    return result


def report(reg):
    light=optical(reg)
    print("Optical scan complete",light["cases"][12],flush=True)
    garment=clothing(reg)
    worst={mark:min(row[mark] for row in garment)for mark in ("skin","43","46")}
    stats=light["cases"][12]
    print("Optics",light["rays"],"rays, nominal",stats,"worst",worst,flush=True)
    print("Unlit proxy samples: ",max(c[m]["unlit"] for m in MARKS for c in light["cases"]),flush=True)
    if any(worst[m]<1 for m in worst) or stats["centers"]!=16 or any(stats[m]["unlit"] for m in MARKS):
        raise ValueError("Review emitter or shirt placement")
    return dict(rays=light,wearer=garment,minimum=worst)


def intro(b,reg,entry):
    b.start("01   /   Assembly","An air gap behind the chest",
           "Attach the lamp only to the wearer’s soft bib. Keep every electrical lead off the two rigid outer assemblies.")
    b.rect(13,47,W-26,76,MIST)
    b.image(str(Path(__file__).resolve().parents[2]/"build/studio/guide/pod.webp"),16,49,W-32,70)
    b.txt(13,131,"Front to back     /     Guard screws, R06, R07, R04 and R05",10,BOLD,SOFT)
    b.txt(13,143,"Wearer side",14,TITLE,RED)
    b.txt(112,143,"Armor side",14,TITLE,RED)
    y=b.para(13,151,"1   Dry-seat the 44.5 mm ring on the six small lands inside the tray. Turn it until no land presses a solder joint or device. Route the pigtail out at six o’clock. Pad the 11 mm opening.",88,10,4.8)
    y=b.para(13,y+3,"2   Insulate the contacts. Seat the clear window in R06. Press the guard down by hand. Test three M2 × 10 forming screws in matching scrap first. Check the actual tip depth and component height.",88,10,4.8)
    z=b.para(112,151,"3   Fit the hollow R01 to C-C01. Put the round opal R03 behind R02. Retain that optic on both suits. For Mark 46 add the three spacers, trapezoid lens R11 and mask R10 with its wide end up.",90,10,4.8)
    z=b.para(112,z+3,"4   Align the lamp across empty space on the supported torso. Adjust the cloth bib. No wire, rigid tube, elastic, adhesive or registration pin crosses the gap. Inspect the visor separately.",90,10,4.8)
    if max(y,z)>222:raise ValueError("Lamp notes overrun")
    b.note(223,"Confirm the real clearances",
           f'The sampled shirt lamp stayed {entry["lightToShell"]["43"]:.1f} mm from Mark 43 and {entry["lightToShell"]["46"]:.1f} mm from Mark 46 at closest entry. '
           f'The nearest modeled skin gap was {entry["lightToSkin"]:.1f} mm. Allow for breath, slack and the full sewn stack. Repeat forward and reverse on a dummy.',31)


def template(b):
    b.start("02   /   Cut and transfer   /   1 : 1","Wearer-side lamp pattern",
         "Actual size on Letter. Verify the ruler. The large rectangle is a trial reinforcement area on a loose soft bib. Fit its position to the body before sewing.",scale=True)
    b.rect(15,51,112,91,MIST,SOFT)
    x,y=71,96.5
    b.line(15,y,127,y,.17,SOFT,True)
    b.line(x,51,x,142,.17,SOFT,True)
    b.circle(x,y,32,INK)
    b.circle(x,y,22.8,RULE)
    b.cross(x,y,RED,3)
    for dx in (-35.5,35.5):
        b.line(x+dx,y-12.5,x+dx,y+12.5,3.8,COOL)
        b.line(x+dx,y-12.5,x+dx,y+12.5,.2,WHITE)
        b.line(x+dx,y+20,x+dx,y+24,.2,COOL)
    for a in np.radians([90,210,330]):
        b.circle(x+27.8*np.cos(a),y-27.8*np.sin(a),1.25,INK)
    b.rect(x-5.5,y+20,11,14,WHITE,SOFT)
    b.txt(71,136,"Lead down",8.5,BOLD,RED,"center")
    b.txt(71,58,"BIB    /    112 × 91 TRIAL",8.4,BOLD,SOFT,"center")
    b.circle(166,87,24.5,INK)
    b.cross(166,87,COOL)
    b.txt(166,121,"C-R07    /    Ø49 × 1",10.3,BOLD,INK,"center")
    b.para(138,129,"Trace on masking film. Remove film from both sides after easing the edge.",58,8.8,4.2,SOFT)
    b.rect(15,152,120,25,MIST,INK)
    b.line(75,152,75,177,.25,COOL,True)
    b.txt(19,162,"25 mm webbing   /   2 pieces   /   120 mm trial",9,BOLD)
    b.txt(19,172,"Fold through slot",8.4,BOOK,SOFT)
    b.txt(80,172,"Return to soft bib",8.4,BOOK,SOFT)
    b.para(141,157,"Use the worn centerline. Place slot centers 71 mm apart. Hold both trial tabs flat and avoid lumps behind the shell.",60,9.2,4.45)
    b.para(15,189,"Sew each end to a separate reinforced textile patch after fitting. Keep the horizontal 25 mm webbing clear of the 28.8 × 3.8 mm slots’ rounded ends. Make the shirt removable. Avoid closed neck loops. Use a broad soft backing and an opening for the cable exit.",W-30,9.8,4.8)
    b.note(215,"Inspect the retention and lighting off the body",
           "The 1.2 mm guard recess takes a 1 mm clear window. Stop if the lens rattles, the ring bows, a screw bottoms, a hot spot develops or a wire is pinched. The separate 2 mm opal lenses are in Fit-check.pdf.",34)


def beam_chart(b,study):
    b.start("03   /   Fit trial","Center the illuminated ring",
            "This is a geometric visibility study. It cannot predict luminous intensity, thermal performance, beam spread or the effect of the diffusers.")
    r=study["rays"]
    b.txt(13,55,"Bare line of sight through the two openings",12,BOLD)
    for mark,x in (("43",58),("46",156)):
        for (u,v),n in zip(r["samples"][mark],r["nominal"][mark]):
            color=RED if n<4 else GOLD if n<9 else COOL if n<15 else "#234255"
            b.circle(x+u*1.18,93-v*1.18,1.05,None,color)
        b.txt(x,132,"MARK "+mark,9.5,BOLD,INK,"center")
    b.para(13,141,f'Points are spaced 2 mm apart on the visible face. Dark blue means 15–16 of the estimated LED centers have a clear path to that area of the first disc. Teal means 9–14, ochre 4–8 and red 0–3. The emission plane is approximately {r["lampToDiffuserMm"]:.1f} mm behind the opal face.',W-26,9.7,4.7)
    b.txt(13,165,"Direct axes reaching the disc",10.4,BOLD)
    for i,x in enumerate([-10,-5,0,5,10]):
        b.txt(39+i*13.3,173,str(x),8.2,BOLD,SOFT,"center")
        b.txt(21,180+i*7.5,str(-x),8.2,BOLD,SOFT,"right")
    for row in r["cases"]:
        i=(row["dx"]+10)//5
        j=(10-row["dz"])//5
        v=row["centers"]
        b.rect(33+i*13.3,175+j*7.5,12,6.5,MIST if v==16 else "#F7E6DE")
        b.txt(39+i*13.3,180+j*7.5,v,8.9,BOLD,COOL if v==16 else RED,"center")
    b.para(108,167,"Columns shift the shirt light sideways in mm. Rows shift it up or down. Numbers count direct forward rays from a 16-point ring. At zero shift, each center clears the optical tunnel.",94,9.6,4.65)
    b.para(108,194,"Bracket the test at ±5 mm, then ±10 mm. Use the real assembly in both postures. If the edges dim, recenter the soft bib.",94,9.5,4.6,SOFT)
    g=study["minimum"]
    b.note(222,"Check the room around the lamp",
           f'Across 75 offset positions including ±5 mm fore and aft, the smallest modeled gaps were {g["skin"]:.1f} mm to skin, {g["43"]:.1f} to Mark 43 and {g["46"]:.1f} to Mark 46. Test breathing and strap drift by hand. These values exclude the fabric stack.',32)


def trial(b):
    b.start("04   /   Witness record","Try the whole release path",
            "Run both columns with an observer, the actual harness and a supported dummy. Keep a person out of the deliberate jam trials. Log the smallest gap you find.")
    b.txt(13,53,"Test with the shell supported",10.2,BOLD,INK)
    b.txt(166,53,"43",10.2,BOLD,RED,"center")
    b.txt(191,53,"46",10.2,BOLD,RED,"center")
    for i,copy in enumerate([
        "Both shirt tabs are secure. No hard pressure point touches skin.",
        "A single hand can reach the physical cutoff without moving a buckle.",
        "Cables stay on the shirt and sleeve. All three waist plugs are mated.",
        "The supported shell can come forward with both top releases open.",
        "Repeat left side first, then right. Neither lower red tab snags a lead.",
        "An obstructed door cannot hold the opened front against the wearer.",
        "Guards cover moving hardware without dragging a wire.",
        "The shirt light clears the bridge through entry, lift and full exit.",
        "The visor, apron and waist belt can each come off independently.",
        "With power off, three waist plugs release for seated belt removal.",
        "Run the lighting bench record before testing either complete shell.",
    ]):
        y=64+i*10
        b.line(13,y-6,W-13,y-6,.2)
        b.txt(13,y,copy,9.7,BOOK,INK,maxw=142)
        for x in [166,191]:b.rect(x-1.7,y-3,3.6,3.6,None,SOFT)
    for i,label in enumerate(["Gap at full breath","Actual lamp spacing","Left-first result","Right-first result","Witness and date"]):
        y=178+10*i
        b.txt(13,y,label,9.7,BOLD)
        b.line(59,y+1,W-13,y+1)
    b.note(227,"Stop if anything catches",
           "Kill power and remove the lamp and harness for diagnosis. Resolve a snag, pressure point, loss of sight or failing release off the wearer. Recheck both suits after every routing change.",28)


def trim_sheet(b,reg):
    b.start("05   /   Mark 46   /   1 : 1","Reflective film for the 28 accents",
            "Print at 100%. The drawing shows the visible side of the film. Use scrap first. A 0.4 mm inset keeps the cut back from each painted edge.",scale=True)
    items=[p for p in reg.parts.values() if p.finish=="Ice" and p.printable]
    assert len(items)==28
    items.sort(key=lambda p:p.id)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="180mm" height="148mm" viewBox="0 0 180 148">',
         '<g fill="none" stroke="black" stroke-width="0.09">']
    cuts={}
    for i,p in enumerate(items):
        shape,error=film(p)
        col=i%7
        row=i//7
        x=13+col*25.5
        y=16.5+row*36
        shift=translate(shape,x,y)
        d="M "+" L ".join(f"{u:.4f},{v:.4f}"for u,v in list(shift.exterior.coords)[:-1])+" Z"
        svg.append(f'<path id="{p.id}" d="{d}"/>')
        pts=np.array(shift.exterior.coords)+[18,48]
        b.poly(pts,INK,.2,True,"#EEF5F6")
        b.txt(x+18,y+65,p.id,8.6,BOLD,COOL,"center",maxw=24)
        cuts[p.id]=dict(row=row+1,column=col+1,edgeP95Pct=round(error,3),area=round(shift.area,2))
    svg.extend(['</g>','</svg>'])
    (OUT/"Reflectors.svg").write_text("\n".join(svg),encoding="utf8")
    b.para(13,208,"Test on low-tack paper with clean fingers. Trim the vinyl on a mat, away from the part. Apply only to the outer face after the sample has cured and passed a peel test. Keep the lenses and eye apertures clear. Leave out a detail if it lifts during flexing.",W-26,9.6,4.8)
    b.para(13,233,"The 180 × 148 mm SVG contains cut lines only. Preserve dimensions and sheet order. Mirror the sheet only if your process cuts through the backing. Use the wearer’s left and right.",W-26,9.6,4.8,SOFT)
    return cuts


def main():
    read=lambda name:json.loads((OUT/(name+".json")).read_text(encoding="utf8"))
    manifest=read("manifest")
    entry=read("entry")
    if set(entry.get("onShirt",[])) != set(SHIRT_LIGHT) or entry["coarse"]:
        raise ValueError("Complete the full entry trial with the shirt module first")
    reg=assembly()
    study=report(reg)
    b=Book(OUT/"Light-and-trim.pdf","Chest light and reflector cuts","Lighting  /  "+manifest["revision"])
    intro(b,reg,entry)
    template(b)
    beam_chart(b,study)
    trial(b)
    cuts=trim_sheet(b,reg)
    b.save()
    print("Film max p95 edge change",max(v["edgeP95Pct"] for v in cuts.values()),flush=True)
    pages={p.id:([1,2,3,4] if p.id in SHIRT_LIGHT else [1,3,4]) for p in reg.parts.values()
           if p.region=="Reactor" or p.id=="C-C01"}
    pages.update({key:[5] for key in cuts})
    save_json(OUT/"Light-and-trim.json",dict(revision=manifest["revision"],pdf_pages_by_id=pages,
           stats=study,film=cuts,units="mm"))


if __name__=="__main__":
    main()
