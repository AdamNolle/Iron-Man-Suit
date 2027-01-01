"""Open leg sections with independent floating knees and lace-on shoe covers."""
import math

import numpy as np
import trimesh

from fitting import SIDES, smoothstep, transform_matrix
from geometry import MARKS, Sweep, circle, rounded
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
                  [(-78,14),(-53,50),(-32,58),(0,66),(33,58),(55,48),
                   (86,19),(90,-9),(56,-35),(30,-67),(17,-74),
                   (-16,-74),(-32,-65),(-54,-40),(-73,-28)],radius=3,area=9)
        reg.panel("K04","Knee hinge bridge","Steel",joint,
                  [(96,39),(116,42),(126,20),(146,6),(153,-28),(142,-51),
                   (115,-65),(96,-48),(102,-20),(102,20)],offset=-3,area=18)
        reg.panel("K02","Outer knee disc","Steel",joint,circle(123,0,27),radius=0)
        reg.trim("K03","Knee disc plug","Gold",joint,circle(123,0,19),radius=0)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Knees",mark,sign,matrix=center,mount="float")
            # The two faces share a curved cup. The colored perimeter is
            # a real receiving plate with a short mounting path to K01.
            if classic:
                bezel=[(-58,15),(-49,45),(-37,50),(-21,55),(19,55),(36,51),
                       (48,44),(60,14),(55,-20),(42,-41),(23,-60),
                       (-22,-60),(-43,-40),(-56,-20)]
                crown=[(-42,-3),(-36,22),(-28,31),(28,31),(37,22),(43,-2),
                       (35,-27),(19,-48),(-19,-48),(-35,-27)]
            else:
                bezel=[(-58,7),(-42,41),(-27,50),(0,60),(27,50),(43,41),
                       (59,8),(50,-14),(27,-54),(14,-61),(-13,-61),
                       (-28,-54),(-49,-17)]
                crown=[(-37,9),(-29,35),(-16,45),(2,51),(18,44),(30,34),
                       (37,8),(29,-20),(18,-45),(0,-52),(-18,-45),(-29,-19)]
            window=([(-35,2),(-29,23),(29,23),(35,2),(21,-24),(13,-36),(-13,-36),(-21,-24)]
                    if classic else [(-31,-1),(-25,32),(25,32),(31,-1),(23,-22),(13,-36),(-13,-36),(-23,-23)])
            reg.trim("K10","Knee shoulder frame","Steel" if classic else "Garnet",joint,
                     bezel,offset=2.74,wall=1.94,holes=[window],radius=2.4,area=8)
            reg.trim("K11","Fluted patella shield","Crimson" if classic else "Scarlet",
                     joint,crown,offset=5.33,wall=2.08,radius=2.4,area=5.)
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
        # Keep the rigid V below the contracting hollow of the knee.
        # Derive both lower returns from the same formed chart. The old
        # upper station remains a flexible, open pleat of the leggings.
        setback = 32.
        margin = 1.2
        bell = [(159,-68),(187,-89),(214,-106),(253,-109),(288,-89),(316,-75),
                (309,-54),(275,-68),(235,-72),(185,-63),(165,-48)]
        flash = [(171,-63),(209,-84),(243,-91),(293,-71),(284,-85),
                 (251,-101),(221,-99),(191,-86)]
        lowered = [(u,v-setback) for u,v in bell]
        reserve = rounded(lowered).buffer(margin,join_style="round")
        def clear(points):
            net=rounded(points).difference(reserve)
            if net.is_empty or net.geom_type!="Polygon" or not net.is_valid:
                raise ValueError("Split calf contour below L06")
            return net
        reg.trim("L03","Calf tendon","Scarlet",shin,
                 clear([(185,-111),(234,-126),(285,-104),(297,-131),(234,-225),(208,-173)]),offset=3.1)
        reg.trim("L04","Calf tendon inset","Steel",shin,
                 clear([(218,-139),(255,-132),(281,-117),(242,-168),(231,-193)]),offset=5.4)
        reg.panel("L06","Upper calf bell","Garnet",shin,
                  lowered,area=18,offset=fit.a["shell"]+margin)
        reg.trim("L07","Calf bell flash","Pewter",shin,
                 [(u,v-setback) for u,v in flash],offset=5.4+fit.a["detail"]+.5,area=13)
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
            crest=([(-41,-98),(-24,-96),(-5,-99),(18,-96),(35,-85),(36,-125),
                    (18,-196),(-6,-252),(-18,-219),(-32,-173)] if classic else
                   [(-39,-98),(-13,-94),(10,-98),(34,-88),(40,-92),
                    (34,-121),(15,-179),(10,-220),(-6,-264),(-14,-260),
                    (-25,-197),(-32,-160)])
            reg.trim("L11","Tibial ridge","Scarlet" if classic else "Crimson",shin,crest,
                     offset=2.77,wall=2.,area=7,radius=3.)
            if classic:
                reg.panel("L12","Outer greave blade","Gold",shin,
                          [(44,-76),(64,-58),(89,-75),(83,-151),(73,-198),
                           (51,-236),(34,-226),(42,-180),(51,-149),(48,-114)],
                          offset=3.4,wall=2.4,area=6,mount="overlay")
                reg.trim("L13","Ankle hinge return","Pewter",shin,
                         [(-38,bottom+10),(-27,bottom+20),(0,bottom+22),
                          (27,bottom+20),(38,bottom+10),(28,bottom+15),
                          (0,bottom+17),(-28,bottom+15)],offset=6.0)
            else:
                reg.panel("L12","Swept greave blade","Steel",shin,
                          [(51,-77),(63,-57),(75,-69),(71,-107),(50,-175),
                           (36,-213),(30,-250),(14,-273),(10,-248),(17,-208),
                           (26,-172),(46,-106)],offset=3.35,wall=2.25,area=5.5,mount="overlay")
                reg.trim("L13","Ankle hinge return","Garnet",shin,
                         [(-38,bottom+11),(-27,bottom+21),(0,bottom+23),
                          (27,bottom+21),(38,bottom+11),(28,bottom+16),
                          (0,bottom+18),(-28,bottom+16)],offset=6.0)
                reg.trim("L14","Shin reflector","Ice",shin,circle(115,-142,8),radius=0,offset=2.5)
        build_boot(reg, sign, measure, fit.section(max(ankle,115),"leg",sign))
        build_ankle_flex(reg,sign,measure,fit,knee,center,bottom)


def build_ankle_flex(reg, sign, measure, fit, knee, center, shin_bottom):
    """Two soft sections of the same stretch gaiter, visible behind both cuffs.

    The forward instep and the Achilles pieces meet at the side seams.
    Both ends tuck under neighboring edges. No rigid ring spans the joint.
    """
    collar = measure("collar_height") - fit.a["sole_rise"]
    rear_low = collar + 33.
    front_low = collar + 37.
    shin = knee + shin_bottom
    top = shin + 37.
    if top - front_low < 38:
        raise ValueError("Check cuff height against shoe collar for the ankle sleeve")
    ankle_radius = measure("ankle_loop") / (2*math.pi)
    rows = []
    for world_z in np.linspace(rear_low,top+6,13):
        section=fit.section(world_z,"leg",sign)
        room = 10.24+.8*smoothstep((world_z-148.)/19.)
        rw = max(section["width"]/2,ankle_radius) + room
        rd = max(section["depth"]/2,ankle_radius) + room
        rows.append((world_z-knee,rw,rd,section["cx"],section["cy"]))
    # Form the raised returns on the garment, with the hem nearest the
    # shoe sliding inside the shoe wrap. Use the back-facing arc for O16.
    reg.group("Boots",sign=sign,matrix=center,mount="textile")
    for back, label, code, low in [(False,"Instep","O15",front_low),(True,"Achilles","O16",rear_low)]:
        arc = Sweep(rows,48,start=180 if back else 0)
        half = (np.pi*48-54. if back else 54.)-.45
        lo=low-knee
        hi=top-knee
        def knit(u,v,t):
            edge=smoothstep((half-np.abs(u))/13.)
            cover=smoothstep((hi-v)/13.) * smoothstep((v-lo)/(31. if back else 15.))
            # Short return, broad slope, then a fine valley on each fold.
            turn=(v-lo+(3.5 if back else -4.)*np.hypot(u/half,.22))/15.
            phase=turn-np.floor(turn)
            rib=np.interp(phase,[0.,.1,.24,.75,.93,1.],[0.,.2,.98,.65,.1,0.])
            drape=cover*edge*(2.6 if back else 2.35)*rib
            return arc(u,v,t+drape)
        points=[(-half,lo+4.),(-half*.76,lo+1.),(0.,lo+4.),(half*.76,lo+1.),
                (half,lo+4.),(half,hi-5.),(.88*half,hi-1.),(0.,hi+3.),
                (-.88*half,hi-1.),(-half,hi-5.)]
        patch=reg.panel(code,label+" · pleated stretch gaiter","Garnet" if back else "Crimson",
                        knit,points,wall=1.2,area=2.55,radius=2.,printable=False)
        patch.metadata["stockGroup"]="ankle-gaiter-pair"
        patch.metadata["gaiter"]=dict(rear=back,span=(hi,lo),rows=rows,frame=center)
        # Cloth marks use the exact garment chart, including its seam inset
        # and rear/instep fold direction. They move with the parent section.
        panel_id=next(reversed(reg.parts))
        levels=((15.,"Pewter"),) if back else ((6.,"Pewter"),(16.,"Gold"))
        for j,(height,finish) in enumerate(levels,1):
            u=np.linspace(-half*.72,half*.72,18)
            v=lo+height+(4.1 if back else -2.4)*abs(u)/(half*.72)
            band=list(zip(u,v-1.2))+list(zip(u[::-1],v[::-1]+1.2))
            ribbon=reg.panel(f"O{26 if back else 25}{j}",label+" flex ribbon "+str(j),finish,
                             knit,band,offset=2.02,wall=.38,area=.45,radius=.65,printable=False)
            ribbon.metadata.update(stockGroup=patch.metadata["stockGroup"],host=panel_id,
                                   gaiter={**patch.metadata["gaiter"],"motionLink":panel_id},
                                   textileDecoration={"metallicFinishOptional":True,
                                       "placementRule":f"Follow {code} folds. Center {height:g} mm above the lower chart station."})


def ankle_fold(mesh, degrees, roll=False):
    """Compress the ankle textile vertically, preserving its inner radii.

    A soft fitting hypothesis. Every fold stays on its own shin chart.
    The assembly is also checked against the shoe at every angle.
    """
    data = mesh.metadata["gaiter"]
    uv = mesh.metadata["uv"]
    back = data["rear"]
    angle = abs(degrees)
    # Trial targets for the free hem. The gaiter needs a sliding edge,
    # not a fixed strap to the lower shoe. Verify with actual material.
    if roll:
        lift=np.interp(angle,[0.,2.,5.,8.],[0.,14.,26.,30.])
    elif back:
        lift=np.interp(degrees,[-16.,-6.,0.,3.,6.,12.,16.],[15.,9.,0.,18.,26.,34.,37.])
    else:
        lift=np.interp(degrees,[-16.,-12.,-8.,-4.,0.],[44.,40.,31.,16.,0.])
    if not lift:return mesh
    high,low = data["span"]
    z = np.tile(uv[:,1],2)
    u = np.tile(uv[:,0],2)
    # Hold the root fixed. Folds gather into a shorter length over the opening.
    t = np.clip((high-z)/(high-low),0.,1.)
    height=z+lift*t
    chart=Sweep(data["rows"],48,start=180 if back else 0)
    frame=data["frame"]
    def upper(v):
        q=chart(u,v,np.zeros(len(u)))
        return q@frame[:3,:3].T+frame[:3,3]
    moved=trimesh.Trimesh(mesh.vertices+upper(height)-upper(z),mesh.faces,process=False)
    if not moved.is_volume:raise ValueError("Soft ankle fold reversed at "+str(degrees))
    return moved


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
        ceiling = np.interp(v,[0,70,peak,flex,length-48,length-15,length+gap],
                            [collar,collar,instep,toe+16,toe+4,toe+1,toe-13])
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
              (16,length-22),(0,length-8),(-16,length-22)],area=5,offset=3.38)
    # Constant-width return measured along the rolled front and both corners.
    # O13 ends ahead of the flexible gusset. Leave the actual tread exposed.
    from scipy.interpolate import CubicSpline
    wing=foot+gap
    stations=np.array([[0,-length-6.55],[wing*.29,-length-5.],[wing*.53,-length-1.5],
                       [wing*.76,-length+6],[wing*.89,-length+13],[wing*.974,-length+22],
                       [wing*1.014,-length+33],[wing*1.015,-flex-33.5]])
    span=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(stations,axis=0),axis=1))]
    rib=CubicSpline(span,stations,bc_type=((1,[1.,0.]),(1,[0.,1.])))
    def lip(u,v,t):
        axis=np.abs(u)
        xy=rib(axis)
        tangent=rib(axis,1)
        out=np.column_stack((tangent[:,1],-tangent[:,0]))
        out/=np.linalg.norm(out,axis=1)[:,None]
        rock=1.55*np.clip((v-33)/11,0.,1.)-1.35*np.clip((v-54)/15,0.,1.)
        xy+=out*(rock+t)[:,None]
        return np.column_stack((np.sign(u)*xy[:,0],xy[:,1],v))
    shoulder=toe+gap-7.
    high=[(span[i],shoulder-z) for i,z in enumerate((0.,.4,2.1,6.,11.,12.,13.))]
    end=span[-1]
    half=high+[(end-5,shoulder-14),(end,45),(end-5.,33),(end-12.,30.),
               (span[4],29),(span[3],30),(span[2],31),(span[1],31),(0,33)]
    reg.panel("O13","Rolled toe return","Garnet",lip,
              half+[(-x,y) for x,y in reversed(half[1:-1])],
              area=4.7,radius=2.7,wall=2.4)
    reg.trim("O14","Toe edge","Crimson",lip,
             [(-foot*.78,44),(-foot*.67,56),(-foot*.36,63),(-foot*.15,62),
              (0,57),(foot*.15,62),(foot*.36,63),(foot*.67,56),(foot*.78,44),
              (foot*.56,51),(foot*.25,47),(0,42),(-foot*.25,47),(-foot*.56,51)],
              area=6,offset=3.19,wall=2.0)
    from boot_rails import ribbing, shoe_rails, shoe_apron
    shield=reg.panel("O03","Lace shield","Crimson",shoe,
              [(-86,98),(-47,111),(-22,peak-4),(-14,peak-1.55),(-7,peak+1.04),
               (0,peak+3),(7,peak+1.04),(14,peak-1.55),(22,peak-4),(45,111),(85,98),
               (84,flex+4),(60,flex-4),(35,flex-6),(0,flex),
               (-36,flex-6),(-62,flex-4),(-88,flex+4)],area=19,offset=3.0)
    ribbing(shield,108.,151.,7.,.22)
    reg.trim("O04","Instep step","Garnet",shoe,
             [(-35,170),(-19,peak+7),(0,peak+2),(19,peak+7),(35,170),
              (24,188),(0,183),(-24,188)],offset=6.0,area=14,wall=2.4)
    guard = Sweep([(39,heel+gap,49+gap,0,-49),(collar-34,heel+gap+4,52+gap,0,-49),
                   (collar-18,heel+gap+5,49+gap,0,-49)],
                  54,start=180)
    reg.panel("O06","Heel counter","Crimson",guard,
              [(-99,44),(0,40),(99,44),(96,collar-38),(60,collar-21),(0,collar-16),
               (-60,collar-21),(-96,collar-38)])
    reg.trim("O07","Heel cap","Garnet",guard,
             [(-56,66),(-36,collar-26),(36,collar-26),(56,66),(19,78),(-19,78)],offset=3.10)
    shoe_rails(reg,shoe,guard,collar,foot,peak,flex)
    shoe_apron(reg,foot,heel,flex,shoe,length)
    reg.group("Boots","46",sign,matrix=center,mount="lace")
    reg.trim("O11","Heel reflector","Ice",guard,circle(0,87,6),offset=5.19,radius=0)
