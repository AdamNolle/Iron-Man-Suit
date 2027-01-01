"""Open leg sections with independent floating knees and lace-on shoe covers."""
import math

import numpy as np

from fitting import SIDES, transform_matrix
from geometry import MARKS, Sweep, circle


def build_legs(reg):
    fit = reg.fit
    for sign, side in SIDES.items():
        def measure(key):
            return fit.mm[key+"_"+side]

        knee = measure("knee_height")
        thigh = measure("thigh_length")
        ankle = knee - measure("shin_length")
        gap = fit.a["limb_gap"] + fit.a["limb_growth"]
        center = transform_matrix((0,0,knee),side=sign)
        # The photographed shorts and stance dominate some scan sections.
        # The shells leave a medial opening instead of forcibly enclosing that region.
        def row(z, minimum, extra=0):
            s = fit.section(knee+z,"leg",sign)
            rw = max(s["width"]/2, minimum) + gap + extra
            rd = max(s["depth"]/2, minimum) + gap + extra
            return (z,rw,rd,s["cx"],s["cy"])

        lower = measure("lower_thigh")/(2*math.pi)
        upper = max(measure("thigh_loop"), measure("seated_thigh"))/(2*math.pi)
        knee_r = max(measure("knee_width")/2,measure("knee_bent")/(2*math.pi))
        thigh_end = thigh - 69
        rows = [row(z,np.interp(z,[62,thigh*.62],[lower,upper]))
                for z in np.linspace(38,thigh_end,12)]
        # Blend sharp changes in the shorts scan into one taper. The support line
        # never shrinks the local maximum below the sampled limb section.
        def blend(i):
            z, rw, rd, x, y = rows[i]
            low, high = rows[0][0], rows[-1][0]
            w = np.clip((z-low)/(high-low),0,1)
            center = rows[0][3]*(1-w)+rows[-1][3]*w
            wide = max(rw+abs(center-x)*.6, min(1.16*w,1)*(max(r[1] for r in rows)-rows[0][1])+rows[0][1])
            dee = max(rd,min(1.04*w,1)*(rows[-1][2]-rows[0][2])+rows[0][2])
            return z,wide,dee,center,y
        quad = Sweep([blend(i) for i in range(len(rows))],102)
        joint = Sweep([row(z,knee_r,6) for z in [-81,-40,0,40,82]],85)
        reg.group("Thighs",sign=sign,matrix=center,mount="thigh")
        reg.split("T01","Hamstring shield","Garnet",quad,
                  [(204,93),(233,120),(290,142),(333,142),(386,117),(382,227),(334,272),
                   (255,301),(205,266)],vertical=[308],horizontal=[177])
        reg.split("T02","Lateral thigh rail","Crimson",quad,
                  [(123,72),(148,54),(199,69),(200,266),(228,309),
                   (184,thigh_end-21),(148,thigh_end),(122,298)],horizontal=[209],area=25)
        reg.panel("T08","Hamstring lower return","Garnet",quad,
                  [(205,103),(235,138),(290,163),(332,168),(379,136),
                   (377,120),(333,142),(296,146),(274,143),(246,128),(227,110),(209,85)],area=18,offset=3.4,mount="overlay")
        reg.trim("T09","Hamstring blade","Pewter",quad,
                 [(220,112),(250,142),(301,157),(344,153),(361,141),
                  (329,149),(293,150),(245,132)],offset=6.3,area=13)
        reg.panel("T03","Adductor return","Steel",quad,
                  [(-150,76),(-111,70),(-94,98),(-96,150),(-114,152),(-136,119)])
        reg.trim("T04","Upper track","Pewter",quad,
                 [(160,225),(184,211),(192,261),(209,307),(176,thigh_end-36),(161,310)],offset=2.9,area=20)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Thighs",mark,sign,matrix=center,mount="thigh")
            outer = ([(-90,99),(-56,58),(12,41),(95,56),(119,83),(118,282),
                      (139,thigh_end-12),(89,thigh_end-23),(22,thigh_end-74),
                      (-47,thigh_end-106),(-79,218)] if classic else
                     [(-90,99),(-44,63),(9,50),(78,60),(119,79),(114,282),
                      (139,thigh_end-8),(97,thigh_end-18),(38,thigh_end-47),
                      (-44,thigh_end-87),(-78,202)])
            reg.split("T10","Quadriceps shield","Gold" if classic else "Crimson",quad,
                      outer,vertical=[33],horizontal=[205],area=20)
            if classic:
                reg.split("T11","Thigh channel","Crimson",quad,
                         [(-2,189),(15,250),(59,thigh_end-63),(110,thigh_end-30),
                          (109,253),(49,207),(48,146),(-26,119),(-33,159)],horizontal=[221],mount="overlay",offset=2.9,wall=1.6,area=18)
                reg.trim("T12","Channel rib","Steel",quad,
                         [(18,179),(31,225),(80,278),(103,265),(40,210),(34,166),
                          (-9,145),(-18,153)],offset=5.1,area=18)
                reg.trim("T13","Knee return","Crimson",quad,
                         [(-71,106),(-36,96),(42,88),(103,116),(109,80),(73,70),
                          (14,72),(-53,79)])
            else:
                reg.split("T11","Thigh channel","Gold",quad,
                         [(23,173),(53,277),(98,thigh_end-29),(112,thigh_end-22),
                          (108,232),(78,183),(71,138),(37,94),(11,108)],horizontal=[225],mount="overlay",offset=2.9,wall=1.6,area=18)
                reg.trim("T12","Channel rib","Pewter",quad,
                         [(51,190),(65,273),(89,309),(91,258),(75,232),(60,169)],offset=5.2,area=18)
                reg.trim("T13","Knee return","Scarlet",quad,
                         [(-74,118),(-30,94),(5,91),(25,71),(-28,68),(-84,103)])
            reg.trim("T14","Inner sweep","Champagne" if classic else "Garnet",quad,
                     [(-74,193),(-42,252),(-7,270),(-21,210),(-53,149),(-69,132)])
            if not classic:
                reg.trim("T15","Thigh reflector","Ice",quad,circle(175,247,7),offset=5.15,radius=0)
                reg.trim("T16","Knee return reflector","Ice",quad,circle(48,135,6),offset=5.15,radius=0)
        reg.group("Knees",sign=sign,matrix=center,mount="float")
        reg.panel("K01","Floating knee cup","Crimson",joint,
                  [(-83,22),(-45,59),(0,66),(49,59),(89,26),(92,-11),
                   (52,-57),(28,-76),(-23,-76),(-75,-41)],radius=4)
        reg.panel("K04","Knee outrigger","Steel",joint,[(83,27),(124,21),(133,-21),(88,-27),(66,-38)],offset=-3)
        reg.panel("K02","Outer knee disc","Steel",joint,circle(123,0,27),radius=0)
        reg.trim("K03","Knee disc plug","Gold",joint,circle(123,0,19),radius=0)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Knees",mark,sign,matrix=center,mount="float")
            reg.trim("K10","Knee chamfer","Pewter" if classic else "Garnet",joint,
                     [(-74,15),(-43,48),(2,57),(46,48),(78,19),(58,-5),
                      (35,11),(-32,11),(-57,-6)])
            reg.trim("K11","Knee crown","Steel" if classic else "Crimson",joint,
                     [(-45,18),(-30,34),(25,34),(49,19),(32,-37),(17,-59),
                      (-15,-59),(-37,-32)],offset=4.55)
            if classic:
                for i in range(3):
                    v = 6 - i*14
                    reg.trim("K2"+str(i+1),"Knee louver","Pewter",joint,
                             [(-28+i*3,v),(-27+i*3,v-5),(26-i*3,v-5),(28-i*3,v)],offset=6.65)
            else:
                reg.trim("K12","Knee reflector","Ice",joint,circle(121,0,7),offset=4.6,radius=0)

        calf = measure("calf_loop")/(2*math.pi)
        ank = max(measure("ankle_loop")/(2*math.pi),measure("heel_width")*.44)
        bottom = max(ankle+60,measure("instep_height")+22-fit.a["sole_rise"],measure("collar_height")+32-fit.a["sole_rise"])-knee+24
        peak = -measure("calf_peak")
        shin = Sweep([row(z,np.interp(z,[bottom,peak,-42],[ank+1,calf+1.5,knee_r-3]),extra=np.interp(z,[bottom,-192,-130],[2.8,1,0]))
                      for z in np.linspace(bottom,-40,10)],75)
        reg.group("Shins",sign=sign,matrix=center,mount="cuff")
        reg.split("L01","Calf shell","Crimson",shin,
                  [(153,-69),(186,-95),(213,-112),(256,-115),(288,-94),(325,-76),(316,-210),(287,bottom+23),
                   (216,bottom+6),(170,bottom+12),(150,-201)],horizontal=[-188])
        reg.split("L02","Boot spine","Garnet",shin,
                  [(99,-43),(147,-65),(146,-202),(165,bottom+14),(95,bottom+5),
                   (76,bottom+28),(88,-181)],horizontal=[-191])
        reg.trim("L03","Calf tendon","Scarlet",shin,
                 [(185,-111),(234,-126),(285,-104),(297,-131),(234,-225),(208,-173)],offset=3.1)
        reg.trim("L04","Calf tendon inset","Steel",shin,
                 [(218,-139),(255,-132),(281,-117),(242,-168),(231,-193)],offset=5.4)
        reg.panel("L06","Upper calf bell","Garnet",shin,
                  [(159,-68),(187,-89),(214,-106),(253,-109),(288,-89),(316,-75),
                   (309,-54),(275,-68),(235,-72),(185,-63),(165,-48)],area=18)
        reg.trim("L07","Calf bell flash","Pewter",shin,
                 [(171,-63),(209,-84),(243,-91),(293,-71),(284,-85),
                  (251,-101),(221,-99),(191,-86)],offset=2.8,area=13)
        reg.panel("L08","Ankle bell","Garnet",shin,
                  [(-57,bottom+4),(-39,bottom-4),(-9,bottom-6),(47,bottom-4),
                   (81,bottom-22),(110,bottom-29),(155,bottom-21),(158,bottom+5),
                   (105,bottom+3),(74,bottom+15),(38,bottom+9),(-11,bottom+12)],
                  area=17,offset=4)
        reg.trim("L09","Ankle bell fin","Pewter",shin,
                 [(68,bottom-2),(74,bottom+6),(114,bottom-6),
                  (139,bottom-15),(112,bottom-19),(84,bottom-16)],area=15,offset=6.8)
        reg.panel("L05","Inner ankle wrap","Garnet",shin,
                  [(-146,-122),(-120,-78),(-95,-93),(-83,-194),(-79,bottom+21),
                   (-139,bottom+31),(-155,-228)])
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Shins",mark,sign,matrix=center,mount="cuff")
            front = ([(-90,-84),(-63,-57),(-23,-83),(19,-83),(61,-47),(95,-43),
                      (83,-177),(70,bottom+24),(38,bottom),(0,bottom+13),
                      (-58,bottom+3),(-75,-211)] if classic else
                     [(-90,-89),(-60,-53),(-26,-73),(24,-79),(64,-45),(93,-44),
                      (81,-183),(66,bottom+24),(38,bottom),(-17,bottom+9),(-74,bottom+4),(-76,-217)])
            reg.split("L10","Shin guard","Crimson",shin,front,horizontal=[-196])
            reg.trim("L11","Tibial ridge","Scarlet",shin,
                     [(-39,-99),(-5,-95),(35,-88),(36,-158),(13,-249),(-7,-241),(-28,-190)])
            if classic:
                reg.trim("L12","Boot pinstripe","Gold",shin,
                         [(48,-74),(78,-61),(74,-174),(50,-220),(40,-167)])
                reg.trim("L13","Ankle return","Pewter",shin,
                         [(-61,bottom+18),(-47,bottom+32),(2,bottom+22),(30,bottom+34),
                          (52,bottom+55),(40,bottom+14),(2,bottom+16)])
            else:
                reg.trim("L12","Boot pinstripe","Pewter",shin,
                         [(47,-80),(79,-64),(73,-173),(52,-244),(36,-224)])
                reg.trim("L13","Ankle return","Gold",shin,
                         [(21,-233),(33,-272),(46,bottom+19),(63,bottom+36),(61,-236),
                          (42,-199)],offset=4.7)
                reg.trim("L14","Shin reflector","Ice",shin,circle(115,-142,8),radius=0,offset=2.5)
        build_boot(reg, sign, measure, fit.section(max(ankle,115),"leg",sign))


def build_boot(reg, sign, measure, sec):
    """Open-bottom saddle. Stations are distances forward from the back of the shoe."""
    length = measure("shoe_length")
    foot = measure("shoe_width")/2
    heel = measure("heel_width")/2
    toe = measure("toe_height")
    instep = measure("instep_height")
    peak = measure("instep_set")
    flex = measure("bend_set")
    collar = measure("collar_height")
    gap = reg.fit.a["shoe_gap"]
    # Foot location is a display estimate. Fit a paper trial directly to the trainer.
    cy = sec["cy"] + .225*length
    foot_center = .80*reg.fit.section(22,"leg",sign)["cx"] + .20*sec["cx"]
    center = transform_matrix((foot_center*sign,cy,-reg.fit.a["sole_rise"]),side=sign)
    def shoe(u,v,t):
        angle = u/61
        width = np.interp(v,[0,70,peak,flex,length-28,length+gap],
                          [heel,heel,foot*.93,foot,foot*.91,foot*.61])
        ceiling = np.interp(v,[0,70,peak,flex,length-48,length,length+gap],
                            [collar,collar,instep,toe+16,toe+4,toe,38])
        # Rounded box cross section with the sole-contacting surface left clear.
        x = np.sign(angle) * np.abs(np.sin(angle))**.82*(width+gap+t)
        z = 28 + (ceiling+gap-28+t+np.interp(v,[90,135,170,200],[2,5,5,0]))*np.abs(np.cos(angle))**.83
        return np.column_stack((x,-v,z))
    reg.group("Boots",sign=sign,matrix=center,mount="lace")
    reg.panel("O01","Toe cap","Crimson",shoe,
              [(-88,flex+13),(-53,flex+7),(53,flex+7),(88,flex+13),
               (88,length-14),(61,length+5),(-61,length+5),(-88,length-14)],area=16,wall=2.45)
    reg.trim("O02","Toe bezel","Scarlet",shoe,
             [(-64,flex+16),(-25,flex+11),(25,flex+11),(63,flex+16),
              (57,length-20),(25,length-7),(-25,length-7),(-57,length-20)],area=14,offset=3.1)
    # Close the toe visually without covering the outsole or crossing
    # the shoe crease. The end of this cap rolls back at both corners.
    def lip(u,v,t):
        arc=(u/foot)**2
        return np.column_stack((u,-length-gap+10.3*arc-t,v))
    reg.panel("O13","Toe return","Garnet",lip,
              [(-foot*.84,39),(-foot*.69,51),(-foot*.31,57),(foot*.31,57),
               (foot*.69,51),(foot*.84,39),(foot*.63,35),(-foot*.63,35)],
              area=10,wall=2.2)
    reg.trim("O14","Toe edge","Crimson",lip,
             [(-foot*.68,41),(-foot*.51,48),(0,51),(foot*.51,48),
              (foot*.68,41),(foot*.24,44),(-foot*.24,44)],area=9,offset=2.75)
    reg.panel("O03","Lace shield","Crimson",shoe,
              [(-86,98),(-47,111),(-22,peak-4),(22,peak-4),(45,111),(85,98),
               (88,flex-24),(52,flex-15),(-56,flex-15),(-88,flex-24)],area=19)
    reg.trim("O04","Instep step","Garnet",shoe,
             [(-52,163),(-24,peak+5),(24,peak+5),(52,163),(44,193),(0,180),(-44,193)],offset=2.95,area=14,wall=1.84)
    reg.trim("O05","Lace band","Steel",shoe,
             [(-66,192),(-41,200),(0,190),(41,200),(66,192),(59,207),(0,205),(-59,207)],offset=3.0,area=14,wall=1.88)
    guard = Sweep([(39,heel+gap,53+gap,0,-49),(collar-18,heel+gap+5,59+gap,0,-49)],
                  54,start=180)
    reg.panel("O06","Heel counter","Crimson",guard,
              [(-99,44),(0,40),(99,44),(96,collar-38),(60,collar-21),(0,collar-16),
               (-60,collar-21),(-96,collar-38)])
    reg.trim("O07","Heel cap","Garnet",guard,
             [(-56,66),(-36,collar-26),(36,collar-26),(56,66),(19,78),(-19,78)])
    reg.group("Boots","46",sign,matrix=center,mount="lace")
    reg.trim("O11","Heel reflector","Ice",guard,circle(0,87,6),offset=4.5,radius=0)
