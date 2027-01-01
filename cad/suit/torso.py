"""Interchangeable pectorals and dorsal leaves on a common harness."""
import math
import numpy as np
from geometry import BOTH, MARKS, Sweep, circle, flat
from fitting import SIDES, transform_matrix


def build_chest(reg):
    fit = reg.fit
    m = fit.mm
    mid = fit.reactor
    width = m["chest_width"]/2 + fit.growth
    deep = m["chest_depth"]/2 + fit.growth
    # Positive t is always away from the wearer. The lens flange mounts on a flat bridge.
    front = Sweep([
        (-165, width-11, deep-9, 0,-25),
        (-76, width, deep+6, 0,-23),
        (-2, width, deep+11, 0,-22),
        (55, width, deep+7, 0,-17),
        (95, width-5, deep-9, 0,-12),
        (142, width-18, deep-23, 0,-13),
        (180, width-29, deep-45, 0,-14),
    ], 190, exponent=.92)
    zaxis = (0,0,mid)
    reg.reactor_y = -deep - 39
    reg.group("Chest", matrix=transform_matrix(zaxis), mount="bridge")
    holes = [circle(0,0,33)] + [circle(x,z,1.85,20) for x in (-28,28) for z in (-28,28)]
    reg.panel("C01", "Reactor bridge", "Garnet", flat(reg.reactor_y),
              [(-60,37),(-41,60),(41,60),(60,37),(57,-33),(37,-57),(-37,-57),(-57,-33)],
              holes=holes, wall=3.2, radius=4)
    for sign in SIDES:
        matrix = transform_matrix(zaxis,side=sign)
        reg.group("Chest", sign=sign, matrix=matrix, mount="carrier")
        reg.panel("C02","Shoulder yoke","Pewter",front,
                  [(13,108),(70,118),(99,154),(147,169),(202,145),(232,107),(213,82),(140,97),(111,78),(44,86)],offset=-7)
        reg.trim("C03","Floating clavicle rail","Gold",front,
                 [(87,115),(108,151),(148,161),(179,146),(167,119),(132,127),(114,107)],offset=-3.5)
        reg.panel("C04","Side carrier","Carbon",front,
                  [(164,-79),(205,-90),(273,-74),(291,-47),(291,42),(235,56),(182,22)],offset=-3)
        def yoke(u,v,t):
            # Join the chest edge to the two shoulder straps, leaving the throat open.
            theta = v*(np.pi/224)
            cs, sn = np.cos(theta), np.sin(theta)
            # Use a quarter ellipse at every width. The constant-X rule avoids
            # folding the inside edge when the strap climbs over the shoulder.
            x = 22 + 1.19*u
            z = np.interp(u,[0,55,83,110,166],[106,120,148,165,122])
            y = np.interp(u,[0,55,83,110,166],[-158,-146,-129,-119,-89])
            ey = np.interp(u,[0,26,61,85,132,166],[-86,-86,-67,-33,-22,-52])
            ez = np.interp(u,[0,26,61,106,132,166],[180,209,248,263,266,246])
            return np.column_stack((x, ey-(ey-y+t)*cs, z+(ez-z+t)*sn))
        reg.panel("C05","Shoulder strap cover","Crimson",yoke,
                  [(5,3),(51,7),(73,2),(104,8),(151,14),(157,104),
                   (138,111),(132,108),(131,77),(124,39),(114,14),(84,12),(60,21),(25,19)],offset=2,area=15)
        reg.trim("C06","Trapezius inlay","Gold",yoke,
                 [(125,22),(137,20),(148,44),(150,85),(140,101),(135,87),(134,68)],offset=4.65,area=13)
        reg.trim("C07","Collar rim","Steel",yoke,
                 [(14,8),(48,11),(64,12),(78,6),(78,10),(63,17),(29,16)],offset=4.65,area=11)
        for mark in MARKS:
            reg.group("Chest", mark, sign, matrix=matrix, mount="carrier")
            classic = mark == "43"
            if classic:
                pectoral = [(2,68),(50,69),(102,110),(155,111),(211,82),(246,36),
                            (194,12),(143,-42),(83,-41),(54,-24),(58,28),(32,52),(2,52)]
                rib = [(144,-44),(196,9),(249,33),(277,4),(277,-83),(188,-137),(151,-105)]
                collar = [(2,73),(49,74),(99,115),(128,114),(101,137),(62,108),(2,99)]
                inset = [(151,-52),(201,2),(248,24),(263,6),(224,-1),(171,-59),
                         (176,-104),(189,-121),(184,-128),(158,-105)]
            else:
                pectoral = [(2,67),(62,76),(125,116),(186,95),(232,62),(257,20),(210,3),
                            (161,-30),(121,-55),(78,-46),(55,-27),(65,37),(2,50)]
                rib = [(126,-59),(160,-34),(214,0),(259,17),(283,-5),(280,-83),(186,-129),(152,-108)]
                collar = [(3,74),(59,81),(118,120),(122,144),(95,140),(77,118),(49,105),(3,102)]
                inset = [(151,-79),(192,-42),(236,-17),(268,-11),(260,-32),(219,-47),(177,-89),(184,-114),(165,-104)]
            reg.panel("C10","Pectoral shield","Crimson",front,pectoral, radius=3.2)
            reg.panel("C11","Rib return","Crimson",front,rib,radius=2.8)
            reg.panel("C12","Neckline","Garnet" if classic else "Crimson",front,collar,offset=3)
            reg.trim("C13","Rib sweep","Gold",front,inset)
            if classic:
                reg.trim("C14","Rib inlay","Pewter",front,
                         [(178,-61),(222,-10),(258,-3),(265,-19),(231,-29),(199,-66),(208,-99),(192,-112)])
                reg.trim("C15","Pectoral facet","Scarlet",front,
                         [(62,21),(89,62),(130,91),(175,77),(192,50),(141,-31),(84,-31),(64,-22)])
                reg.trim("C16","Collar bevel","Steel",front,[(4,91),(56,95),(72,105),(53,103),(4,99)],offset=6.1)
            else:
                reg.trim("C14","Lateral blade","Pewter",front,[(225,16),(251,24),(222,65),(180,90),(165,84),(197,58)],offset=4.65)
                reg.trim("C15","Shoulder trace","Scarlet",front,
                         [(70,48),(127,101),(171,93),(187,72),(120,43),(103,9),(86,-13)],offset=2.85)
                reg.trim("C16","Reactor surround","Garnet",front,
                         [(5,52),(62,40),(70,24),(60,-24),(79,-42),(93,-41),(83,52),(5,65)],offset=5.2)
                for j, (u,v) in enumerate(((154,55),(251,-53))):
                    reg.trim(f"C17{j+1}","Micro light bezel","Pewter",front,circle(u,v,9),offset=4.6,radius=0)
                    reg.trim(f"C18{j+1}","Reflector","Ice",front,circle(u,v,5.6),offset=6.6,radius=0)
            reg.panel("C19","Sternal bevel","Crimson",front,
                      [(2,-60),(37,-60),(53,-37),(77,-50),(118,-59),(140,-55),(148,-102),(85,-80),(2,-79)],offset=-3)
    reg.group("Chest", "46", matrix=transform_matrix(zaxis), mount="overlay")
    reg.panel("C20","Inverted trapezoid reveal","Steel",flat(reg.reactor_y),
              [(-59,44),(-43,50),(43,50),(59,44),(42,-31),(29,-49),(-29,-49),(-42,-31)],
              holes=[circle(0,0,45)],offset=3.7,wall=2,radius=2)


def build_back(reg):
    fit = reg.fit
    axis, py, pz = fit.pivot
    d = fit.mm["chest_depth"]/2 + fit.growth
    # Keep the hinge line straight. The upper edge narrows above the underarm.
    x_end = axis - 13
    def back(u,v,t):
        # Keep the moving leaf behind the full arm envelope. A shallow convex
        # back lets either door rotate beyond 90 degrees without swinging inward.
        q = u/291
        half = np.interp(v,[-100,-10,100,190,242],[x_end-11,x_end,x_end,x_end-14,x_end-29])
        depth = np.interp(v,[-100,-10,100,190,242],[d-11,d+2,d+12,d+10,d-5])
        x = half*(1.08*q-.08*q*q)
        y = depth+(py+5-depth)*q*q
        return np.column_stack((x+t*q*.12,y+t,v))

    edge = fit.a["spine_half_gap"]
    for sign in SIDES:
        matrix = transform_matrix((0,0,pz),side=sign)
        reg.group("Back", sign=sign, move="wing", matrix=matrix, mount="wing")
        reg.panel("B01","Lower door return","Garnet",back,
                  [(edge,-74),(92,-94),(165,-87),(164,38),(72,62),(edge,43)])
        reg.panel("B02","Outer door return","Crimson",back,
                  [(168,-87),(232,-79),(288,-62),(290,32),(243,57),(168,39)])
        reg.panel("B03","Underarm hinge stave","Carbon",back,
                  [(246,59),(290,35),(291,135),(273,158),(243,132)])
        # The upper tab travels with its door. It never fastens around the neck.
        def back_slope(u,v,t):
            p = v/90
            a = np.interp(u,[14,95,155,222],[179,211,192,119])
            base = back(u,a,np.zeros(len(u)))
            xt = np.interp(u,[14,95,155,222],[16,100,149,205])
            zt = np.interp(u,[14,95,155,222],[258,279,282,244])
            yt = np.interp(u,[14,95,155,222],[164,167,161,155])
            return np.column_stack(((1-p)*base[:,0]+xt*p,base[:,1]*(1-p)+yt*p+t,a*(1-p)+zt*p))
        reg.split("B05","Upper door blade","Garnet",back_slope,
                  [(15,2),(110,5),(222,4),(222,75),(147,88),(93,89),(15,76)],vertical=[111],offset=9.3)
        reg.trim("B06","Upper door rim","Crimson",back_slope,
                 [(18,49),(113,65),(168,63),(183,77),(97,84),(18,72)],offset=12)
        reg.panel("B04","Spine end cap","Gold",back,
                  [(edge+3,-64),(25,-67),(46,-42),(44,21),(edge+3,32)],offset=2.6)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Back",mark,sign,move="wing",matrix=matrix,mount="wing")
            outline = ([(edge,47),(72,66),(164,43),(241,61),(239,133),(202,175),
                        (156,211),(94,231),(56,206),(edge,199)] if classic else
                       [(edge,47),(72,66),(164,43),(241,61),(235,115),(207,146),
                        (173,203),(100,234),(63,207),(edge,188)])
            reg.split("B10","Scapular door","Crimson",back,outline,vertical=[135])
            if classic:
                reg.trim("B11","Spinal blade","Gold",back,
                         [(edge+2,52),(39,63),(52,100),(47,161),(19,189),(edge+2,184)])
                reg.trim("B12","Vent carrier","Pewter",back,
                         [(53,108),(92,145),(126,198),(166,193),(202,162),(150,92),(83,74)])
                reg.trim("B13","Trapezius shield","Crimson",back,
                         [(64,196),(101,225),(154,204),(134,197),(103,203),(73,177)])
            else:
                reg.trim("B11","Spinal blade","Steel",back,
                         [(edge+2,51),(59,65),(91,127),(85,194),(59,202),(edge+2,185)])
                reg.trim("B12","Scapular blade","Gold",back,
                         [(98,110),(120,193),(166,194),(196,149),(168,103),(116,75)])
                reg.trim("B13","Back rim","Pewter",back,
                         [(175,93),(206,139),(232,110),(235,67),(197,76)])
            for i in range(4):
                x = 86+i*17 if classic else 30+i*15
                z = (97+i*12) if classic else 87+i*12
                reg.trim("B2"+str(i+1),"Back louver","Steel" if classic else "Carbon",back,
                         [(x,z),(x+22,z-7),(x+33,z-6),(x+12,z+2)], offset=4.9)
            if not classic:
                reg.trim("B31","Dorsal reflector","Ice",back,circle(157,138,7),radius=0,offset=4.6)
                reg.trim("B32","Wing reflector","Ice",back,circle(206,-13,7),radius=0,offset=2.5)
            reg.trim("B30","Kidney fin","Gold" if classic else "Pewter",back,
                     [(54,-38),(95,-79),(157,-65),(159,-35),(105,-53),(71,-18)])


def build_waist(reg):
    f = reg.fit
    w = f.waist
    width = f.mm["waist_width"]/2 + f.growth
    hip = f.mm["hip_width"]/2 + f.growth
    depth = max(f.mm["waist_depth"], f.section(w)["depth"])/2 + f.growth
    hdepth = f.mm["hip_depth"]/2 + f.growth
    belt = Sweep([(-345,hip-20,hdepth-12,0,23),(-230,hip,hdepth,0,19),(-145,hip-18,hdepth-7,0,0),
                  (-74,width,depth+16,0,-16),(0,width,depth,0,-27),(96,width-10,depth+13,0,-22),
                  (131,width-6,depth+15,0,-23)],180,exponent=.91)
    matrix = transform_matrix((0,0,w))
    for i in range(3):
        z = 76-i*53
        reg.group("Abdomen", matrix=matrix, mount="flex")
        reg.panel("A0"+str(i+1),"Floating abdominal plate","Crimson",belt,
                  [(-93,z+18),(-41,z+27),(41,z+27),(93,z+18),(81,z-15),(48,z-25),(-48,z-25),(-81,z-15)],
                  offset=3*i)
        for mark in MARKS:
            for sign in SIDES:
                reg.group("Abdomen",mark,sign,matrix=transform_matrix((0,0,w),side=sign),mount="flex")
                if mark=="43":
                    tab = [(82,z-18),(102,z+16),(156,z+34),(207,z+25),(212,z+3),
                           (166,z+9),(119,z-13),(103,z-25)]
                    blade = [(92,z-15),(108,z+8),(151,z+27),(172,z+20),(128,z+1),(105,z-21)]
                else:
                    tab = [(85,z-21),(103,z+19),(176,z+34),(244,z+24),(242,z-8),
                           (189,z+2),(126,z-18)]
                    blade = [(138,z-7),(183,z+22),(234,z+20),(224,z+10),(187,z+10),(158,z-7)]
                if i==2 and mark=="43":
                    tab=[(u,level+max(0.,z-level)*.24) for u,level in tab]
                    blade=[(u,level+max(0.,z-level)*.24) for u,level in blade]
                reg.panel("A1"+str(i+1),"Oblique panel","Gold" if mark=="43" else "Crimson",belt,
                          tab,offset=3*i-10)
                reg.trim("A2"+str(i+1),"Oblique blade","Pewter" if mark=="43" else "Gold",
                         belt,blade,offset=3*i-7.5)
    reg.group("Pelvis", move="access", matrix=matrix,mount="peel")
    reg.panel("P01","Lift-off front apron","Crimson",belt,
              [(-79,-102),(-55,-92),(55,-92),(79,-102),(64,-154),(52,-228),(32,-270),
               (-32,-270),(-52,-228),(-64,-154)],offset=6)
    reg.trim("P02","Apron crown","Garnet",belt,
             [(-70,-107),(-51,-99),(51,-99),(70,-107),(56,-142),(30,-127),(-30,-127),(-56,-142)],offset=8.5)
    reg.panel("P09","Apron fly extension","Garnet",belt,
              [(-41,-209),(0,-216),(41,-209),(29,-293),(12,-307),
               (-12,-307),(-29,-293)],offset=2)
    reg.trim("P10","Apron keel","Scarlet",belt,
             [(-37,-133),(0,-138),(37,-133),(32,-178),(13,-245),(-13,-245),(-32,-178)],offset=9)
    reg.group("Pelvis",matrix=matrix,mount="belt")
    reg.panel("P03","Front belt bridge","Crimson",belt,
              [(-99,-66),(-57,-62),(57,-62),(99,-66),(79,-93),(55,-86),(-55,-86),(-79,-93)],offset=6)
    for sign in SIDES:
        reg.group("Pelvis",sign=sign,matrix=transform_matrix((0,0,w),side=sign),mount="belt")
        reg.panel("P04","Belt clasp fairing","Steel",belt,
                  [(82,-95),(103,-67),(205,-66),(218,-88),(186,-109),(122,-118)])
        reg.panel("P05","Hip skirt","Crimson",belt,
                  [(132,-124),(175,-119),(216,-95),(266,-81),(287,-122),(298,-199),
                   (256,-187),(204,-188),(185,-158)], offset=4)
        reg.trim("P06","Hip insert","Gold",belt,
                 [(190,-133),(219,-107),(250,-98),(258,-121),(226,-145),(201,-146)],offset=6.5)
        rear = Sweep([(-215,hip,hdepth,0,19),(-148,hip-10,hdepth-6,0,12),
                      (-66,width,depth+18,0,-17)],180,start=180)
        reg.panel("P07","Detachable seat fairing","Garnet",rear,
                  [(-182,-94),(-103,-65),(-9,-73),(-9,-190),(-95,-205),(-150,-180)])
        reg.panel("P08","Rear hip wrap","Crimson",rear,
                  [(-185,-96),(-262,-103),(-264,-177),(-222,-202),(-185,-180)])
        reg.panel("P11","Front hip scale","Crimson",belt,
                  [(74,-132),(101,-122),(127,-127),(167,-161),(195,-197),
                   (180,-244),(128,-225),(73,-249),(57,-202)],offset=1)
        reg.trim("P12","Iliac crest","Gold",belt,
                 [(79,-159),(109,-134),(139,-158),(174,-199),(134,-187),(82,-207)],offset=3.5)
        reg.panel("P13","Hanging hip tasset","Garnet",belt,
                  [(189,-199),(262,-195),(298,-206),(292,-259),(248,-248),(202,-263)],offset=-8.2)
        reg.panel("P14","Seat extension","Crimson",rear,
                  [(-9,-194),(-99,-210),(-165,-179),(-204,-193),(-196,-244),
                   (-102,-263),(-10,-253)],offset=-3)
        lumbar = Sweep([(-80,width+3,depth+23,0,-6),(18,width-6,depth+23,0,-5)],185,start=180)
        for j in range(2):
            k = -55 + 39*j
            reg.panel(f"A3{j+1}","Lumbar scale","Garnet" if j==0 else "Crimson",lumbar,
                      [(-5,k-13),(-73,k-19),(-144,k-10),(-140,k+11),(-55,k+17),(-5,k+14)])
            reg.panel(f"A4{j+1}","Flank scale","Steel",lumbar,
                      [(-148,k-9),(-207,k-15),(-277,k-10),(-266,k+19),(-196,k+15),(-148,k+12)])
        reg.group("Pelvis","46",sign,matrix=transform_matrix((0,0,w),side=sign),mount="belt")
        reg.trim("P15","Hip reflector","Ice",belt,circle(129,-170,6),radius=0,offset=5.5)
