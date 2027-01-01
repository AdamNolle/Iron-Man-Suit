"""Draped arm covers, light carriers and independent open finger scales."""
import math

import numpy as np
from geometry import MARKS, Sweep, circle
from fitting import SIDES, transform_matrix


def build_arms(reg):
    f = reg.fit
    for sign, side in SIDES.items():
        def measure(key):
            return f.mm[key+"_"+side]

        root = f.arm[sign]
        upper = f.arm_info[side]["upper_mockup"]
        lower = f.arm_info[side]["lower_mockup"]
        wrist = upper + lower
        radial = f.a["limb_gap"] + f.a["limb_growth"]
        biceps = max(measure("arm_flexed")/(2*math.pi)+radial, 72)
        forearm = max(measure("forearm_loop")/(2*math.pi)+radial,61)
        wrist_width = measure("wrist_width")/2 + radial
        wrist_depth = measure("wrist_depth")/2 + radial
        cap = Sweep([(-121,77,80,9,0),(-74,91,97,6,0),(-20,105,103,3,0),
                     (22,101,100,0,0),(59,82,86,0,0),(82,56,61,0,0),(98,26,32,0,0)],94)
        upper_sweep = Sweep([(-upper,63,62,0,0),(-upper+55,biceps-4,biceps-7,0,0),
                             (-140,biceps,biceps,0,0),(-80,biceps+5,biceps+5,0,0),(-20,77,80,0,0)],68)
        elbow = Sweep([(-58,60,60,0,0),(0,74,74,0,0),(58,76,76,0,0)],64,start=90)
        fore = Sweep([(-lower,wrist_width+4,wrist_depth+6,0,0),
                      (-lower+43,wrist_width+5,wrist_depth+6,0,0),
                      (-measure("forearm_peak"),forearm,forearm,0,0),(-20,forearm-1,forearm,0,0)],57)
        at_elbow = root @ transform_matrix((0,0,-upper))
        reg.group("Shoulders",sign=sign,matrix=root,mount="float")
        reg.panel("S01","Pauldron saddle","Steel",cap,
                  [(3,-63),(49,2),(136,-2),(169,-61),(227,-84),(206,-122),(111,-98),(41,-81)],offset=-5)
        reg.panel("S02","Rear cap","Crimson",cap,
                  [(178,-53),(196,39),(247,69),(299,53),(334,-12),(318,-73),(271,-102),(228,-89)])
        reg.panel("S03","Crown saddle","Garnet",cap,
                  [(-47,41),(23,72),(92,75),(163,62),(218,72),(272,74),(320,49),
                   (338,74),(307,97),(-34,97)],offset=-4,wall=2.8)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Shoulders",mark,sign,matrix=root,mount="float")
            top = ([(-52,24),(-3,55),(51,74),(121,69),(192,41),(175,-51),(151,-71),(82,-57),
                    (36,-31),(-9,-22)] if classic else
                   [(-52,22),(-12,52),(61,75),(135,56),(190,29),(172,-50),(145,-79),
                    (76,-62),(45,-24),(-5,-15)])
            reg.split("S10","Pauldron", "Crimson",cap,top,vertical=[75])
            reg.trim("S11","Shoulder bridge","Gold" if classic else "Pewter",cap,
                     [(-42,21),(-9,46),(48,68),(67,55),(51,32),(46,-13),(-4,-16)],offset=3.1,area=18,wall=1.84)
            reg.trim("S12","Pauldron rim","Garnet",cap,
                     [(52,-26),(85,-48),(151,-61),(173,-43),(152,-69),(80,-55)])
            if not classic:
                reg.trim("S13","Shoulder lens seat","Steel",cap,circle(127,1,14),radius=0)
                reg.trim("S14","Shoulder reflector","Ice",cap,circle(127,1,9),radius=0,offset=4.4)
        reg.group("Upper arms", sign=sign, matrix=root,mount="cuff")
        # Scallop the rear inside edge, where the trailing arm passes the gate.
        reg.split("U01","Back biceps cuff","Crimson",upper_sweep,
                  [(112,-76),(193,-57),(277,-75),(268,-upper*.31),(238,-upper*.50),
                   (234,-upper*.64),(241,-upper+48),(219,-upper+32),(143,-upper+40),(113,-155)],horizontal=[-min(242,upper-112)])
        reg.panel("U02","Inside biceps tab","Steel",upper_sweep,
                  [(-104,-161),(-81,-137),(-72,-159),(-61,-upper+54),(-100,-upper+72)])
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Upper arms",mark,sign,matrix=root,mount="cuff")
            reg.split("U10","Front biceps shell","Gold" if classic else "Crimson",upper_sweep,
                      [(-82,-89),(11,-58),(107,-74),(110,-152),(137,-upper+43),(112,-upper+37),
                       (96,-upper+79),(75,-upper+111),(56,-upper+124),(24,-upper+129),
                       (-4,-upper+123),(-25,-upper+101),(-54,-upper+71),(-69,-140)],
                      horizontal=[-min(230,upper-149)])
            if classic:
                reg.trim("U11","Biceps accent","Crimson",upper_sweep,
                         [(63,-82),(102,-79),(104,-153),(125,-212),(86,-194),(66,-163)])
                reg.trim("U12","Biceps piston","Pewter",upper_sweep,
                         [(54,-167),(81,-198),(118,-215),(96,-234),(64,-219)])
            else:
                reg.trim("U11","Biceps accent","Gold",upper_sweep,
                         [(-65,-141),(-32,-112),(16,-131),(80,-179),(112,-174),(120,-214),
                          (77,-225),(18,-190),(-31,-162)])
                reg.trim("U12","Biceps piston","Pewter",upper_sweep,
                         [(71,-97),(92,-84),(100,-128),(102,-166),(89,-165),(74,-129)])
                reg.trim("U13","Upper arm reflector","Ice",upper_sweep,circle(89,-131,6),offset=4.65,radius=0)
        reg.group("Elbows",sign=sign,matrix=at_elbow,mount="float")
        reg.panel("E01","Elbow cop","Garnet",elbow,
                  [(-26,12),(-14,41),(16,43),(57,23),(64,-21),(20,-44),(-23,-25)],offset=13)
        reg.trim("E02","Elbow hub","Steel",elbow,circle(4,0,24),offset=15.5,radius=0)
        reg.trim("E03","Elbow plug","Crimson",elbow,circle(4,0,16),offset=17.6,radius=0)
        reg.group("Forearms",sign=sign,matrix=at_elbow,mount="cuff")
        reg.split("F01","Inside forearm shell","Garnet",fore,
                  [(120,-43),(200,-37),(262,-67),(268,-lower+32),(203,-lower+14),(123,-lower+21)],horizontal=[-min(192,lower-64)])
        reg.split("F02","Outside gauntlet seam","Steel",fore,
                  [(79,-44),(94,-25),(117,-39),(119,-lower+26),(94,-lower+23),(74,-lower+59)],offset=-1,horizontal=[-min(192,lower-64)])
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Forearms",mark,sign,matrix=at_elbow,mount="cuff")
            reg.split("F10","Gauntlet shield","Crimson",fore,
                      [(-79,-61),(-42,-70),(-6,-86),(25,-85),(56,-66),(76,-47),(71,-lower+57),
                       (86,-lower+22),(29,-lower+10),(-34,-lower+13),(-72,-lower+33)],horizontal=[-min(192,lower-64)])
            swoop = ([(-63,-85),(-39,-80),(-10,-94),(3,-110),(26,-123),(59,-111),
                      (61,-148),(23,-152),(-9,-186),(-39,-175),(-14,-135),(-37,-109),(-63,-112)]
                     if classic else
                     [(-52,-95),(-17,-89),(8,-106),(57,-143),(63,-179),(30,-166),(-16,-141)])
            reg.trim("F11","Gauntlet flash","Gold",fore,swoop)
            reg.trim("F12","Dorsal service cover","Garnet" if classic else "Scarlet",fore,
                     [(23,-90),(48,-79),(68,-60),(62,-105),(44,-111),(30,-107)])
            if not classic:
                reg.trim("F13","Gauntlet reflector","Ice",fore,circle(49,-92,7),offset=4.5,radius=0)
                reg.trim("F14","Wrist reflector","Ice",fore,circle(17,-lower+38,6),offset=2.5,radius=0)
        build_hands(reg, sign, root @ transform_matrix((0,0,-wrist)), measure)


def build_hands(reg, sign, matrix, measure):
    width = reach = measure("palm_width")
    palm = min(measure("palm_length"), measure("hand_length")-measure("middle_length"))
    hand = Sweep([(-palm-7,width*.66,34,-5,0),(-58,width*.69,33,4,0),
                  (-10,width*.60,34,4,0)],48,start=180)
    reg.group("Hands",sign=sign,matrix=matrix,mount="hand")
    reg.panel("D01","Hand shield","Crimson",hand,
              [(-44,-24),(-15,-8),(30,-12),(48,-46),(51,-palm+11),
               (29,-palm),(-29,-palm+5),(-43,-palm+14),(-42,-74)])
    reg.trim("D02","Metacarpal bevel","Scarlet",hand,
             [(-19,-17),(17,-22),(37,-64),(27,-90),(4,-86),(-16,-52)])
    for i in range(4):
        p = -30+i*22
        reg.trim("D3"+str(i+1),"Knuckle cap","Pewter",hand,
                 [(p-8,-palm+29),(p+8,-palm+29),(p+8,-palm+15),(p,-palm+9),(p-8,-palm+15)],
                 offset=4.55)
    # Finger lengths are recorded. Widths, joint fractions and display splay require tracing.
    # The center of the palm stays free for D10. Each little flared return
    # sits on its own glove pad below the wrist and above the finger roots.
    for direction,code in ((1,"D21"),(-1,"D23")):
        def palmar(u,v,t):
            x=width*.32+(u-30)*min(1.10,width/90)
            y=-42+np.interp(u,[22,32,47,58,65],[-5,-2,5,18,31])
            y+=np.interp(v,[-palm,-palm*.60,-25],[1.5,-3,0])
            return np.column_stack((direction*(x+t*.63),y-t,v))
        reg.panel(code,"Thumb-side palm wing" if direction==1 else "Inner palm wing","Crimson",palmar,
                  [(29,-palm*.78),(29,-palm*.48),(17,-palm*.36),(22,-palm*.22),
                   (41,-palm*.26),(53,-palm*.35),(60,-palm*.53),(52,-palm*.70),(39,-palm*.81)],
                  radius=2,area=10)
        reg.trim("D22" if direction==1 else "D24","Palm knuckle bevel","Garnet",palmar,
                 [(37,-palm*.72),(34,-palm*.60),(46,-palm*.51),
                  (39,-palm*.34),(48,-palm*.39),(55,-palm*.53),(48,-palm*.67)],
                 area=9,offset=2.65)

    for code,(digit,x0,x1,start,width) in enumerate([
        ("thumb",.53,.94,.64,18),("index",.27,.402,1.055,17),("middle",.015,-.018,1.035,18),
        ("ring",-.26,-.412,.89,17),
        ("little",-.54 if sign>0 else -.435,-.79 if sign>0 else -.63,.94 if sign>0 else .88,15)],1):
        length = measure(digit+"_length")
        splits = [0,.55,1] if digit=="thumb" else [0,.43,.74,1]
        for j,(a,b) in enumerate(zip(splits,splits[1:])):
            plate_w = width * (1-j*.055)/2
            size = max(9, length*(b-a)-7)
            center = (a+b)/2
            cx = reach*(x0+center*(x1-x0))
            z = -palm*start - length*center
            slope = -(x1-x0)*reach/length
            def scale(u,v,t):
                rise = np.interp(-v-z, [57,96,120,158,201],[36,32,31,23,19])
                if digit=="thumb":rise -= 6
                if digit in ("index","middle","ring"): rise += 2.8
                if digit=="little":rise -= 13 if sign>0 else 5
                if digit=="ring":rise -= 7 * center
                # Stand the proximal plates off the edges of the shield and knuckle caps.
                rise += np.interp(-v-z,[90,120,141],[14,13,2.7])
                return np.column_stack([u+cx+slope*v, rise+t-(u/plate_w)**2*4, v+z])
            reg.panel(f"D{code+3}{j+1}",f"{digit.title()} scale {j+1}",
                      "Garnet" if j==1 else "Crimson",scale,
                      [(-plate_w,size*.39),(-.6*plate_w,size*.5),(.6*plate_w,size*.5),
                       (plate_w,size*.39),(.94*plate_w,-size*.34),(.55*plate_w,-size*.5),
                       (-.55*plate_w,-size*.5),(-.94*plate_w,-size*.34)],
                      wall=2.2, area=4, radius=1.3, mount="digit")
