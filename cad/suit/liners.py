"""Flexible backing, stand-off covers and purchased trainer envelopes.
Soft pattern dimensions are reference paths. Cut with allowances and trim on the wearer.
"""
import math

import numpy as np
import trimesh

from geometry import Sweep, circle, flat
from fitting import SIDES, transform_matrix
from hardware import rounded_box, rotate, hand
from controls import TABS, TAB_YAW
from tailor import suspend, BELT


def handle(reg,code,label,item,center,yaw,finish):
    pose=transform_matrix(center) @ rotate(yaw,[0,0,1]) @ rotate(90,[1,0,0])
    mesh=reg.add(code,label,finish,hand(item).apply_transform(pose))
    datum=np.linalg.inv(reg.matrix @ pose)
    if np.linalg.det(datum[:3,:3])<0:
        datum[0]*=-1
    mesh.metadata["print_datum"]=datum


def woven_end(reg, code, center, yaw):
    """A parked web end through the two real grip slots.

    This models the short moving end only. Continue from the upper return
    into its own garment strap. Nothing joins an opening across the back.
    """
    from shapely.geometry import LineString
    key,width,label,finish={
        "G53":("G55",50,"Upper peel web","Garnet"),
        "G54":("G56",25,"Lower peel web","Garnet"),
        "P16":("P19",12,"Apron pull web","Garnet"),
        "P17":("P20",25,"Belt release web","Carbon"),
    }[code]
    end=-15 if code=="P16" else -41
    route=[(17,-1.55),(10,-1.55),(9,-.55),(9,3.52),
           (8,4.52),(2,4.52),(1,3.52),(1,-.55),
           (0,-1.55),(-15,-1.55)]
    if end<-15:
        route.extend([(-19,1.5),(-25,3.9),(-32,3.9),(-36,4.04),(-39,4.48),(end,4.63)])
    profile=LineString(route).buffer(.6,cap_style=2,quad_segs=6)
    web=trimesh.creation.extrude_polygon(profile,width,engine="earcut")
    # Map local length and stand-off onto the same OpenSCAD grip datum.
    web.vertices=np.column_stack([web.vertices[:,2]-width/2,web.vertices[:,0],web.vertices[:,1]])
    x,y,_=web.vertices.T.copy()
    # The full width goes through the grip. Only the final loose corners
    # turn under on the long pull ends. Keep the central grip target flat.
    if end<-15:
        web.vertices[:,0] *= 1.-.15*np.clip((-y-33.)/8.,0.,1.)**1.6
    web.metadata.update(webCode=key,webWidth=width,
                        webUV=np.column_stack((.5+x/width,np.clip((y-end)/60.,.002,.998))))
    pose=transform_matrix(center) @ rotate(yaw,[0,0,1]) @ rotate(90,[1,0,0])
    reg.add(key,label,finish,web.apply_transform(pose),mount="web-end",printable=False)


def build_releases(reg):
    z=reg.fit.waist
    for sign in SIDES:
        frame=transform_matrix((0,0,z),side=sign)
        for code,label,item,center,yaw,finish,region,mode in [
            ("G53","Upper peel grip · 50 mm","peel-50-chest",(168,-169,99),24,"Crimson","Entry","upper-peel"),
            ("G54","Lower peel grip · 25 mm","peel-25-chest",(210,-146,10),33,"Crimson","Entry","tear"),
            ("P16","Lift-off apron grip · 12 mm","peel-12",(27,-185,-108),9,"Garnet","Pelvis","peel"),
            ("P17","Belt grip · 25 mm","peel-25",(243,-79,-68),75,"Carbon","Pelvis","hip-release")]:
            if code.startswith("G"):center=suspend(center)
            if code=="P17":center=np.array(center)+[*BELT,0.]
            reg.group(region,sign=sign,matrix=frame,mount=mode,move="access" if code=="P16" else "")
            handle(reg,code,label,item,center,yaw,finish)
            woven_end(reg,code,center,yaw)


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
        reg.group("Entry",sign=sign,matrix=mat,mount="side-sling")
        # Keep the upper wing on this side of the stationary textile
        # support. It ends forward of the hinge and below the free shoulder.
        def sideband(u,v,t):
            start=np.interp(v,[-117,-50,32,72,116,164],[210,216,217,215,208,203])
            x=np.interp(u,[-64,-36,-23,0,40,80,101,115,141],[-20,-4,0,-2,1,7,17,53,65])
            upper=np.clip((v-37)/60,0,1)
            wrap=np.interp(u,[-64,-31,-7,22,48,75,96,111,141],
                           [-26,-2,5,5,-1,-9,-16,-26,-37])
            # A wide rolled ridge follows the ribs and dies into the aft bevel.
            rib=3.8*np.maximum(0,1-abs(u-.40*(v-84)-38)/17)**1.5
            rear_scoop=12.4*np.clip((u-97)/14,0,1)*np.maximum(0,1-abs(v-75)/32)
            shape=upper*(wrap+rib)-rear_scoop
            return np.column_stack((start+x+shape+t,u,v))

        return_mesh=reg.panel("G40","Sculpted axillary return","Crimson",sideband,
                  [(-21,-17),(-12,27),(-24,54),(-42,87),(-42,104),(-27,106),
                   (3,108),(31,109),(54,108),(74,108),(87,124),(103,115),
                   (117,99),(118,81),(110,57),(101,21),(96,0),(101,-76),
                   (65,-96),(-15,-89)],offset=-5.82,area=15,wall=3.20)
        # The steep aft wrap needs a local backing to retain the normal wall.
        # Move only the inner surface after engraving, keeping the exact outer
        # face, trim seats and outside bore rims in their original positions.
        uv=return_mesh.metadata["uv"]
        u,v=uv.T
        backing=np.zeros_like(u)
        for center_u,center_v,width,height,extra in (
            (114.5,73.,11.,19.,1.28),
            (102.,98.,13.,16.,.65),
            (102.,27.,13.,19.,.55),
        ):
            radius=((u-center_u)/width)**2+((v-center_v)/height)**2
            backing+=extra*np.maximum(0.,1.-radius)**2
        return_mesh.vertices[:len(uv)]-=backing[:,None]*mat[:3,0]
        reg.trim("G41","Side stripe","Garnet",sideband,
                 [(-7,-56),(11,-28),(20,-32),(8,-51),(64,-80),(10,-70)],offset=-2.15)
        reg.trim("G42","Stepped axillary vane","Gold",sideband,
                 [(29,-13),(37,38),(53,70),(48,90),(33,97),(46,101),
                  (66,97),(73,84),(69,65),(52,33),(49,5),(72,-28),
                  (82,-59),(66,-60)],offset=-2.05,area=10,wall=2.06)
        reg.panel("G43","Rear support sling","Liner",sideband,
                  [(-17,9),(68,34),(103,19),(114,9),(114,-48),(93,-59),(-19,-64)],
                  offset=-12,wall=1.5,printable=False,mount="textile")
        rear=transform_matrix((axis*sign,py,pz),side=sign)
        reg.group("Entry",sign=sign,matrix=rear,mount="rail")
        def shroud(u,v,t):
            # Wrap the stationary side only. The slot for G31/G32 and the
            # swept volume behind the left/right leaves remain open.
            a=np.interp(u,[0,6.7,12.2,18.2,23.6,28.1,31,34.2],[0,.1,.14,.43,.91,1.2,1.44,1.56])
            x=np.interp(u,[0,6.7,12.2,18.2,23.6,28.1,31,34.2],[9,15,20,26,31,35,37,38])
            x+=np.interp(v,[-98,-34,31,70,140],[1,0,-3,-5,-5])*np.clip((u-9)/10,0,1)
            y=np.interp(u,[0,6.7,12.2,18.2,23.6,28.1,31,34.2],[10,13,15,15,13,11,9,6])
            return np.column_stack((x+t*np.sin(a), y+t*np.cos(a),v))
        reg.panel("G44","Outer hinge guard","Garnet",shroud,
                  [(3,-93),(8,-101),(24,-107),(30,-93),(33,-64),(34,16),
                   (30,81),(26,138),(16,145),(8,131),(4,46)],wall=2.6,area=9)
        reg.trim("G45","Hinge guard flash","Crimson",shroud,
                 [(9,-69),(12,-51),(14,-44),(18,2),(16,39),(11,48),(11,90),
                  (17,125),(22,127),(25,76),(24,49),(29,-10),(29,-70),(22,-94),(11,-85)],
                  area=5,offset=3.65,wall=2.15)
        # A second, independently removable return shields the pull posts.
        # The lower and inboard edges stay open for free lead and inspection.
        def guard(u,v,t):
            u0=[0,14,31,44,58,68,80,98,116,141,156]
            a=np.interp(u,u0,[.53,.59,.74,.94,1.24,1.41,1.57,1.65,1.72,1.86,1.98])
            x=np.interp(u,u0,[21,32,41,50,55,56,55,53,51,46,42])
            y=np.interp(u,u0,[85,78,72,63,54,40,28,10,-7,-32,-46])
            amount=np.interp(v,[-180,-154,-135,-112,-92,-69,-39],[.95,1.,1.,1.,.92,.84,.8])
            # A kicked outer crease follows the curve over the cap.
            k=np.clip(1-abs(v+97-.23*(u-38))/15,0,1)*3
            return np.column_stack(((x-14)*amount+14+(t+k)*np.sin(a),
                                    y*amount+(t+k)*np.cos(a),v))
        reg.panel("G60","Pull post shield","Crimson",guard,
                  [(14,-119),(15,-144),(32,-154),(51,-145),(66,-119),(93,-113),(127,-117),
                   (151,-101),(151,-86),(126,-62),(84,-52),(62,-69),(39,-76),(22,-94)],
                  radius=2.4,wall=2.46,area=12)
        reg.trim("G61","Pull post crest","Gold",guard,
                 [(21,-118),(25,-137),(42,-143),(61,-104),(86,-101),(142,-98),
                  (137,-84),(113,-82),(56,-96),(39,-125),(29,-118),(24,-107)],
                 offset=3.8,wall=2.15,area=10)
        # A separate hand-removable shell over the outside rail, on
        # the stationary side. Remove this first for access to both pins.
        def brow(u,v,t):
            row=[-82,-50,-14,16,37,58,82,105,123,155]
            stations=[70,84,101,117,128,142,158]
            x=np.interp(u,stations,[211,222,235,248,257,267,278])
            taper=np.interp(v,row,[9,7,4,3,2,0,-6,-12,-17,-23])
            y=np.interp(u,stations,[121,125,129,132,134,137,141])
            skirt=np.interp(v,row,[3,4,5,6,6,6,6,5,4,0])
            y+=skirt*np.clip((147-u)/57,0.,1.)
            angle=np.interp(u,stations,[.34,.30,.27,.22,.23,.30,.36])
            swage=1.5*np.clip(1.-abs(u-.11*(v+62)-99)/18,0,1)**1.8
            n=swage+t
            return np.column_stack((x+taper+n*np.sin(angle),y-n*np.cos(angle),v))
        reg.group("Entry",sign=sign,matrix=mat,mount="side-sling")
        reg.panel("G69","Fixed rail cheek","Crimson",brow,
             [(74,-52),(101,-77),(127,-73),(143,-48),(154,-21),(157,16),
              (156,80),(154,136),(137,155),(116,155),(102,147),(96,117),
              (74,41),(74,14),(92,-22)],wall=2.6,area=8,radius=2.7)
        reg.trim("G70","Swept rail channel","Garnet",brow,
             [(83,-44),(103,-57),(127,-52),(128,-31),(114,-29),(105,-10),
              (105,23),(134,69),(139,115),(129,141),(115,127),(108,99),(118,75),
              (87,31),(83,16),(100,-27)],offset=3.8,wall=2.2,area=5,radius=2.1)
        # The rib is integral. A separate textile tail keeps each handle soft at the hand.
        reg.group("Entry",sign=sign,matrix=mat,mount="pull")
        handle(reg,"G51","Open · ribbed tab","open",TABS[True],TAB_YAW,"Amber")
        handle(reg,"G52","Close · smooth tab","close",TABS[False],TAB_YAW,"Carbon")
        # Two top segments conceal the independent thigh suspender straps.
        reg.group("Thighs",sign=sign,matrix=transform_matrix((0,0,f.joint-6),side=sign),mount="thigh")
        from thigh import hip_surface, hip_fraction
        contour=hip_surface(f,sign)
        scale=.65+.015*hip_fraction(f)
        def upper(u,v,t):
            return contour(u,v*scale,t)
        backing=reg.panel("Y02","Soft tasset backing","Carbon",upper,
                  [(-18,-120),(-18,-69),(14,-37),(62,-11),(101,-12),(121,-29),
                   (121,-104),(102,-106),(58,-120),(14,-129),(-7,-130)],
                  offset=5.0,wall=0.9,area=12,mount="textile",printable=False)
        backing.metadata["stockGroup"]="stretch-hip-yoke"
        reg.panel("T05","Upper thigh tasset","Crimson",upper,
                  [(-20,-133),(-21,-66),(1,-42),(39,-17),(73,-7),(103,-8),(128,-32),
                   (126,-79),(118,-105),(95,-110),(76,-120),(59,-141),
                   (37,-185),(23,-217),(12,-224),(1,-221),(-9,-195),(-12,-165)],offset=7.5,area=12,radius=3.3)
        reg.trim("T06","Floating thigh edge","Scarlet",upper,
                 [(-11,-155),(19,-132),(48,-101),(91,-78),(115,-80),(101,-100),
                  (83,-109),(46,-130),(24,-155),(10,-180),(-1,-175)],offset=10.15)
        reg.group("Thighs",sign=sign,matrix=transform_matrix((0,0,f.joint),side=sign),mount="thigh")
        reg.panel("T07","Rear thigh tasset","Garnet",hip_surface(f,sign,rear=True),
                  [(201,-150),(217,-104),(235,-75),(266,-68),(302,-71),(341,-84),
                   (371,-104),(391,-134),(384,-154),(366,-185),(316,-200),
                   (265,-175),(227,-164)],offset=6.5,area=14,radius=3.2)
        # The return sits between the raised edge and the hamstring shield.
        side_cap=hip_surface(f,sign,rear=True)
        reg.panel("T19","Greater trochanter fairing","Crimson",side_cap,
                  [(127,-117),(131,-72),(145,-58),(172,-57),(194,-68),(210,-105),
                   (208,-126),(187,-141),(166,-117),(152,-104)],offset=5.9,area=18)
        reg.trim("T20","Hip vent rib","Pewter",side_cap,
                 [(143,-80),(162,-71),(174,-80),(198,-109),(196,-123),
                  (173,-101),(165,-88),(144,-89)],offset=8.7,area=10)
        # A fallback trainer envelope, independent of the removable FLEX shoe trial.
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
            # Use the same two measured stations as the hard instep and the
            # folding tongue, including when the crease is ahead of three quarters.
            peak=f.mm["instep_set_"+side]
            crease=f.mm["bend_set_"+side]
            toe=f.mm["toe_height_"+side]
            stations=np.array([0,25,70,peak,crease,.91*reach,reach])
            width=np.interp(v,stations,[heel*.16,heel*.48,heel*.5,w*.527,w*.518,w*.46,w*.24])
            top=np.interp(v,stations,[57,h-16,h-12,f.mm["instep_height_"+side]-6,toe+15,toe,44])
            # The top patch curves down to the middle of the sidewall.
            return np.column_stack([width*u/60,-v,np.maximum(24,26+(top-26)*np.maximum(0,1-(abs(u)/60)**2.45)**.46)+t])
        reg.panel("O08","Trainer upper · envelope","Carbon",trainer,
                  [(-60,136),(-31,147),(31,147),(60,136),(60,length-3),(-60,length-3)],wall=1.4,area=23,printable=False)
        from footwear import Dimensions,sole_top,slab
        from shapely.geometry import box
        dim=Dimensions.from_fit(f,side)
        # The forefoot lowers into the footbed. Keep 1 mm at the top
        # for the sock and insole inside the purchased trainer proxy.
        radius=heel/2-4
        outsole=box(-w/2+.5+radius,1+radius,w/2-.5-radius,length-1-radius).buffer(radius)
        sole=slab(outsole,lambda x,y:np.zeros_like(x),lambda x,y:sole_top(dim,y)-1.)
        sole.apply_scale([1.,-1.,1.])
        reg.add("O09","Trainer sole · envelope","Liner",sole,printable=False)
        # These foam spats stay on the shoe and terminate below the shin.
        # Tuck the soft rear hem under the counter and blend into the side rails.
        gaiter=Sweep([(72,50,59,foot_center-sec["cx"],-52),
                         (89,52,61,(foot_center-sec["cx"])*.76,-53.5),
                         (104,56,62,(foot_center-sec["cx"])*.42,-57),
                         (121,60,64,0,-63),(130,61,65,0,-65),(176,58,62,0,-70)],61)
        reg.group("Boots",sign=sign,matrix=transform_matrix((sec["cx"]*sign,cy,-f.a["sole_rise"]),side=sign),mount="textile")
        from boot_rails import ribbing, ankle_rails
        knit=reg.panel("O12","Ribbed ankle wrap","Garnet",gaiter,
                  [(62,87),(97,77),(131,74),(165,72),(205,72),(235,74),(278,79),(312,87),
                   (312,158),(215,174),(145,171),(70,156)],wall=2.2,area=8,printable=False)
        ribbing(knit,99.,168.,9.,.38)
        ankle_rails(reg,gaiter)
