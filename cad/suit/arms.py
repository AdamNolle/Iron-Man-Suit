"""Layered pauldrons, forearm shells and hand armor on split soft carriers."""
import math

import numpy as np
from shapely import contains_xy
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Polygon
from geometry import MARKS, Sweep, circle, rounded
from fitting import SIDES, hand_frame, smoothstep, transform_matrix


SHOULDER_SEAM = ((-95,-65,-28,7,25,60,92),(-.5,-1.5,8,5,-.5,6,15))


def formed(sweep, axis, relief):
    """Make a sloping crest while keeping the shell and its keys on one surface."""
    center, half_width, height = np.asarray(relief).T
    def panel(u, v, t):
        middle = np.interp(v, axis, center)
        width = np.interp(v, axis, half_width)
        crown = np.interp(v, axis, height)
        flank = np.maximum(0., 1-np.abs(u-middle)/width)
        return sweep(u, v, t+crown*flank)
    return panel


def muscle_land(u,v,axis,heights,center,width,span_mm):
    """Taper a raised or recessed feature across the sweep chart."""
    v=np.asarray(v)
    span=np.asarray(axis)*span_mm
    lift=np.interp(v,span,heights,left=0.,right=0.)
    c=np.interp(v,span,center)
    w=np.interp(v,span,width)
    x=np.clip(1.-((u-c)/w)**2,0.,1.)
    return lift*x*x


def sculpted_split(reg, code, name, color, surface, outline, station, breaks, travel, vertical=False, **options):
    """Warp only the print seam chart, leaving the shell and perimeter in place."""
    outline=np.asarray(outline,dtype=float)
    fixed, moving=(1,0) if vertical else (0,1)
    outline[:,moving]-=np.interp(outline[:,fixed],breaks,travel)

    def diagonal(u,v,t):
        xy=[u,v]
        xy[moving]=xy[moving]+np.interp(xy[fixed],breaks,travel)
        return surface(*xy,t)

    reg.split(code,name,color,diagonal,outline,**({'vertical':[station]} if vertical else {'horizontal':[station]}),**options)


def build_arms(reg):
    f = reg.fit
    body=f.body() if hasattr(f,"body") else None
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
        cap = formed(Sweep([(-126,77,80,9,3),(-82,91,94,8,3),(-28,104,103,5,2),
                            (19,102,101,2,0),(52,89,89,0,0),(73,67,72,0,0),
                            (90,42,48,-3,0),(100,24,31,-4,0)],94,exponent=.90),
                     [-126,-75,-28,33,74,100],
                     [(110,88,0),(99,93,3),(87,103,8),(75,103,6),(63,83,2),(58,70,0)])
        muscle=Sweep([(-upper,62,61,0,1),(-.87*upper,biceps-10,biceps-11,0,0),
                      (-.72*upper,biceps-5,biceps-5,1,3),(-.56*upper,biceps+1,biceps+4,2,4),
                      (-.39*upper,biceps+8,biceps+5,2,1),(-.22*upper,biceps+4,biceps+2,1,0),
                      (-.08*upper,76,75,0,1)],68,exponent=.82)
        deltoid=formed(muscle,np.asarray([-.94,-.75,-.63,-.43,-.24,-.10])*upper,
                        [(8,57,0),(20,64,4),(18,61,10),(15,63,17),(10,56,7),(8,51,0)])
        upper_base=formed(Sweep([(-upper,63,62,0,0),(-upper+52,biceps-5,biceps-7,0,1),
                                 (-140,biceps,biceps,0,2),(-83,biceps+5,biceps+5,0,1),
                                 (-20,77,80,0,0)],68,exponent=.91),
                          np.asarray([-1,-.68,-.42,-.12])*upper,
                          [(7,61,0),(17,66,4),(20,70,6),(15,65,0)])

        def upper_sweep(u,v,t):
            # Keep the established armpit, outer rail attachments and bend clearance.
            outer=np.interp(u,[-63,-46,-14,28,60,78],[0.,.2,1.,1.,.15,0.])
            axis=np.interp(v/upper,[-.66,-.55,-.44,-.35,-.26,-.18],[0.,.2,1.,.75,.2,0.])
            weight=(outer*axis)[:,None]
            sweep=np.interp(v/upper,[-.82,-.76,-.71,-.675,-.625,-.59],[0.,3.0,7.7,9.5,5.4,0.])
            inner=np.interp(u,[-64,-42,-18,37,52,70],[0.,.42,1.,1.,.7,0.])
            return (1-weight)*upper_base(u,v,t-sweep*inner)+weight*deltoid(u,v,t)

        def triceps(u,v,t):
            # Two offset muscular returns share the neutral cuff edges.
            # A shallow depression between them follows the triceps taper.
            axis=[-.89,-.76,-.62,-.44,-.29,-.19]
            long=muscle_land(u,v,axis,[0.,.7,3.2,4.15,2.1,0.],
                              [184.,180.,177.,174.,181.,187.],[18.,29.,35.,33.,25.,15.],upper)
            lateral=muscle_land(u,v,axis,[0.,.7,2.0,2.85,1.55,0.],
                                 [226.,230.,234.,235.,241.,242.],[15.,23.,24.,26.,25.,13.],upper)
            divide=muscle_land(u,v,axis,[0.,.25,.6,.55,.35,0.],
                                [203.,202.,203.,209.,213.,220.],[7.,11.,12.,13.,11.,7.],upper)

            # Shadow break between the two triceps heads. The smooth return
            # remains backed by the same broad garment cuff.
            pocket=muscle_land(u,v,[-.82,-.73,-.63,-.51,-.42,-.31],
                               [0.,.55,1.9,2.4,1.35,0.],
                               [129.,126.,128.,131.,132.,130.],
                               [9.,12.,13.,12.,11.,8.],upper)
            return upper_sweep(u,v,t+long+lateral-divide-pocket)
        # Seat the outside boss over the padded jersey, with a tapered skirt
        # below the forearm rail and no rigid bridge across the inner bend.
        elbow = Sweep([(-58,47,50,0,0),(-35,52,52,0,0),(-17,56,56,0,0),
                       (2,58,58,0,0),(20,58,58,0,0),(43,60.8,60.8,0,0),(59,61,61,0,0)],64,start=90)
        elbow_run = Sweep([(-lower,wrist_width+4,wrist_depth+6,0,0),
                           (-lower+43,wrist_width+5,wrist_depth+6,0,0),
                           (-measure("forearm_peak"),forearm,forearm,0,0),(-20,forearm-1,forearm,0,0)],57)
        bracer = formed(Sweep([(-lower,wrist_width+3,wrist_depth+4,0,1),
                             (-lower+39,wrist_width+8,wrist_depth+9,0,2),
                             (-measure("forearm_peak"),forearm,forearm,0,2),
                             (-55,forearm+1,forearm,0,1),(-18,forearm-4,forearm-5,0,0)],57,exponent=.87),
                      np.asarray([-1,-.78,-.37,-.09])*lower,
                      [(15,65,0),(15,64,5),(26,78,10),(20,60,1)])

        def fore(u,v,t):
            # Preserve the small elbow-side sweep before introducing the long wrist crest.
            weight=np.clip((-v-87)/48,0,1)[:,None]
            return (1-weight)*elbow_run(u,v,t)+weight*bracer(u,v,t)
        at_elbow = root @ transform_matrix((0,0,-upper))
        reg.group("Shoulders",sign=sign,matrix=root,mount="float")

        def skirt(u,v,t):
            # Follow the scallop above the upper arm with a low stepped crest.
            seam=np.interp(u,[-57,-29,16,62,105,150,205],[-63,-62,-70,-87,-92,-99,-109])
            envelope=np.interp(u,[52,62,86,111,141,169],[0.,.3,1.,.9,.35,0.])
            cross=np.interp(v-seam,[-11,-7,-3,2,6,11],[0.,.22,1.1,.9,.32,0.])
            # H10 pinch posture brings the shoulder forward against C05.
            # Ease the return inward as one continuous surface across the fasteners.
            mouth=np.interp(u,[23,30,37,48,54,64],[0.,.43,1.,1.,.56,0.])
            lean=np.interp(v,[-66,-57,-50,-34,-28,-20],[0.,.37,1.,1.,.42,0.])
            return cap(u,v,t+envelope*cross-2.45*mouth*lean)

        reg.panel("S01","Lower shoulder skirt","Garnet",skirt,
                  [(-57,-33),(-42,-5),(18,-9),(57,1),(112,2),(140,-8),(168,-39),
                   (210,-70),(227,-87),(207,-112),(150,-106),(116,-107),
                   (85,-104),(48,-97),(6,-83),(-32,-76),(-51,-64)],
                  offset=-6.4,wall=2.1,area=15)
        reg.panel("S02","Rear cap","Crimson",cap,
                  [(171,-49),(177,23),(213,64),(241,79),(266,79),(292,69),(313,50),(325,24),
                   (329,-13),(318,-55),(298,-84),(272,-105),(233,-99),(204,-75)],
                  offset=-3.14,wall=2.18)
        reg.panel("S03","Crown saddle","Garnet",cap,
                  [(-65,39),(-33,68),(22,84),(76,88),(101,87),(133,82),(167,80),(211,82),(238,81),(250,77),
                   (171,56),(97,61),(26,55),(-35,29)],offset=-8.3,wall=2.45)
        reg.trim("S04","Shoulder skirt lip","Steel",skirt,
                 [(-45,-40),(-27,-46),(-6,-51),(19,-61),(45,-73),(68,-79),(91,-91),(120,-93),
                  (151,-98),(143,-103),(95,-101),(70,-97),
                  (26,-87),(0,-77),(-23,-70),(-39,-64)],offset=-3.56,wall=1.85,area=6)
        reg.trim("S05","Rear deltoid key","Garnet",cap,
                 [(219,-60),(237,-56),(265,-58),(286,-49),(310,-24),
                  (305,-49),(279,-77),(258,-88),(233,-83)],offset=-.19,wall=1.78,area=10)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Shoulders",mark,sign,matrix=root,mount="float")
            top = ([(-64,14),(-44,48),(-11,69),(36,83),(85,87),(123,80),(157,64),(184,43),
                    (193,14),(183,-21),(173,-58),(150,-82),(117,-90),(79,-76),(42,-61),
                    (17,-46),(-17,-30),(-49,-19)] if classic else
                   [(-64,18),(-38,53),(5,77),(53,87),(105,85),(151,72),(186,48),(203,18),
                    (188,-14),(181,-48),(165,-71),(157,-98),(116,-96),(81,-82),
                    (62,-61),(46,-53),(32,-40),(-10,-25),(-50,-18)])
            sculpted_split(reg,"S10","Sculpted pauldron","Crimson",cap,top,75,
                            *SHOULDER_SEAM,
                            vertical=True,wall=2.45,area=19)
            bridge = ([(-48,18),(-18,54),(19,70),(50,75),(67,71),(45,57),(14,52),(-11,34),(-32,12)]
                      if classic else
                      [(-40,27),(-12,57),(26,72),(49,76),(61,72),(49,64),(22,65),(7,54),(-21,41),(-30,27)])
            reg.trim("S11","Crown leading key","Gold" if classic else "Steel",cap,bridge,
                     offset=3.31,area=12,wall=2.18)
            rim = ([(79,-63),(112,-77),(145,-72),(166,-53),(151,-77),(118,-86),(93,-78)] if classic else
                   [(85,-63),(107,-80),(149,-83),(162,-65),(153,-92),(121,-91),(97,-78)])
            reg.trim("S12","Lower pauldron bevel","Scarlet" if classic else "Garnet",cap,rim,offset=3.14)
            if not classic:
                reg.trim("S13","Shoulder pivot key","Pewter",cap,
                         [(133,26),(144,33),(157,28),(161,17),(153,8),(140,9),(131,17)],offset=3.91)
                reg.trim("S14","Pivot inset","Steel",cap,circle(147,20,7),radius=0,offset=5.91)
        reg.group("Upper arms", sign=sign, matrix=root,mount="cuff")
        # Scallop the rear inside edge, where the trailing arm passes the gate.
        reg.split("U01","Split triceps shell","Crimson",triceps,
                  [(114,-79),(154,-59),(191,-53),(239,-57),(276,-75),(267,-upper*.32),
                   (243,-upper*.49),(233,-upper*.66),(239,-upper+47),(218,-upper+30),
                   (175,-upper+35),(144,-upper+41),(115,-154)],horizontal=[-min(242,upper-112)],area=26)
        reg.panel("U02","Inside biceps tab","Steel",upper_sweep,
                  [(-111,-159),(-96,-136),(-86,-152),(-85,-197),(-77,-upper+59),
                   (-89,-upper+63),(-107,-upper+75)],area=19)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Upper arms",mark,sign,matrix=root,mount="cuff")
            def muscle_map(u,v,t):
                # Keep relief on the thick belly and taper it before the
                # proximal saddle, elbow fold and lateral attachment eyes.
                axis=[-.74,-.64,-.51,-.37,-.27,-.21]
                body=muscle_land(u,v,axis,[0.,.55,2.35,4.45,2.35,0.] if classic
                                  else [0.,.35,2.75,5.7,2.35,0.],
                                 [10.,1.,-2.,-10.,-21.,-23.] if classic
                                 else [19.,17.,9.,-3.,-15.,-22.],
                                 [17.,31.,46.,46.,33.,17.],upper)
                tendon=muscle_land(u,v,axis,[0.,.92,1.75,1.40,.42,0.] if classic
                                    else [0.,.85,2.45,2.30,.6,0.],
                                   [45.,45.,49.,42.,31.,25.],
                                   [12.,17.,21.,21.,15.,9.],upper)
                hollow=muscle_land(u,v,axis,[0.,.21,.43,.32,.11,0.],
                                   [22.,24.,29.,25.,16.,12.],
                                   [5.,8.,10.,10.,8.,5.],upper)
                # Scoop the outer edge below the retainer to accent the split.

                corner=muscle_land(u,v,[-.94,-.87,-.78,-.68,-.62,-.56],
                                   [0.,.60,1.95,2.25,.98,0.],
                                   [107.,104.,106.,111.,111.,108.],
                                   [10.,15.,17.,16.,13.,8.],upper)
                return upper_sweep(u,v,t+.78*body+.68*tendon-.66*hollow-corner)

            def biceps_face(u,v,t):
                # Fair the belly and upper insertion. Keep the fold, rail
                # landings and cuff seams on their original surface.
                if classic:
                    # Ease the front biceps root below the cap's return.
                    root_ease=smoothstep((u+58.)/20.)*smoothstep((-4.-u)/18.)
                    root_ease*=smoothstep((v+109.)/34.)
                    v=v-6.3*root_ease
                mid=muscle_map(u,v,t)
                influence=(smoothstep((u+76)/31)*smoothstep((113-u)/30)
                           *smoothstep((-v-65)/25)*smoothstep((v+upper-108)/42))
                even=np.zeros_like(mid)
                for a,b,w in ((0,0,.18),(0,12,.14),(0,-12,.14),(6,0,.13),(-6,0,.13),
                              (8,9,.07),(-8,9,.07),(8,-9,.07),(-8,-9,.07)):
                    even+=w*muscle_map(u+a,v+b,t)
                return mid+(even-mid)*influence[:,None]

            upper_outline=([(-81,-86),(-53,-68),(-16,-59),(11,-53),(41,-54),(62,-59),(106,-76),(110,-145),
                            (136,-upper+44),(113,-upper+37),(96,-upper+76),(73,-upper+103),
                            (48,-upper+108),(16,-upper+120),(-17,-upper+106),(-42,-upper+76),
                            (-63,-upper+69),(-72,-146)] if classic else
                           [(-84,-87),(-46,-66),(-14,-61),(18,-54),(49,-56),(69,-60),(106,-78),(110,-150),
                            (135,-upper+47),(113,-upper+40),(98,-upper+72),(75,-upper+99),
                            (45,-upper+111),(14,-upper+117),(-21,-upper+105),(-51,-upper+81),
                            (-68,-upper+77),(-73,-146)])
            sculpted_split(reg,"U10","Front biceps shell","Gold" if classic else "Crimson",biceps_face,
                            upper_outline,-min(230,upper-149),[-85,-51,-24,6,39,75,108,140],
                            [14,9,3,-7,-11,-6,7,12],wall=2.07,area=24)
            if classic:
                reg.trim("U11","Biceps outer keel","Garnet",biceps_face,
                         [(78,-91),(96,-91),(101,-112),(104,-142),(110,-170),(109,-198),
                          (100,-202),(91,-189),(90,-160),(84,-138),(83,-114)],offset=2.6)
                reg.trim("U12","Biceps lower key","Pewter",biceps_face,
                         [(46,-173),(61,-174),(75,-192),(91,-205),(94,-219),(88,-225),
                          (74,-217),(61,-203),(53,-189)],offset=2.55)
            else:
                reg.trim("U11","Lower biceps collar","Gold",biceps_face,
                         [(-61,-upper+116),(-33,-upper+138),(-5,-upper+146),
                          (19,-upper+149),(34,-upper+145),(67,-upper+138),
                          (90,-upper+141),(104,-upper+118),(110,-upper+81),
                          (92,-upper+78),(76,-upper+93),(53,-upper+110),
                          (43,-upper+114),(15,-upper+122),(-15,-upper+118),
                          (-41,-upper+95),(-51,-upper+93)],offset=2.98,wall=1.98,area=6)
                g=-min(230,upper-149)
                # The side inset carries through the outer half of the flexor
                # to the lower shell seam. The front red point stays exposed.
                reg.trim("U12","Swept biceps insert","Gold",biceps_face,
                         [(29,-98),(57,-89),(83,-93),(100,-108),(105,-134),
                          (102,g+22),(86,g+10),(70,g+7),(51,g+3),(24,g+5),
                          (0,g+21),(-10,g+38),(6,-171),(20,-142),(25,-115)],
                         offset=2.87,area=6,wall=1.87,radius=2.)
                reg.trim("U13","Louvered upper arm medallion","Steel",biceps_face,
                         [(54,-130),(61,-117),(77,-114),(87,-120),(90,-133),
                          (80,-148),(67,-149),(57,-143)],offset=5.39,area=3,wall=1.9,radius=2.1)
        reg.group("Elbows",sign=sign,matrix=at_elbow,mount="float")
        def elbow_cop(u,v,t):
            slope = np.interp(u,[-35,-14,8,25,64],[0.,0.,-.65,-.95,-1.0])
            hub=1.65*np.exp(-((np.hypot(u-4.,v)-22.)/6.3)**2)
            rib=1.28*np.exp(-((v+26.-u*.25)/5.5)**2)
            return elbow(u,v,t+slope+hub+rib)

        reg.panel("E01","Recessed elbow cop","Crimson",elbow_cop,
                  [(-26,12),(-16,36),(3,42),(22,40),(48,27),(59,13),(67,-19),
                   (44,-34),(20,-44),(-12,-35),(-23,-25)],offset=13)
        reg.trim("E02","Elbow hub","Steel",elbow_cop,circle(4,0,24),offset=15.5,radius=0)
        reg.trim("E03","Elbow plug","Garnet",elbow_cop,circle(4,0,15),offset=17.6,radius=0)
        elbow_front(reg,sign,at_elbow)
        reg.group("Forearms",sign=sign,matrix=at_elbow,mount="cuff")

        def rear_vambrace(u,v,t):
            # One taper continues across the print split. Its inner landing
            # and the independently moving wrist cuff keep their old datums.
            span=(-v/lower)
            main=np.interp(span,[.19,.30,.53,.69,.84,.94],[0.,1.0,3.1,3.3,2.2,0.])
            crest=np.interp(span,[.19,.38,.65,.83,.94],[173.,181.,204.,215.,218.])
            relief=np.interp(abs(u-crest),[0.,12.,25.,43.,59.],[1.,1.,.72,.16,0.])
            # Bypass the knit fold at deep flex without thinning this lip.
            fold=np.interp(abs(u-179.),[0.,11.,20.,32.],[1.,1.,.56,0.])
            fold*=np.interp(v,[-70.,-58.,-47.,-37.],[0.,.13,.72,1.])
            return elbow_run(u,v,t+main*relief*np.clip(t/2.25,0.,1.)+1.24*fold)

        def side_vambrace(u,v,t):
            span=-v/lower
            crest=np.interp(span,[.24,.40,.61,.79,.94],[100.,102.,98.,91.,88.])
            flank=np.interp(abs(u-crest),[0.,5.,9.,17.],[1.,.95,.45,0.])
            rise=np.interp(span,[.22,.33,.53,.68,.83,.94],[0.,1.25,2.8,2.4,1.6,0.])
            return fore(u,v,t+rise*flank*np.clip((t+1.)/2.25,0.,1.))

        reg.split("F01","Rear vambrace","Garnet",rear_vambrace,
                  [(122,-46),(156,-38),(164,-38),(171,-39.35),(177,-40.7),
                   (182,-40.7),(188,-39.55),(196,-38.35),(225,-44),(249,-54),(262,-67),
                   (264,-lower*.55),(267,-lower+53),(263,-lower+33),(245,-lower+20),
                   (221,-lower+15),(203,-lower+10.5),(168,-lower+15),(144,-lower+20),(123,-lower+21)],
                  horizontal=[-min(192,lower-64)],area=28)
        # Relieve the rear edge beside the removable Dock cradle.
        reg.split("F02","Nested vambrace rail","Garnet",side_vambrace,
                  [(83,-64),(95,-55),(116,-67),(119,-lower*.45),(119,-lower*.63),
                   (118,-lower*.67),(113,-lower*.71),(113,-lower*.77),(118,-lower*.81),
                   (119,-lower+26),(103,-lower+23),(88,-lower+26),(78,-lower+42),
                   (73,-lower+57),(76,-lower*.66),(77,-lower*.50)],
                  offset=-1,horizontal=[-min(192,lower-64)],area=15)
        bank_fairing(reg,sign,at_elbow)
        for mark in MARKS:
            classic = mark=="43"
            reg.group("Forearms",mark,sign,matrix=at_elbow,mount="cuff")
            shield = ([(-79,-61),(-42,-70),(-6,-86),(25,-85),(56,-66),(76,-47),(70,-89),
                       (65,-lower+77),(63,-lower+53),(72,-lower+26),(62,-lower+16),(26,-lower+11),
                       (-34,-lower+14),(-62,-lower+24),(-75,-lower+40)] if classic else
                      [(-79,-61),(-42,-70),(-6,-86),(25,-85),(56,-66),(76,-47),
                       (73,-lower+80),(66,-lower+60),(79,-lower+27),(55,-lower+16),(25,-lower+11),
                       (-37,-lower+14),(-65,-lower+25),(-76,-lower+44)])
            # A shallow scallop gives the thumb-side lip more room as
            # the upper arm approaches the forearm. Keep the F12/13 seat.
            shield=([(-79,-61),(-69,-74),(-64,-91),(-60,-108),(-50,-115),
                     (-28,-117),(-9,-115),(11,-112),(25,-106),(36,-99),
                     (48,-95),(60,-93),(70,-91),(76,-94),
                     *shield[7 if classic else 6:]])
            vents=() if classic else [LineString([(u,sv),(u+5,sv-18)]).buffer(1.4,quad_segs=4)
                                       for u,sv in ((-44,-124),(-26,-126),(-8,-122))]
            reg.split("F10","Gauntlet shield","Crimson",fore,shield,
                      horizontal=[-min(192,lower-64)],holes=vents,area=23)
            if classic:
                key=[(-64,-89),(-41,-78),(-21,-91),(0,-119),(29,-129),(59,-116),
                     (60,-138),(24,-155),(11,-178),(-7,-185),(-6,-151),(-18,-129),
                     (-44,-100),(-62,-108)]
                lid=[(26,-94),(45,-79),(64,-64),(65,-97),(54,-106),(48,-107),(39,-105)]
            else:
                key=[(-60,-83),(-43,-77),(-22,-91),(11,-118),(37,-126),(65,-120),(66,-144),
                     (35,-147),(4,-160),(-9,-158),(-12,-138),(-37,-117),(-59,-104)]
                lid=[(16,-95),(43,-82),(65,-63),(66,-101),(57,-116),(32,-116)]
            # Seat the gold key clear of the inside biceps through full elbow fold.
            key=[(u,v-(14 if classic else 52)) for u,v in key]
            if classic:
                # Set the gold fork onto the new seat, preserving its lower
                # tip and retaining the separate upper service cover.
                key=[(u,v-np.interp(v,[-171.,-148.,-128.,-109.,-92.],[0.,4.,10.,24.,27.]))
                     for u,v in key]
            reg.trim("F11","Gauntlet flash","Gold",fore,key,offset=2.58,area=16)
            # Seat the removable service accent a little below the
            # remaining upper lip instead of bridging the relief.
            lid=[(u,v-31.) for u,v in lid]
            reg.trim("F12","Dorsal service cover","Garnet" if classic else "Scarlet",fore,lid,
                     offset=2.62,area=15)
            if not classic:
                reg.trim("F13","Gauntlet inset","Steel",fore,
                         [(34,-132),(47,-120),(56,-117),(55,-132),(48,-141),(38,-141)],offset=4.56)
                reg.trim("F14","Wrist armor key","Pewter",fore,
                         [(-35,-lower+24),(-33,-lower+44),(-18,-lower+59),(5,-lower+61),
                          (34,-lower+49),(45,-lower+31),(21,-lower+20)],offset=2.55,area=14)
            else:
                reg.trim("F14","Wrist return inlay","Gold",fore,
                         [(-52,-lower+33),(-37,-lower+22),(-8,-lower+18),(14,-lower+17),
                          (38,-lower+23),(40,-lower+34),(16,-lower+26),(-8,-lower+27),
                          (-36,-lower+31),(-48,-lower+42)],offset=2.65,area=10)
        build_hands(reg,sign,hand_frame(f,sign) @ transform_matrix((0,0,-wrist)),measure,body)


def elbow_fold(u,v):
    """Outward rise of the neutral knitted folds above the arm landing."""
    front=u+100.
    breakline=.155*np.maximum(0.,np.abs(front-5.)-13.)
    pitch=v-breakline
    broad=np.zeros_like(pitch)
    for crest in (-65.,-47.,-27.,-7.,13.,33.,55.,75.):
        broad=np.maximum(broad,np.interp(pitch-crest,[-8.,-5.,-2.,0.,3.,9.],
                                               [0.,.48,3.1,3.85,1.65,0.]))
    amount=np.interp(abs(front),[0.,22.,58.,67.,86.,110.],[1.,1.,.89,.72,.38,0.])
    fade=np.interp(v,[-100.,-88.,-66.,-54.,44.,61.,80.,99.],[0.,.15,.7,1.,1.,.78,.24,0.])
    chatter=.18*np.maximum(0.,np.cos((v-.07*front)*2*np.pi/18.))**4
    return amount*fade*broad+chatter


def elbow_cap_fold(u,v,z,width):
    """Rounded, compressible backing for a raised contrast-knit ridge."""
    local=u+99.
    distance=v-(z-1.1+.075*np.abs(local-3.))
    return 2.10*np.maximum(0.,1.-np.abs(distance)/4.4)**1.35 * np.clip(1.-abs(local)/width,0.,1.)**.45


def elbow_front(reg, sign, matrix):
    """A folded textile sleeve carries four independent face scales."""
    # A finished knit gusset supplies the four front lamellae. The wearer
    # can flatten each ridge into the inside bend without trapping a hard edge.
    folds=[]
    for code, name, color, z, width in (
            ("E04","Upper woven chevron","Crimson",32.5,40),
            ("E05","Upper-middle woven chevron","Scarlet",16,38),
            ("E06","Lower-middle woven chevron","Crimson",-3,36),
            ("E07","Lower woven chevron","Crimson",-22.5,35)):
        local=np.asarray([(-1.,0.),(-.72,2.4),(-.33,5.1),(.04,6.8),
                          (.42,5.6),(.73,3.5),(1.,1.1),(.87,-2.6),
                          (.56,-4.1),(.16,-6.0),(-.26,-6.0),(-.64,-4.5),(-.88,-2.9)])
        u,v=local.T
        panel=Polygon(np.column_stack((u*width-99.,v+z)))
        folds.append((code,name,color,panel,z,width))
    sleeve = reg.fit.body() if hasattr(reg.fit,"body") else reg.fit.mesh()
    upper_outline=[(-182,42),(-152,43),(-125,46),(-98,44),(-62,43),(-25,45),
                   (-23,81),(-30,80),(-37,71),(-43,67),(-72,66),(-86,69),(-97,70),
                   (-109,69),(-122,65),(-142,65),(-161,96),(-181,86)]
    lower_outline=[(-183,-76),(-151,-78),(-120,-78),(-98,-79),(-87,-83),(-78,-82),(-71,-76),(-52,-68),(-24,-56),
                   (-23,-76),(-39,-92),(-70,-101),(-99,-106),(-123,-104),
                   (-147,-95),(-173,-86)]
    center_outline=[(-181,-47),(-154,-49),(-115,-51),(-89,-51),(-69,-49),(-44,-46),(-25,-49),
                    (-24,43),(-60,41),(-93,42),(-125,44),(-153,41),(-182,40)]
    rear_upper=[(-21,-32),(3,-35),(44,-35),(83,-34),(121,-32),(152,-29),
                (155,41),(150,78),(121,96),(86,103),(44,97),(11,91),(-20,85)]
    rear_lower=[(-21,-57),(4,-56),(45,-57),(83,-60),(121,-58),(154,-57),
                (151,-75),(136,-89),(107,-95),(74,-95),(40,-91),(4,-88),(-21,-77)]

    def padded(u,v):
        # A broad crescent of flexible spacer fabric supports the side boss.
        # The ridges end before the inside fold. No strap crosses the crease.
        outer=smoothstep((u+84.)/78.)*smoothstep((125.-u)/81.)
        pillar=np.interp(v,[-103.,-79.,-59.,-39.,-28.,-10.,21.,40.,60.,83.,102.],
                         [0.,3.,5.,9.,12.,13.,14.,10.,7.,4.,0.])
        pad=outer*pillar
        # Feather the pleated fabric into the two cuffs. Strong, ordered
        # highlights appear across the flutes on the shinier tricot face.
        span=smoothstep((u+188.)/53.)*smoothstep((68.-u)/63.)
        apex=np.sqrt((u+97.)**2+20.)
        edge=np.abs(v)-.29*apex
        body=np.interp(edge,[22.,34.,45.,57.,66.,91.,109.,126.],[0.,1.,3.3,7.,8.8,8.,4.,0.])
        ribs=np.zeros_like(v)
        for level in (48.,63.,78.,93.):
            ribs=np.maximum(ribs,np.interp(edge-level,[-6.,-3.,-1.5,0.,3.,7.],
                                              [0.,.42,2.55,2.95,1.6,0.]))
        return pad+span*(body+ribs)*(1.-outer*.83)*smoothstep((np.abs(v)-52.)/25.)

    def drape(u,v,t):
        angle=np.pi/2 + u/64.
        rays=np.c_[np.sin(angle),-np.cos(angle),np.zeros(len(u))]
        centers=np.c_[np.zeros(len(u)),np.zeros(len(u)),v]
        axes=rays @ matrix[:3,:3].T
        positions=centers @ matrix[:3,:3].T + matrix[:3,3]
        hits,index,_=sleeve.ray.intersects_location(positions+82.*axes,-axes,multiple_hits=True)
        hit_radius=np.sum((hits-positions[index])*axes[index],axis=1)
        inside=(hit_radius>23.) & (hit_radius<76.)
        base=np.full(len(u),-np.inf)
        np.maximum.at(base,index[inside],hit_radius[inside])
        fallback=np.interp(v,[-110,-65,-30,0,50,120],[46,48,49,51,54,57])
        base=np.where(np.isfinite(base),base,fallback)
        return centers + rays*(base + 1.25 + elbow_fold(u,v) + padded(u,v) + t)[:,None]

    def lining(code,name,color,outline,region,patch=drape):
        reg.group(region,sign=sign,matrix=matrix,mount="textile")
        mesh=reg.panel(code,name,color,patch,outline,wall=.82,radius=1.6,area=2.5,printable=False)
        mesh.metadata["stockGroup"]="stretch-elbow-sleeve-pair"
        return mesh

    lining("E08","Stretch elbow sleeve · upper front","Garnet",upper_outline,"Elbows")
    lining("E09","Stretch elbow sleeve · lower front","Crimson",lower_outline,"Forearms")
    # These colors denote knit zones on the same sleeve. Only the
    # chevrons and the two small bends carry contrasting light yarn.
    accents=[("E11", "Garnet", LineString([(-164,30),(-153,31),(-143,33)]).buffer(1.0,quad_segs=4)),
             ("E12", "Steel", LineString([(-164,9),(-153,11),(-145,13)]).buffer(1.0,quad_segs=4)),
             ("E13", "Garnet", LineString([(-161,-10),(-151,-8),(-143,-6)]).buffer(1.0,quad_segs=4)),
             ("E16", "Steel", LineString([(-164,-35),(-153,-32),(-139,-35),(-129,-40)]).buffer(1.0,quad_segs=4)),
             ("E17", "Steel", LineString([(-76,-42),(-65,-39),(-50,-34),(-38,-33)]).buffer(1.0,quad_segs=4))]
    center=Polygon(center_outline)
    for _,_,_,patch,_,_ in folds:
        center=center.difference(patch.buffer(.34,quad_segs=4))
    for _,_,stripe in accents:
        center=center.difference(stripe.buffer(.35,quad_segs=4))
    lining("E10","Stretch elbow sleeve · chevron bellow","Garnet",center,"Elbows")
    lining("E14","Stretch elbow sleeve · upper rear","Garnet",rear_upper,"Elbows")
    lining("E15","Stretch elbow sleeve · lower rear","Crimson",rear_lower,"Forearms")
    for code,color,stripe in accents:
        lining(code,"Stretch elbow sleeve · woven crease",color,stripe,"Elbows")
    for code,name,color,patch,z,width in folds:
        def woven(u,v,t):
            rise=elbow_cap_fold(u,v,z,width)
            return drape(u,v,t+rise)
        mesh=lining(code,name,color,patch,"Elbows",woven)
        mesh.metadata["foldDimensions"]=(z,width)


def bank_fairing(reg, sign, elbow):
    """Open-sided shell over the bank; the device stays on its separate textile cradle."""
    from banks import BANK_SIZE, DOCK_SIZE, FLOOR, support_frames

    bank,dock=support_frames(reg,sign)
    local=np.linalg.inv(elbow)
    bank,dock=local@bank,local@dock
    position, across, normal=bank[:3,3],bank[:3,0],bank[:3,2]
    roof=BANK_SIZE[2]+FLOOR+4.15

    def fairing(u,v,t):
        # The center and the USB end keep the service datum. The two shoulders
        # wrap back into the vambrace as the crown sweeps toward the elbow.
        column=np.abs(u)
        relief=np.interp(column,[0,8.8,12.5,17,22.8,28.5,32],
                         [roof+.34,roof+.34,roof-.28,roof-2.3,roof-5.0,roof-10.7,roof-15.2])
        end=np.interp(v,[-53,-48,-33,-21,27,40,51,61],[1.4,.6,.18,0,0,.17,.55,2.5])
        land=np.interp(v,[27,42,52,59],[0,.63,.65,0])*np.clip(1-column/17.,0,1)
        run=np.interp(v,[-45,-35,-19,19,37,48,53],[0,.13,1.,1.,.87,.3,0])
        spine=np.interp(column,[0,4.,7.4,10.8,14.9,17.8,21.5,26.5,31.],
                         [2.6,2.6,1.9,.55,.36,.20,.48,.82,.35])
        roll=np.interp(column,[0,18.8,22.4,26.8,30.4,32.8,35.],[0.,0.,.74,3.65,7.25,9.7,11.0])
        cheek=np.interp(v,[-49,-32,-22,19,35,45,54,59],[0.,0.,.63,1.,1.09,.92,.41,0.])
        wall_land=np.interp(column,[0,18.8,22.4,26.8,30.4,33.,35.],[0.,0.,.28,.78,.94,.94,.84])
        bumper=1.45*np.maximum(0.,1-abs(v+42.)/10.)*np.maximum(0.,1-abs(column-17.5)/8.)
        outer=np.clip(t/2.25,0.,1.)*(run*spine+bumper+wall_land*cheek)
        return (position+u[:,None]*across+np.column_stack((np.zeros(len(v)),np.zeros(len(v)),v))
                +(relief-end+land+t+outer-roll*cheek)[:,None]*normal)

    reg.group("Forearms",sign=sign,matrix=elbow,mount="cuff")
    vents=[LineString([(s*(u-.7),v-4),(s*(u+.7),v+4)]).buffer(1.45,quad_segs=5)
           for s in (-1,1) for u,v in ((19.4,-15),(20.1,0),(20.1,15))]
    reg.panel("F05","Vented power cowling","Garnet",fairing,
              [(-17,-49),(-12,-48),(-10,-41),(-6,-37),(6,-37),(10,-41),
               (12,-48),(17,-49),(22,-40),(25,-31),(32,-19),(35,-6),(35,15),(33,28),(29,40),
               (22,48),(11,56),(2,59),(-8,56),(-21,49),(-28,43),(-33,32),(-35,19),
               (-35,-12),(-31,-24),(-26,-30),(-21,-41)],
              holes=vents,radius=1.55,wall=2.25,area=6.8)

    def dock_guard(u,v,t):
        height=FLOOR+DOCK_SIZE[2]+3.68
        ramp=np.interp(v,[-3,3,9,17,28],[0,0,.25,1.5,3.6])
        bevel=np.interp(abs(u),[0,12,17,24],[0,0,.55,1.87])
        keel=1.38*np.maximum(0,1-abs(u-.12*(v-9))/8.5)
        keel*=np.interp(v,[-4,2,7,17,26,29],[0,.5,1,1,.35,0])
        rail=np.interp(abs(u),[0.,11.,15.,18.,22.,25.],[0.,0.,.40,1.12,1.26,.22])
        rail*=np.interp(v,[2.,6.,10.,15.,23.],[0.,.32,1.,.70,0.])
        local=np.c_[u,-v,height-ramp-bevel+t+(keel+rail)*np.clip(t/2.05,0.,1.)]
        return local @ dock[:3,:3].T + dock[:3,3]

    # Left and right scallops open onto the two Belt sockets. Keep the
    # printed face behind the dock rim and the cover on the sleeve.
    reg.panel("F06","Scalloped dock cheek","Crimson",dock_guard,
              [(-21,-1),(-17,-2),(-12,2.7),(-9,3.2),(-4,-1.9),
               (4,-1.7),(9,3.4),(13,3.0),(18,-.7),(21,0),(24,6),(22,10),
               (17,15),(12,20),(4,26),(1,28),(-8,26),(-18,18),(-23,11),(-24,5)],
              radius=1.4,wall=2.05,area=4.2)

def dorsal_fit(patch, outline, body, matrix, allowance, maximum, upward=3, coverage=.24):
    """Use the clothed fitting form to bound padding depth within tape-based stations."""
    if body is None:
        return maximum
    chart=Polygon(outline)
    lo_u,lo_v,hi_u,hi_v=chart.bounds
    u,v=np.meshgrid(np.linspace(lo_u,hi_u,13),np.linspace(lo_v,hi_v,13))
    valid=contains_xy(chart,u,v)
    points=patch(u[valid],v[valid],np.zeros(valid.sum()))
    origins=points.copy()
    origins[:,1]=85
    rotor=matrix[:3,:3]
    hits,ray,_=body.ray.intersects_location(origins @ rotor.T+matrix[:3,3],
                                     np.tile(-rotor[:,1],(len(origins),1)),multiple_hits=False)
    levels=(hits-matrix[:3,3]) @ rotor[:,1]
    sample=(levels>-45)&(levels<58)
    if np.count_nonzero(sample)<len(origins)*coverage:
        return maximum
    permitted=float(np.min(points[ray[sample],1]-levels[sample]-allowance))
    return np.clip(permitted,-upward,maximum)


def glove_surface(patch, body, matrix):
    """Drape a thin dorsal textile skin over the sampled hand surface."""
    dorsal=matrix[:3,1]

    def drape(u,v,t):
        nominal=patch(u,v,np.zeros_like(v))
        world=nominal @ matrix[:3,:3].T + matrix[:3,3]
        hits,rays,_=body.ray.intersects_location(world + 29.*dorsal,
                            np.broadcast_to(-dorsal,world.shape).copy(),multiple_hits=False)
        step=np.zeros(len(u))
        step[rays]=np.clip((hits-world[rays]) @ dorsal+.7,0,8)
        covered=patch(u,v,t)
        covered[:,1]+=step
        return covered

    return drape


def dorsal_seat(patch, outline, body, matrix, *, maximum, clearance=4.35, face=1.):
    """Keep the tape chart while seating the shell toward the observed dorsal surface."""
    domain=Polygon(outline)
    x0,y0,x1,y1=domain.bounds
    uu,vv=np.meshgrid(np.linspace(x0,x1,31),np.linspace(y0,y1,34))
    valid=contains_xy(domain,uu,vv)
    uu,vv=uu[valid],vv[valid]
    points=patch(uu,vv,np.zeros_like(uu))
    world=points@matrix[:3,:3].T+matrix[:3,3]
    dorsal=matrix[:3,1]*face
    hits,rays,_=body.ray.intersects_location(world+45.*dorsal,
                           np.broadcast_to(-dorsal,world.shape).copy(),multiple_hits=False)
    height=(hits-matrix[:3,3])@dorsal
    keep=(height>-46)&(height<58)
    if np.count_nonzero(keep)<np.count_nonzero(valid)*.23:
        return patch
    ids=rays[keep]
    height=height[keep]
    x_mid,y_mid=(x0+x1)/2,(y0+y1)/2
    half_x,half_y=(x1-x0)/2,(y1-y0)/2

    def basis(u,v):
        x,y=(u-x_mid)/half_x,(v-y_mid)/half_y
        return np.c_[np.ones(len(u)),x,x*x,y,y*y,x*y]

    observation=basis(uu[ids],vv[ids])
    free=points[ids,1]*face-height
    desired=np.clip(free-clearance,0.,maximum)
    regular=np.diag([.13,1.4,1.5,1.45,1.5,1.8])
    fit=np.linalg.lstsq(np.vstack((observation,regular)),np.r_[desired,np.zeros(6)],rcond=None)[0]
    drive=np.clip(observation@fit,0.,maximum)
    over=float(np.max(drive-np.maximum(free-max(2.4,clearance-1.3),0.),initial=0.))

    def seated(u,v,t):
        xyz=patch(u,v,t)
        xyz[:,1]-=face*np.clip(basis(u,v)@fit-over,0.,maximum)
        return xyz

    return seated


def cuff_lining(surface, outline, body, matrix):
    """Shape the glove rib hem around its local wrist sections."""
    bounds=Polygon(outline)
    x0,y0,x1,y1=bounds.bounds
    grid_u,grid_v=np.meshgrid(np.linspace(x0,x1,57),np.linspace(y0,y1,21))
    keep=contains_xy(bounds,grid_u,grid_v)
    u,v=grid_u[keep],grid_v[keep]
    xyz=surface(u,v,0.)
    points=xyz@matrix[:3,:3].T+matrix[:3,3]
    outward=(surface(u,v,1.)-xyz)@matrix[:3,:3].T
    hits,rays,_=body.ray.intersects_location(points+34.*outward,-outward,multiple_hits=False)
    asked=np.sum((hits-points[rays])*outward[rays],axis=1)+1.9
    valid=(asked>-10.)&(asked<17.)
    rays,asked=rays[valid],asked[valid]

    def basis(u,v):
        x=u/80.
        y=(v-3.)/13.
        return np.column_stack((np.ones_like(x),x,x*x,x*x*x,y,x*y,x*x*y,y*y))

    # A smooth field across the cuff avoids copying individual garment facets.
    # Include a margin for examples that protrude through the least-squares fit.
    observed=basis(u[rays],v[rays])
    damping=np.diag([.55,3.,3.4,5.3,2.5,4.7,6.1,4.2])
    profile=np.linalg.lstsq(np.vstack((observed,damping)),
                           np.r_[asked,np.zeros(8)],rcond=None)[0]
    extra=float(np.max(asked-observed@profile,initial=0.))

    def place(u,v,t):
        raise_by=np.clip(basis(u,v)@profile+extra,-4.,12.)
        # Offset, flattened ribs on one flexible cuff. Their chevron
        # disappears toward the open sides and lies low over the hand crease.
        slope=.073*np.abs(u)-1.25
        envelope=np.clip((75.-np.abs(u))/29.,0.,1.)
        rib=0.95*np.exp(-((v-1.5+slope)/1.9)**2)
        rib+=.74*np.exp(-((v-7.9+slope)/2.15)**2)
        rib+=.62*np.exp(-((v-14.4+slope)/2.25)**2)
        taper=.35*smoothstep((v+3.)/11.)*envelope
        return surface(u,v,t+raise_by+envelope*rib+taper)

    return place


def inward_crown(surface, outline, body, matrix, half_width, length, limit):
    """Seat a dorsal crown without drawing the edges around the finger."""
    chart=Polygon(outline)
    x0,y0,x1,y1=chart.bounds
    grid_u,grid_v=np.meshgrid(np.linspace(x0,x1,27),np.linspace(y0,y1,24))
    keep=contains_xy(chart,grid_u,grid_v)
    u,v=grid_u[keep],grid_v[keep]

    def central(u,v):
        cross=np.maximum(0.,1.-(u/(half_width*.90))**2)**1.7
        axial=.65+.35*np.maximum(0.,1.-(v/(length*.62))**2)
        return cross*axial

    xyz=surface(u,v,np.zeros_like(v))
    points=xyz@matrix[:3,:3].T+matrix[:3,3]
    dorsal=matrix[:3,1]
    hits,rays,_=body.ray.intersects_location(points+40.*dorsal,
                           np.broadcast_to(-dorsal,points.shape).copy(),multiple_hits=False)
    sample=central(u[rays],v[rays])
    valid=sample>.075
    if np.count_nonzero(valid)<len(u)*.25:
        return surface
    free=(points[rays[valid]]-hits[valid])@dorsal
    amount=float(np.clip(np.min((free-3.9)/sample[valid]),0.,limit))

    def seat(u,v,t):
        coords=surface(u,v,t)
        coords[:,1]-=amount*central(u,v)
        return coords

    return seat


def radial_shell(chart,weight=0.76,span=2.4):
    """Tilt the outer wall towards the curved panel's surface normal.

    The inside of the saddle stays on the glove fit. A finite-width tangent
    prevents local texture or a tiny surface change from tipping the lip.
    """
    def patch(u,v,t):
        inside=chart(u,v,np.zeros_like(t))
        outer=chart(u,v,np.ones_like(t))
        left=chart(u-span,v,np.zeros_like(t))
        right=chart(u+span,v,np.zeros_like(t))
        top=chart(u,v+span,np.zeros_like(t))
        foot=chart(u,v-span,np.zeros_like(t))
        normal=np.cross(top-foot,right-left)
        normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-9)
        base=outer-inside
        normal[np.sum(normal*base,axis=1)<0]*=-1
        vector=(1-weight)*base+weight*normal
        vector/=np.maximum(np.linalg.norm(vector,axis=1,keepdims=True),1e-9)
        return inside+t[:,None]*vector
    return patch


def digit_layout(sign):
    # Each station is a fraction of measured palm width or length. The axis
    # starts at the proximal pad and keeps the measured digit length intact.
    return (
        ("thumb",.53,.94,.64,18),
        ("index",.27,.402,1.055,17),
        ("middle",.015,-.018,1.035,18),
        ("ring",-.26,-.412,.89,17),
        ("little",-.54 if sign>0 else -.435,-.79 if sign>0 else -.63,.82 if sign>0 else .83,15),
    )


def scale_ports(surface,outline):
    """Two drafted openings admit soft ribbon across one plate."""
    shape=rounded(outline,.74)
    region=shape.buffer(-1.16,quad_segs=4)
    center=(shape.bounds[1]+shape.bounds[3])*.5
    offsets=(0.,.25,-.25,.5,-.5,.75,-.75,1.,-1.,1.4,-1.4)
    # Cap dimensions are in the real local tangential plane, not
    # cylindrical chart units. Try a quarter-turn for short tip saddles.
    for angle in (0,90):
        theta=math.radians(angle)
        R=np.array([[math.cos(theta),-math.sin(theta)],[math.sin(theta),math.cos(theta)]])
        for dx in (0.,-.4,.4):
            for dv in offsets:
                p=np.array([dx,center+dv])
                before=np.array([p,p+[.10,0.],p+[0.,.10]])
                q=surface(*before.T,np.zeros(3))
                tangent=(q[1:]-q[0]).T/.10
                frame=np.linalg.cholesky(tangent.T@tangent).T
                local=np.linalg.solve(frame,R)
                mapping=(*local[0],*local[1],*p)
                holes=[]
                for d in (-1.68,1.68):
                    rim=LineString([(-1.78,d),(1.78,d)]).buffer(.81,quad_segs=6)
                    holes.append(affine_transform(rim,mapping))
                if all(region.contains(hole) for hole in holes):
                    return holes,angle
    return [],None


def build_hands(reg, sign, matrix, measure, body=None):
    width = measure("palm_width")
    palm = min(measure("palm_length"), measure("hand_length")-measure("middle_length"))
    dorsal_surface=formed(Sweep([(-palm-7,width*.66,31,-5,0),(-64,width*.69,32,2,0),
                                 (-32,width*.63,34,4,0),(-8,width*.58,32,4,0)],48,start=180,exponent=.82),
                          [-palm,-palm*.55,-8],[(2,56,2),(-6,57,6),(-8,51,0)])
    dorsal=[(-45,-28),(-24,-13),(-9,-9),(21,-11),(38,-26),(45,-47),(43,-palm+28),
            (34,-palm+21),(18,-palm+8),(-7,-palm+14.5),(-23,-palm+21),(-31,-palm+29),
            (-34,-64),(-43,-46)]
    drop=dorsal_fit(dorsal_surface,dorsal,body,matrix,5.1,6)
    if body is None:
        # Keep the idealized display forearm from touching the dorsal panel at its wrist edge.
        drop-=.45

    def hand_base(u,v,t):
        return dorsal_surface(u,v,t)-[0,drop,0]

    hand_body=body if body is not None else reg.fit.mesh()
    dorsal_rim=dorsal_seat(hand_base,dorsal,hand_body,matrix,maximum=6.5,clearance=6.8)
    dorsal_center=dorsal_seat(dorsal_rim,dorsal,hand_body,matrix,maximum=10.2,clearance=6.35)

    def hand(u,v,t):
        rim=dorsal_rim(u,v,t)
        center=dorsal_center(u,v,t)
        # Preserve the wrist lip and the first flexing finger plates.
        track=smoothstep((-v-20.)/23.)*smoothstep((v+palm-12.)/21.)
        track*=smoothstep((39.-np.abs(u))/19.)
        return rim+track[:,None]*(center-rim)

    def metacarpal(u,v,t):
        # Shallow stamped tendon valleys on the back only; touch-side
        # fingertips and the plate's glove seat keep their original space.
        going=np.maximum(0.,1.-((v+.61*palm)/(.30*palm))**2)
        ridge=-18.+.11*(v+53.)
        outer=np.maximum(0.,1.-((u-ridge)/4.8)**2)**2
        heel=np.maximum(0.,1.-((u+28.)/9.)**2)*np.maximum(0.,1.-((v+.36*palm)/9.)**2)
        # The four shoulders are formed into the dorsal shell. The inner
        # surface and the free knuckle hinge stay at their fitted heights.
        knobs=np.zeros_like(u)
        for across,station,span in ((-24.,32.,5.8),(-10.,23.,6.5),(8.,20.,6.6),(28.,25.,5.7)):
            ray=u-across-.095*(v+palm-station)
            lobe=np.maximum(0.,1.-(ray/span)**2-((v+palm-station)/10.5)**2)
            knobs+=1.26*lobe*lobe
        return hand(u,v,t*(1.-.13*going*outer-.055*heel)+knobs*smoothstep(t/2.1))

    reg.group("Hands",sign=sign,matrix=matrix,mount="hand")
    shell_outline=list(dorsal)
    shell_outline[9]=(-7,-palm+12.5)
    shell_outline[10]=(-23,-palm+18.5)
    reg.panel("D01","Sculpted metacarpal shell","Crimson",metacarpal,shell_outline,radius=1.35,wall=2.1,area=11)
    cover=Polygon([(-19,-21),(10,-22),(30,-36),(42,-57),(39,-palm+39),(30,-palm+37),
                   (26,-palm+38),(22,-palm+33),(10,-palm+32),(3,-palm+29),
                   (-8,-palm+36),(-14,-palm+46),(-23,-54),(-21,-36)])
    def raised_plate(u,v,t):
        return hand(u,v,t+2.96)
    cover_shell=radial_shell(raised_plate,weight=.90,span=2.9)
    for mark in MARKS:
        classic=mark=="43"
        reg.group("Hands",mark,sign,matrix=matrix,mount="hand")
        rim=([(-19,-20),(10,-21),(24,-29),(31,-39),(35,-54),(42,-60),(37,-palm+39),
              (26,-palm+36),(16,-palm+38),(1,-palm+30),(-16,-palm+43),(-24,-54),(-21,-35)]
             if classic else
             [(-16,-22),(8,-23),(18,-27),(33,-43),(41,-55),(39,-palm+42),
              (30,-palm+41),(28,-palm+38),(18,-palm+33),(8,-palm+36),(1,-palm+30),
              (-8,-palm+40),(-22,-palm+50),(-23,-51),(-19,-32)])
        variant=cover.intersection(Polygon(rim)).buffer(-.32,join_style=1).simplify(.16,preserve_topology=True)
        reg.trim("D02","Dorsal metacarpal shield","Scarlet" if classic else "Garnet",cover_shell,
                 variant,offset=0.,wall=1.9,area=7.5)
    reg.group("Hands",sign=sign,matrix=matrix,mount="hand")
    # Four shallow hexagonal guards bridge dorsal metacarpal shell and
    # proximal finger scales. Keep them on hand link and behind flex pivots;
    # fine V stamp makes each small part read as intentional armor.
    for i,u in enumerate((-19,-8,14,32)):
        v = -palm+20+(16,0,0,6)[i]
        outline=np.asarray([(-6.7,2.6),(-4.6,7.2),(-1.9,8.5),(4.1,7.5),(6.6,3.0),
                            (5.7,-4.1),(2.0,-8.3),(-3.8,-7.3),(-6.7,-3.0)],dtype=float)
        outline[:,0]*=.76
        if i==0:
            outline[:,0]*=.88
        if i==3:
            outline[:,0]*=.82
        def stamped_guard(uu,vv,tt,cx=u,cy=v):
            x,y=uu-cx,vv-cy
            ridge=.50*np.abs(x)-1.6
            bank=np.clip(1.-np.abs(y-ridge)/1.65,0.,1.)
            run=np.clip((3.5-np.abs(x))/.85,0.,1.)
            # Recess only the top of each wedge. Keep its existing carrier
            # face and length clear of the finger flex line.
            face=np.clip((tt-3.55)/1.72,0.,1.)
            return hand(uu,vv,tt-.29*face*bank*run)
        def seat_key(uu,vv,tt):
            return stamped_guard(uu,vv,tt+3.55)
        cap_shell=radial_shell(seat_key,weight=.9,span=2.1)
        reg.panel("D3"+str(i+1),"Low-profile knuckle wedge","Garnet",cap_shell,
                  outline+[u,v],wall=1.68,radius=.55,area=1.5,mount="overlay")
    # Wings share the soft glove with the independent plug-in D10 lamp sled.
    for direction,code in ((1,"D21"),(-1,"D23")):
        def palm_base(u,v,t):
            x=width*.32+(u-30)*min(1.10,width/90)
            x-=10.2*smoothstep((u-39.)/24.)
            # Flare the thumb-side hem over the cuff seam, leaving the palm
            # cradle, lacing slots and the heel of the hand unchanged.
            welt=smoothstep((u-46.)/14.)*smoothstep((-v/palm-.30)/.22) if direction==1 else 0.
            x+=6.2*welt
            y=-44+np.interp(u,[22,32,47,58,65],[-5,-2,5,18,31])
            y+=np.interp(v,[-palm,-palm*.60,-25],[1.5,-3,0])-5.5*welt
            return np.column_stack((direction*(x+t*.63),y-t,v))
        wing=[(31,-palm*.84),(29,-palm*.65),(29,-palm*.48),(16,-palm*.35),(20,-palm*.22),
              (35,-palm*.23),(47,-palm*.30),(56,-palm*.43),(63,-palm*.53),
              (57,-palm*.68),(48,-palm*.81),(39,-palm*.88)]
        bevel=[(36,-palm*.76),(34,-palm*.64),(44,-palm*.52),(39,-palm*.32),
               (48,-palm*.38),(56,-palm*.54),(48,-palm*.73)]
        if direction<0:
            # The curled ring and little scales pass the distal return.
            wing[:2]=[(36,-palm*.595),(30,-palm*.54)]
            wing[-3:]=[(57,-palm*.60),(48,-palm*.60),(40,-palm*.60)]
            bevel[:2]=[(40,-palm*.55),(35,-palm*.50)]
            bevel[-1]=(48,-palm*.55)
        else:
            wing[:2]=[(32,-palm*.77),(29,-palm*.61)]
            wing[-2:]=[(48,-palm*.77),(39,-palm*.77)]
            bevel[0]=(36,-palm*.695)
        palm_contact=dorsal_seat(palm_base,wing,hand_body,matrix,maximum=13.5,clearance=5.6,face=-1.)
        def palmar(u,v,t):
            base=palm_base(u,v,t)
            seat=palm_contact(u,v,t)
            # Feather the adjusted face near the wrist and the flex line.
            blend=smoothstep((-v-.20*palm)/(.15*palm))*smoothstep((v+.89*palm)/(.20*palm))
            return base+blend[:,None]*(seat-base)

        def palm_facet(u,v,t):
            run=np.clip(1.-np.abs(v+palm*.51)/(.29*palm),0.,1.)
            line=np.clip(1.-np.abs(u-(40.+.11*(v+palm*.55)))/4.1,0.,1.)
            return palmar(u,v,t*(1.-.10*line*run))
        reg.panel(code,"Thumb-side palm wing" if direction==1 else "Inner palm wing","Crimson",palm_facet,
                  wing,radius=2,area=8)
        reg.trim("D22" if direction==1 else "D24","Palm knuckle bevel","Garnet",palmar,
                 bevel,area=9,offset=2.65)

    def palm_heel(u,v,t):
        curl=5.5*np.clip(1.-(u/27.)**2,0.,1.)
        return np.column_stack((u,-31+curl-t+(u/20)**2*2,v))

    heel_outline=[(-23,-palm*.91),(-14,-palm*.87),(-2,-palm*.89),(14,-palm*.86),
                  (24,-palm*.91),(17,-palm*.98),(3,-palm*.99),(-11,-palm*.98)]
    heel_seat=dorsal_seat(palm_heel,heel_outline,hand_body,matrix,maximum=7.5,clearance=4.2,face=-1.)
    reg.panel("D25","Lower palm shield","Garnet",heel_seat,heel_outline,radius=1.2,wall=1.8,area=8)
    wrist_width=measure("wrist_width")/2
    wrist_depth=measure("wrist_depth")/2
    cuff=Sweep([(-10,wrist_width+3.4,wrist_depth+4.1,0,0),
                (-4,wrist_width+3.0,wrist_depth+3.4,0,0),
                (19,wrist_width+3.9,wrist_depth+4.1,0,0)],42,start=180)
    cuff_outline=[(-78,1),(-63,5),(-52,4),(-41,10),(-19,16),(3,18.5),(24,16),
                  (41,11),(62,5),(78,2),(82,-5),(66,-7),(43,-7),(26,-5),
                  (7,-8),(-11,-8),(-27,-5),(-46,-7),(-66,-7),(-79,-5)]
    cuff_body=body if body is not None else reg.fit.mesh()
    binding=cuff_lining(cuff,cuff_outline,cuff_body,matrix)

    def glove_panel(code,name,patch,outline,**options):
        mesh=reg.panel(code,name,"Garnet",patch,outline,mount="textile",printable=False,**options)
        chart=mesh.metadata["uv"]
        start=chart.min(axis=0)
        span=np.ptp(chart,axis=0)
        fabric=(chart-start)/np.maximum(span,1.e-4)
        mesh.metadata.update(stockGroup="wearable-glove-pair",webCode=code,
                             webWidth=float(span[0]),webUV=np.vstack((fabric,fabric)))
        return mesh

    glove_panel("D26","Folded dorsal glove cuff",binding,cuff_outline,
                radius=1.75,area=5.5,wall=1.20)
    cuff_under=Sweep([(-32,wrist_width+12.,wrist_depth+10.,0.,0.),
                      (-16,wrist_width+5.5,wrist_depth+6.4,0.,0.),
                      (4,wrist_width+4.,wrist_depth+4.2,0.,0.)],42)
    # Extend the prefinished glove cuff over the palm crease. Keep the
    # thumb-side wire port open and leave the palm lamp on its own mount.
    palm_cuff=[(-43,-7),(-33,0),(-13,4),(12,3),(34,-2),(46,-5),
               (39,-12),(18,-22),(-5,-27),(-34,-25),(-44,-19)]
    pu,pv=np.meshgrid(np.arange(-50.,48.,3),np.arange(-27.,6.,2))
    keep=contains_xy(Polygon(palm_cuff),pu,pv)
    pu,pv=pu[keep],pv[keep]
    local=cuff_under(pu,pv,0.)
    normal=(cuff_under(pu,pv,1.)-local) @ matrix[:3,:3].T
    xyz=local @ matrix[:3,:3].T + matrix[:3,3]
    hits,rays,_=cuff_body.ray.intersects_location(xyz+28.*normal,-normal,multiple_hits=False)
    needed=np.sum((hits-xyz[rays])*normal[rays],axis=1)+1.3
    spread=float(np.clip(np.max(needed,initial=0.),0.,11.))
    def palm_binding(u,v,t):
        rib=.55*np.maximum(0,np.cos((v+.028*u)*2*np.pi/8.))**4
        return cuff_under(u,v,t+spread+rib)
    glove_panel("D29","Stretch glove · palm cuff facing",palm_binding,palm_cuff,
                radius=1.65,area=11,wall=1.0)

    # The open wrist end leaves the lead and both outboard strap openings
    # reachable. A continuous spacer follows the palm, beneath the sled.
    from hardware import palm_mount
    pocket=palm_mount(reg.fit,sign,SIDES[sign])
    local=np.linalg.inv(matrix)@pocket
    cheek=[(-18.7,7.),(-13.8,7.),(-12.1,-4.),(-7.,-7.4),(7.,-7.4),
           (12.1,-4.),(13.8,7.),(18.7,7.),(18.7,-8.4),(15.4,-12.),
           (-15.4,-12.),(-18.7,-8.4)]
    chart=Polygon(cheek)
    gu,gv=np.meshgrid(np.linspace(-18.7,18.7,31),np.linspace(-12.,7.,19))
    use=contains_xy(chart,gu,gv)
    u,v=gu[use],gv[use]
    plate=np.column_stack((u,v,np.zeros_like(u)))@pocket[:3,:3].T+pocket[:3,3]
    normal=pocket[:3,2]
    hits,rays,_=cuff_body.ray.intersects_location(plate+4.*normal,
                     np.broadcast_to(-normal,plate.shape).copy(),multiple_hits=False)
    if len(hits)<.80*len(plate):
        raise ValueError("Paper-fit the glove pad and recheck the palm body")

    def pad_basis(u,v):
        x,y=u/20.,v/12.
        return np.column_stack((np.ones_like(x),x,y,x*x,x*y,y*y))

    z=(hits-plate[rays])@normal
    design=pad_basis(u[rays],v[rays])
    curve=np.linalg.lstsq(design,z,rcond=None)[0]
    slack=1.35+float(np.max(z-design@curve,initial=0.))

    def padding(u,v,t):
        body_side=np.minimum(-1.6,pad_basis(u,v)@curve+slack)
        depth=body_side+(-.62-body_side)*t
        xyz=np.column_stack((u,v,depth))
        return xyz@local[:3,:3].T+local[:3,3]

    glove_panel("D30","Open palm pocket spacer",padding,cheek,radius=1.45,area=3.8,wall=1.)
    hem=[(-37,-22),(-25,-13),(-17,-13),(-13,-16),(-26,-21),(-33,-31),
         (-34,-44),(-30,-56),(-33,-62),(-41,-56),(-42,-42)]
    web=[(-32,-palm+28),(-27,-palm+24),(-19,-palm+21),(-5,-palm+21),
         (10,-palm+27),(22,-palm+31),(32,-palm+36),(37,-palm+32),
         (32,-palm+25),(23,-palm+20),(17,-palm+16),(10,-palm+14),
         (5,-palm+10),(6,-palm+5),(1,-palm+4),(-7,-palm+4),
         (-14,-palm+3),(-21,-palm-1),(-26,-palm+1),(-32,-palm+6),(-36,-palm+13)]

    def backing(cloth):
        soft=lambda u,v,t: hand(u,v,t-1.35)
        fitted=dorsal_seat(soft,cloth,cuff_body,matrix,maximum=18.,clearance=1.65)
        return glove_surface(fitted,cuff_body,matrix)

    glove_panel("D27","Stretch glove · tapered dorsal hem",backing(hem),hem,
                wall=.92,area=3.7,radius=1.3)
    glove_panel("D28","Stretch glove · scalloped knuckle web",backing(web),web,
                wall=.85,area=3.2,radius=1.2)

    # Tape defines length. The width, flex fractions and splay need a paper glove.
    depth_limit={"thumb":(18,17),"index":(7,3,4),"middle":(5,8,5),"ring":(7,7,5),"little":(19,17,16)}
    for code,(digit,x0,x1,start,digit_width) in enumerate(digit_layout(sign),1):
        length=measure(digit+"_length")
        splits=[0,.55,1] if digit=="thumb" else [0,.43,.74,1]
        for j,(a,b) in enumerate(zip(splits,splits[1:])):
            half_width=digit_width*(1-j*.065)*1.035/2
            if digit=="little" and sign<0 and j==0:
                half_width-=2.1
            # Reduce large black gaps between dorsal scale tips while keeping
            # visible flex reveals and the measured finger endpoint.
            reveal=4.5 if j==0 and digit in ("index","middle") else (5.5 if j==0 else 4.0)
            size=max(9,length*(b-a)-reveal)
            center=(a+b)/2
            x=width*(x0+center*(x1-x0))
            if digit=="thumb" and sign<0:
                x+=.035*width
            if digit=="little" and sign>0 and j<2:
                x-=.045*width
            z=-palm*start-length*center
            offset_tip=False
            if digit=="little" and j==2:
                # Preserve the measured digit, with the rigid tip behind the tape endpoint.
                z+=.070*length
                size=max(8,size-.075*length)
                if body is not None:
                    # If the modeled fingertip ends inside the tape-defined card,
                    # check for tissue at the same station and just proximal.
                    # Set the scale back on the existing terminal segment.
                    check=np.array([[x+dx,60.,z+dz] for dz in (0.,4.5,8.5)
                                    for dx in (-3.,0.,3.)])
                    test=check@matrix[:3,:3].T+matrix[:3,3]
                    _,seen,_=cuff_body.ray.intersects_location(test,
                           np.broadcast_to(-matrix[:3,1],test.shape).copy(),multiple_hits=False)
                    count=np.bincount(seen//3,minlength=3)
                    if count[0]<2 and count[2]==3:
                        offset_tip=True
                        z+=1.7
                        size-=1.25
            slope=-(x1-x0)*width/length
            distal = b == 1.
            toe = min({"thumb":5.5,"index":5.3,"middle":5.5,"ring":2.4,"little":5.0}[digit],
                      max(0., length*(b-center) - size*.5 - 1.4)) if distal else 0.
            if offset_tip:
                toe-=1.0
            outline=[(-.88*half_width,size*.36),(-.45*half_width,size*.5),(.44*half_width,size*.5),
                     (.89*half_width,size*.36),(half_width,size*.05),(.90*half_width,-size*.28),
                      (.60*half_width,-size*.44-.52*toe),(.23*half_width,-size*.5-toe),
                      (-.26*half_width,-size*.5-toe),(-.65*half_width,-size*.42-.52*toe),
                      (-.92*half_width,-size*.24),(-half_width,size*.04)]
            if j==0 and digit in ("thumb","little"):
                # Preserve the relief beside the rigid metacarpal return.
                outline=[(u,v*(1.-min(.42,4.6/size)) if v>0 else v) for u,v in outline]
            if digit=="ring" and j==0:
                # Set the open knuckle edge back from the metacarpal plate.
                outline=[(u,v*(1.-min(.54,7.8/size)) if v>0 else v) for u,v in outline]
            if digit=="little" and j==1:
                outline=[(u,v*.56 if v<0 else v) for u,v in outline]
            if digit=="little" and distal:
                outline=[(u,v*.49 if v>0 else v) for u,v in outline]
            raised=phalanx(digit,half_width,x,z,slope,center,sign)

            def saddle(u,v,t):
                dive=1.6*np.clip((-v-size*.34)/max(toe+size*.16,1.),0.,1.) if distal else 0.
                return raised(u,v,t)-np.column_stack((np.zeros(len(v)),np.broadcast_to(dive,v.shape),np.zeros(len(v))))

            # This drawable cloth surface is part of the glove. Each piece rides
            # one link and stays open around the palm-facing touch surface.
            segment=f"D{code+3}{j+1}"
            cloth_id=f"D9{j+1}" if digit=="little" else f"{segment}T"
            reach_half=max(size*.5+.8, length*(b-a)*.5-1.4)
            tail=max(reach_half,.5*size+toe+1.65) if distal else reach_half

            def cuff_chart(span,front,tail):
                return [(-.88*span,front*.68),(-.49*span,front),(.53*span,front),
                        (.92*span,front*.64),(span,0),(.88*span,-tail*.66),
                        (.47*span,-tail),(-.44*span,-tail),(-.88*span,-tail*.66),(-span,0)]

            fit_cover=half_width * (1. if digit=="little" and j==1 else 1.08)
            fit_chart=cuff_chart(fit_cover,reach_half,tail)
            front=reach_half
            if digit=="middle" and j==2:
                # Leave the folded strap face short of the light guard at
                # full curl. Retain the card length and hard tip saddle.
                tail-=1.6
            if digit=="little" and j==0:
                tail*=.83
            if digit=="little" and j==1:
                front*=.79
                tail=3.35
            if digit=="little" and distal:
                front=.9
            if digit=="ring" and j==0:
                front*=.53
            if j==0 and digit in ("index","middle"):
                front+=.9
            across={"thumb":1.07,"index":1.09,"middle":1.10,"ring":1.10,"little":1.02}[digit]
            if distal:
                across=min(across,.99 if digit=="middle" else 1.055)
            pad=cuff_chart(across*half_width,front,tail)
            if distal:
                # The backing tapers into the glove before the padded touch
                # face. Leave the ribbon seat and the two rigid edges exposed.
                tip=min(tail,.5*size+toe+.45)
                pad=[(u*(1.-.19*smoothstep((-v-tail*.48)/(tail*.52))),
                      v if v>=0 else v*tip/tail) for u,v in pad]
            limit=depth_limit[digit][j]
            depth_base=dorsal_fit(saddle,outline,cuff_body,matrix,4.45,limit,upward=16,coverage=.08)
            depth_pad=dorsal_fit(saddle,fit_chart,cuff_body,matrix,3.25,limit,upward=16,coverage=.08)
            setback=min(depth_base,depth_pad)

            def scale_base(u,v,t):
                return saddle(u,v,t)-[0,setback-(1.2 if offset_tip else 0.),0]

            clearance=6.6 if digit=="little" and j==1 else 4.35
            scale=dorsal_seat(scale_base,fit_chart,cuff_body,matrix,maximum=10.,clearance=clearance)
            if j==0 and digit in ("thumb","index","middle","ring"):
                scale=inward_crown(scale,outline,cuff_body,matrix,half_width,size,
                                   limit=6. if digit!="thumb" else 3.4)

            normal_shell=radial_shell(scale)
            def fingertip(u,v,t):
                # Machined shoulders on the outside of the saddle. The
                # open-sided glove fit is the t=0 surface, as before.
                edge=np.clip((np.abs(u)/half_width-.39)/.56,0.,1.)
                axial=np.clip(1.-np.abs(v/(.5*size+toe+.1)),0.,1.)
                return normal_shell(u,v,t*(1.-.105*edge*axial))
            windows,angle=scale_ports(fingertip,outline)
            shell=reg.panel(segment, f"{digit.title()} dorsal tip saddle" if distal else f"{digit.title()} scale {j+1}",
                            "Garnet" if j==1 else "Crimson",
                            fingertip,outline,holes=windows,wall=2.04,area=1.7,radius=.74,mount="digit")
            if angle is not None:
                shell.metadata["ribbonAxisDegrees"]=angle
                shell.metadata["ribbonPass"]=[np.asarray(slot.exterior.coords)[:-1].round(5).tolist()
                                              for slot in windows]
            def sleeve_skin(u,v,t):
                skin=t
                if distal:
                    roll=smoothstep((-v-tail*.43)/(tail*.57))
                    skin=t*(1.-.32*roll)
                return scale(u,v,skin-(1.75 if offset_tip else 2.4)) + np.c_[u*.055,np.zeros(len(u)),np.zeros(len(u))]

            def turned_backing(u,v,t):
                # Turn the outer soft extensions over the dorsal sides.
                # The part stays open where the wearer pinches or grips.
                bound=.96*half_width
                original=np.clip(u,-bound,bound)
                xyz=sleeve_skin(original,v,t)
                free=u-original
                xyz[:,0]+=free
                xyz[:,1]-=1.45*np.abs(free)
                return xyz

            textile=glove_surface(turned_backing,cuff_body,matrix)
            sample=glove_panel(cloth_id,f"Stretch glove · {digit} section {j+1}",textile,
                               pad,wall=1.05,area=2.9,radius=.75)
            sample.metadata["digitLink"]=segment


def phalanx(digit,width,x,z,splay,along,sign):
    """An open protective saddle leaves the palm side and flex creases uncovered."""
    arches={"thumb":76,"index":82,"middle":79,"ring":74,"little":72}
    theta=np.deg2rad(arches[digit])
    back={"thumb":-3.5,"index":3.5,"middle":1.5,"ring":-1.5,"little":-11 if sign>0 else -4}

    def plate(u,v,t):
        a=u/width*theta
        depth=-v-z
        ridge=np.interp(depth,[65,97,126,157,208],[34,35,33,25,19])+back[digit]
        if digit=="ring":
            ridge-=5*along
        ridge+=np.interp(depth,[90,121,144],[9,11,2.0])
        floor=ridge-(15.5-3*along)
        return np.column_stack((x+splay*v+np.sin(a)*(width+.86*t)/np.sin(theta),
                                floor+(ridge-floor+t)*np.cos(a),v+z))

    return plate
