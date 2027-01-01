"""Open leg sections with independent floating knees and lace-on shoe covers."""
import math

import numpy as np

from fitting import SIDES, smoothstep, transform_matrix
from geometry import MARKS, Sweep, circle
from thigh import Thigh, hip_fraction


def emboss_outer(mesh, stations):
    """Raise an existing panel's outside while keeping the fit face fixed.

    Stations are (surface-height, centerline, half-width, relief-mm).
    """
    count = int(mesh.metadata["inner_count"])
    uv = np.asarray(mesh.metadata["uv"], dtype=float)
    z, center, half_width, peak = np.asarray(sorted(stations), dtype=float).T
    c = np.interp(uv[:, 1], z, center)
    w = np.maximum(np.interp(uv[:, 1], z, half_width), 1.)
    h = np.interp(uv[:, 1], z, peak)
    q = np.clip(1. - np.abs(uv[:, 0] - c) / w, 0., 1.)
    q = np.minimum(q / .22, 1.)
    direction = mesh.vertices[count:2*count] - mesh.vertices[:count]
    direction /= np.maximum(np.linalg.norm(direction, axis=1, keepdims=True), 1e-8)
    vertices = mesh.vertices.copy()
    vertices[count:2*count] += direction * (h*q)[:, None]
    mesh.vertices = vertices
    mesh.fix_normals()
    return mesh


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
        def row(z, minimum, extra=0):
            s = fit.section(knee+z,"leg",sign)
            rw = max(s["width"]/2, minimum) + gap + extra
            rd = max(s["depth"]/2, minimum) + gap + extra
            return (z,rw,rd,s["cx"],s["cy"])

        knee_r = max(measure("knee_width")/2,measure("knee_bent")/(2*math.pi))
        thigh_end = thigh - 69
        form = Sweep(Thigh(fit,sign).rows(38,thigh_end),102)
        crown_lift=28.-6.*hip_fraction(fit)
        def quad(u,v,t):
            x,y,z=form(u,v,t).T
            # Lift the quadriceps crown through its midline and let its
            # upper edge pass outside the rolling belt scale.
            mid=smoothstep((u+76)/68)*smoothstep((113-u)/69)
            lift=crown_lift*mid*smoothstep((v-thigh+248)/119)
            return np.column_stack((x,y-lift,z))
        joint = Sweep([row(z,knee_r,6+5*smoothstep((z+6)/48)) for z in [-81,-40,0,40,82]],85)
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
        reg.panel("T03","Adductor return","Garnet",quad,
                  [(-153,88),(-128,74),(-108,78),(-93,107),(-88,162),
                   (-86,193),(-101,219),(-125,179),(-151,129)],area=17)
        reg.trim("T04","Upper track","Pewter",quad,
                 [(160,225),(184,211),(192,261),(209,307),(176,thigh_end-36),(161,310)],offset=2.9,area=20)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Thighs",mark,sign,matrix=center,mount="thigh")
            outer = ([(-90,99),(-56,58),(12,41),(95,56),(119,83),(118,282),
                      (139,thigh_end-12),(93,thigh_end-33),(46,thigh_end-60),(13,thigh_end-58),
                      (-17,thigh_end-78),(-50,thigh_end-102),(-79,218)] if classic else
                     [(-90,99),(-44,63),(9,50),(78,60),(119,79),(114,282),
                      (139,thigh_end-8),(96,thigh_end-31),(51,thigh_end-54),(10,thigh_end-58),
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
                         [(15,165),(45,238),(75,thigh_end-48),(92,thigh_end-37),
                          (92,247),(70,195),(58,143),(36,101),(15,113)],horizontal=[218],mount="overlay",offset=2.9,wall=1.6,area=18)
                reg.trim("T12","Channel rib","Pewter",quad,
                         [(-17,190),(-2,273),(20,309),(31,258),(16,232),(-5,169)],offset=5.2,area=18)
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
        reg.panel("K04","Knee hinge bridge","Steel",joint,
                  [(96,39),(116,42),(126,20),(146,6),(153,-28),(142,-51),
                   (115,-65),(96,-48),(102,-20),(102,20)],offset=-3,area=18)
        reg.panel("K02","Outer knee disc","Steel",joint,circle(123,0,27),radius=0)
        reg.trim("K03","Knee disc plug","Gold",joint,circle(123,0,19),radius=0)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Knees",mark,sign,matrix=center,mount="float")
            # Low, broad socket bezel follows the common floating cup.
            # The smaller crown exposes a variant-colored shoulder instead
            # of one large flat block across the front of the knee.
            bezel = [(-72,16),(-56,39),(-31,52),(0,58),(31,52),(56,39),
                     (73,16),(65,-5),(49,-34),(24,-53),(-3,-58),
                     (-31,-47),(-55,-27),(-68,-5)]
            bezel_opening = [(-65,14),(-51,33),(-28,45),(0,51),(28,45),(51,33),
                             (66,14),(58,-4),(43,-29),(21,-47),(-3,-52),
                             (-28,-42),(-50,-24),(-62,-5)]
            reg.trim("K10", "Knee socket bezel", "Gold" if classic else "Pewter",
                     joint, bezel, offset=2.6, holes=[bezel_opening], radius=2.0, area=18)
            if classic:
                crown = [(-37,12),(-28,25),(-14,31),(1,33),(18,30),(31,22),
                         (38,9),(32,-4),(23,-19),(11,-27),(-5,-29),
                         (-20,-24),(-31,-14),(-36,-3)]
                vents = [[(-12,13),(12,13),(12,10),(-12,10)],
                         [(-10,2),(10,2),(10,-1),(-10,-1)],
                         [(-8,-9),(8,-9),(8,-12),(-8,-12)]]
                blades = ((18, 23), (20, 6), (16, -22))
            else:
                crown = [(-32,23),(-22,37),(0,43),(22,37),(34,22),
                         (32,-5),(24,-27),(9,-41),(-9,-41),(-25,-27),(-33,-6)]
                vents = [[(-17,16),(17,16),(17,12),(-17,12)],
                         [(-15,3),(15,3),(15,-1),(-15,-1)],
                         [(-12,-10),(12,-10),(12,-14),(-12,-14)]]
                blades = ((20, 31), (21, -5), (18, -28))
            reg.trim("K11", "Inset patella shield", "Steel" if classic else "Garnet",
                     joint, crown, offset=4.55, holes=vents, radius=2.0, area=12)

            # Three short blades sit inside the recessed scoring.
            for i, (width, v) in enumerate(blades, 1):
                half = width / 2
                reg.trim("K2" + str(i), "Knee vent blade",
                         "Gold" if classic else "Steel", joint,
                         [(-half + 2, v + 1.5), (half - 2, v + 1.5),
                          (half, v), (half - 2, v - 1.5),
                          (-half + 2, v - 1.5), (-half, v)],
                         offset=6.65, radius=0.55, area=5)
            if not classic:
                reg.trim("K12", "Knee reflector", "Ice", joint,
                         circle(121,0,7), offset=4.6, radius=0)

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
            crest = reg.trim("L11","Tibial ridge","Scarlet",shin,
                             [(-39,-99),(-5,-95),(35,-88),(36,-158),(13,-249),(-7,-241),(-28,-190)])
            emboss_outer(crest,[(-249,2,15,2),(-170,0,20,5),(-88,-2,15,2)])
            if classic:
                blade=reg.panel("L12","Outer greave blade","Gold",shin,
                                [(43,-77),(62,-58),(89,-75),(83,-151),(75,-209),
                                 (57,-239),(42,-218),(50,-153)],
                                offset=3.4,wall=2.4,area=18,mount="overlay")
                emboss_outer(blade,[(-241,60,18,2),(-157,65,22,5),(-58,65,18,2)])
                reg.trim("L13","Ankle hinge return","Pewter",shin,
                         [(-38,bottom+10),(-27,bottom+20),(0,bottom+22),
                          (27,bottom+20),(38,bottom+10),(28,bottom+15),
                          (0,bottom+17),(-28,bottom+15)],offset=6.0)
            else:
                blade=reg.panel("L12","Outer greave blade","Pewter",shin,
                                [(43,-82),(64,-59),(91,-78),(86,-156),(77,-220),
                                 (58,-246),(42,-223),(50,-159)],
                                offset=3.4,wall=2.4,area=18,mount="overlay")
                emboss_outer(blade,[(-248,61,18,2),(-162,66,22,5),(-62,66,18,2)])
                reg.trim("L13","Ankle hinge return","Garnet",shin,
                         [(-38,bottom+11),(-27,bottom+21),(0,bottom+23),
                          (27,bottom+21),(38,bottom+11),(28,bottom+16),
                          (0,bottom+18),(-28,bottom+16)],offset=6.0)
                reg.trim("L14","Shin reflector","Ice",shin,circle(115,-142,8),radius=0,offset=2.5)
        build_boot(reg, sign, measure, fit.section(max(ankle,115),"leg",sign))
        build_ankle_flex(reg,sign,measure,fit,knee,center,bottom)


def build_ankle_flex(reg, sign, measure, fit, knee, center, shin_bottom):
    """Display a front textile bridge between the boot spat and shin cuff.

    It is a soft, non-printable reference patch.  Its measured inner face is
    kept clear of the ankle; the sewn/elastic construction remains to be fitted.
    """
    collar = measure("collar_height") - fit.a["sole_rise"]
    lower = collar + 30.0
    upper = min(149.0, knee + shin_bottom - 31.0)
    if upper - lower < 15:
        return
    ankle_radius = measure("ankle_loop") / (2*math.pi)
    rows = []
    for world_z in np.linspace(lower,upper,4):
        section = fit.section(world_z,"leg",sign)
        clearance = fit.a["limb_gap"] + 2.0
        rw = max(section["width"]/2,ankle_radius) + clearance
        rd = max(section["depth"]/2,ankle_radius) + clearance
        rows.append((world_z-knee,rw,rd,section["cx"],section["cy"]))
    gaiter = Sweep(rows,48)
    z0,z1=lower-knee,upper-knee
    # The split zig-zag edges read as a stitched flex gusset.  It stays on the
    # forward ankle quadrant and leaves the O12 side/back foam spat unobstructed.
    outline=[(-26,z0),(-32,z0+4),(-29,z0+8),(-33,z1-6),(-29,z1),
             (29,z1),(33,z1-6),(29,z0+8),(32,z0+4),(26,z0)]
    reg.group("Boots",sign=sign,matrix=center,mount="textile")
    flex=reg.panel("O15","Soft front ankle flex bridge","Matte",gaiter,outline,
                   offset=5.0,wall=1.2,area=10,printable=False)
    emboss_outer(flex,[(z0,0,23,0),(z0+5,0,26,.65),(z0+10,0,26,0),
                       (z0+15,0,26,.65),(z1,0,23,0)])

    # Rear Achilles bridge stays inside the side seams of the existing O12
    # spat, clear of the forefoot's lace shield. This is a flexible reference
    # patch, not a rigid cuff or a printed part.
    rear_lower = collar + 22.0
    rear_upper = min(172.0, knee + shin_bottom - 31.0)
    rear_z0, rear_z1 = rear_lower-knee, rear_upper-knee
    if rear_z1-rear_z0 >= 15:
        rear=[(-42,rear_z0),(-45,rear_z0+6),(-42,rear_z0+12),
              (-45,rear_z1-8),(-40,rear_z1),(40,rear_z1),
              (45,rear_z1-8),(42,rear_z0+12),(45,rear_z0+6),(42,rear_z0)]
        reg.panel("O16","Soft rear ankle flex bridge","Matte",gaiter,rear,
                  offset=2.0,wall=1.2,area=12,printable=False)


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
              [(-86,flex+37),(-65,flex+29),(-36,flex+30),(0,flex+35),
               (36,flex+30),(65,flex+29),(86,flex+37),(82,length-21),
               (57,length-7),(0,length+5),(-57,length-7),(-82,length-21)],area=16,wall=2.45)
    reg.trim("O02","Toe bezel","Scarlet",shoe,
             [(-19,flex+44),(-12,flex+37),(0,flex+40),(12,flex+37),(19,flex+44),
              (16,length-22),(0,length-8),(-16,length-22)],area=5,offset=3.1)
    # Close the toe visually without covering the outsole or crossing
    # the shoe crease. The end of this cap rolls back at both corners.
    def lip(u,v,t):
        arc=(u/foot)**2
        contour=4.1*np.clip((v-52)/18.,0.,1.)
        return np.column_stack((u,-length-gap+16.4*arc+contour-t,v))
    reg.panel("O13","Toe return","Garnet",lip,
              [(-foot*.92,36),(-foot*.80,58),(-foot*.60,66),(-foot*.35,68),
               (0,69),(foot*.35,68),(foot*.60,66),(foot*.80,58),(foot*.92,36),
               (foot*.67,31),(foot*.25,32),(0,35),(-foot*.25,32),(-foot*.67,31)],
              area=6,wall=2.3)
    reg.trim("O14","Toe edge","Crimson",lip,
             [(-foot*.78,44),(-foot*.67,56),(-foot*.36,63),(-foot*.15,62),
              (0,57),(foot*.15,62),(foot*.36,63),(foot*.67,56),(foot*.78,44),
              (foot*.56,51),(foot*.25,47),(0,42),(-foot*.25,47),(-foot*.56,51)],
              area=6,offset=2.92,wall=2.0)
    from boot_rails import ribbing, shoe_rails, shoe_apron
    shield=reg.panel("O03","Lace shield","Crimson",shoe,
              [(-86,98),(-47,111),(-22,peak-4),(22,peak-4),(45,111),(85,98),
               (84,flex+4),(60,flex-4),(35,flex-6),(0,flex),
               (-36,flex-6),(-62,flex-4),(-88,flex+4)],area=19,offset=3.0)
    ribbing(shield,108.,151.,7.,.22)
    reg.trim("O04","Instep step","Garnet",shoe,
             [(-35,170),(-19,peak+7),(0,peak+2),(19,peak+7),(35,170),
              (24,188),(0,183),(-24,188)],offset=6.0,area=14,wall=2.4)
    guard = Sweep([(39,heel+gap,53+gap,0,-49),(collar-18,heel+gap+5,59+gap,0,-49)],
                  54,start=180)
    reg.panel("O06","Heel counter","Crimson",guard,
              [(-99,44),(0,40),(99,44),(96,collar-38),(60,collar-21),(0,collar-16),
               (-60,collar-21),(-96,collar-38)])
    reg.trim("O07","Heel cap","Garnet",guard,
             [(-56,66),(-36,collar-26),(36,collar-26),(56,66),(19,78),(-19,78)])
    shoe_rails(reg,shoe,guard,collar,foot,peak,flex)
    shoe_apron(reg,foot,heel,flex,shoe,length)
    reg.group("Boots","46",sign,matrix=center,mount="lace")
    reg.trim("O11","Heel reflector","Ice",guard,circle(0,87,6),offset=4.5,radius=0)
