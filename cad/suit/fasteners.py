"""Check stock fastener envelopes and seating faces in the assembled frame.

A single solid represents a screw plus any washer and nut on it. Hex hardware
uses a conservative circumscribed diameter except inside the reactor nut trap.
Fastener threads, pilot deformation and soft caps must be checked physically.
"""
import math
import numpy as np
import trimesh


def stack(diameter,length,head,*,seat=0,washer=None,nut=None,tip=None,insert=None):
    # +Z toward screw head, seat is the underside of that head.
    lower=seat-length
    intervals=[(lower,seat,diameter/2),(seat,seat+head[1],head[0]/2)]
    if tip is not None:
        intervals[0]=(lower+tip,seat,diameter/2)
        intervals.insert(0,(lower,lower+tip,.725))
    for row in (nut,washer,insert):
        if row:
            bottom,top,width=row
            intervals.append((bottom,top,width/2))
    points=sorted({p for start,end,_ in intervals for p in (start,end)})
    ring=[(0,points[0])]
    for a,b in zip(points,points[1:]):
        mid=(a+b)/2
        if b-a<1.e-5:
            continue
        r=max(q for v,w,q in intervals if v<mid<w)
        if ring[-1][0]==r:
            ring.pop()
        ring.extend([(r,a),(r,b)])
    ring.append([0,points[-1]])
    return trimesh.creation.revolve(ring,sections=32)


def rear_bolts(reg,sign):
    from hardware import rotate
    from controls import frame
    for direction in (1,-1):
        moving=direction<0
        reg.group("Entry",sign=sign,matrix=frame(reg.fit,sign),mount="bolts",move="wing" if moving else "")
        x=17.4625*direction
        for j,offset in enumerate((-103.4625,-68.5375,68.5375,103.4625)):
            bolt=stack(4,12,(8,2.35),seat=-.79375,washer=(-6.55,-5.75,9),nut=(-11.55,-6.55,8.1))
            bolt.apply_transform(rotate(-90,[1,0,0])).apply_translation((x,0,offset))
            reg.add(("G91" if moving else "G90")+str(j+1),"Hinge · M4 × 12 set","Steel",bolt,printable=False)
        seat=-5.75 if moving else -10.75
        for j,z in enumerate((-138,-118)):
            length=16 if moving else 20
            bolt=stack(4,length,(8,2.35),seat=2.25,washer=(seat-.8,seat,9),nut=(seat-5.8,seat-.8,8.1))
            bolt.apply_transform(rotate(-90,[1,0,0])).apply_translation((x,0,z))
            reg.add(("G93" if moving else "G92")+str(j+1),f"Control · M4 × {length} set","Steel",bolt,printable=False)
    reg.group("Entry",sign=sign,matrix=frame(reg.fit,sign),mount="bolts")
    for j,(x,y,z) in enumerate([(42,42,-125),(-42,-48,-113)]):
        bolt=stack(4,25,(8,2.35),seat=z,washer=(z-18.8,z-18,9),nut=(z-23.8,z-18.8,8.1))
        reg.add("G94"+str(j+1),"Roller axle · M4 × 25 set","Pewter",bolt.apply_translation((x,y,0)),printable=False)


def reactor_bolts(reg,frame):
    reg.group("Reactor",matrix=frame,mount="bolts")
    for j,(x,y) in enumerate([(-28,-28),(-28,28),(28,-28),(28,28)]):
        bolt=stack(3,10,(5.6,1.8),seat=3.2,washer=(-3.7,-3.2,6.8),nut=(-6.1,-3.7,6.4))
        reg.add("R5"+str(j+1),"Flange · M3 × 10 set","Steel",bolt.apply_translation((x,y,0)),printable=False)
    # Round envelope of the seated hex nut uses its across-flats dimension.
    for mark,seat,base,length in [("43",16.2,14.5,16),("46",25.2,23.6,25)]:
        reg.group("Reactor",mark,matrix=frame,mount="bolts")
        for j,angle in enumerate((30,150,270)):
            bolt=stack(3,length,(5.6,1.8),seat=seat,washer=(base,seat,6.55),nut=(.3,2.7,5.53))
            loc=(33*math.cos(math.radians(angle)),33*math.sin(math.radians(angle)),0)
            reg.add("R6"+str(j+1),f"Bezel · M3 × {length} set","Steel",bolt.apply_translation(loc),printable=False)


def controller_bolts(reg,frame):
    reg.group("Power",matrix=frame,mount="bolts")
    for j,(sx,sy) in enumerate([(-1,-1),(1,-1),(1,1),(-1,1)]):
        bolt=stack(3,6,(5.6,2.0),seat=11.1,washer=(10.6,11.1,6.6),insert=(4.8,9,4.1))
        reg.add("Q1"+str(j+1),"PCB · M3 × 6 set","Steel",
                bolt.apply_translation((38.5*sx,23.5*sy,0)),printable=False)
        bolt=stack(3,8,(5.6,1.9),seat=44,insert=(35.6,41.6,4.3))
        reg.add("Q2"+str(j+1),"Cover · M3 × 8 set","Steel",
                bolt.apply_translation((45.4*sx,29.1*sy,0)),printable=False)
        # Recessed head length includes the cone. The pilot is represented
        # by the core swept inside it, not an overlapping threaded surface.
        bolt=trimesh.creation.revolve([(0,39.35),(.725,39.35),(.725,44.05),(1,44.05),
                                     (1,44.45),(1.9,45.35),(0,45.35)],sections=32)
        reg.add("Q3"+str(j+1),"Grille · M2 × 6","Steel",
                bolt.apply_translation((32*sx,12*sy,0)),printable=False)


def repeater_bolts(reg,sign,matrix):
    reg.group("Upper arms",sign=sign,matrix=matrix,mount="bolts")
    # Local core envelope only below the lid, since the threads displace plastic.
    for j,(sx,sy) in enumerate([(-1,-1),(1,-1),(1,1),(-1,1)]):
        bolt=stack(2,10,(3.9,1.6),seat=16.3,tip=8.55)
        reg.add("X1"+str(j+1),"Repeater · M2 × 10","Steel",
                bolt.apply_translation((11.25*sx,23.25*sy,0)),printable=False)
