"""Open collar and overlapping returns. Keep the back halves independent."""
import numpy as np
from shapely import LineString

from fitting import SIDES, transform_matrix
from geometry import MARKS, Sweep
from liners import handle


def build_shields(reg):
    f=reg.fit
    w=f.waist
    # Each shoulder receives its own open, swept cowl on the shirt.
    # Coordinates here already refer to the notch, after chest tailoring.
    # They end lateral to the neck and forward of the rear-door hinge.
    from scipy.interpolate import RectBivariateSpline
    surface=RectBivariateSpline(
        [-150,-127,-107,-88,-70,-50,-33,-15,2,25,45],
        [29,56,80,104,126,151,174],[
            [34,39,46,47,58,65,68],
            [31,36,43,51,61,64,67],
            [30,36,43,51,61,70,81],
            [37,44,51,57,65,73,85],
            [58,56,61,65,73,77,83],
            [84,81,79,78,80,80,84],
            [102,101,95,92,88,86,91],
            [119,116,109,104,100,97,100],
            [127,123,117,113,109,108,110],
            [129,128,124,122,117,116,117],
            [128,127,125,123,120,120,119]
        ])
    def cowl(u,v,t):
        z=surface.ev(v,u)
        dx=surface.ev(v,u,dy=1)
        dy=surface.ev(v,u,dx=1)
        thickness=t/np.sqrt(1.+dx*dx+dy*dy)
        return np.column_stack((u-dx*thickness,v-dy*thickness,z+thickness))
    for sign in SIDES:
        reg.group("Chest",sign=sign,matrix=transform_matrix((0,0,f.notch),side=sign),mount="shirt-pad")
        reg.panel("C44","Swept clavicle guard","Crimson",cowl,
                  [(42,-131),(61,-138),(81,-141),(99,-133),(106,-126),(118,-123),(123,-108),(140,-88),(143,-61),(156,-33),(157,-13),(148,6),(135,25),(116,41),(102,35),(94,12),(89,-29),(79,-48),(61,-68),(53,-87),(39,-106),(34,-119)],
                  area=8,wall=2.48,radius=2.75)

    # The underside of the jaw sweeps through the middle. Each clavicle
    # is carried on a single shoulder strap and ends beside that path.
    def collar(u,v,t):
        # Radial depth keeps the jaw turning path open above the breastplate.
        x=np.abs(u)
        sweep=np.interp(x,[53,78,99,128,152,173,192,208] ,
                        [-185,-183,-179,-170,-154,-135,-113,-89])
        up=np.interp(v,[268,303,333,372,410,437],[1,-3,0,5,9,15])
        seam=np.maximum(0,1-abs(v-303-.36*(x-95))/13)*2.3
        cut=np.clip((v-285)/150.,0.,1.)*np.interp(x,[56,89,141,174,199],[0,9,29,42,33])
        h=v-cut
        y=sweep+up-seam-t*1.12-6*np.clip((v-301)/52,0,1)
        return np.column_stack((u,y,h))

    # Arc around the outboard textile channels, with an open back for service.
    def fairing(u,v,t):
        dx=np.interp(v,[-55,-10,48],[-4,2,-6])
        x=np.interp(u,[-148,-126,-107,-79,-42,-10,20,56,86,119],
                     [189,215,235,248,264,276,278,268,274,283])
        return np.column_stack((x+dx+t,u,v))

    reg.group("Chest",matrix=transform_matrix((0,0,w)),mount="carrier")
    def airbridge(u,v,t):
        return np.column_stack((u,-184.5+.00035*u*u+.115*(v-317)-t,v))
    reg.panel("C34","Front collar intake","Garnet",airbridge,
              [(-75,308),(-69,330),(-39,336),(-24,332),(24,332),(39,336),
               (69,330),(75,308),(46,288),(0,283),(-46,288)],area=8,
              holes=[LineString([(i-2,303),(i+2,321)]).buffer(1.6,quad_segs=5)
                     for i in range(-28,29,8)])
    reg.trim("C35","Intake sill","Pewter",airbridge,
             [(-64,311),(-37,298),(37,298),(64,311),(47,294),
              (14,289),(-14,289),(-47,294)],offset=2.85,area=8)

    # A perforated stand-up return on the front breast only. Sides and
    # nape are fully open. The top edge stops short of the chin sweep.
    def gorget(u,v,t):
        x=np.abs(u)
        y=np.interp(v,[303,328,341,354,368,391],[-180,-175,-173,-172,-168,-165])
        y+=np.interp(x,[0,19,37,54,66,77],[0,.3,3,9,18,31])
        z=v+.0029*x*x
        return np.column_stack((u,y-1.15*t,z))
    reg.panel("C36","Open neck return","Garnet",gorget,
              [(-73,332),(-66,344),(-53,353),(-34,363),(-18,364),
               (18,364),(34,363),(53,353),(66,344),(73,332),(56,312),
               (34,305),(-34,305),(-56,312)],area=9,wall=2.32,
              holes=[LineString([(-25,h),(25,h)]).buffer(1.8,quad_segs=4)
                     for h in (338,348,358)])
    for j in range(3):
        k=333+j*10
        reg.trim("C"+str(37+j),"Gorget rib "+str(j+1),"Steel" if j!=2 else "Pewter",gorget,
                 [(-46+j*5,k+9),(-36+j*4,k+4),(-25,k+2),(25,k+2),(36-j*4,k+4),(46-j*5,k+9),
                  (43-j*5,k),(30,k-2),(-30,k-2),(-43+j*5,k)],radius=.8,offset=2.87,area=6,wall=2.12)

    for sign in SIDES:
        mat=transform_matrix((0,0,w),side=sign)
        reg.group("Chest",sign=sign,matrix=mat,mount="carrier")
        reg.panel("C31","Open collar return","Garnet",collar,
                  [(46,283),(86,286),(141,318),(180,345),(198,374),(201,421),
                   (178,431),(148,430),(109,393),(74,364),(70,342),(78,308)],area=13,wall=2.45)
        reg.trim("C32","Clavicle shield","Crimson",collar,
                 [(57,287),(90,293),(135,322),(169,348),(191,379),(193,414),
                  (153,419),(131,398),(89,354),(78,334),(85,309)],offset=5.2,area=10,wall=2.45)
        # Bridge the open area behind the clavicle dart, supported on the
        # same shoulder web. The inside curve leaves a free path for the
        # jaw and ends before the neck. No link to the rear shells.
        def saddle(u,v,t):
            # Roll down behind the raised gold strap. Only the outboard
            # half arcs over the shoulder. Keep the rear tip clear of S40.
            crest=np.interp(u,[136,151,161,176,190,204],[332,341,349,353,351,347])
            rise=np.interp(v,[-107,-88,-74,-62,-45,-30,-20,-8],[0,7,13,20,36,51,57,65])
            fold=2.2*np.maximum(0,1-abs(u-.34*v-184)/9)
            return np.column_stack((u-.38*t,v-.66*t,crest+rise+fold+t))
        reg.panel("C42","Clavicle underlap","Crimson",saddle,
                  [(150,-84),(165,-81),(174,-70),(181,-46),(184,-32),(182,-22),
                   (174,-15),(171,-21),(170,-41),(164,-56),(154,-67)],wall=2.55,area=8)
        reg.trim("C43","Clavicle spine","Garnet",saddle,
                 [(153,-80),(160,-76),(174,-51),(180,-36),(178,-24),
                  (175,-23),(173,-45),(163,-64),(156,-70)],wall=1.95,offset=3.45,area=7)
        for mark in MARKS:
            reg.group("Chest",mark,sign,matrix=mat,mount="carrier")
            reg.trim("C33","Collar dart","Pewter" if mark=="43" else "Gold",collar,
                     ([(81,300),(108,311),(146,338),(183,378),(184,405),(168,405),
                  (161,381),(122,347),(103,330),(92,323)] if mark=="43" else
                  [(91,300),(112,312),(139,338),(157,363),(183,387),(185,406),
                   (169,402),(148,382),(112,342),(98,327)]),offset=8.75,area=9,wall=2.43)

        from thigh import hip_surface
        # Carry the inner return above the swept hem of the moving thigh.
        contour=hip_surface(f,sign)
        def fascia(u,v,t):
            return contour(u,v+48,t)
        thigh=transform_matrix((0,0,f.joint),side=sign)
        reg.group("Thighs",sign=sign,matrix=thigh,mount="thigh")
        reg.panel("T17","Inner hip return","Garnet",fascia,
                  [(-80,-148),(-76,-132),(-66,-112),(-53,-90),(-38,-71),(-28,-73),
                   (-25,-92),(-27,-119),(-34,-139),(-54,-150),(-65,-161),(-78,-158)],offset=5.2,area=14,radius=3.0)
        for mark in MARKS:
            reg.group("Thighs",mark,sign,matrix=thigh,mount="thigh")
            reg.trim("T18","Hip return edge","Champagne" if mark=="43" else "Crimson",fascia,
                     [(-68,-145),(-59,-127),(-46,-112),(-37,-89),(-33,-82),
                      (-29,-112),(-37,-131),(-50,-142),(-63,-151),(-72,-154)],area=9,offset=8.2,radius=2.2)
        reg.group("Entry",sign=sign,matrix=mat,mount="side-sling")
        # Stow both tails over a scalloped return on the side sling. The
        # lower rim leaves the guide mouths and finger pull clear. Neither
        # corner reaches across a red web or the chest's extraction path.
        def landing(u,v,t):
            rise=np.interp(v,[-13,2,21,34,43,54],[-5,1,5,9,14,10])
            sweep=np.interp(u,[106,114,131,148,172,191,205],
                            [166,164,161,151,134,125,121])
            return np.column_stack((u,-sweep-rise-1.28*t,v))
        reg.panel("G57","Twin pull escutcheon","Crimson",landing,
                  [(107,-10),(109,28),(121,40),(145,51),(157,51),
                   (168,45),(182,29),(189,27),(192,22),(191,16),(185,1),(173,-4),
                   (153,0),(134,-4),(123,-15)],
                   area=6,wall=2.65,radius=2.0)
        reg.trim("G58","Pull escutcheon lip","Garnet",landing,
                 [(109,21),(114,31),(123,38),(145,49),(157,49),(166,44),
                  (181,27),(189,24),(189,20),(185,19),
                  (178,23),(160,37),(146,38),(122,30)],wall=2.2,offset=3.3,area=5)
        # Upper cheek of the side sling. It sits outside the swept rib edge
        # and inside G46. A folded rear leg locates on the same textile as
        # G40. Leave the inside accessible to remove the entire assembly.
        def cheek(u,v,t):
            x=np.interp(u,[-122,-107,-89,-65,-49,-22,5,32,74],
                        [217,223,230,235,237,235,234,235,237])
            taper=np.interp(v,[8,25,44,83,110,131,172],[.5,1.,1.5,0,-1,-2,-3])
            ridge=3.7*np.exp(-((v-.43*u-68)/13)**2)
            return np.column_stack((x+taper+ridge+t*1.1,u,v))
        reg.panel("G62","Floating rib return","Crimson",cheek,
                  [(-108,22),(-91,42),(-69,54),(-40,85),(-35,124),
                   (-12,154),(9,149),(23,123),(26,77),(49,42),(44,23),
                   (13,16),(-8,6),(-46,12),(-67,2),(-82,1)],wall=2.55,area=12,radius=3)
        reg.trim("G63","Axillary wave","Garnet",cheek,
                 [(-76,40),(-65,47),(-33,70),(-24,115),
                  (-12,140),(-4,125),(-9,95),(-3,63),(-34,46),
                  (-52,39),(-64,35)],offset=3.28,wall=1.94,area=8)
        reg.trim("G64","Axillary vane","Gold",cheek,
                 [(5,131),(13,121),(20,67),(42,42),(22,48),
                  (6,65),(-2,86)],offset=3.4,wall=1.91,area=8)
        reg.panel("G46","Forward cord deflector","Crimson",fairing,
                  [(-128,-23),(-117,-42),(-48,-50),(6,-40),(7,12),
                   (-38,22),(-81,38),(-114,15)],area=18)
        reg.panel("G47","Rear cord deflector","Garnet",fairing,
                  [(12,-39),(34,-59),(76,-59),(90,-43),(103,-28),(88,1),
                   (60,20),(12,13)],area=15,wall=2.6,
                  holes=[LineString([(43,-48),(67,-48)]).buffer(2.75,quad_segs=6)])
        reg.trim("G48","Cord deflector rail","Gold",fairing,
                 [(-116,-18),(-93,-19),(-36,-37),(-12,-30),
                  (-41,-23),(-88,-5),(-114,11)],offset=2.7,area=12,wall=2.0)
        # Lower cable return. Fold between, never across, the two
        # moving control tails. The hem stays above the lift-off belt.
        from scipy.interpolate import CubicSpline
        profile=CubicSpline([85,104,127,144,158,173,187,198,210,225],
                            [166,170,172,171,168,163,149,135,118,92],bc_type="natural")
        def tunnel(u,v,t):
            c=profile(u)
            slope=-profile(u,1)
            normal=1./np.hypot(1.,slope)
            line=-33+.14*(u-126)
            roll=2.1*np.maximum(0.,1.-np.abs(v-line)/9.)**1.6
            toe=1.55*np.maximum(0.,1.-abs(v+40)/11.)
            skin=t+roll-toe
            return np.column_stack([u+slope*normal*skin,-c-normal*skin,v])
        reg.panel("G67","Control tunnel return","Crimson",tunnel,
            [(97,-24),(102,-15),(109,-10),(117,-6),(123,-16),(129,-23),
             (137,-27),(145,-26),(151,-9),(158,-4),(164,-10),
             (174,-11),(179,-13),(185,-9),(191,-5),(197,4),
             (208,9),(215,-6),(216,-25),(211,-41),(187,-45),
             (165,-39),(145,-40),(125,-44),(109,-40),(98,-31)],wall=2.66,area=3.5,radius=2.4)
        for mark in MARKS:
            classic=mark=="43"
            reg.group("Entry",mark,sign,matrix=mat,mount="side-sling")
            raised=([(123,-30),(128,-29),
                     (141,-31),(149,-23),(154,-11),(164,-15),
                     (180,-18),(192,-11),(201,-4),(208,-4),
                     (207,-18),(194,-31),(181,-34),(157,-32),
                     (139,-37),(126,-40)] if classic else
                    [(122,-34),(125,-29),(137,-32),
                     (148,-29),(153,-14),(161,-12),(167,-18),
                     (180,-19),(192,-14),(205,-12),(208,-18),
                     (189,-35),(178,-39),(157,-33),(127,-41)])
            reg.trim("G68","Waist return blade","Pewter" if classic else "Gold",tunnel,
                     raised,offset=3.65,wall=1.93,radius=1.6,area=2.6)
        reg.group("Entry",sign=sign,matrix=mat,mount="carry")
        # G49 is shown parked. The soft 25 mm cradle comes through G47,
        # completely below the two leads. Never lift by the trim itself.
        from tailor import sling
        handle(reg,"G49","Ribbed carry shoe","carry",sling((280,55,-8)),90,"Crimson")
