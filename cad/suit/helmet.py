"""Helmet patterns with sight openings, side vents and a hand-lift brow pivot and removable pads."""
import math
import numpy as np
from shapely.geometry import Polygon

from geometry import MARKS, Sweep, circle
from fitting import SIDES, transform_matrix


def head_envelope(fit):
    m, a = fit.mm, fit.a
    measured = fit.section(fit.eye + 14, "head")
    # The common brow has a finite footprint. Preserve its yoke and
    # journal land when a small skull would otherwise shorten the crown.
    half = max(a["brow_half"], m["ear_span"]/2 + a["ear_gap"], m["head_width"]/2 + a["head_liner"],
               measured["width"]/2 + a["head_liner"])
    rear = fit.head_y + max(a["brow_depth"], m["head_depth"], measured["depth"])/2 + a["head_liner"]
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
    # The inner projection is set from the tape-first envelope. The central
    # seat is identical on both masks, so H32 can move from one to the other.
    # The chin guard has an open lower edge. Keep the full projection
    # in front of the talking envelope and end the cosmetic skirt above
    # its lowest position. No chin rest wraps under a moving jaw.
    relief=min(31.,max(0.,m["talk_height"]-m.get("head_height",235))*.5)
    def lower(v):
        return v+np.clip((-v-22)/(-bottom-22),0,1)*relief

    def mask(u,v,t):
        # Planar gold from the eye sill to the lip, changing to a short
        # steeper bevel under the mouth. Each shell and its appliques
        # follow the same chart so their contact faces stay concentric.
        x=np.abs(u)
        line=np.interp(v,[-188,-168,-149,-134,-115,-108,-76,-44,-22,-14,2,30,58,87,105],
                       [chin+18,chin+10,chin+4,chin+2,chin-.4,chin-2,
                        chin-4.3,chin-6.7,chin-7.,chin-6.9,
                        nose-7.3,nose-3.,nose+3,nose+8,nose+17])
        facet=np.interp(v,[-172,-139,-109,-95,-78,-57,-36,-22,-13,6,31,66,92],
                        [29,29,34,35,38,46.5,57,64,69,70,64,59,53])
        slope=np.interp(v,[-160,-113,-56,-22,3,40,84],[.19,.12,.115,.12,.17,.135,.15])
        turn=np.maximum(0,x-facet)
        depth=slope*(np.hypot(x,20)-20)+.72*turn+.0061*turn**2
        # Quiet central plane and a crisp corner break above the mouth.
        cheek=np.interp(v,[-135,-116,-97,-71,-40,-18],[0,.22,.86,1.2,.75,0])
        depth-=cheek*np.clip(1-abs(x-facet+2)/9,0,1)*.5
        crease=np.clip(1.-abs(x-19)/8,0,1)*np.interp(v,[-22,-16,1,21,44],[0,.6,1.35,.5,0])
        ramp=np.clip((x-30)/40,0,1)*np.interp(v,[-48,-12,4,20,55,92],[0,1.1,5,0,-1,-4])
        y=line+depth+.05*crease+.31*ramp
        # A shallow brow facet continues across the removable insert at rest.
        # Let it die away before the yokes, temple seam and cheek returns.
        cove=np.interp(x,[0,17,54,74,84,93],[.12,.71,1.,.86,.39,0.])
        brow_line=v-x*.176
        y+=cove*np.interp(brow_line,[-48,-29,-10,-3,1.5,10,36],[0,.22,.71,.15,-2.37,-1.07,0.])
        # Break the cheek plane toward the mouth with a long side facet.
        edge=abs(x-(49+.245*v))
        y-=.58*np.clip(1.-edge/19.,0.,1.)*np.interp(v,[-111,-100,-47,-25],[0,1,.74,0])
        # The recessed bridge and folded eyebrows are common to the loose
        # display bezels and both bare sight apertures. End all extra shape
        # short of the hinge seats and outside edges of the moving mask.
        bridge=np.interp(x,[0.,8.,14.,16.,19.,25.,34.,56.,69.,78.,88.],
                            [.48,.57,.21,.16,.71,1.,1.,.92,.72,.38,0.])
        line_to_eye=v-.154*x
        rib=np.interp(line_to_eye,[-45,-27,-18,-12,-9,-5,0,2,5,14,23,38,47],
                      [.0,.68,1.34,1.11,.05,-.42,1.2,3.0,3.35,2.47,1.45,.26,0.])
        y-=bridge*rib
        dart=x-np.interp(v,[0,9,26,58,72,84],[15.,15.,19.,53.,58.,62.])
        y+=np.interp(dart,[-15,-4,-.8,.6,2.3,8.,22.],[0.,-.12,.40,.53,.2,-.23,0.])*np.interp(
            v,[1.,8.,26.,58.,78.,90.],[0.,.6,.74,1.,.52,0.])
        # A shallow central muzzle flares toward the cheekbone, then
        # disappears into the flat of the mouth. Keep it out of the jaw.
        muzzle=np.interp(v,[-114,-100,-92,-61,-36,-19,-5],[0.,.65,1.6,3.9,4.0,2.1,0.])
        wing=x/np.interp(v,[-114,-88,-64,-33,-14],[32.,36.,43.,57.,65.])
        y-=muzzle*np.interp(wing,[0.,.32,.7,.85,.92,1.005,1.12,1.3],[.92,1.,1.04,.96,.81,.32,.11,0.])
        # Catch an underlight over the crease at the lower edge.
        y-=np.interp(v,[-109,-104,-99,-95,-86],[0.,.42,1.4,.82,0.])*np.clip((43.-x)/14.,0.,1.)
        # Preserve the H32 yoke lands. Roll the crown only beyond them.
        roll=np.clip((v-54)/13,0,1)*np.clip((49-x)/16,0,1)
        y+=(nose+1.35+.002*x*x-y)*roll
        fair=np.clip((x-32)/14,0,1)*np.clip((89-x)/25,0,1)
        y+=np.clip((v-75)/37,0,1)**2*(3.05-1.15*fair)
        return np.column_stack((u,y-t*(1+.50*np.clip(turn/14,0,1)),lower(v)))

    reg.visor_axis = [0, nose+10, eye+brow+6]
    reg.sight = []
    for mark in MARKS:
        reg.group("Helmet",mark,move="visor",matrix=transform_matrix((0,0,eye)),mount="brow")
        classic = mark=="43"
        half_profile = ([(0,97),(29,97),(38,105.5),(47,104),(70,94),(81,82),(87,46),
                         (hw,18),(hw+2,-13),(87,-37),(71,-56),(59,-81),
                         (53,-106),(55,-113),(43,-124),(34,-110),(0,-109)] if classic else
                        [(0,97),(27,97),(39,106),(46,105),(72,94),(86,81),(91,40),
                         (hw-3,20),(hw+2,12),(hw+3,-19),(hw,-30),(82,-49),
                         (67,-68),(56,-95),(54,-108),(55,-116),(43,-124),
                         (35,-111),(0,-109)])
        face_shape = half_profile + [(-x,z) for x,z in half_profile[-2:0:-1]]
        inner = max(4,m["pupil_distance"]/2-29)
        outer = min(hw-12,m["pupil_distance"]/2+49)
        top_eye=24.8 if classic else 23.95
        eye_hole=[(inner,-20.9),(inner,17.1),(outer-10,top_eye+1),(outer,13.5),
                  (outer-4,-5),(outer-20,-19),(inner+12,-24.6)]
        eyes=[[(s*x,z) for x,z in eye_hole] for s in SIDES]
        if classic:
            reg.sight = eyes
        reg.panel("H10","Lift-up faceplate","Gold",mask,face_shape,holes=eyes,
                  wall=2.45,area=2.24,radius=1.5)

        # A shallow center shelf clears the fixed yokes at full lift.
        # A moving brow escutcheon shrouds the twin journals in the closed
        # position. It bears only on H10, never on the fixed crown or H33.
        reg.trim("H15","Brow pivot cover","Crimson",mask,
                 ([(-14,38),(14,38),(16,42),(19,77),(34,99),
                   (-34,99),(-19,77),(-16,42)] if classic else
                 [(-21,50),(21,50),(37,94),(32,100),(-32,100),(-37,94)]),offset=3.76,wall=2.32,radius=1.65,area=6)
        for sign in SIDES:
            reg.group("Helmet",mark,sign,move="visor",matrix=transform_matrix((0,0,eye),side=sign),mount="brow")
            blade=([(7,22.8),(9,28.9),(19,43),(22,76),(37.7,99),(50,99),
                    (69,92),(78,80),(82,43),(76,36),(62,32)]
                   if classic else
                   [(16,23),(16.3,29),(47,57),(55.5,95),(51,99.3),(69,93),
                    (81,82),(86,36),(76,33),(58,30.5)])
            reg.trim("H11","Swept brow facet","Gold",mask,blade,
                     offset=3.68,radius=1.6,area=5.5,wall=2.38)
            reg.trim("H12","Temple keyline","Gold",mask,
                     [(hw-14,20),(hw-7,17),(hw-2,11),(hw+.5,5),(hw,-12),
                      (hw-2,-15),(hw-10,-5),(hw-8,0)],
                     offset=3.88,radius=.8,area=4.5,wall=2.15)
            sweep=([(outer-17,-20),(outer-1,-10),(hw-8,-14),(hw-12,-29),
                    (72,-48),(60,-68),(51,-94),(46,-100),(49,-75),
                    (56,-61),(73,-28),(71,-21)] if classic else
                   [(outer-17,-20),(outer-1,-10),(hw-7,-15),(hw-10,-30),
                    (77,-47),(63,-66),(54,-90),(49,-102),(52,-78),(64,-47),
                    (77,-25),(72,-19)])
            reg.trim("H13","Cheek bevel","Gold",mask,sweep,
                     offset=3.55,radius=1.3,wall=2.19,area=4.5)
            reg.trim("H14","Recessed eye rim","Gold",mask,
                     [(inner+1,17.5),(outer-10,top_eye+2.),(outer+.5,14.5),(outer-9,top_eye+5.25),
                      (inner+3,20.55)],offset=3.61,radius=.65,area=3.5,wall=1.7)

    # Unpowered inserts for an empty helmet on a shelf. The gold reveal
    # frames an opal strip without shrinking either sight opening in H10.
    # The whole insert peels out before the helmet is put on.
    for sign in SIDES:
        reg.group("Helmet",sign=sign,move="visor",mount="display",
                  matrix=transform_matrix((0,0,eye),side=sign))
        # A swept display insert sits level with the outer gold skin. Its dark
        # inner reveal stays with the detachable carrier, outside the sight study.
        slit=[(16.6,-6.5),(16.6,-3.1),(20.4,-.65),(63.4,7.4),
              (71.2,7.2),(72.3,3.9),(65.1,-3.2),(29.8,-7.65),(19.,-7.7)]
        window=[(14.6,-7.8),(14.7,-1.7),(19.4,1.4),(64.2,9.4),
                (72.6,9.1),(74.4,3.5),(65.9,-5.),(30.,-9.6),(18.,-9.8)]
        # Keep the thin shadow line inside the detachable window itself.
        # The rigid display inserts come out together before any fitting.

        # H16 is a flush floating land. H18 overlaps the back of H10 to
        # carry it and the chalk-white diffuser. Lift out from the rear.
        # The smaller opening governs both masks.
        aperture = Polygon([(inner,-20.9),(inner,17.1),(outer-10,24.95),(outer,13.5),
                            (outer-4,-5),(outer-20,-19),(inner+12,-24.6)])
        lip = aperture.buffer(-.54, join_style=2).buffer(-1).buffer(1, quad_segs=3)
        reg.panel("H16","Display eye bezel","Gold",mask,lip,holes=[window],
                  offset=-.39,wall=2.85,area=1.85)
        reg.panel("H18","Display aperture carrier","Gold",mask,
                  [(1.7,-22),(2,22),(44,30),(69,31),(83,19),(91,0),
                   (80,-15),(63,-25),(15,-30)],holes=[slit],
                  offset=-4.12,wall=2.50,area=2.5,radius=1.5)
        reg.panel("H17","Display eye insert","Ice",mask,
                  [(10,-10),(12,10),(61,21),(72,22),(79,4),
                   (65,-12),(16,-17)],offset=-7.56,wall=2.2,area=3,radius=1.5)

    for sign,side in SIDES.items():
        axis = transform_matrix((0,0,eye),side=sign)
        reg.group("Helmet",sign=sign,matrix=axis,mount="cap")
        # Wrap each half from nape to temple. The lower front stays open for the jaw.
        def hood(u,v,t):
            theta = u/108
            width = np.interp(v,[bottom,-105,-45,30,67,96,top-13,top],[76,half-15,half-1,half+3,
                               half+2,half-6,half-27,64])
            depth = np.interp(v,[bottom,-92,0,70,96,top],[81,101,rear-fit.head_y+12,
                                                            rear-fit.head_y+12,119,60])
            fore = np.interp(v,[-180,-45,20,58,77,87,94,100,110,top-9],
                             [155,165,165,159,152,145,140,134,119,98])
            depth = np.where(np.cos(theta)<0,fore,depth)
            compensation=np.interp(v,[68,76,95,103,117,132],[1,1.15,1.55,1.90,2.5,2.5])
            return np.column_stack([(width+t*compensation)*np.sin(theta),
                                    fit.head_y+(depth+t*compensation)*np.cos(theta),v])
        reg.panel("H01","Occipital shell","Crimson",hood,
                  [(1.35,-94),(41,-95),(104,-95),(144.2,-91),(146.2,50.2),(89,79),(1.35,64)],
                  holes=[[(20,-88+i*14),(78,-85+i*14),(77,-79+i*14),(19,-82+i*14)] for i in range(3)])
        ear_height = m["eye_drop"] - m["ear_drop_"+side]
        ear_y = rear - fit.a['head_liner'] - m['ear_set_'+side]
        ear_u = math.acos(np.clip((ear_y-fit.head_y)/158,-1,1))*108
        # An aperture behind the perforated trim provides an actual sound path.
        holes = [circle(max(172,ear_u),ear_height,16,48)]
        reg.panel("H02","Temple and jaw rail","Crimson",hood,
                  [(151,56),(166,78),(239,80),(270,78),(269,43),(262,28),(256,16),(260,-11),(258,-25),(229,-60),
                   (226,-111),(209,-110),(188,-101),(148,-97)], holes=holes)
        reg.panel("H03","Crown quarter","Crimson",hood,
                  [(1.35,69),(89,85),(146,59),(164,82),(165,top-10),(1.35,top-10)],area=16)
        reg.panel("H04","Crown brow","Crimson",hood,
                  [(166,81),(197,82),(271,80),(296,74),(320,81),(338.23,81),
                   (338.23,top-9),(167,top-10)],area=16)
        def ear(u,v,t):
            # Seat the curved grille on the perforated temple. Keep the
            # center open to the actual hearing port behind the slots.
            radius=np.hypot(u,v)
            offset=4.4+2.05*np.clip((35-radius)/8,0,1)
            offset+=2.35*np.clip((-u-15.)/14.,0.,1.)
            angle=max(172,ear_u)-u*.762
            base=hood(angle,v+ear_height,np.zeros(len(u)))
            return base+np.column_stack((offset+t,np.zeros(len(u)),np.zeros(len(u))))
        reg.panel("H05","Acoustic grille","Garnet",ear,circle(0,0,36),
                  holes=[[(i-2,-16),(i+2,-16),(i+2,16),(i-2,16)] for i in range(-14,15,7)],radius=0)
        reg.trim("H06","Ear rim","Pewter",ear,circle(0,0,33),holes=[circle(0,0,27)],radius=0)
        reg.trim("H07","Jaw return","Garnet",hood,
                 [(206,-102),(218,-96),(236,-61),(249,-24),(242,-25),(213,-52),(197,-88)])
        reg.trim("H08","Temple track","Garnet",hood,[(158,38),(188,16),(237,39),(252,64),(240,54),(224,45),(188,25),(158,48)])
        # Each return follows the same facial break line as the moving shell.
        # It sits deeper than the bevel for passive release at any lift angle.
        def cheek(u,v,t):
            g=u/100
            vx=[bottom,-161,-135,-115,-96,-65,-35,-21,3,55]
            x0=np.interp(v,vx,[33,49,52,48,51,61,79,86,hw,92])
            x1=np.interp(v,[bottom,-146,-100,-42,0,55],[64,90,101,107,half+2,half])
            # Keep a rigid cap stock below the cheeks. Its inside edge
            # is recessed behind the moving faceplate.
            y0=mask(x0,v,np.zeros(len(u)))[:,1]+np.interp(v,[-175,-142,-124,-86,-39,-20],[12,13,15,13,10,7])
            y1=np.interp(v,[bottom,-155,-122,-65,-20,10],[chin+40,-86,-84,-82,-96,-94])
            x=x0*(1-g)+x1*g+np.interp(v,[-163,-110,-43,2],[8,10,6,3])*4*g*(1-g)
            return np.column_stack((x+t*(.58+.62*g),y0*(1-g)+y1*g-t*(1-g),lower(v)))
        reg.panel("H23","Chin side bridge","Crimson",cheek,
                  [(0,-158),(1,-112),(1,-70),(0,-34),(2,-19),(31,-21),(48,-28),
                   (68,-69),(78,-107),(79,-133),(67,-136),(52,-139),(37,-145),(19,-155),(7,bottom+12)],
                   area=10,wall=2.7)
        # The pocket opens at the rear, away from the moving faceplate.
        reg.trim("H24","Chin cheek joint","Garnet",cheek,
                 [(9,-136),(7,-106),(11,-91),(36,-66),(57,-79),(46,-90),
                  (30,-118),(25,-133),(17,-136)],area=6,wall=2.35,offset=3.7)
        reg.trim("H28","Cheek servo reveal","Pewter",cheek,
                 [(12,-127),(12,-103),(16,-93),(37,-74),(43,-78),
                  (25,-97),(20,-107),(17,-123)],offset=7.89,area=3.8,wall=2.2)
        reg.trim("H25","Jaw line","Garnet",cheek,
                 [(19,-141),(54,-123),(65,-91),(74,-109),(73,-132),
                  (51,-135),(35,-140),(24,-146)],area=8,wall=2.2,offset=3.65)
        # Sweep beneath the fixed jaw rail. The lower edge stays open.
        def jaw_link(u,v,t):
            root=np.interp(v,[-168,-146,-113,-85,-65],[91,99,105,107,108])
            ridge=3.1*np.clip(1-abs(u+79-.14*(v+110))/10,0,1)
            return np.column_stack((root+.11*(u+80)+ridge+t,u,lower(v)))
        reg.panel("H26","Mandible return","Crimson",jaw_link,
                  [(-104,-104),(-83,-86),(-69,-86),(-53,-104),(-44,-114),(-50,-122),
                   (-73,-129),(-90,-131),(-105,-137)],area=8,wall=2.45)
        reg.trim("H27","Jaw lock inset","Garnet",jaw_link,
                 [(-94,-126),(-86,-110),(-72,-97),(-64,-110),(-73,-121),
                  (-85,-125)],offset=3.55,area=7,wall=1.9)
    reg.group("Helmet",matrix=transform_matrix((0,0,eye)),mount="cap")
    # Match the different anterior and posterior return radii of H03/H04.
    # Keep the top rim tucked in at the nape instead of a shelf above H03.
    width = np.interp(top-10,[top-13,top],[half-27,64])+2.1 # seat at crown root
    aft = np.interp(top-10,[96,top],[119,60])+2.25
    def summit(u,v,t):
        v0 = np.where(v<0,100.,aft)
        r2 = (u/width)**2 + (v/v0)**2
        roll = r2*(.73+.27*r2)
        contour=top+14.27-22.8*(.22*r2+.78*roll)+.35*np.clip(-v/35,0,1)
        return np.column_stack([u,v+fit.head_y,contour+t])
    reg.panel("H09","Crown cap","Crimson",summit,
              [(math.cos(t)*width,math.sin(t)*(100 if math.sin(t)<0 else aft))
               for t in np.linspace(0,2*math.pi,96,endpoint=False)],area=13,wall=2.2)
    reg.panel("H20","Open chin guard","Garnet",mask,
              [(-62,-116),(-43,-130),(-33,-114),(0,-113),(33,-114),(43,-130),(62,-116),
               (63,-143),(56,-166),(35,bottom),(-35,bottom),(-56,-166),(-63,-143)],
               offset=.6,area=7,wall=2.4)
    reg.trim("H22","Chin return","Crimson",mask,
             [(-24,bottom+4),(-34,bottom+16),(-32,bottom+31),(-24,bottom+39),
              (24,bottom+39),(32,bottom+31),(34,bottom+16),(24,bottom+4)],
             holes=[[(-23,bottom+16),(-21,bottom+20),(21,bottom+20),(23,bottom+16)]],
             offset=4.15,area=6,wall=2.3)
    for mark in MARKS:
        classic=mark=="43"
        reg.group("Helmet",mark,matrix=transform_matrix((0,0,eye)),mount="cap")
        lip=([(0,-116),(31,-117),(43,-133),(58,-122),(59,-140),(44,-154),
              (28,-134),(0,-133)] if classic else
             [(0,-114),(31,-115),(41,-131),(56,-122),(57,-133),(42,-146),(27,-133),(0,-132)])
        reg.trim("H21","Lower lip plate","Gold",mask,
                 lip+[(-x,y) for x,y in lip[-2:0:-1]],offset=3.95,area=4,wall=2.25,radius=1.15)

    # A matched pair of cut-away supports shares the H10 rotation line.
    from brow import build_yokes
    build_yokes(reg)
