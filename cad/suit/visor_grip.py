"""Bench pickup with the thumb pad meeting the side of the bent index.
All poses are provisionally splayed and require a paper glove. No loads."""
import numpy as np
from scipy.spatial.transform import Rotation
from arms import digit_layout
from fitting import hand_frame, SIDES, transform_matrix
from mobility import turn
from reach import unit, norm, visor_rim, VISOR_PEEL, VISOR_LIFT, VISOR_PICKUP
from assembly import movement
from scipy.interpolate import CubicSpline
import trimesh
from mobility import pitch


def point(mat,p):
    return mat[:3,:3]@p+mat[:3,3]

def hold(axis,turns,pivot):
    return turn(turns,np.asarray(axis,dtype=float),pivot)

def key_pose(f,sign,amount=1.,bend=52.,heel=15.,axial=50.,stow=55.,station=.92):
    side=SIDES[sign]
    m=lambda key:f.mm[key+"_"+side]
    shape=f.arm_info[side]
    frame=hand_frame(f,sign)@transform_matrix((0,0,-shape["upper_mockup"]-shape["lower_mockup"]))
    palm=min(m("palm_length"),m("hand_length")-m("middle_length"))
    width=m("palm_width")
    anchors={}
    matrices={}
    bones={}
    for i,(name,x0,x1,start,_) in enumerate(digit_layout(sign)):
        length=m(name+"_length")
        fractions=[0.,.55,1.] if not i else [0.,.43,.74,1.]
        anchors[name]=np.array([[width*(x0+(x1-x0)*t),6.,-palm*start-length*t] for t in fractions])
        if not i:continue
        at=np.eye(4)
        knuckles=anchors[name]
        bones[name]=[knuckles[0]]
        for j,(origin,gain) in enumerate(zip(knuckles[:-1],(.87,1.,.5)),1):
            at=at@hold([1.,0.,0.],-amount*(bend if i==1 else stow)*gain,origin)
            matrices[f"D{i+4}{j}"]=at
            bones[name].append(point(at,knuckles[j]))
    # Define the closed position in the mirrored local glove frame.
    root,middle,tip=anchors["thumb"]
    distal=hold([1.,0.,0.],-heel,middle)
    pad=point(distal,root+(tip-root)*station)
    fingertip=hold([1.,0.,0.],-bend*.87,anchors["index"][0])
    finger=anchors["index"][0]
    direction=point(fingertip,anchors["index"][1])-finger
    radius=norm(pad-root)
    normal=unit(np.array([1.,0.,0.])-unit(direction)*unit(direction)[0])
    wanted=finger+normal*19.
    # Center the soft contact on the side of the index.
    ray=unit(direction)
    p=unit(pad-root)
    v=wanted-root
    r=np.sqrt(max(0.,radius**2-(norm(v)**2-(v@ray)**2)))-v@ray
    goal=wanted+r*ray
    if not 0. <= r <= norm(direction) or abs(norm(goal-root)-radius)>.01:
        raise ValueError("Thumb pad cannot meet the inside segment of the index. Refit the glove.")
    q=unit(goal-root)
    axis=unit(np.cross(p,q))
    swing=hold(axis,np.rad2deg(np.arccos(np.clip(p@q,-1.,1.))),root)
    thumb_turn=hold(q,axial,root)@swing
    rv=Rotation.from_matrix(thumb_turn[:3,:3]).as_rotvec()
    base=np.eye(4)
    base[:3,:3]=Rotation.from_rotvec(amount*rv).as_matrix()
    base[:3,3]=root-base[:3,:3]@root
    matrices["D41"]=base
    matrices["D42"]=base@hold([1.,0.,0.],-amount*heel,middle)
    bones["thumb"]=[root,point(base,middle),point(matrices["D42"],tip)]
    normal_at_tip=thumb_turn[:3,:3]@distal[:3,:3]@np.array([0.,1.,0.])
    return dict(skins={k:frame@v@np.linalg.inv(frame) for k,v in matrices.items()},local=matrices,
                frame=frame,axes=bones,pick=goal-normal*9.5,normal=normal,pad=point(base,point(hold([1.,0.,0.],-amount*heel,middle),root+(tip-root)*station)),
                fraction=r/norm(direction),padAngle=np.rad2deg(np.arccos(np.clip(normal_at_tip@normal,-1,1))))


# Shoulder motion is defined in the arm frame. Each entry is a station
# followed by the rotation vector in degrees. The final point comes from
# the elbow solution. Right and left hands mirror the Y and Z components.
ARC = [
    (0., 0., 0., 0.), (.12, 1., -11., 4.), (.26, 3., -23., 4.),
    (.38, 3., -34., 2.), (.56, -2., -39., -17.),
    (.73, -17., -39., -31.), (.86, -33., -39., -42.),
]
# Mid-stroke cap steering on a soft saddle, in degrees then mm.
SLIDE = {
    "43": ((-1.301, -.437, -6.581), (5.550, -4.878, .050)),
    "46": ((-1.899, -.061, -5.635), (8.731, -.380, -1.765)),
}
# Last leg offset about the shoulder in mm.
SEAT = {"43": (14.5759,6.3152,-8.455), "46": (12.5759,4.3152,-6.455)}
# Fixed palm orientation and free elbow azimuth in degrees. Never a
# prescription for joint angles. Changing the tape data requires a new check.
GRIP = (35.46,25.6,11.2,-36.76)
STEER = 8.
RAISE = 80


def joint(rotation,origin,destination=None):
    out=np.eye(4)
    out[:3,:3]=rotation
    out[:3,3]=(origin if destination is None else destination)-rotation@origin
    return out


def swing(a,b):
    """Shortest arc from one unit vector to the next."""
    v=np.cross(a,b)
    s=1.+a@b
    if s<1.e-5:
        raise ValueError("Ambiguous link rotation")
    x,y,z=v
    k=np.array([[0.,-z,y],[z,0.,-x],[-y,x,0.]])
    return np.eye(3)+k+k@k/s


def twist(axis,a,b):
    def reject(v):
        return unit(v-axis*(axis@v))
    left,right=reject(a),reject(b)
    return np.rad2deg(np.arctan2(np.cross(left,right)@axis,left@right))


def portion(r,t):
    return Rotation.from_rotvec(t*Rotation.from_matrix(r).as_rotvec()).as_matrix()


def key_link(part):
    if part.region=="Shoulders" and part.id.split("-")[1][:2] in ("S0","S1"):
        return "cap"
    if part.region in ("Shoulders","Upper arms","Elbows"):
        return "upper"
    if part.region=="Forearms":
        return "lower"
    if part.region=="Hands":
        return part.id.split("-")[1] if part.mount=="digit" else "palm"
    return None


class Pickup:
    """Rigid approximation for one wearer side from neutral to first lift."""
    def __init__(self,reg,mark,sign):
        self.reg,self.mark,self.sign=reg,mark,sign
        f=reg.fit
        frame=f.arm[sign]
        data=f.arm_info[SIDES[sign]]
        self.upperLength=data["upper_mockup"]
        self.lowerLength=data["lower_mockup"]
        self.start=frame[:3,3]
        self.axis=-frame[:3,2]
        self.elbow=self.start+self.axis*self.upperLength
        self.wrist=self.elbow+self.axis*self.lowerLength
        self.palm=hand_frame(f,sign)[:3,:3]
        self.grasp=key_pose(f,sign)
        self.rim=visor_rim(reg,mark,sign)
        self.contact=self.rim-np.array([0.,VISOR_PEEL,0.])
        self.mask=reg.parts[mark+"-H10"]
        yaw,tilt,roll,az=np.deg2rad(GRIP)
        self.az=az
        fingers=np.array([-sign*np.cos(yaw)*np.cos(tilt),np.sin(yaw)*np.cos(tilt),np.sin(tilt)])
        up=unit([0.,0.,1.]-fingers*fingers[2])
        dorsal=up*np.cos(roll)+sign*np.cross(fingers,up)*np.sin(roll)
        self.hand=np.column_stack((sign*np.cross(fingers,dorsal),dorsal,-fingers))
        self.mirror=np.array([1,sign,sign])
        self.hinge=sign*STEER

    def sample(self,distance,lift):
        sign=self.sign
        matrix=movement(self.reg,self.mask,lift)
        target=point(matrix,self.contact)-np.array([0.,distance,0.])
        wrist=target-self.hand@self.grasp["pick"]
        glove=joint(self.hand@self.palm.T,self.wrist,wrist)

        span=wrist-self.start
        length=norm(span)
        a,b=self.upperLength,self.lowerLength
        if not abs(a-b)<length<a+b:
            raise ValueError("Pinch outside tape arm envelope")
        axial=(a*a-b*b+length*length)/(2.*length)
        shaft=unit(span)
        outer=unit(np.array([sign,0.,0.])-shaft[0]*sign*shaft)
        free=outer*np.cos(self.az)+sign*np.cross(shaft,outer)*np.sin(self.az)
        elbow=self.start+shaft*axial+free*np.sqrt(max(0.,a*a-axial*axial))
        u=unit(elbow-self.start)
        v=unit(wrist-elbow)
        delta=swing(self.axis,u)
        # The neutral modeling axis is canted outward. Solve the mechanical
        # pitch separately from the angle between the two arm segments.
        cos_pitch=(u@v-self.axis[0]**2)/(1.-self.axis[0]**2)
        angle=np.rad2deg(np.arccos(np.clip(cos_pitch,-1,1)))
        flex=pitch(-angle,self.elbow)
        yaw=twist(u,delta@flex[:3,:3]@self.axis,v)
        upper=joint(delta,self.start)@hold(self.axis,yaw-self.hinge,self.start)
        lower=upper@hold(self.axis,self.hinge,self.elbow)@flex
        dorsal=lower[:3,:3]@self.palm[:,1]
        spin=twist(v,dorsal,swing(-self.hand[:,2],v)@self.hand[:,1])
        lower=lower@hold(self.axis,spin,self.elbow)
        if (norm(point(lower,self.wrist)-wrist)>.01 or
                norm(point(upper,self.elbow)-elbow)>.01):
            raise ValueError("Wrist or elbow does not meet its adjoining link")

        # Keep the cap separate from the moving rear socket S44 and S45.
        basis=trimesh.geometry.align_vectors(self.axis,u)[:3,:3]
        cap=joint(portion(basis,1.1107),self.start)
        cap=hold([0.,1.,0.],sign*12.082,self.start)@cap
        cap=hold(-cap[:3,2],sign*14.9879,self.start)@cap
        cap[:3,3]+=np.array(SEAT[self.mark])*[sign,1,1]
        return dict(cap=cap,upper=upper,lower=lower,palm=glove,mask=matrix,
                    angle=angle,spin=spin,lift=lift,openMm=distance)

    def stages(self,steps=RAISE):
        """Raise with the tab grip formed in free space, then approach.

        Also check the two separated finger movements with open and
        partially closed hands using the separate grip study.
        """
        end=self.sample(VISOR_PICKUP,0)
        rate=end["upper"][:3,:3]
        final=np.rad2deg(Rotation.from_matrix(rate).as_rotvec())
        guides=np.array(ARC+[(1.,*(final*self.mirror))])
        curve=CubicSpline(guides[:,0],guides[:,1:]*self.mirror)
        relative=end["lower"][:3,:3].T@end["palm"][:3,:3]
        cap_rot=rate.T@end["cap"][:3,:3]
        cap_offset=rate.T@(point(end["cap"],self.start)-self.start)
        lean,slide=SLIDE[self.mark]
        for t in np.arange(steps)/steps:
            driver=Rotation.from_rotvec(np.deg2rad(curve(t))).as_matrix()
            upper=joint(driver,self.start)
            flex=pitch(-end["angle"]*t,self.elbow)
            spin=hold(self.axis,end["spin"]*t,self.elbow)
            lower=upper@hold(self.axis,self.hinge*t,self.elbow)@flex@spin
            palm=lower@joint(portion(relative,t),self.wrist)
            arc=np.sin(np.pi*t)**2
            sweep=Rotation.from_rotvec(np.deg2rad(np.array(lean)*self.mirror*arc)).as_matrix()
            offset=driver@(cap_offset*t+np.array(slide)*[self.sign,1,1]*arc)
            cap=joint(driver@sweep@portion(cap_rot,t),self.start,self.start+offset)
            yield dict(stage=f"raise-{t:.4f}",cap=cap,upper=upper,lower=lower,palm=palm,
                       mask=np.eye(4),angle=end["angle"]*t,spin=end["spin"]*t,lift=0,openMm=None)
        stops=[(d,0) for d in np.arange(VISOR_PICKUP,0,-3.)]+[(0.,a) for a in range(VISOR_LIFT+1)]
        for i,(d,a) in enumerate(stops):
            yield dict(stage=f"pinch-{i:02}",**self.sample(d,a))
