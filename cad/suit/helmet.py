"""Helmet patterns with sight openings, side vents and a hand-lift brow pivot and removable pads."""
import math
import numpy as np
from shapely.geometry import Polygon

from geometry import MARKS, Sweep, circle
from fitting import SIDES, transform_matrix


def head_envelope(fit):
    m, a = fit.mm, fit.a
    measured = fit.section(fit.eye + 14, "head")
    half = max(m["ear_span"]/2 + a["ear_gap"], m["head_width"]/2 + a["head_liner"],
               measured["width"]/2 + a["head_liner"])
    rear = fit.head_y + max(m["head_depth"], measured["depth"])/2 + a["head_liner"]
    face = rear - a["head_liner"] - m["nose_depth"] - a["face_gap"]
    chin = rear - a["head_liner"] - max(m["chin_depth"], m["nose_depth"]) - a["face_gap"]
    top = m["eye_drop"] + a["crown_gap"]
    bottom = m["eye_drop"] - m["talk_height"] - a["jaw_gap"]
    # The reported chin projection exceeds the nose. Use the deeper datum across
    # the *whole* face as a conservative stand test and taper only below the jaw.
    return half, rear, min(face,chin+6), chin, top, bottom


def build_helmet(reg):
    fit = reg.fit
    m = fit.mm
    half, rear, nose, chin, top, bottom = head_envelope(fit)
    eye, hw = fit.eye, half * .865
    brow = min(87,top-35)
    # The two marks use a common eye datum and temple gap.
    def mask(u,v,t):
        line = np.interp(v, [-150,-106,-49,-5,42,brow],
                         [chin+5,chin,nose-10,nose-7,nose+5,nose+11])
        depth = np.interp(v,[-145,-60,15,87],[39,60,57,42])
        scale = np.abs(u)/hw
        # A shallow center plane, two cheek breaks and a high temple return.
        # Keep the measured eye openings and the two yoke seats unchanged.
        cheek=np.interp(v,[-125,-90,-60,-27,0,50,88],[.47,.53,.60,.63,.68,.61,.54])
        ridge=np.interp(v,[-132,-105,-64,-22,4,26,58,80],[0,.25,.9,1,.46,.24,.30,0])
        crown=np.clip(1.-abs(scale-cheek)*5.7,0,1)
        nose_rib=np.clip(1.-scale*2.25,0,1)*np.interp(v,[-94,-64,-35,-15,10],[0,.36,1,.8,0])
        lift=3.8*crown*ridge+3.6*nose_rib
        return np.column_stack([u, line + depth*scale**2.2 - lift - t, v])

    reg.visor_axis = [0, nose+10, eye+brow+6]
    reg.sight = []
    for mark in MARKS:
        reg.group("Helmet",mark,move="visor",matrix=transform_matrix((0,0,eye)),mount="brow")
        classic = mark=="43"
        half_profile = ([(0,54),(27,54),(40,brow),(67,brow-8),(85,53),(83,25),
                         (hw,12),(hw,-22),(72,-48),(69,-85),(54,-120),(45,-129),
                         (31,-120),(0,-120)] if classic else
                        [(0,59),(24,59),(43,brow),(71,brow-4),(91,54),(93,20),
                         (hw,7),(hw,-13),(81,-42),(73,-62),(62,-102),(45,-116),
                         (36,-110),(0,-110)])
        face_shape = half_profile + [(-x,z) for x,z in half_profile[-2:0:-1]]
        inner = max(6, m["pupil_distance"]/2 - 25)
        outer = min(hw-12, m["pupil_distance"]/2 + 48)
        v0 = -17 if classic else -16
        eye_hole = [(inner,v0+3),(inner,7),(outer-9,19 if classic else 15),(outer,12),
                    (outer-4,-5),(outer-21,-13),(inner+12,v0)]
        eyes = [[(s*x,z) for x,z in eye_hole] for s in SIDES]
        if classic:
            reg.sight = eyes
        mouth = [(-46,-100),(-32,-94),(32,-94),(46,-100),(43,-104),(30,-100),(-30,-100),(-43,-104)]
        reg.panel("H10","Lift-up faceplate","Gold",mask,face_shape,holes=eyes+[mouth],wall=2.4,area=17)
        for sign in SIDES:
            reg.group("Helmet",mark,sign,move="visor",matrix=transform_matrix((0,0,eye),side=sign),mount="brow")
            blade = ([(12,17),(28,26),(37,39),(46,71),(63,66),(71,49),(66,27),
                      (41,23),(35,20)] if classic else
                     [(12,17),(25,22),(35,32),(47,71),(63,68),(78,40),(77,27),(58,25),(42,21)])
            reg.trim("H11","Brow facet","Champagne",mask,blade,offset=2.8,radius=.75,area=19,wall=1.76)
            reg.trim("H12","Temple keyline","Garnet",mask,
                     [(hw-15,20),(hw-6,18),(hw-2,4),(hw-6,-10),(hw-15,-16),(hw-12,-3)],
                     offset=2.9,radius=.65,wall=2.1)
            reg.trim("H13","Cheek bevel","Gold" if classic else "Champagne",mask,
                     [(10,-23),(41,-22),(68,-15),(86,-20),(65,-49),(56,-78),
                      (43,-93),(39,-88),(47,-67),(51,-43),(34,-29)],offset=3.4,radius=.9,wall=1.95,area=10)
            reg.trim("H14","Eye accent seat","Steel",mask,
                     [(inner+1,9),(outer-9,21 if classic else 17),(outer-4,17 if classic else 14),
                      (outer-9,24 if classic else 20),(inner+1,12)],offset=2.75,radius=.35,area=12,wall=1.76)
    for sign,side in SIDES.items():
        axis = transform_matrix((0,0,eye),side=sign)
        reg.group("Helmet",sign=sign,matrix=axis,mount="cap")
        # Wrap each half from nape to temple. The lower front stays open for the jaw.
        def hood(u,v,t):
            theta = u/108
            width = np.interp(v,[bottom,-105,-45,30,67,96,top-13,top],[76,half-7,half+7,half+8,
                                                                 half+5,half-8,half-30,40])
            depth = np.interp(v,[bottom,-92,0,70,96,top],[83,109,rear-fit.head_y+14,
                                                            rear-fit.head_y+12,119,60])
            fore = np.interp(v,[-180,-60,35,83,top-9],[158,168,165,143,98])
            depth = np.where(np.cos(theta)<0,fore,depth)
            compensation=np.interp(v,[68,76,95,103,117,132],[1,1.15,1.55,1.90,2.5,2.5])
            return np.column_stack([(width+t*compensation)*np.sin(theta),
                                    fit.head_y+(depth+t*compensation)*np.cos(theta),v])
        reg.panel("H01","Occipital shell","Crimson",hood,
                  [(3,-104),(41,-106),(104,-100),(144,-92),(148,53),(89,82),(3,67)],
                  holes=[[(20,-95+i*14),(78,-90+i*14),(77,-84+i*14),(19,-89+i*14)] for i in range(3)])
        ear_height = m["eye_drop"] - m["ear_drop_"+side]
        ear_y = rear - fit.a['head_liner'] - m['ear_set_'+side]
        ear_u = math.acos(np.clip((ear_y-fit.head_y)/158,-1,1))*108
        # An aperture behind the perforated trim provides an actual sound path.
        holes = [circle(max(172,ear_u),ear_height,16,48)]
        reg.panel("H02","Temple and jaw rail","Crimson",hood,
                  [(151,58),(158,73),(237,79),(248,30),(245,-14),(229,-61),
                   (224,-126),(205,-146),(150,-100)], holes=holes)
        reg.panel("H03","Crown quarter","Crimson",hood,
                  [(2,70),(89,85),(144,59),(163,91),(165,top-10),(2,top-10)],area=16)
        reg.panel("H04","Crown brow","Crimson",hood,
                  [(166,89),(178,77),(246,85),(298,93),(320,65),(337,65),
                   (337,top-9),(167,top-10)],area=16)
        def ear(u,v,t):
            return np.column_stack([half+10+t+np.zeros(len(u)),u+ear_y,v+ear_height])
        reg.panel("H05","Acoustic grille","Garnet",ear,circle(0,0,36),
                  holes=[[(i-2,-16),(i+2,-16),(i+2,16),(i-2,16)] for i in range(-14,15,7)],radius=0)
        reg.trim("H06","Ear rim","Pewter",ear,circle(0,0,33),holes=[circle(0,0,27)],radius=0)
        reg.trim("H07","Jaw return","Garnet",hood,
                 [(208,-126),(219,-114),(239,-61),(255,-20),(242,-24),(213,-52),(194,-97)])
        reg.trim("H08","Temple track","Garnet",hood,[(157,26),(186,12),(231,35),(246,51),(221,40),(182,23),(157,42)])
        # Non-locking side rails connect the static cup to the open cheek edge.
        def cheek(u,v,t):
            g = u / 100
            x0 = np.interp(v,[bottom,-151,-125,-104,-65,-25,5,55],
                           [37,66,63,62,75,89,hw+2,94])
            x1 = np.interp(v,[bottom,-146,-100,-42,0,55],[65,83,97,110,half+4,half+2])
            y0 = mask(x0,v,np.zeros(len(u)))[:,1]+2
            y1 = np.interp(v,[bottom,-150,-122,-66,-13,55],
                           [chin+32,-78,-78,-104,-133,-122])
            return np.column_stack((x0*(1-g)+x1*g+(9+np.clip(v/-20,0,4))*4*g*(1-g)+t,
                                    y0*(1-g)+y1*g-t*(1-g),v))
        reg.panel("H23","Chin side bridge","Crimson",cheek,
                  [(2,-150),(3,-114),(13,-85),(12,-49),(25,-31),(64,-45),(76,-75),
                   (84,-115),(81,-143),(72,-165),(7,bottom+5)],area=18)
        reg.trim("H24","Chin cheek joint","Steel",cheek,
                 [(13,-141),(17,-111),(31,-92),(61,-83),(69,-119),(43,-145),(26,-157)],area=13)
        reg.trim("H25","Jaw line","Garnet",cheek,
                 [(47,-150),(71,-118),(75,-86),(80,-102),(79,-140),(67,-159)],area=12,wall=1.95)
    reg.group("Helmet",matrix=transform_matrix((0,0,eye)),mount="cap")
    def summit(u,v,t):
        return np.column_stack([u,v+fit.head_y,top + 6 - 14*((u/79)**2+(v/104)**2)+t])
    reg.panel("H09","Crown cap","Scarlet",summit,
              [(math.cos(t)*73,math.sin(t)*(94 if math.sin(t)<0 else 84)) for t in np.linspace(0,2*math.pi,72,endpoint=False)],area=25)
    reg.panel("H20","Fixed red chin cup","Crimson",mask,
              [(-61,-126),(-49,-137),(-31,-127),(31,-127),(49,-137),(61,-126),(69,-148),
               (36,bottom),(-36,bottom),(-69,-148)],offset=1,area=19)
    reg.trim("H21","Chin inset","Gold",mask,
             [(-44,-142),(-30,-133),(30,-133),(44,-142),(34,-151),(-34,-151)],offset=3.6)
    reg.trim("H22","Chin air slot surround","Steel",mask,
             [(-28,bottom+7),(-34,bottom+14),(34,bottom+14),(28,bottom+7)],offset=3.7)

    # A matched pair of cut-away supports shares the H10 rotation line.
    from brow import build_yokes
    build_yokes(reg)
