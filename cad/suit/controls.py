"""Tangential pull geometry for a passive, guarded, two-hand rear opening.

All construction uses one hinge frame (X outboard, Y rearward, Z up).
'Open' and 'close' have separate tapes, guides and soft liners. No powered
actuation. Geometry does not predict friction, flex, force or safe release.
"""
import math
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import CubicSpline
import trimesh

from fitting import transform_matrix


TAB_YAW=29.
# Sign-independent hinge frame, paired with guide() in cad/hand/Rear.scad.
GUIDE_POST={True:(42.,42.),False:(-23.,-47.)}
# Tab face center in the local stationary module before mirroring. Z shares
# the rear-axis datum. The two real OpenSCAD eyes sit above this point.
from tailor import RAIL,PAD,suspend
TABS={True:suspend((125.,-193.,-98.)),False:suspend((163.,-179.,-91.))}


def tab_vectors(opening):
    yaw=math.radians(TAB_YAW)
    base=np.asarray(TABS[opening])
    normal=np.array([math.sin(yaw),-math.cos(yaw),0.])
    up=np.array([0.,0.,1.])
    return base,normal,up


def thread_tab(x,y,opening,mouth,draw):
    """Parked/extended tail through both eyes, with the tie at the back."""
    base,out,up=tab_vectors(opening)
    tab=base-[x,y,0]+draw*out
    seat=tab+18*up
    height=3.2 if opening else 2.45
    # Ease the stationary lead into the low aperture normal to its face.
    # The first bore, the outside U return and second bore are one path.
    b=seat-4.8*out
    ctrl=seat-12*out
    free=np.vstack((np.linspace(mouth,ctrl,9)[:-1],np.linspace(ctrl,b,4)))
    cap=height+1.3
    floor=b+4.8*out
    a=np.linspace(0,math.pi,19)
    turn=(floor+(cap+3*np.sin(a))[:,None]*out+(3-3*np.cos(a))[:,None]*up)
    loop=np.vstack((floor,turn,seat+6*up,seat+6*up-7.*out))
    return free,loop


def horn_end(A,R,opening,h):
    """Return through the moving G02 eye and allow for a back-side tie."""
    direction=1. if opening else -1.
    first=R.T@A
    # The straight centerline extends past the inside face. The 2 mm
    # cord changes direction only after the exterior of the horn.
    inner=-2.75 if opening else 2.25
    back=R@np.array([-80.,inner-direction*3.5])
    front=R@np.array([-80.,first[1]-direction*1.4])
    return np.array([[*back,h],[*front,h]])


@dataclass
class Pull:
    cord: np.ndarray
    sleeve: np.ndarray
    tail: np.ndarray
    loop: np.ndarray
    horn: np.ndarray
    length: float
    wrap: float
    lever: float
    bend: float

    @property
    def draw_vector(self):
        """Straight variable segment up to the eased approach to the eye."""
        return self.tail[-4]-self.tail[0]

    @property
    def lead_to_tab(self):
        return float(np.linalg.norm(self.draw_vector)+np.linalg.norm(self.loop[0]-self.tail[-4]))

    @property
    def extra_stock(self):
        horn=np.vstack((self.horn,self.cord[:1]))
        return sum(float(np.linalg.norm(np.diff(line,axis=0),axis=1).sum()) for line in (horn,self.loop))

    def hand_draw(self,stroke,opening):
        """Translate the grip along its normal until the moving lead is taut."""
        direction=tab_vectors(opening)[1]
        lead=self.draw_vector
        projection=float(lead@direction)
        return math.sqrt(projection**2+stroke**2+2*np.linalg.norm(lead)*stroke)-projection


def route(fit,opening,deg,draw=0.):
    x,y,z=fit.pivot
    angle=-math.radians(deg)
    cosine,sine=math.cos(angle),math.sin(angle)
    R=np.array([[cosine,-sine],[sine,cosine]])
    # Knot bulks and final loose ends require a separate physical mockup.
    A=R@np.array([-80.,3.8 if opening else -4.25])
    P=np.array(GUIDE_POST[opening])
    h=-134. if opening else -122.
    direction=-1 if opening else 1
    # 11 mm post OD and 2 mm cord, with 0.15 drawing relief. This produces
    # tangent leads on the same post face throughout the motion.
    r=6.65
    if opening:
        E=np.array([299-x,144-y])
        controls=np.array([[299,144],[288,120],[254,89],[235,46],[229,-46],[204,-110],
                           [168,-152],[137,-159]],dtype=float)-[x,y]
    else:
        E=np.array([249-x,92-y])
        controls=np.array([[249,92],[263,24],[255,-6],[234,-58],[208,-105],[170,-140]],
                          dtype=float)-[x,y]
    E+=RAIL
    blend=np.clip((-controls[:,1]-y-65.)/82.,0,1)
    controls+=RAIL+blend[:,None]*(PAD-RAIL)
    def angle_to(a,sign):
        delta=a-P
        return math.atan2(delta[1],delta[0])+sign*math.acos(r/np.linalg.norm(delta))
    start=angle_to(A,direction)
    finish=angle_to(E,-direction)
    wrap=((finish-start)*direction)%(2*math.pi)
    if wrap>math.pi or wrap<.05:
        raise ValueError("Cord lifts off its post or crosses itself.")
    theta=start+direction*np.linspace(0,wrap,24)
    arc=P+r*np.column_stack([np.cos(theta),np.sin(theta)])
    u=arc[0]-A
    v=E-arc[-1]
    lever=direction*(A[0]*u[1]-A[1]*u[0])/np.linalg.norm(u)
    if lever<15:
        raise ValueError("Poor mechanical advantage in one pull direction.")
    length=np.linalg.norm(u)+wrap*r+np.linalg.norm(v)
    cord=np.vstack((A,arc,E))
    # Smooth textile channels to the two distinct front tabs.
    dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(controls,axis=0),axis=1))]
    path=CubicSpline(dist,controls,axis=0,bc_type=((1,v/np.linalg.norm(v)),"natural"))
    ts=np.linspace(0,dist[-1],85)
    d1,d2=path(ts,1),path(ts,2)
    k=np.abs(d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1])/np.linalg.norm(d1,axis=1)**3
    def z_plane(line):
        return np.column_stack([line,np.full(len(line),h)])
    tail,loop=thread_tab(x,y,opening,z_plane(path(ts))[-1],draw)
    horn=horn_end(A,R,opening,h)
    return Pull(z_plane(cord),z_plane(path(ts)),tail,loop,horn,float(length),math.degrees(wrap),float(lever),1/float(k.max()))


def tube(pull,*,free_end=False):
    # One indexed model per cable assembly. The continuous outer jacket changes
    # diameter only at the fixed throat; each annular band is perpendicular to
    # the local path, not a separate loose cylinder.
    vertices=np.vstack([pull.horn,pull.cord,pull.sleeve[1:],pull.tail[1:],pull.loop])
    diff=trimesh.unitize(np.diff(vertices,axis=0))
    tangents=trimesh.unitize(np.vstack([diff[0],diff[1:]+diff[:-1],diff[-1]]))
    # Parallel transport carries circular sections around the vertical tab
    # return without a singularity. Invent no twist at the change in plane.
    first=np.array([tangents[0,1],-tangents[0,0],0.])
    first/=np.linalg.norm(first)
    cross=np.empty_like(tangents)
    cross[0]=first
    for i,(a,b) in enumerate(zip(tangents,tangents[1:])):
        v=cross[i]
        c=1.+a@b
        if c<1e-5:raise ValueError("Backtracking cord segment")
        cross[i+1]=v-(v@b)/c*(a+b)
    up=np.cross(cross,tangents)
    radial=np.r_[np.ones(len(pull.horn)+len(pull.cord)),np.full(len(pull.sleeve)-1,3.),np.ones(len(pull.tail)+len(pull.loop)-1)]
    n=16
    angles=np.linspace(0,2*math.pi,n,endpoint=False)
    rings=vertices[:,None,:]+radial[:,None,None]*(
        cross[:,None,:]*np.cos(angles)[None,:,None]+up[:,None,:]*np.sin(angles)[None,:,None])
    if free_end:
        # Same transport and tip faces as the complete cord. Cap two
        # segments inside the stationary sleeve for the draw sweep only.
        rings=rings[-(len(pull.loop)+len(pull.tail)+2):]
    a=np.arange((len(rings)-1)*n)
    b=a-a%n+(a%n+1)%n
    edges=np.vstack([np.c_[a,b,b+n],np.c_[a,b+n,a+n]])
    q=np.arange(1,n-1)
    ends=np.c_[np.zeros_like(q),q,q+1]
    mesh=trimesh.Trimesh(rings.reshape(-1,3),np.vstack([edges,ends[:,::-1],ends+len(a)]),process=False)
    if mesh.volume<0:
        mesh.invert()
    if not mesh.is_volume:
        raise ValueError("Non-manifold cord path")
    return mesh


def frame(fit,sign):
    x,y,z=fit.pivot
    return transform_matrix((x*sign,y,z),side=sign)


def cord_mesh(fit,piece,angle,draw=0.):
    return tube(route(fit,piece.id.startswith("C-G71"),angle,draw)).apply_transform(
        frame(fit,1 if piece.side=="left" else -1))


def build_pulls(reg,sign):
    reg.group("Entry",sign=sign,matrix=frame(reg.fit,sign),move="cord",mount="cord")
    for opening in (True,False):
        label="Opening line" if opening else "Closing line"
        reg.add("G71" if opening else "G72",label+" and guide sleeve","Amber" if opening else "Steel",
                tube(route(reg.fit,opening,0)),printable=False)
