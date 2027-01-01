"""One set of drafting stations for the fitted chest, shoulder and side returns.

The rear axle, fixed cheek, fabric pocket and leading tangent of each guide
move as a kit. The grips and the inner cord ends have their own rigid datum.
The bridge, halved hinges, handle apertures and electrical trays are invariant.
"""
import numpy as np
from fitting import smoothstep

RAIL=np.array([-36.,-14.])
BELT=np.array([-26.,-5.])
PAD=np.array([-20.,-4.])


def suspend(p):
    x,y,z=p
    return x+PAD[0],y+PAD[1],z


def sling(p):
    x,y,z=p
    return x+RAIL[0],y+RAIL[1],z


def contour(reg,code,patch):
    """Shape the panel chart before computing recessed fields and lacing holes."""
    group=reg.region
    f=reg.fit
    if group=="Entry" and code in ("G40","G41","G42","G43","G46","G47","G48","G62","G63","G64","G69","G70"):
        def slim(u,v,t):
            xyz=patch(u,v,t)
            x,y,z=xyz.T
            shift=RAIL[0]
            if code in ("G40","G41","G42","G43"):
                shift+=(16.+8.*smoothstep((-8.-y)/36.))*smoothstep((92.-y)/45.)
                shift-=12.*smoothstep((-y-6.)/21.)*smoothstep((z-25.)/42.)
                shift+=20.*smoothstep((y-48.)/47.)*smoothstep((z-20.)/65.)
                if code=="G40":
                    # Align the forward face parallel to the underarm. The
                    # sling passes between the armhole and the side carrier.
                    seat=182.3+.092*(y+17.)+.50*np.cos(z/21.)
                    feather=smoothstep((-y-3.)/10.)*smoothstep((z-18.)/20.)
                    shift+=feather*(seat+t+5.82-x-shift)
                z-=23.*smoothstep((z-55.)/57.)
            elif code in ("G46","G48"):
                transition=smoothstep((-y-66.)/57.)
                shift+=(PAD[0]-RAIL[0])*transition
                y+=(PAD[1]-RAIL[1])*transition
            elif code in ("G69","G70"):
                z-=12.*smoothstep((z-92.)/50.)
            x+=shift
            y+=RAIL[1]
            return xyz
        return slim
    if group=="Entry" and code in ("G57","G58","G67","G68"):
        def hood(u,v,t):
            xyz=patch(u,v,t)+[*PAD,0.]
            if code in ("G57","G58"):xyz[:,2]-=9.*smoothstep((v-12.)/32.)*smoothstep((u-130.)/36.)
            return xyz
        return hood
    if group=="Abdomen" and code in ("A31","A32"):
        return lambda u,v,t:patch(u,v,t)+[0.,-6.,0.]
    if group=="Pelvis" and code in ("P11","P12","P18","P15","P13"):
        def hip(u,v,t):
            xyz=patch(u,v,t)
            x,y,z=xyz.T
            k=smoothstep((x-155.)/39.)*smoothstep((-v-137.)/52.)
            x+=9.*k
            y-=8.*k
            z+=6.*k
            return xyz
        return hip
    if group=="Chest" and code not in ("C01","C44"):
        def pectoral(u,v,t):
            xyz=patch(u,v,t)
            x,y,z=xyz.T
            height=z+reg.matrix[2,3]-f.waist
            d=np.abs(x)
            # Retain the reactor land. Sweep the axillary returns inboard,
            # narrowing fastest below the pectoral and under the shoulder.
            take=np.interp(height,[65,130,196,275,312,395],[34,33,30,23,21,16])
            x-=np.sign(x)*smoothstep((d-63.)/155.)*take
            lower=smoothstep((height-259.)/139.)
            z-=34.*lower
            if code in ("C05","C06"):
                x-=6.6*smoothstep((x-165.)/22.)*smoothstep((height-325.)/64.)
            if code in ("C42","C43"):
                z+=9.4*smoothstep((y+81.)/48.)
            if code=="S46":
                y-=23.*smoothstep((y-71.)/69.)
            return xyz
        return pectoral
    if group=="Shoulders" and code in ("S44","S45"):
        return lambda u,v,t:patch(u,v,t)+[-18.,0.,-30.]
    if group=="Back" and code!="B44":
        def sweep(u,v,t):
            xyz=patch(u,v,t)
            x,y,z=xyz.T
            if code in ("B45","B46"):
                x+=RAIL[0]
                y+=RAIL[1]
            z-=33.*smoothstep((z-170.)/146.)
            return xyz
        return sweep
    return patch
