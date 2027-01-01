"""Continuous clothed fitting form from the millimetre workbook alone.

Every loop and length is read from a copy of the original fitting. Between
landmarks this is a tailor's mannequin. The neutral limb axes, section shapes
and posture are explicit assumptions. No scanned point or inferred body mass
participates in the construction. No generated mesh belongs in source control.
"""
import math
import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq
from fitting import SIDES, smoothstep, transform_matrix, hand_frame


def signed_power(x, exponent):
    return np.sign(x)*np.power(np.abs(x), exponent)


def perimeter(width, depth, power=1.):
    angle=np.linspace(0., np.pi*.5, 361)
    x=width*.5*signed_power(np.sin(angle),power)
    y=depth*.5*signed_power(np.cos(angle),power)
    return 4.*np.hypot(np.diff(x),np.diff(y)).sum()


def solve_span(loop, fixed, power=1.):
    """The opposite full span at a known depth or width and perimeter."""
    if fixed*2>=loop:
        raise ValueError("A straight span exceeds half of its loop. Check both readings.")
    return brentq(lambda w: perimeter(w,fixed,power)-loop,1.e-4,loop*.5)


def radii(loop, ratio, power=1.):
    d=loop/perimeter(ratio,1.,power)
    return .5*ratio*d,.5*d


def torso_stations(fit):
    """Depth and loop solve the transverse stations, retaining conflicting spans."""
    m=fit.mm
    for key,level,loop,power,cy in (
            ("hip",fit.waist-m["waist_hip"],"hip_loop",.94,19.),
            ("waist",fit.waist,"waist_loop",.95,-9.),
            ("chest",fit.reactor,"chest_loop",.94,-8.)):
        d=m[key+"_depth"]
        full=m["chest_full"] if key=="chest" else m[loop]
        raw_d=d
        if key=="hip":
            # Straight hip spans can conflict strongly with the loop. Share
            # the correction with depth in proportion to that discrepancy.
            d*=1.-fit.a['hip_depth_share']*(1.-full/perimeter(m[key+"_width"],d,power))
        w=solve_span(full,d,power)
        scale=m[loop]/full
        yield key,dict(z=level,cy=cy,width=w*scale,depth=d*scale,power=power,loop=m[loop],
                       inhaledWidth=w,inhaledDepth=d,
                       directWidth=m[key+"_width"],directDepth=raw_d,depthDeltaMm=d-raw_d,
                       widthDeltaMm=w-m[key+"_width"],directPerimeter=perimeter(m[key+"_width"],raw_d,power),
                       hold=abs(w-m[key+"_width"])>8.)


def leg_stations(fit,sign):
    side=SIDES[sign]
    m=lambda k: fit.mm[k+"_"+side]
    k=m("knee_height")
    bottom=k-m("shin_length")
    high=k-m("calf_peak")
    s=fit.scale
    x_hip=fit.hip_center
    xk=x_hip+fit.a["knee_outset"]*s
    xa=xk+fit.a["stance_outset"]*s
    yk=fit.a["knee_backset"]
    ya=fit.a["ankle_backset"]
    w=m("knee_width")
    kx,ky=w*.5,solve_span(m("knee_loop"),w)*.5
    cw,cd=radii(m("calf_loop"),.905)
    if "ankle_width_"+side in fit.mm and 2*m("ankle_width")<m("ankle_loop"):
        ax,ay=m("ankle_width")*.5,solve_span(m("ankle_loop"),m("ankle_width"))*.5
    else:
        ax,ay=radii(m("ankle_loop"),.90)
    calf=lambda p:bottom+(high-bottom)*p
    mix=lambda p:high+(k-high)*p
    return np.array([
        [.5, ax*.78,ay*.80,xa,ya-1],
        [30.,ax*1.05,ay*1.10,xa,ya-3],
        [bottom-17,1.09*ax,1.05*ay,xa,ya-1],
        [bottom,ax*1.07,ay*1.01,xa,ya],
        [calf(.21),ax,ay,xa-.7,ya-.2],
        [calf(.46),ax*1.12,ay*1.10,xa-2,ya+.7],
        [calf(.65),cw*.82,cd*.84,xa-3.,ya+3.],
        [calf(.86),cw*.96,cd*.976,xk+.46*(xa-xk),ya+7.],
        [high,cw,cd,xk+.39*(xa-xk),ya+8.],
        [mix(.29),cw*.946,cd*.95,xk+.24*(xa-xk),ya+6],
        [mix(.60),.79*kx,.91*ky,xk+.11*(xa-xk),.37*ya+.63*yk],
        [mix(.82),.94*kx,ky,xk+.04*(xa-xk),yk+2.],
        [k,kx,ky,xk,yk],
    ])


def loft(rings):
    """Seal a grid of consistently ordered rings with two small flat ends."""
    n,cols,_=rings.shape
    ids=np.arange(n*cols).reshape(n,cols)
    u=ids[:-1].ravel()
    v=np.roll(ids[:-1],-1,axis=1).ravel()
    faces=np.vstack([np.c_[u,v,v+cols],np.c_[u,v+cols,u+cols]])
    for row in (ids[0,::-1],ids[-1]):
        faces=np.vstack([faces,np.c_[np.full(cols-2,row[0]),row[1:-1],row[2:]]])
    model=trimesh.Trimesh(rings.reshape(-1,3),faces,process=False)
    if model.volume<0:model.invert()
    return model


def sections(rows,count=76,step=7.,modifier=None):
    """Monotone cubic between specified sections. Include the sections exactly."""
    rows=np.array(sorted(rows),float)
    z=rows[:,0]
    if np.any(np.diff(z)<=0):
        raise ValueError("Fitting levels out of order: "+str(rows))
    t=np.unique(np.r_[np.linspace(z[0],z[-1],max(3,int(np.ptp(z)/step)+1)),z])
    t=t[np.r_[True,np.diff(t)>.02]]
    a,b,x,y,p=PchipInterpolator(z,rows[:,1:])(t).T
    angle=np.arange(count)*2.*np.pi/count
    x=x[:,None]+a[:,None]*signed_power(np.sin(angle),p[:,None])
    y=y[:,None]-b[:,None]*signed_power(np.cos(angle),p[:,None])
    xyz=np.stack((x,y,np.broadcast_to(t[:,None],x.shape)),axis=-1)
    if modifier is not None:
        modifier(xyz,angle)
    return loft(xyz)

def bell(x,x0,w):
    return np.exp(-np.square((x-x0)/w))

def trunk(f):
    """Join an athletic, relaxed chest, a swept clavicle and the pelvis."""
    m=f.mm
    waist=f.waist
    hip=f.outline['hip']
    belt=f.outline['waist']
    pec=f.outline['chest']
    s=f.scale
    n=f.notch
    sh=f.shoulder_height
    ni,nj=radii(m['neck_loop'],.93)
    hx,hy=hip['width']*.5,hip['depth']*.5
    bx,by=belt['width']*.5,belt['depth']*.5
    cx,cy=pec['width']*.5,pec['depth']*.5
    outer=.5*m['outer_shoulders']
    base=m['inseam']
    q=hip['z']
    # Shape landmarks are flat, opaque base-layer stations. In particular,
    # neither the pelvis breadth nor its rise is traced from the scan.
    rows=[
        (base,12,24,0,3,1.),
        (base+(q-base)*.093,hx*.264,hy*.334,0,6,.996),
        (base+(q-base)*.265,hx*.624,hy*.549,0,10,.982),
        (base+(q-base)*.519,hx*.865,hy*.767,0,14,.963),
        (base+(q-base)*.735,hx*.972,hy*.916,0,18,.954),
        (q,hx,hy,0,hip['cy'],hip['power']),
        (q+44,hx*.984,hy*.958,0,10,.94),
        (q+89,hx*.959,hy*.910,0,3,.95),
        (waist-75,.50*(hx+bx),.48*(hy+by),0,-3,.95),
        (waist-29,bx*1.012,by*1.05,0,-7,.95),
        (waist,bx,by,0,belt['cy'],belt['power']),
        (waist+47,bx*1.012,by*1.069,0,-9,.95),
        (f.reactor-66,cx*.969,cy*.938,0,-8,.96),
        (f.reactor,cx,cy,0,pec['cy'],pec['power']),
        (f.reactor+46,cx*1.019,cy*.99,0,-5,.94),
        (n-16,cx*1.032,cy*.902,0,0,.94),
        (n+21,outer*.84,cy*.806,0,7,.91),
        (sh-3.,outer*.884,cy*.738,0,12,.911),
        (sh+20,outer*.824,cy*.661,0,14,.923),
        (sh+38,outer*.8,cy*.615,0,15,.96),
        (sh+51,outer*.732,cy*.541,0,15,.98),
        (sh+64,outer*.588,cy*.47,0,14,.99),
        (sh+84,ni*.937,nj*.777,0,12,1.),
    ]
    def detail(rings,t):
        X,Y,Z=rings.transpose((2,0,1))
        rear=np.maximum(0.,-np.cos(t))
        front=np.maximum(0.,np.cos(t))
        # The narrow spinal channel dies out at the three measured tapes.
        free=1.
        for level in (waist,hip["z"],f.reactor):
            free=free*(1.-bell(Z,level,30.))
        blades=5.*bell(abs(X),84.,47.)*bell(Z,n-4.,77.)
        back=5.5*bell(X,0.,17.)*bell(Z,n-109.,277.)
        breast=3.9*bell(abs(X),85.,60.)*bell(Z,f.reactor+34.,56.)
        Y+=free*((blades-back)*rear-breast*front)
        # Let the trapezius climb toward the nape, with a separate
        # hollow over each clavicle. Keep all three tape sections and
        # the shoulder pivots fixed. This is an interpolated surface.
        neck=smoothstep((184.-np.abs(X))/71.)
        incline=smoothstep((Z-n+4.)/112.)
        lateral=.62+.38*smoothstep((np.abs(X)-38.)/49.)
        Z-=24*incline*neck*lateral*smoothstep((52.-Y)/79.)
    return sections(rows,100,6.,detail)


def cowl(f):
    """Covered skull and neck. The taller open-jaw box stays in the separate helmet study."""
    m=f.mm
    h=f.stature
    chin=h-m['head_height']
    pivot=f.eye
    cy=f.head_y
    rw=m['head_width']/2
    rd=m['head_depth']/2
    jaw=m['jaw_span']/2
    nx,ny=radii(m['neck_loop'],.925)
    neck=sections([
        (f.notch-11,nx*1.19,ny*1.15,0,11,1.),
        (f.notch+20,nx,ny,0,11,1.),
        (chin-18,nx*.93,ny*.97,0,6,1.),
        (chin+32,nx*1.01,ny*1.02,0,4,1.),
        (chin+92,nx*1.03,ny*1.15,0,4,1.),
    ],60)
    def hood(xyz,t):
        x,y,z=xyz.transpose((2,0,1))
        y-=np.maximum(0.,np.cos(t))**2*bell(x,0.,21.)*bell(z,pivot-28.,26.)*max(0.,m["nose_depth"]-m["head_depth"])
    head=sections([
        (chin,.32*jaw,.21*rd,0,cy-.67*rd,1.),
        (chin+12,.69*jaw,.54*rd,0,cy-.44*rd,.94),
        (chin+33,.97*jaw,.73*rd,0,cy-.296*rd,.86),
        (chin+61,1.02*jaw,.838*rd,0,cy-.171*rd,.88),
        (pivot-23,rw*.939,rd*.96,0,cy-.04*rd,.91),
        (pivot+13,rw,rd,0,cy,.99),
        (pivot+40,rw*.993,rd*.987,0,cy+.018*rd,.99),
        (h-44,rw*.92,rd*.88,0,cy+.038*rd,1.),
        (h-23,rw*.738,rd*.707,0,cy+.037*rd,1.),
        (h-9,rw*.49,rd*.478,0,cy+.016*rd,1.),
        (h-2.4,rw*.267,rd*.258,0,cy,1.),
        (h,4.5,6.,0,cy,1.),
    ],76,4.,hood)
    shapes=[neck,head]
    for sign,side in SIDES.items():
        # Read the ear level independently. Place its width on a padded hood.
        mid=m['ear_span']*.5
        radius=max(18.,(mid-rw)+10.)
        ear=trimesh.creation.icosphere(subdivisions=3)
        ear.apply_scale([radius,20,36])
        ear.apply_translation([sign*(mid-radius),cy+rd-m['ear_set_'+side],h-m['ear_drop_'+side]])
        shapes.append(ear)
    return shapes


def leg(f,sign):
    from thigh import Thigh
    thigh=Thigh(f,sign)
    q=f.legs[sign]
    rows=[(*row,1.) for row in q]
    knee=thigh.z0
    high=thigh.length
    last=knee+high
    for v in np.unique(np.r_[np.linspace(.045,.96,24),thigh.station_low,thigh.station_high])*high:
        _,a,b,x,y=thigh.section(v)
        blend=smoothstep(v/72.)
        rw=a*blend+q[-1,1]*(1.-blend)
        rd=b*blend+q[-1,2]*(1.-blend)
        rows.append((knee+v,rw,rd,x,y,1.))
    rows.extend([(last+5.,a*.92,b*.952,x,18.,1.),
                 (last+46.,a*.73,b*.756,x-5.,18.,1.),
                 (last+79.,a*.26,b*.284,x-10.,16.,1.)])
    def form(xyz,angle):
        X,Y,Z=xyz.transpose((2,0,1))
        dz=Z-knee
        shin=np.maximum(0.,np.cos(angle))
        # Patellar and calf relief stays subtle and converges at each tape.
        X+=np.sin(angle*2)*1.9*bell(dz,-235.,92.)*(1.-bell(dz,-f.mm["calf_peak_"+SIDES[sign]],46.))
        Y-=shin**3*3.1*bell(dz,-89.,66.)*(1.-bell(dz,0.,33.))
        Y-=bell(dz,151.,85.)*np.sin(2*angle)*.94
        X*=sign
    return sections(rows,64,6.,form)

def upper_limb(f,sign):
    """Whole local arm, with measured wrist widths and five articulated finger axes."""
    from arms import digit_layout
    side=SIDES[sign]
    m=lambda key:f.mm[key+"_"+side]
    hi=m("upper_arm")
    low=m("forearm")
    wrist=hi+low
    length=m("hand_length")
    palm=min(m("palm_length"),length-m("middle_length"))
    hand=m("palm_width")*.5
    dx,dy=radii(m("arm_relaxed"),.935)
    bx,by=radii(m("forearm_loop"),.959)
    ex=.5*m("elbow_width")
    ey=.5*solve_span(m("elbow_loop"),2*ex)
    wx,wy=m("wrist_width")*.5,m("wrist_depth")*.5
    roll=math.radians(f.a["palm_roll_degrees"])
    def profile(xyz,angle):
        x,y,z=xyz.transpose((2,0,1))
        u=smoothstep((-z-hi)/low)
        s,c=np.sin(roll*u),np.cos(roll*u)
        # The axis turns continuously into the measured palm plane.
        a=x*c-y*s
        y[:]=x*s+y*c
        x[:]=a
    peak=hi+m("forearm_peak")
    arm=sections([
        (-wrist-14.,wx*.88,wy*.87,0.,0.,.935),
        (-wrist,wx,wy,0,0,.922),
        (-wrist+31.,1.046*wx,1.17*wy,0,0,.94),
        (-hi-low*.72,1.083*wx,1.33*wy,0,0,.98),
        (-hi-low*.49,.869*bx,.862*by,0,0,.98),
        (-peak,bx,by,0,0,1.),
        (-hi-22,.977*bx,.977*by,0,2,1.),
        (-hi,ex,ey,0,3.,1.),
        (-hi+35,dx*.919,dy*.911,0,2,1.),
        (-hi*.755,.948*dx,.942*dy,0,0,1.),
        (-hi*.52,dx,dy,0,-2.,1.),
        (-hi*.379,.988*dx,dy,0,0,1.),
        (-hi*.26,dx*1.065,dy*1.044,0,1,1.),
        (-70.,dx*1.20,dy*1.175,0,1,1.),
        (-24.,dx*1.291,dy*1.298,0,0,1.),
        (4.,dx*1.246,dy*1.261,0,1,1.),
        (28.,dx*.911,dy*1.039,0,2,1.),
        (46.,dx*.426,dy*.566,0,3,1.),
        (51.,dx*.205,dy*.29,0,3,1.),
    ],56,5.,profile)
    palm_depth=m("hand_depth")*.50
    hand_shapes=[sections([
        (-palm-10,.27*hand,.46*palm_depth,2.,-1.,.88),
        (-palm+2,.63*hand,.71*palm_depth,2.,-1.,.77),
        (-palm*.829,.956*hand,.892*palm_depth,-2.,-1.,.76),
        (-palm*.56,hand,palm_depth,0,0,.833),
        (-palm*.37,.93*hand,palm_depth*1.113,1.,0,.817),
        (-palm*.19,.86*hand,wy*.893,0,0,.87),
        (0.,wx*.998,wy*.992,0,0,.921),
        (12.,wx*.906,wy*.82,0,0,.99)
    ],48,3.)]
    for finger,x0,x1,at,size in digit_layout(sign):
        a,b=x0*2.*hand,x1*2.*hand
        ln=m(finger+"_length")
        total=palm*at+ln
        origin=palm*at
        width=.5*size
        # Drape a thin glove over the shared joint stations. Keep the ends open
        # on the armor side. Width and roll still need paper checks.
        dist=np.r_[-22,-11,0.,.19*ln,.43*ln,.58*ln,.74*ln,ln-10.,ln-5.,ln-2.,ln]
        radius=[.8,1.04,1.01,.968,1.013,.90,.937,.861,.713,.47,.17]
        rows=[]
        for v,scale in zip(dist,radius):
            x=a+(b-a)*max(0.,v)/ln
            if v<0:x+=(-.32*a)*min(1.,-v/22.)
            rows.append((-origin-v,width*scale,width*scale*.938,x,-.8-.006*v,.935))
        hand_shapes.append(sections(rows,24,2.5))
    hand_matrix=transform_matrix((0,0,-wrist))@trimesh.transformations.rotation_matrix(roll,(0,0,1))
    return [arm,*[q.apply_transform(hand_matrix) for q in hand_shapes]]


def pose_limb(f,sign,pieces,pose,elbow=None):
    """Blend the deltoid into its own clavicle without lengthening the hand."""
    from fitting import SIDES
    side=SIDES[sign]
    upper=f.mm["upper_arm_"+side]
    skeleton=np.array([sign*f.shoulder,13.,f.shoulder_height])
    shift=skeleton-pose[:3,3]
    out=[]
    for p in pieces:
        v=p.vertices
        down=-v[:,2]
        world=trimesh.transform_points(v,pose)
        weight=smoothstep((180.-down)/180.)
        if elbow is None:
            world+=weight[:,None]*shift
        else:
            low=trimesh.transform_points(v,elbow)
            world+=smoothstep((down-upper+27.)/54.)[:,None]*(low-world)
        item=trimesh.Trimesh(world,p.faces,process=False)
        if item.volume<0:item.invert()
        out.append(item)
    return out


def connected(shapes):
    mesh=trimesh.boolean.union(shapes,engine="manifold")
    if not mesh.is_volume or mesh.body_count!=1:
        raise ValueError("Detached or open station in the fitting form: "+str(mesh.body_count))
    return mesh


class Mannequin:
    """Closed hooded base, with zero scan dependencies for all generated surfaces."""
    def __init__(self,fit):
        self.fit=fit
        from foot_proxy import provisional_foot
        feet={s:provisional_foot(fit,side,leg_stations) for s,side in SIDES.items()}
        self.shoes={SIDES[s]:f[1] for s,f in feet.items()}
        self.core=connected([trunk(fit),*cowl(fit),*[leg(fit,s) for s in SIDES],
                              *[geom for geom,notes in feet.values()]])
        self.arms={s:upper_limb(fit,s) for s in SIDES}

    def pose(self,arms):
        parts=[self.core]
        for sign in SIDES:
            parts.extend(pose_limb(self.fit,sign,self.arms[sign],*arms[sign]))
        return connected(parts)

    def extended(self):
        f=self.fit
        return self.pose({s:(transform_matrix((s*f.shoulder,13.,f.shoulder_height),math.pi/2,s),)
                          for s in SIDES})

    def neutral(self):
        return self.pose({s:(self.fit.arm[s],) for s in SIDES})
