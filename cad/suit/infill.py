"""Open collar and overlapping returns. Keep the back halves independent."""
import numpy as np
from shapely import LineString

from fitting import SIDES, transform_matrix
from geometry import MARKS, Sweep
from liners import handle


def build_shields(reg):
    f=reg.fit
    w=f.waist
    # The underside of the jaw sweeps through the middle. Each clavicle
    # is carried on a single shoulder strap and ends beside that path.
    def collar(u,v,t):
        rho=np.interp(u,[70,120,154,185],[183,184,193,209])+t
        rho+=np.interp(v,[310,365,415],[0,1,-2])
        y=f.head_y-np.sqrt(rho**2-u**2)
        return np.column_stack((u,y,v))

    # A pair of segmented vanes on the upper blades. They peel away with
    # the rear leaves and are never joined to one another near the spine.
    def mantle(u,v,t):
        y=np.interp(u,[10,110,168,217,240],[184,186,184,177,173])
        y-=np.maximum(0,v-391)*np.interp(u,[10,100,195],[.26,.32,.49])
        return np.column_stack((u,y+t,v))

    # Arc around the outboard textile channels, with an open back for service.
    def fairing(u,v,t):
        dx=np.interp(v,[-55,-10,48],[-4,2,-6])
        x=np.interp(u,[-148,-126,-107,-79,-42,-10,20,56,86,119],
                     [189,215,235,248,264,276,278,268,274,283])
        return np.column_stack((x+dx+t,u,v))

    reg.group("Chest",matrix=transform_matrix((0,0,w)),mount="carrier")
    def airbridge(u,v,t):
        return np.column_stack((u,-176.5+.00135*u*u-.10*(v-304)-t,v))
    reg.panel("C34","Front collar intake","Garnet",airbridge,
              [(-76,319),(-54,328),(-18,321),(18,321),(54,328),(76,319),
               (65,304),(34,293),(-34,293),(-65,304)],area=14,
              holes=[LineString([(i-1,304),(i+1,313)]).buffer(1.6,quad_segs=5)
                     for i in range(-24,25,8)])
    reg.trim("C35","Intake sill","Pewter",airbridge,
             [(-56,307),(-36,301),(36,301),(56,307),(48,301),
              (31,296),(-31,296),(-48,301)],offset=2.65,area=12)

    for sign in SIDES:
        mat=transform_matrix((0,0,w),side=sign)
        reg.group("Chest",sign=sign,matrix=mat,mount="carrier")
        reg.panel("C31","Open collar return","Garnet",collar,
                  [(74,315),(106,315),(138,323),(167,338),(177,378),(174,408),
                   (153,411),(134,387),(117,363),(96,354)],area=16)
        reg.trim("C32","Clavicle shield","Crimson",collar,
                 [(92,323),(124,329),(158,343),(171,382),(164,399),
                  (142,383),(119,352),(99,347)],offset=2.8,area=12)
        for mark in MARKS:
            reg.group("Chest",mark,sign,matrix=mat,mount="carrier")
            reg.trim("C33","Collar dart","Pewter" if mark=="43" else "Gold",collar,
                     [(106,331),(136,339),(158,361),(164,388),(146,369),
                      (130,346),(114,344)],offset=5.05,area=11)

        reg.group("Thighs",sign=sign,matrix=mat,mount="thigh")
        def fascia(u,v,t):
            y=np.interp(v,[-425,-365,-319,-276],[-140,-146,-147,-165])
            y+=max(0.,f.joint-f.waist+210)*2.3
            return np.column_stack((u,y+.00275*(u-108)**2-t,v))
        reg.panel("T17","Inner hip return","Garnet",fascia,
                  [(63,-326),(87,-330),(107,-307),(116,-324),(139,-335),
                   (116,-352),(95,-358),(72,-355),(47,-350)],area=19)
        for mark in MARKS:
            reg.group("Thighs",mark,sign,matrix=mat,mount="thigh")
            reg.trim("T18","Hip return edge","Champagne" if mark=="43" else "Crimson",fascia,
                     [(60,-347),(72,-336),(86,-339),(105,-323),
                      (116,-344),(104,-349),(89,-351),(68,-348)],area=15,offset=2.7)
        reg.group("Back",sign=sign,matrix=mat,mount="wing",move="wing")
        reg.panel("B40","Nape vane","Garnet",mantle,
                  [(15,373),(60,365),(113,379),(141,376),(138,409),
                   (114,421),(77,412),(40,395),(15,393)],area=16)
        reg.panel("B41","Scapular return","Crimson",mantle,
                  [(143,375),(176,369),(195,325),(223,305),(236,363),
                   (213,400),(173,423),(143,410)],area=16)
        reg.trim("B42","Nape rib","Crimson",mantle,
                 [(21,386),(63,375),(123,387),(130,402),(108,413),(74,400),(51,390)],offset=2.9,area=12)
        for mark in MARKS:
            reg.group("Back",mark,sign,matrix=mat,mount="wing",move="wing")
            reg.trim("B43","Scapular return stripe","Gold" if mark=="43" else "Pewter",mantle,
                     [(150,396),(180,379),(199,355),(207,331),(222,328),
                      (217,365),(198,388),(171,406)],offset=2.8,area=12)

        reg.group("Entry",sign=sign,matrix=mat,mount="carrier")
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
        reg.group("Entry",sign=sign,matrix=mat,mount="carry")
        # G49 is shown parked. The soft 25 mm cradle comes through G47,
        # completely below the two leads. Never lift by the trim itself.
        handle(reg,"G49","Ribbed carry shoe","carry",(280,55,-8),90,"Crimson")
