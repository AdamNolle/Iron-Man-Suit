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
    from hardware import layered,rotate
    reg.group("Chest",matrix=transform_matrix((0,reg.reactor_y,mid)) @ rotate(90,[1,0,0]),mount="bridge")
    layered(reg,"C01","Integrated chest socket","Garnet","bridge")
    for sign in SIDES:
        matrix = transform_matrix(zaxis,side=sign)
        reg.group("Chest", sign=sign, matrix=matrix, mount="carrier")
        reg.panel("C02","Shoulder yoke","Pewter",front,
                  [(13,108),(70,118),(99,154),(147,169),(202,145),(232,107),(213,82),(140,97),(111,78),(44,86)],offset=-7)
        reg.trim("C03","Floating clavicle rail","Gold",front,
                 [(87,115),(108,151),(148,161),(179,146),(167,119),(132,127),(114,107)],offset=-3.5)
        reg.panel("C04","Side carrier","Carbon",front,
                  [(164,-79),(205,-90),(273,-74),(282,-47),(282,42),(235,56),(182,22)],offset=-6.3)
        def yoke(u,v,t):
            # Join the chest edge to the two shoulder straps, leaving the throat open.
            theta = v*(np.pi/224)
            cs, sn = np.cos(theta), np.sin(theta)
            # Use a quarter ellipse at every width. The constant-X rule avoids
            # folding the inside edge when the strap climbs over the shoulder.
            x = 22 + 1.19*u - np.clip((u-85)/71,0,1)*sn*4
            # Give the cap's crown key a little room beside the top lip.
            outer=np.clip((u-149.)/7.,0.,1.)
            lip=np.clip((v-86.)/16.,0.,1.)
            x-=1.45*outer*outer*(3.-2.*outer)*lip*lip*(3.-2.*lip)
            z = np.interp(u,[0,55,83,110,166],[106,120,148,165,122])
            y = np.interp(u,[0,55,83,110,166],[-158,-146,-129,-119,-89])
            ey = np.interp(u,[0,26,61,85,132,166],[-86,-86,-67,-33,-22,-52])
            ez = np.interp(u,[0,26,61,106,132,166],[180,208,242,254,255,236])
            return np.column_stack((x, ey-(ey-y+t)*cs, z+(ez-z+t)*sn))
        reg.panel("C05","Shoulder strap cover","Crimson",yoke,
                  [(5,3),(51,7),(73,2),(104,8),(151,14),(157,104),
                   (143,109),(138,104),(136,91),(131,68),(126,48),(120,33),
                   (110,19),(84,18),(60,24),(25,19)],offset=2,area=15)
        reg.trim("C06","Trapezius inlay","Gold",yoke,
                 [(124,25),(147,21),(151,43),(152,83),(145,102),(141,97),(137,75),(133,55)],offset=4.65,area=13)
        reg.trim("C07","Collar rim","Steel",yoke,
                 [(14,8),(48,11),(64,12),(78,6),(78,10),(63,17),(29,16)],offset=4.65,area=11)
        # Follow the strap around the shoulder without bridging to a moving door.
        # The inside edge sweeps aft beyond the jaw on a lowered head turn.
        reg.group("Chest",sign=sign,matrix=transform_matrix((0,0,fit.waist),side=sign),mount="shirt-pad")
        def mantle(u,v,t):
            # Fixed to separate shirt pads, never the deltoid or the pickup frame.
            arc=np.interp(v,[-19,1,23,44,68,93,121],[422,429,434,433,428,419,402])
            peak=np.interp(u,[88,115,140,166,184,200],[-7,-3,2,2,0,-4])
            spine=np.maximum(0,1-abs(u+.28*v-185)/14)*2.4
            return np.column_stack((u,v,arc+peak+spine+t))
        reg.panel("S40","Shoulder saddle","Crimson",mantle,
                  [(180,-18),(194,-16),(198,26),(200,70),(188,107),(152,118),
                   (122,105),(119,80),(129,60),(146,42),(162,19)],area=12,wall=2.3)
        reg.trim("S41","Saddle escutcheon","Garnet",mantle,
                 [(187,0),(192,35),(184,80),(151,97),(128,85),
                  (147,73),(164,63),(179,25)],offset=3.1,area=9,wall=1.9)
        # A narrow return sits behind the shoulder on the shirt only.
        # Offset the leading edge from the underarm and stagger it under
        # the rear leaf. Air and release travel stay open around the ends.
        def pleat(u,v,t):
            x=np.interp(u,[48,66,81,103,119,132,148,164],
                          [180,179,175,168,157,148,134,111])
            x+=np.interp(v,[159,206,241,278,338,379,407,437],[7,5,4,2,0,-1,0,1])
            angle=np.interp(u,[52,74,93,123,138,155],[.13,.35,.59,.63,.73,.94])
            s=v+.56*(u-113)
            roll=sum(2.9*np.clip(1.-abs(s-level)/12,0,1)**1.6 for level in [223,251,279,307,335,363])
            skin=t+roll
            return np.column_stack((x+skin*np.cos(angle),u+skin*np.sin(angle),v))
        reg.panel("S46","Stepped armhole return","Garnet",pleat,
              [(65,210),(72,188),(115,185),(138,196),(153,230),(157,270),
               (149,325),(141,355),(135,385),(124,404),(111,401),(98,392),
               (96,365),(97,323),(89,289),(73,260),(63,240)],
              wall=2.42,area=10,radius=3.5)
        reg.group("Shoulders",sign=sign,matrix=transform_matrix((0,0,fit.waist),side=sign),mount="float")
        # A sliding fan closes the shoulder socket without tying the arms
        # to the chest. The rear end returns behind the leading cap.
        def root_fan(u,v,t):
            ang=(v-356.)/110.
            h=np.interp(u,[197,209,220,234,254,270],[73,86,93,99,104,105])
            h+=np.maximum(0,1-abs(u-.13*(v-335)-226)/14)*3.1
            # Ease the upper inboard return where the fan passes the yoke.
            rise=np.clip((v-395.)/30.,0.,1.)
            width=np.clip((238.-u)/17.,0.,1.)
            relief=rise*rise*(3.-2.*rise)*width*width*(3.-2.*width)
            h-=2.15*relief
            return np.column_stack((u+.76*relief,-(h+t)*np.cos(ang),356+(h+t)*np.sin(ang)))
        reg.panel("S42","Deltoid underlap","Garnet",root_fan,
                  [(209,330),(211,314),(226,282),(235,267),(245,275),
                   (248,289),(249,343),(245,372),(241,411),(227,439),
                   (214,431),(211,397)],wall=2.32,area=9)
        reg.trim("S43","Deltoid vane","Crimson",root_fan,
                 [(214,331),(229,293),(243,286),(244,319),(232,353),(229,393),
                  (220,418),(216,384)],offset=3.3,wall=1.95,area=8)
        def aft_fan(u,v,t):
            ang=(v-352.)/119
            r=np.interp(u,[168,177,193,213,235,259,280],[116,117,116,113,109,106,105])
            r-=2.5*np.maximum(0,1-abs(u+.11*(v-327)-222)/10)
            return np.column_stack((u,14+(r+t)*np.cos(ang),352+(r+t)*np.sin(ang)))
        reg.panel("S44","Rear deltoid underlap","Garnet",aft_fan,
                  [(191,355),(202,308),(223,266),(234,253),(249,272),
                   (255,318),(253,352),(262,380),(247,405),(239,440),
                   (223,444),(212,421),(198,405)],wall=2.35,area=12)
        reg.trim("S45","Rear socket rail","Crimson",aft_fan,
                 [(199,354),(212,328),(222,306),(213,362),(219,399),
                  (228,427),(207,406)],offset=3.3,wall=1.95,area=8)
        reg.group("Chest", sign=sign, matrix=transform_matrix((0,0,fit.waist),side=sign),mount="carrier")
        def collar_welt(u,v,t):
            rr=np.interp(u,[99,125,145,172,195,209,223,234,240],
                         [-179,-166,-155,-145,-131,-120,-109,-101,-95])
            return np.column_stack((u,rr+(v-270)*.09-t*1.45,v))
        reg.panel("C40","Anterior axillary shield","Crimson",collar_welt,
                  [(151,303),(161,311),(178,321),(188,331),(202,342),
                   (208,341),(211,326),(216,296),(224,275),(223,255),
                   (215,243),(205,255),(191,273),(164,289)],wall=2.6,area=12)
        reg.trim("C41","Pectoral rim return","Garnet",collar_welt,
                 [(158,302),(179,313),(198,330),(204,319),(212,288),
                  (218,265),(214,255),(199,276),(181,286)],offset=3.4,wall=2.2,area=9)
        reg.group("Chest", sign=sign, matrix=matrix, mount="carrier")
        # Surface stations are radial allowances from the tape chest depth.
        # A cubic loft keeps the highlight continuous at the pectoral crown.
        # The central landing clears C01 and the four soft ties in its flange.
        from scipy.interpolate import RectBivariateSpline
        stations=[0,22,42,63,89,117,144,171,196,226]
        loft=RectBivariateSpline(
            [-146,-110,-82,-64,-42,-14,18,46,61,79,105,127,158],
            stations,[
             [ 0,-1,-5,-11,-25,-41,-54,-65,-80,-100],
             [22,21,16, 10,  0,-16,-37,-54,-72, -89],
             [42,41,38, 32, 19,  2,-21,-42,-65, -81],
             [48,48,47, 43, 28,  9,-11,-30,-54, -76],
             [50,49,48, 45, 37, 23,  3,-22,-46, -70],
             [51,50,49, 46, 40, 31, 12,-13,-38, -64],
             [51,50,49, 47, 43, 34, 16, -9,-33, -62],
             [50,49,48, 44, 38, 29, 14, -9,-35, -65],
             [48,48,47, 42, 34, 25, 11,-11,-36, -67],
             [41,40,38, 33, 25, 17,  4,-17,-41, -72],
             [30,28,26, 21, 14,  5,-10,-29,-53, -80],
             [18,18,15, 11,  5, -4,-21,-44,-66, -92],
             [14,12, 9,  1,-11,-24,-43,-63,-85,-106]
            ])
        def shield(u,v,t):
            x,y,_=front(u,v,t*1.10).T
            zone=np.clip((225-u)/65,0,1)
            skin=-deep-loft.ev(v,u)-np.cos(u/190)*t*1.17
            # Keep the whole plate outside the original open side band.
            gain=.5*(y-skin+np.hypot(y-skin,4.))
            return np.column_stack((x,y-gain*zone*zone*(3-2*zone),v))
        for mark in MARKS:
            reg.group("Chest", mark, sign, matrix=matrix, mount="carrier")
            classic = mark == "43"
            if classic:
                pectoral=[(1,65),(52,71),(103,118),(152,121),(210,92),(246,43),
                           (200,20),(147,-39),(108,-29),(70,-25),(36,-15),
                           (33,20),(24,39),(1,46)]
                rib = [(148,-43),(202,16),(249,40),(277,4),(277,-83),(188,-137),(151,-105)]
                collar = [(1,69),(52,75),(101,121),(126,124),(101,145),(59,112),(1,105)]
                inset = [(151,-52),(201,2),(248,24),(263,6),(224,-1),(171,-59),
                         (176,-104),(189,-121),(184,-128),(158,-105)]
            else:
                pectoral=[(1,69),(61,79),(116,123),(145,117),(189,98),(233,65),
                           (255,22),(210,4),(162,-29),(122,-55),(70,-43),
                           (34,-26),(45,26),(34,47),(1,48)]
                rib=[(126,-59),(160,-34),(214,0),(259,17),(283,-5),(280,-83),(186,-129),(152,-108)]
                collar=[(1,72),(60,82),(117,127),(127,145),(96,144),(71,122),(51,112),(1,109)]
                inset=[(137,-67),(184,-32),(236,-10),(269,-7),(258,-31),(218,-48),
                       (177,-89),(184,-114),(165,-104)]
            reg.panel("C10","Pectoral shield","Crimson",shield,pectoral,radius=2.1,area=16,wall=2.25)
            reg.panel("C11","Rib return","Crimson",shield,rib,radius=2.1,area=16,wall=2.25)
            reg.panel("C12","Neckline","Garnet" if classic else "Crimson",shield,collar,radius=2,area=15,wall=2.25)
            reg.trim("C13","Rib sweep","Gold",shield,inset,offset=3.3,wall=1.9)
            if classic:
                reg.trim("C14","Rib inlay","Pewter",shield,
                         [(178,-61),(222,-10),(258,-3),(265,-19),(231,-29),(199,-66),
                          (208,-99),(192,-112)],offset=3.25,wall=1.9)
                reg.trim("C15","Pectoral facet","Crimson",shield,
                         [(38,37),(71,79),(106,110),(151,110),(186,89),(207,65),
                          (183,25),(165,9),(146,-27),(111,-22),(86,-18),(50,-9)],offset=3.3,wall=2)
                reg.trim("C16","Collar bevel","Steel",shield,
                         [(5,91),(49,96),(73,110),(57,105),(4,100)],offset=3.2,wall=1.9)
            else:
                reg.trim("C14","Lateral blade","Pewter",shield,[(219,14),(247,24),(225,65),(188,93),(173,84),(201,52)],
                         offset=3.3,area=12,wall=1.9)
                reg.trim("C15","Shoulder trace","Crimson",shield,
                         [(71,50),(119,114),(151,102),(167,77),(131,36),(113,13),(91,-18),(76,-36),
                          (56,-25),(60,19)],offset=3.3,area=15,wall=1.9)
                reg.trim("C16","Reactor surround","Garnet",shield,
                         [(4,51),(36,49),(49,26),(38,-26),(55,-32),(58,32),(39,58),(4,61)],offset=3.3,wall=1.9)
                for j,(u,v) in enumerate(((147,64),(248,-54))):
                    reg.trim(f"C17{j+1}","Micro light bezel","Pewter",shield,circle(u,v,8),
                             offset=(6.4 if not j else 3.2),wall=1.86,radius=0)
                    reg.trim(f"C18{j+1}","Reflector","Ice",shield,circle(u,v,5),offset=(9 if not j else 5.8),wall=1.74,radius=0)
            keel=([(1,-44),(22,-41),(36,-20),(73,-28),(105,-32),(145,-43),(150,-97),
                   (105,-78),(58,-66),(1,-71)] if classic else
                  [(1,-48),(20,-44),(32,-30),(70,-47),(120,-59),(121,-78),
                   (107,-78),(49,-85),(1,-85)])
            reg.panel("C19","Sternal bevel","Crimson",shield,keel,area=12,radius=2,wall=2.25)
    reg.group("Chest", "43", matrix=transform_matrix(zaxis), mount="overlay")
    reg.panel("C20","Round reactor outer lip","Crimson",flat(reg.reactor_y),
              circle(0,0,50),holes=[circle(0,0,44)],offset=3.7,wall=2.2,radius=0,area=8)
    reg.group("Chest", "46", matrix=transform_matrix(zaxis), mount="overlay")
    reg.panel("C20","Inverted trapezoid reveal","Steel",flat(reg.reactor_y),
              [(-59,44),(-43,50),(43,50),(59,44),(42,-31),(29,-49),(-29,-49),(-42,-31)],
              holes=[circle(0,0,45)],offset=3.7,wall=2,radius=2)


def build_back(reg):
    """Two contoured doors, with no connecting parts over the spine.

    Each u coordinate is a station from the center out to the moving
    hinge rail. Height is measured above the sleeve joint in millimeters.
    The outboard mounting strip stays straight while the shells flare
    over the shoulder blades and tuck back in under the collar.
    """
    from scipy.interpolate import RectBivariateSpline
    from tailor import RAIL
    fit=reg.fit
    axis,py,pz=fit.pivot
    center=fit.mm["chest_depth"]/2+fit.growth+RAIL[1]
    edge=fit.a["spine_half_gap"]
    # Shape relative to the rear center plane. The shallow channel just
    # inside the hinge rail is a textile landing for the moving sling.
    crown=RectBivariateSpline(
        [-101,-66,-18,27,57,87,133,161,201,229,260,279,302,332],
        [0,35,77,116,152,196,229,263,291],[
            [ -4, -2, -5,-12,-15, -6,  4,  9,  9],
            [  4,  7, -1, -8, -9,  1,  8, 10,  9],
            [ 12, 16, 12,  3, -2,  0,  6, 10,  9],
            [ 16, 21, 18, 11,  7,  6,  5,  8,  9],
            [ 14, 19, 22, 19, 16, 11,  8,  8,  9],
            [  8, 12, 22, 29, 29, 20, 14, 10,  9],
            [  7, 15, 28, 41, 44, 39, 29, 16, 10],
            [  9, 19, 33, 43, 46, 41, 33, 22, 13],
            [  4, 12, 25, 35, 39, 38, 31, 20,  6],
            [ -2,  8, 20, 28, 30, 28, 21, 10, -5],
            [ -6,  1, 13, 20, 21, 18,  9, -2,-15],
            [-15,-10,  1,  7,  9,  5, -6,-18,-29],
            [-24,-18,-12, -8, -9,-16,-24,-36,-45],
            [-44,-43,-42,-45,-47,-49,-51,-57,-59],
        ])
    def back(u,v,t):
        q=u/291
        half=np.interp(v,[-101,-31,150,250,310],[axis-22,axis-13,axis-13,axis-10,axis-17])
        x=half*(q+.06*q*(1-q))
        # Slightly close the visible dry seam without joining the leaves.
        lip=np.maximum(0.,1-(u-edge)/35.)
        taper=np.interp(v,[-105,-72,220,255,349],[.25,1.,1.,0.,0.])
        x-=2.75*lip**2*taper
        # Give the upper fold clearance above the ends of the hinge
        # journals. Keep a mild crease down the central edge of each leaf.
        y=center+crown.ev(v,u)
        y+=np.interp(u,[0,12,22,41,53],[0,0,2.1,1.5,0])
        land=np.clip((u-251)/35,0,1)*np.clip((184-v)/30,0,1)
        y+=(py+6.8-y)*land
        # Ease over the return through the critical forearm lift.
        y+=10.5*np.clip((u-215.)/41,0,1)*np.exp(-((v-254)/38.)**2)
        # Leave the entire ingress path at least as wide as the two
        # alignment sleeves, including the return above each scapula.
        limit=py-4.25+(x-axis)*.055
        y+=.5*(limit-y+np.hypot(limit-y,4.5))
        # Stop the rolled nape at the clearance plane for the sleeve
        # opening. Taper the metal edge down over the folded liner.
        shell_roll=np.clip((v-289)/53.,0,1)
        roll=(shell_roll**2)*(2.-shell_roll)
        y-=6.2*roll*np.clip((166-u)/100.,0,1)
        y+=11.2*np.clip((v-244)/45.,0,1)*np.clip((u-120)/66.,0,1)
        t=t*(1.+.33*np.clip((v-258.)/31.,0,1)*np.clip((216-u)/56,0,1)
              +.18*np.clip((v-216.)/20.,0,1)*np.clip((u-170.)/50.,0,1))
        return np.column_stack((x+t*q*.10,y+t,v))

    for sign in SIDES:
        matrix=transform_matrix((0,0,pz),side=sign)
        reg.group("Back",sign=sign,move="wing",matrix=matrix,mount="wing")
        reg.panel("B01","Lower door return","Crimson",back,
                  [(edge,-103),(56,-106),(100,-108),(165,-104),(162,-31),
                   (140,16),(113,47),(67,67),(edge,49)],area=15)
        reg.panel("B02","Outer door return","Crimson",back,
                  [(168,-103),(219,-104),(252,-92),(288,-70),(291,34),
                   (245,56),(204,39),(166,27),(145,18),(165,-29)],area=15)
        reg.panel("B03","Underarm hinge stave","Garnet",back,
                  [(248,59),(291,38),(291,150),(273,179),(252,158),(240,125)],area=14)
        reg.trim("B04","Spine end cap","Garnet",back,
                 [(edge+3,-69),(29,-74),(56,-58),(53,-17),(44,33),
                  (edge+4,42)],offset=2.75,area=10)

        shoulder=[(edge,194),(54,206),(113,226),(160,220),(203,184),
                  (236,134),(249,162),(274,185),(269,239),(230,265),
                  (163,277),(108,267),(52,233),(edge,227)]
        reg.split("B05","Upper door blade","Crimson",back,
                  shoulder,vertical=[140],offset=0,area=14)
        reg.trim("B06","Upper door rim","Garnet",back,
                 [(14,205),(56,214),(113,237),(163,232),(212,191),(234,157),
                  (245,169),(229,205),(186,248),(156,262),(102,252),(55,226),
                  (14,221)],offset=2.75,area=11)
        reg.panel("B40","Nape vane","Garnet",back,
                  [(edge,231),(49,237),(107,271),(156,281),(151,315),(124,324),(82,337),
                   (38,342),(edge,340)],area=12)
        reg.panel("B41","Scapular return","Crimson",back,
                  [(160,280),(229,269),(274,240),(284,269),(267,295),
                   (219,317),(156,315)],area=12)
        reg.trim("B42","Nape rib","Crimson",back,
                 [(13,241),(46,245),(107,277),(149,287),(145,309),
                  (104,304),(65,297),(38,286),(13,275)],offset=2.85,area=10)

        for mark in MARKS:
            classic=mark=="43"
            reg.group("Back",mark,sign,move="wing",matrix=matrix,mount="wing")
            outline=[(edge,53),(67,71),(115,50),(140,21),(207,44),
                     (244,59),(236,127),(201,180),(158,216),(114,222),
                     (54,202),(edge,190)]
            reg.split("B10","Scapular door","Crimson",back,outline,vertical=[134],area=14)
            if classic:
                reg.trim("B11","Spinal blade","Gold",back,
                         [(edge+2,61),(43,74),(56,116),(45,167),(21,185),
                          (edge+2,180)],offset=2.8,area=12)
                reg.trim("B12","Vent carrier","Pewter",back,
                         [(62,111),(81,135),(125,193),(158,191),(188,164),
                          (145,82),(119,60),(92,77)],offset=2.8,area=12)
                reg.trim("B13","Trapezius shield","Gold",back,
                         [(51,188),(90,205),(117,215),(155,209),(181,187),
                          (169,188),(159,195),(121,197),(101,183),(62,156)],offset=2.8,area=12)
            else:
                reg.trim("B11","Spinal blade","Garnet",back,
                         [(edge+2,60),(57,75),(88,112),(102,178),
                          (70,194),(edge+2,181)],offset=2.8,area=12)
                reg.trim("B12","Scapular blade","Crimson",back,
                         [(96,103),(122,187),(160,193),(196,144),(168,90),
                          (119,61)],offset=2.8,area=12)
                reg.trim("B13","Back rim","Gold",back,
                         [(181,103),(208,147),(229,118),(236,67),(188,50),
                          (157,46)],offset=2.8,area=12)
            for i in range(4):
                x=86+i*15 if classic else 23+i*12
                z=105+i*12 if classic else 93+i*13
                reg.trim("B2"+str(i+1),"Back louver","Steel" if classic else "Carbon",back,
                         [(x,z),(x+21,z-10),(x+34,z-8),(x+14,z+3)],
                         radius=1,offset=5.25,area=6)
            if not classic:
                reg.trim("B31","Dorsal reflector","Ice",back,circle(151,129,7),radius=0,offset=5.1)
                reg.trim("B32","Wing reflector","Ice",back,circle(227,-10,7),radius=0,offset=2.85)
            reg.trim("B30","Kidney fin","Gold" if classic else "Pewter",back,
                     [(60,-28),(89,-63),(108,-70),(153,-57),(153,-32),
                      (117,-44),(105,-40),(81,-10),(67,38)],offset=2.8,area=10)
            reg.trim("B43","Scapular return stripe","Gold" if classic else "Pewter",back,
                     [(165,287),(229,276),(270,249),(276,268),
                      (250,290),(217,303),(161,308)],offset=3.04,area=12,wall=2.42)
        reg.group("Back",sign=sign,move="wing",matrix=matrix,mount="wing")
        # Side return on each rear leaf. The upper edge tucks toward
        # the wearer but clears the independently moving shoulder cap.
        def fold(u,v,t):
            stations=[0,12,28,49,67,79,94,112]
            y=np.interp(u,stations,[108,115,122,130,138,147,159,172])
            x=np.interp(u,stations,[187,201,219,235,244,247,247,241])
            slope=np.interp(u,stations,[.5,.54,.63,.76,1.04,1.4,1.74,2.14])
            x+=np.interp(v,[136,160,217,262,295,311],[4,2,0,-1,-3,-6])
            y+=np.interp(v,[142,179,235,267,307],[9,11,12,7,5])
            y+=10.7*np.clip((62-u)/37,0,1)*np.clip((v-214)/39,0,1)
            # Keep a channel clear of the aft deltoid return when
            # the elbow rolls outward to bring a hand up to the mask.
            dome=np.interp(v,[143,160,174,190,206,224,243,254,266,279,297],
                           [0,0,5,11.5,15,15.7,15.3,10,3.1,.5,0])
            x+=dome*.83*np.clip((u-16)/50.,0,1)
            y+=dome*np.interp(u,[12,26,39,52,66,81,98],[0,.49,.95,1,.96,.80,.58])
            # Retain the clear passage at the open stop. The inside
            # skin returns behind the plane of the alignment sleeve.
            near=py-RAIL[1]-1.82+(x-axis+RAIL[0])*.049
            y+=.5*(near-y+np.hypot(near-y,4.))
            edge=1.85*np.maximum(0,1.-abs(u+.25*(v-208)-76)/12.)**1.6
            return np.column_stack((x+(t+edge)*np.sin(slope),y-(t+edge)*np.cos(slope),v))
        reg.panel("B45","Shoulder blade return","Crimson",fold,
             [(42,187),(51,171),(69,155),(86,158),(96,176),
              (92,217),(89,254),(75,284),(54,300),(25,309),
              (12,297),(18,281),(41,247),(51,218)],wall=3.04,radius=3,area=4.8)
        reg.trim("B46","Scapular channel","Garnet",fold,
             [(54,197),(63,177),(71,164),(83,171),(90,178),(82,202),
              (76,225),(77,256),(48,293),(26,301),(44,272),(54,239),
              (67,211),(71,179)],offset=4.38,wall=2.94,radius=2,area=4)
        # An independent, softly backed skirt follows one moving leaf.
        # It shields the outside edge of the barrel without crossing either pin head.
        reg.group("Back",sign=sign,move="wing",
                  matrix=transform_matrix((axis*sign,py,pz),side=sign),mount="wing")
        def barrel(u,v,t):
            a=np.interp(u,[-26,-16,-12,-9,-5],[3.1,3.2,3.6,5.8,8.6])
            return np.column_stack((u,a+t,v))
        reg.panel("B44","Door hinge cover","Crimson",barrel,
                  [(-18,-91),(-12,-101),(-6,-99),(-5,-71),(-5,81),
                   (-7,120),(-18,126),(-22,107),(-20,28),(-20,-31)],wall=2,area=5)


def build_waist(reg):
    from thigh import hip_fraction
    f = reg.fit
    lower_lip = 20. - 12.*hip_fraction(f)
    w = f.waist
    width=f.section(w)["width"]/2+f.growth if hasattr(f,"outline") else f.mm["waist_width"]/2+f.growth
    hip=(f.outline["hip"]["width"] if hasattr(f,"outline") else f.mm["hip_width"]-20.)/2+f.growth
    depth = max(f.mm["waist_depth"], f.section(w)["depth"])/2 + f.growth
    hdepth = f.mm["hip_depth"]/2 + f.growth
    belt = Sweep([(-345,hip-20,hdepth-12,0,23),(-230,hip,hdepth,0,19),(-145,hip-18,hdepth-7,0,0),
                  (-74,width,depth+16,0,-16),(0,width,depth,0,-27),(96,width-10,depth+13,0,-22),
                  (131,width-6,depth+15,0,-23)],180,exponent=.91)
    matrix = transform_matrix((0,0,w))
    # Wear the independent abdominal band before chest pickup. Leave
    # the handles and forward ends of both cord channels outside the band.
    def abs_shell(u,v,t):
        x,y,z=belt(u,v,t).T
        a=np.abs(u)
        ridge=np.interp(a,[0,23,31,55,72,84,106,128,162],[13,13,12,8,5,4,0,0,0])
        amount=np.interp(v,[-64,-38,2,58,97,130],[.52,.85,1,1,.68,.1])
        return np.column_stack((x,y-ridge*amount,z))

    for i in range(3):
        z = 74-i*52
        reg.group("Abdomen", matrix=matrix, mount="flex")
        # Mitred seams seen from the front. Each free edge sits clear of
        # its neighbour rather than passing through the next plate.
        upper=[(0,z+18),(27,z+18),(43,z+21),(71,z+42),(83,z+44)]
        lower=[(77,z-9),(59,z-17),(39,z-32),(23,z-33),(0,z-33)]
        if i==0:
            upper=[(0,z+25),(26,z+25),(59,z+32),(77,z+37),(88,z+33)]
        if i==2:
            lower=[(77,z-8),(63,z-17),(35,z-26),(0,z-26)]
        edge=upper+lower
        panel=edge+[(-u,v) for u,v in edge[-2:0:-1]]
        reg.panel("A0"+str(i+1),"Floating abdominal plate","Crimson",abs_shell,panel,
                  offset=i*2.9,area=14,radius=2)
        for mark in MARKS:
            reg.group("Abdomen",mark,matrix=matrix,mount="flex")
            # Slanted, tapered lands sit wholly on one plate so twisting
            # the belt cannot pull on an adjacent plate.
            if mark=="43":
                scallop=[(-64,z-1),(-33,z-18),(33,z-18),(64,z-1),(63,z-9),
                         (35,z-26 if i<2 else z-22),(-35,z-26 if i<2 else z-22),(-63,z-9)]
            else:
                scallop=[(-56,z+8),(-34,z+5),(34,z+5),(56,z+8),
                         (39,z-12),(28,z-17),(-28,z-17),(-39,z-12)]
            reg.trim("A0"+str(i+4),"Ventral step","Pewter" if mark=="43" else "Crimson",
                     abs_shell,scallop,offset=i*2.9+2.7,area=8,wall=1.95)
            for sign in SIDES:
                reg.group("Abdomen",mark,sign,matrix=transform_matrix((0,0,w),side=sign),mount="flex")
                if mark=="43":
                    tab=[(76,z-22),(84,z+3),(97,z+27),(140,z+36),(206,z+31),
                         (214,z-13),(155,z-11),(91,z-24),(84,z-30)]
                    blade=[(79,z-20),(85,z-5),(107,z+24),(164,z+32),(195,z+19),
                           (153,z+14),(115,z+16),(93,z-15),(85,z-23)]
                else:
                    tab=[(75,z-24),(80,z+4),(102,z+32),(156,z+39),(210,z+32),
                         (239,z+22),(237,z-14),(172,z-10),(117,z-16),(82,z-29)]
                    blade=[(79,z-18),(98,z+8),(127,z+31),(178,z+33),(203,z+23),
                           (150,z+20),(131,z+16),(101,z-9),(86,z-23)]
                # Keep the inside tips off the bib bank as the waist
                # scales down. The center plate still overlaps in front.
                shift=max(0.,(219-width)*.5)
                if shift:
                    tab=[(u+shift*max(0,145-u)/70,v) for u,v in tab]
                    blade=[(u+shift*max(0,145-u)/70,v) for u,v in blade]
                if i==2:
                    tab=[(u,level+max(0.,z-level)*.38) for u,level in tab]
                    blade=[(u,level+max(0.,z-level)*.38) for u,level in blade]
                # Leave the lateral ends short of the side slings during
                # pickup. Preserve the recorded radii and shorten only the
                # coverage arc. The flexible band spans the return beneath.
                def shorten(field):
                    stop=214 if mark=="43" else 239
                    cap=min((205.,198.,191.)[i]+np.clip(220.-width,0.,22.),stop)
                    return [(u if u<=119 else 119+(u-119)*(cap-119)/(stop-119),v)
                            for u,v in field]
                tab=shorten(tab)
                blade=shorten(blade)
                reg.panel("A1"+str(i+1),"Oblique panel","Gold" if mark=="43" else "Crimson",belt,
                          tab,offset=2.8*i-8,area=16,wall=2.2)
                reg.trim("A2"+str(i+1),"Oblique blade","Pewter" if mark=="43" else "Gold",
                         belt,blade,offset=2.8*i-4.95,area=12,wall=1.9)
    # The upper belt is independent of the three rib plates. The two side
    # pieces have a nested diagonal at the lift-away apron, so the split
    # follows the line of the hip instead of cutting across it.
    def front(u,v,t):
        x,y,z=belt(u,v,t).T
        crown=np.interp(v,[-309,-270,-205,-165,-126,-108,-80,-55],[1,3,5,6,5,4,5,4])
        line=np.interp(v,[-309,-255,-201,-127,-68],[11,19,31,43,57])
        taper=np.clip(1-(np.abs(u)-line)/23,0,1)
        z+=45*np.clip((-v-189.)/120.,0.,1.)
        y-=10*np.clip((-v-180)/75,0.,1.)
        return np.column_stack((x,y-taper*crown,z))

    reg.group("Pelvis", move="access", matrix=matrix,mount="peel")
    reg.panel("P01","Lift-off front apron","Crimson",front,
              [(-74,-100),(-49,-92),(49,-92),(74,-100),(64,-133),(57,-157),(45,-189),(43,-202),(32,-250),(23,-271),
               (-23,-271),(-32,-250),(-43,-202),(-45,-189),(-57,-157),(-64,-133)],
              offset=6,area=13)
    reg.trim("P02","Apron crown","Scarlet",front,
             [(-68,-105),(-50,-97),(50,-97),(68,-105),(61,-134),
              (37,-129),(19,-119),(-19,-119),(-37,-129),(-61,-134)],
             offset=8.65,area=9)
    reg.panel("P09","Apron fly extension","Garnet",front,
              [(-32,-211),(0,-219),(32,-211),(27,-247),(16,-292),(9,-308),
               (-9,-308),(-16,-292),(-27,-247)],offset=2,area=14)
    reg.trim("P10","Apron keel","Crimson",front,
             [(-44,-138),(-22,-126),(22,-126),(44,-138),(39,-179),
              (21,-234),(11,-247),(-11,-247),(-21,-234),(-39,-179)],
             offset=8.72,area=11)

    reg.group("Pelvis",matrix=matrix,mount="belt")
    reg.panel("P03","Front belt bridge","Crimson",front,
              [(-101,-53),(-77,-46),(-40,-59),(40,-59),(77,-46),(101,-53),
               (77,-97),(48,-89),(-48,-89),(-77,-97)],offset=6,area=13)
    for sign in SIDES:
        reg.group("Pelvis",sign=sign,matrix=transform_matrix((0,0,w),side=sign),mount="belt")
        def iliac_stock(u,v,t):
            x,y,z=belt(u,v,t).T
            rim=np.interp(u,[48,68,100,126,178,201,224,248,302],[3,5,6,6,2,1,4,2,0])
            flange=np.interp(v,[-280,-247,-194,-153,-115,-94,-77,-49],[1,4,6,8,6,3,1,3])
            shift=.46*(rim+flange)*np.clip((300-u)/94,0,1)
            # Sweep the lower hem up over the advancing thigh.
            s=np.clip((-v-137)/149,0.,1.)
            z=z+s*np.interp(u,[36,55,76,102,145,181,206],[0,18,34,48,58,46,17])
            lift=np.interp(u,[40,55,76,102,145,181,206,248],[0.335,0.38,0.39,0.33,0.275,0.17,0.08,0])
            z+=np.maximum(0,-v-139)*lift
            # The upper leg slides beneath this return on both marks.
            lip=lower_lip*np.clip((252.-u)/50.,0.,1.)*np.clip((u-44)/43.,0.,1.)
            lip*=np.clip((-v-117)/68.,0.,1.)
            lip+=21*np.clip((-v-107)/137.,0.,1.)*np.clip((190.-u)/50.,0.,1.)
            return np.column_stack((x+.45*shift*np.sin(u/180),y-shift*np.cos(u/180)-lip,z))
        def iliac(u,v,t):
            # Fair the transition from the deep ventral curve into the tilted
            # hip hem so that the return no longer folds across a chart station.
            weights=((0.,.375),(-4.,.25),(4.,.25),(-8.,.0625),(8.,.0625))
            near=iliac_stock(u,v,t)
            smooth=sum(w*iliac_stock(u+step,v,t) for step,w in weights)
            wave=sum(w*iliac_stock(u,v+step,t) for step,w in weights)
            return smooth+wave-near

        reg.panel("P04","Belt clasp fairing","Crimson",iliac,
                  [(79,-98),(104,-53),(148,-54),(188,-47),(215,-54),(226,-78),
                   (188,-109),(146,-119),(122,-113),(108,-108)],offset=3.8,area=14)
        reg.panel("P05","Hip skirt","Crimson",iliac,
                  [(134,-119),(150,-122),(189,-112),(229,-78),(247,-69),(274,-76),
                   (288,-121),(298,-199),(256,-187),(204,-188),(177,-151)],
                  offset=3.9,area=16)
        reg.trim("P06","Hip insert","Garnet",iliac,
                 [(158,-125),(194,-117),(235,-84),(264,-83),(271,-97),
                  (239,-121),(222,-161),(205,-166),(188,-146)],
                 offset=6.6,area=12)

        rear = Sweep([(-215,hip,hdepth,0,19),(-148,hip-10,hdepth-6,0,12),
                      (-66,width,depth+18,0,-17)],180,start=180)
        reg.panel("P07","Detachable seat fairing","Garnet",rear,
                  [(-182,-94),(-103,-65),(-9,-73),(-9,-190),(-95,-205),(-150,-180)])
        reg.panel("P08","Rear hip wrap","Crimson",rear,
                  [(-185,-96),(-262,-103),(-264,-177),(-222,-202),(-185,-180)])
        reg.panel("P11","Front hip scale","Crimson",iliac,
                  [(78,-101),(110,-112),(131,-119),(175,-153),(202,-191),
                   (187,-236),(148,-242),(99,-266),(62,-299),(43,-304),
                   (40,-268),(60,-198),(72,-133)],offset=1.5,area=15)
        reg.trim("P12","Iliac crest","Gold",iliac,
                 [(73,-143),(82,-115),(121,-126),(160,-150),(189,-188),
                  (171,-178),(134,-149),(110,-148),(84,-179)],offset=4.25,area=9,wall=2.29)
        reg.panel("P13","Hanging hip tasset","Garnet",belt,
                  [(217,-194),(261,-191),(298,-203),(292,-242),(266,-232),
                   (243,-227),(220,-218)],offset=8.3,area=15)

        reg.panel("P14","Seat extension","Crimson",rear,
                  [(-9,-194),(-99,-210),(-165,-179),(-204,-193),(-196,-244),
                   (-102,-263),(-10,-253)],offset=-3)
        reg.group("Abdomen",sign=sign,matrix=transform_matrix((0,0,w),side=sign),mount="flex")
        lumbar = Sweep([(-80,width+3,depth+23,0,-6),(18,width-6,depth+23,0,-5)],185,start=180)
        for j in range(2):
            k = -55 + 39*j
            reg.panel(f"A3{j+1}","Lumbar scale","Garnet" if j==0 else "Crimson",lumbar,
                      [(-5,k-13),(-73,k-19),(-144,k-10),(-140,k+11),(-55,k+17),(-5,k+14)])
            reg.panel(f"A4{j+1}","Flank scale","Steel",lumbar,
                      [(-148,k-9),(-167,k-15),(-206,k-10),(-200,k+16),(-162,k+15),(-148,k+12)])
        for mark in MARKS:
            reg.group("Pelvis",mark,sign,matrix=transform_matrix((0,0,w),side=sign),mount="belt")
            edge=([(51,-257),(69,-198),(94,-176),(111,-157),(132,-157),
                   (156,-175),(176,-201),(143,-187),(117,-188),(101,-211),(65,-264),
                   (49,-288)] if mark=="43" else
                  [(68,-212),(85,-186),(113,-158),(133,-158),
                   (190,-194),(167,-226),(134,-226),(103,-241),(68,-276),(51,-288)])
            reg.trim("P18","Hip ridge","Champagne" if mark=="43" else "Crimson",iliac,
                     edge,offset=4.42,area=9,wall=2.22)
        reg.group("Pelvis","46",sign,matrix=transform_matrix((0,0,w),side=sign),mount="belt")
        reg.trim("P15","Hip reflector","Ice",iliac,circle(110,-136,6),radius=0,offset=7.15,wall=2.21,area=5.5)
