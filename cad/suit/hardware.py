"""Place the actual Fusion and OpenSCAD parts, plus clearly identified buy/cut items."""
import math
import numpy as np
import trimesh

from fitting import ROOT, SIDES, transform_matrix
from geometry import circle, flat, skin
import fasteners

LIBRARY = ROOT / "cad" / "modules" / "parts"
CONTROLLER = ROOT / "cad" / "controller"
RAIL = ROOT / "cad" / "fusion" / "rail" / "A1-rail.stl"


# These seven objects stay with the wearer's textile bib at all times.
SHIRT_LIGHT = ("C-R04", "C-R05", "C-R06", "C-R07", "C-R71", "C-R72", "C-R73")


def item(name):
    return trimesh.load_mesh(LIBRARY / (name+".stl"))


def cylinder(diameter, thick, base, hole=0):
    kwargs = dict(height=thick,sections=72)
    solid = (trimesh.creation.annulus(r_min=hole/2,r_max=diameter/2,**kwargs) if hole
             else trimesh.creation.cylinder(radius=diameter/2,**kwargs))
    return solid.apply_translation((0,0,base+thick/2))


def rounded_box(x,y,z,r,center=(0,0,0)):
    # A soft-cornered box with local z as thickness direction.
    outline = np.vstack([circle(sx*(x/2-r),sy*(y/2-r),r,24)
                         for sx in (-1,1) for sy in (-1,1)])
    from shapely.geometry import MultiPoint
    return trimesh.creation.extrude_polygon(MultiPoint(outline).convex_hull, z,
                engine="earcut").apply_translation((center[0],center[1],center[2]-z/2))


def rotate(degrees,axis):
    return trimesh.transformations.rotation_matrix(math.radians(degrees),axis)


def build_hardware(reg):
    face = rotate(90,[1,0,0])
    f = reg.fit
    mount = transform_matrix((0,reg.reactor_y-3.2,f.reactor)) @ face
    reg.group("Reactor",matrix=mount,mount="reactor")
    reg.add("R01","Open optical tunnel","Steel",item("reactor"))
    reg.add("R02","Reactor bezel","Pewter",item("retainer").apply_translation([0,0,12]))
    reg.add("R03","Opal disc · 55 × 2","Ice",cylinder(55,2,11.9),mount="diffuser",printable=False)
    fasteners.reactor_bolts(reg,mount)
    # Electrical system stays on a separate soft bib. Only light crosses
    # the opening, with no rigid socket, magnetic catch or connecting wire.
    pod = mount @ transform_matrix((0,0,-f.a["shirt_light_recess"]))
    reg.group("Reactor",matrix=pod,mount="bib")
    reg.add("R04","16-pixel RGB ring","Liner",cylinder(44.5,6.7,5.05,31.7),mount="lighting",printable=False)
    reg.add("R05","Shirt lamp tray","Matte",item("shirt-light"))
    reg.add("R06","Shirt lamp guard","Matte",item("shirt-guard").apply_translation((0,0,12.2)))
    reg.add("R07","Clear window · 49 × 1","Ice",cylinder(49,1,12.3),mount="window",printable=False)
    for j, deg in enumerate((90,210,330),1):
        pos=np.radians(deg)
        screw=fasteners.stack(2,10,(3.9,1.6),seat=15.8,tip=6.4)
        reg.add("R7"+str(j),"Lamp guard · M2 × 10","Steel",
                screw.apply_translation((27.8*np.cos(pos),27.8*np.sin(pos),0)),mount="bolts",printable=False)
    # The later model gets a separate mask over the same light cartridge.
    # Reuse all three holes on the 33 mm bolt radius with longer screws.
    reg.group("Reactor","46",matrix=transform_matrix((0,reg.reactor_y-3.2-21.2,f.reactor)),mount="reactor")
    seats=[(33*math.cos(math.radians(deg)),33*math.sin(math.radians(deg))) for deg in (30,150,270)]
    window=[(-23,20),(23,20),(24,16),(14,-15),(8,-21),(-8,-21),(-14,-15),(-24,16)]
    reg.panel("R10","Trapezoid reactor mask","Pewter",flat(0),
              [(-43,27),(-34,31),(34,31),(43,27),(38,9),(21,-28),(11,-40),(-11,-40),(-21,-28),(-38,9)],
              holes=[window]+[circle(x,z,1.8,24) for x,z in seats],radius=3.2,wall=2.4)
    reg.panel("R11","Trapezoid opal lens","Ice",flat(0),
              [(x*1.043,z*1.105) for x,z in window],offset=-2,wall=2,radius=1,printable=False,mount="diffuser")
    for i,(x,z) in enumerate(seats):
        spacer=cylinder(6.8,6.7,0,3.55).apply_transform(face).apply_translation((x,6.7,z))
        reg.add("R2"+str(i+1),"Bezel spacer","Carbon",spacer,printable=False)
    for sign,side in SIDES.items():
        arm = f.arm_info[side]
        wrist = arm["upper_mockup"]+arm["lower_mockup"]
        palm = min(f.mm["palm_length_"+side],f.mm["hand_length_"+side]-f.mm["middle_length_"+side])
        place = f.arm[sign] @ transform_matrix((0,-43,-wrist-.58*palm)) @ face
        reg.group("Hands",sign=sign,matrix=place,mount="palm")
        reg.add("D10","Palm light cradle","Garnet",item("palm"))
        reg.add("D11","Palm light ring","Pewter",item("palm-bezel").apply_translation((0,0,10)))
        reg.add("D12","Opal disc · 26 × 2","Ice",cylinder(26,2,10.1),mount="diffuser",printable=False)
        reg.add("D13","Seven-pixel RGB Jewel","Liner",cylinder(23,5,2.8),mount="lighting",printable=False)
        repeater(reg,sign)
        rear_mechanism(reg,sign)
        fasteners.rear_bolts(reg,sign)

    # Keep both kit items in front of the flank. Do not route cables across rear leaves.
    tray = transform_matrix((186,-149,f.waist-70)) @ rotate(49,[0,0,1]) @ face
    reg.group("Power",matrix=tray,mount="controller")
    reg.add("Q01","Controller tray","Steel",trimesh.load_mesh(CONTROLLER/"controller-base.stl"))
    reg.add("Q02","Service cover","Crimson",trimesh.load_mesh(CONTROLLER/"controller-cover-red.stl"))
    reg.add("Q03","Vent grille","Carbon",trimesh.load_mesh(CONTROLLER/"controller-grill.stl").apply_translation([0,0,44]))
    board = skin(flat(0),[(-42.5,-27.5),(42.5,-27.5),(42.5,27.5),(-42.5,27.5)],
                 wall=1.6,holes=[circle(x,y,1.7,24) for x in (-38.5,38.5) for y in (-23.5,23.5)],radius=1)
    board.apply_transform(rotate(-90,[1,0,0]))
    reg.add("Q04","KiCad A0 carrier · board envelope","Matte",board.apply_translation((0,0,9)),mount="lighting",printable=False)
    fasteners.controller_bolts(reg,tray)
    pouch = transform_matrix((-186,-149,f.waist-70)) @ rotate(-49,[0,0,1]) @ face
    reg.group("Power",matrix=pouch,mount="power")
    reg.add("Q05","USB bank · in removal pouch","Matte",rounded_box(90.3,63,23,7,(0,0,17.5)),printable=False)
    reg.add("Q06","Soft battery pouch flap","Garnet",rounded_box(101,72,4,7,(0,0,32)),printable=False)
    reg.add("Q07","Master cut-off · accessible","Amber",rounded_box(26,17,9,4,(19,8,39)),printable=False)
    reg.add("Q08","Momentary mode button","Steel",cylinder(13,6,34).apply_translation((-22,8,0)),printable=False)


def repeater(reg,sign):
    # An exterior pocket on the biceps strap. Keep the hard enclosure off skin
    # and route both flexible tails toward the free edge of the cuff.
    form=rotate(40,[0,0,1]) @ rotate(90,[1,0,0])
    matrix=reg.fit.arm[sign] @ form @ transform_matrix((0,-134,81))
    reg.group("Upper arms", sign=sign, matrix=matrix, mount="repeater")
    for tag,component,name,finish in [
        ("X01","tray","Repeater tray","Steel"),("X02","cover","Repeater cover","Garnet")
    ]:
        part=reg.add(tag,name,finish,item("inline-repeater-"+component))
        inverse=np.linalg.inv(matrix)
        if component=="cover":
            inverse=rotate(180,[1,0,0]) @ inverse
        part.metadata["print_datum"]=inverse
    reg.add("X03","Dark signal repeater","Liner",cylinder(12.5,2.5,3),printable=False,mount="lighting")
    fasteners.repeater_bolts(reg,sign,matrix)


def rear_mechanism(reg,sign):
    from controls import build_pulls
    build_pulls(reg,sign)
    axis,py,pz = reg.fit.pivot
    mount = transform_matrix((sign*axis,py,pz),side=sign)
    for fixed in (False,True):
        direction = 1 if fixed else -1
        movement = "" if fixed else "wing"
        label = "Stationary" if fixed else "Moving"
        reg.group("Entry",sign=sign,matrix=mount,move=movement,mount="rail")
        tf = transform_matrix((direction*5,-2.75,-150),side=direction) @ rotate(90,[1,0,0])
        rail = trimesh.load_mesh(RAIL).apply_transform(tf)
        reg.add("G01" if fixed else "G02",label+" A1 rail","Steel",rail,printable=False)
        if fixed:
            for j,station in enumerate((-86,86)):
                pin = cylinder(8.7,53,station-26.5)
                reg.add("G3"+str(j+1),"Removable hinge barrel","Pewter",pin,printable=False)
        for j,station in enumerate((-86,86)):
            # Nominal leaves, bores per National Hardware N139-659. Excludes swage and head shape.
            plate = skin(flat(-.79375),[(4.5,-25.4),(25.4,-25.4),(25.4,25.4),(4.5,25.4)],
                         wall=1.95625,radius=.5,
                         holes=[circle(17.4625,dy,2.25,32) for dy in (-17.4625,17.4625)])
            plate.apply_transform(transform_matrix((0,0,station),side=direction))
            reg.add(("G1" if fixed else "G2")+str(j+1),label+" hinge leaf","Pewter",plate,printable=False)
    reg.group("Entry",sign=sign,matrix=mount,move="wing",mount="controls")
    reg.add("G04","Twin pull arm","Gold",item("horn").apply_translation((0,0,-144)))
    reg.group("Entry",sign=sign,matrix=mount,mount="controls")
    for j,(code,x,y,z0) in enumerate([("guide-open",42,42,-143),("guide-close",-42,-48,-131)]):
        reg.add("G0"+str(j+5),["Opening guide","Closing guide"][j],
                "Steel",item(code).apply_translation((0,0,-144)))
        reg.add("G0"+str(j+7),"Cord roller","Amber",cylinder(11,9.6,z0+4.2,4.6)
                .apply_translation((x,y,0)),printable=False)
