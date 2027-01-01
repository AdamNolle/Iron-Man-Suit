"""Flexible backing, stand-off covers and purchased trainer envelopes.
Soft pattern dimensions are reference paths. Cut with allowances and trim on the wearer.
"""
import math

import numpy as np
import trimesh

from geometry import Sweep, circle, flat
from fitting import SIDES, transform_matrix
from hardware import rounded_box, rotate, hand


def handle(reg,code,label,item,center,yaw,finish):
    pose=transform_matrix(center) @ rotate(yaw,[0,0,1]) @ rotate(90,[1,0,0])
    mesh=reg.add(code,label,finish,hand(item).apply_transform(pose))
    datum=np.linalg.inv(reg.matrix @ pose)
    if np.linalg.det(datum[:3,:3])<0:
        datum[0]*=-1
    mesh.metadata["print_datum"]=datum


def build_releases(reg):
    z=reg.fit.waist
    for sign in SIDES:
        frame=transform_matrix((0,0,z),side=sign)
        for code,label,item,center,yaw,finish,region,mode in [
            ("G53","Upper peel grip · 50 mm","peel-50",(168,-169,99),24,"Scarlet","Entry","upper-peel"),
            ("G54","Lower peel grip · 25 mm","peel-25",(210,-146,10),33,"Scarlet","Entry","tear"),
            ("P16","Lift-off apron grip · 12 mm","peel-12",(84,-178,-108),9,"Garnet","Pelvis","peel"),
            ("P17","Belt grip · 25 mm","peel-25",(243,-79,-68),75,"Carbon","Pelvis","hip-release")]:
            reg.group(region,sign=sign,matrix=frame,mount=mode,move="access" if code=="P16" else "")
            handle(reg,code,label,item,center,yaw,finish)


def build_layers(reg):
    build_releases(reg)
    f = reg.fit
    axis,py,pz=f.pivot
    # Flares are positioned above the armour opening, with no strap across the throat.
    reg.group("Chest",matrix=transform_matrix((0,0,f.reactor)),mount="flex")
    def neck(u,v,t):
        return np.column_stack((u,-161+.22*v+.00155*u*u-t,110+v+.00155*u*u))
    reg.panel("C08","Upper breast return","Crimson",neck,
              [(-44,17),(-37,25),(-24,15),(24,15),(37,25),(44,17),
               (38,4),(28,1),(-28,1),(-38,4)],offset=5)
    reg.trim("C09","Upper breast lip","Steel",neck,
             [(-38,19),(-29,14),(-25,10),(25,10),(29,14),(38,19),(34,9),
              (22,4),(-22,4),(-34,9)],offset=7.5)
    for sign,side in SIDES.items():
        mat=transform_matrix((0,0,pz),side=sign)
        reg.group("Entry",sign=sign,matrix=mat,mount="carrier")
        # This return connects the underarm band to the fixed leaf of the hinge.
        # The top and rear are free for access. Keep daylight below the axilla.
        def sideband(u,v,t):
            start=np.interp(v,[-117,-50,32,80],[210,216,217,191])
            x=np.interp(u,[-23,0,40,80,101,115],[0,-2,1,7,17,53])
            return np.column_stack((start+x+t,u,v))
        reg.panel("G40","Underarm return","Crimson",sideband,
                  [(-21,-17),(-9,15),(55,31),(86,22),(96,0),(101,-76),
                   (65,-96),(-15,-89)],offset=-5)
        reg.trim("G41","Side stripe","Garnet",sideband,
                 [(-7,-56),(11,-28),(20,-32),(8,-51),(64,-80),(10,-70)],offset=-2.4)
        reg.trim("G42","Hinge fairing","Gold",sideband,
                 [(29,-13),(54,20),(75,15),(43,-21),(82,-59),(66,-60)],offset=-2.4)
        reg.panel("G43","Rear support sling","Liner",sideband,
                  [(-17,9),(68,34),(103,19),(114,9),(114,-48),(93,-59),(-19,-64)],
                  offset=-12,wall=1.5,printable=False,mount="textile")
        rear=transform_matrix((axis*sign,py,pz),side=sign)
        reg.group("Entry",sign=sign,matrix=rear,mount="rail")
        def shroud(u,v,t):
            return np.column_stack((u, 6+3*np.sin(np.pi*(u-14)/21)+t,v))
        reg.panel("G44","Outer hinge guard","Garnet",shroud,
                  [(15,-99),(27,-104),(32,-86),(32,61),(28,112),(13,108),(13,46),(14,-72)])
        reg.trim("G45","Hinge guard flash","Crimson",shroud,[(20,-67),(26,-35),(26,66),(19,91)])
        # The rib is integral. A separate textile tail keeps each handle soft at the hand.
        reg.group("Entry",sign=sign,matrix=mat,mount="pull")
        handle(reg,"G51","Open · ribbed tab","open",(125,-193,-98),29,"Amber")
        handle(reg,"G52","Close · smooth tab","close",(163,-179,-91),29,"Carbon")
        # These flexible accents dress the bend zones. Never glue them across two rigid shells.
        reg.group("Elbows",sign=sign,matrix=f.arm[sign] @ transform_matrix((0,0,-f.arm_info[side]["upper_mockup"])),
                  mount="textile")
        elastic=Sweep([(-39,60,61,0,0),(0,61,62,0,0),(40,60,61,0,0)],61)
        for i in range(3):
            v=-10+i*12
            reg.panel("E1"+str(i+1),"Flexible elbow rib","Steel" if i==1 else "Matte",elastic,
                      [(-57,v-4),(-28,v-6),(28,v-6),(53,v-4),(52,v+4),(22,v+3),
                       (-31,v+3),(-56,v+6)],wall=1.7,printable=False)

        # Two top segments conceal the independent thigh suspender straps.
        reg.group("Thighs",sign=sign,matrix=transform_matrix((0,0,f.joint-6),side=sign),mount="thigh")
        upper=Sweep([(-175,127,147,119,11),(-84,133,158,118,16),
                     (0,134,164,119,19)],110)
        reg.panel("T05","Upper thigh tasset","Garnet",upper,
                  [(-4,-98),(6,-73),(42,-41),(75,-36),(110,-48),(111,-76),
                   (87,-86),(14,-111),(-9,-113)],offset=18)
        reg.trim("T06","Floating thigh edge","Crimson",upper,
                 [(0,-95),(26,-70),(52,-49),(99,-48),(85,-67),(42,-90),(4,-104)],offset=20.65)
        reg.group("Thighs",sign=sign,matrix=transform_matrix((0,0,f.joint),side=sign),mount="thigh")
        reg.panel("T07","Rear thigh tasset","Garnet",upper,
                  [(190,-84),(243,-58),(295,-79),(362,-93),(433,-111),
                   (425,-144),(333,-159),(268,-132),(224,-138)],offset=7)
        # Shoe and sole are simple clearance aids only. Never print a walking surface.
        ankle=f.mm["knee_height_"+side]-f.mm["shin_length_"+side]
        sec=f.section(max(ankle,115),"leg",sign)
        length=f.mm["shoe_length_"+side]
        heel=f.mm["heel_width_"+side]
        h=f.mm["collar_height_"+side]
        w=f.mm["shoe_width_"+side]
        cy=sec["cy"]+.225*length
        foot_center=.80*f.section(22,"leg",sign)["cx"] + .20*sec["cx"]
        reg.group("Boots",sign=sign,matrix=transform_matrix((foot_center*sign,cy,-f.a["sole_rise"]),side=sign),mount="shoe")
        def trainer(u,v,t):
            reach=length
            stations=np.array([0,25,70,.48*reach,.75*reach,.91*reach,reach])
            width=np.interp(v,stations,[heel*.16,heel*.48,heel*.5,w*.527,w*.518,w*.46,w*.24])
            top=np.interp(v,stations,[57,h-16,h-12,f.mm["instep_height_"+side]-6,80,64,44])
            # The top patch curves down to the middle of the sidewall.
            return np.column_stack([width*u/60,-v,np.maximum(24,26+(top-26)*np.maximum(0,1-(abs(u)/60)**2.45)**.46)+t])
        reg.panel("O08","Trainer upper · envelope","Carbon",trainer,
                  [(-60,136),(-31,147),(31,147),(60,136),(60,length-3),(-60,length-3)],wall=1.4,area=23,printable=False)
        sole=rounded_box(w-1,length-2,f.a["sole_rise"],heel/2-4,(0,-length/2,f.a["sole_rise"]/2))
        reg.add("O09","Trainer sole · envelope","Liner",sole,printable=False)
        # These foam spats stay on the shoe and terminate below the shin.
        gaiter = Sweep([(89,58,63,0,-61),(130,61,65,0,-65),(176,58,62,0,-70)],61)
        reg.group("Boots",sign=sign,matrix=transform_matrix((sec["cx"]*sign,cy,-f.a["sole_rise"]),side=sign),mount="textile")
        reg.panel("O12","Flexible ankle spat","Garnet",gaiter,
                  [(62,92),(123,99),(155,114),(209,116),(243,104),(312,91),
                   (312,158),(215,174),(145,171),(70,156)],wall=2.2,area=24,printable=False)
