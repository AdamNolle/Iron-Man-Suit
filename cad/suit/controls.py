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


@dataclass
class Pull:
    cord: np.ndarray
    sleeve: np.ndarray
    tail: np.ndarray
    length: float
    wrap: float
    lever: float
    bend: float


def route(fit,opening,deg):
    x,y,z=fit.pivot
    angle=-math.radians(deg)
    cosine,sine=math.cos(angle),math.sin(angle)
    R=np.array([[cosine,-sine],[sine,cosine]])
    # Short knot tails are omitted. Leave free lead on the appropriate side of each eye.
    A=R@np.array([-80.,3.8 if opening else -4.25])
    P=np.array([42.,42.] if opening else [-42.,-48.])
    h=-134. if opening else -122.
    direction=-1 if opening else 1
    # 11 mm roller OD and 2 mm cord, with 0.15 drawing relief. This produces
    # tangent leads on the same roller face throughout the motion.
    r=6.65
    if opening:
        E=np.array([299-x,144-y])
        controls=np.array([[299,144],[288,120],[254,89],[235,46],[229,-46],[204,-110],
                           [168,-152],[137,-159]],dtype=float)-[x,y]
    else:
        E=np.array([244-x,78-y])
        controls=np.array([[244,78],[261,53],[259,-6],[234,-58],[208,-105],[170,-140]],
                          dtype=float)-[x,y]
    def angle_to(a,sign):
        delta=a-P
        return math.atan2(delta[1],delta[0])+sign*math.acos(r/np.linalg.norm(delta))
    start=angle_to(A,direction)
    finish=angle_to(E,-direction)
    wrap=((finish-start)*direction)%(2*math.pi)
    if wrap>math.pi or wrap<.05:
        raise ValueError("Cord lifts off its roller or crosses itself.")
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
    # Last section from sleeve mouth to the underside of the fabric pull tab.
    # Stored position only. Put surplus in a separate soft keeper per line.
    grip=np.array([125.,-195.,-117.] if opening else [163.,-181.,-110.])
    grip[:2]-=[x,y]
    mouth=z_plane(path(ts))[-1]
    end=grip-6*trimesh.unitize(grip-mouth)
    tail=np.linspace(mouth,end,12)
    return Pull(z_plane(cord),z_plane(path(ts)),tail,float(length),math.degrees(wrap),float(lever),1/float(k.max()))


def tube(pull):
    # One indexed model per cable assembly. The continuous outer jacket changes
    # diameter only at the fixed throat; each annular band is perpendicular to
    # the local path, not a separate loose cylinder.
    vertices=np.vstack([pull.cord,pull.sleeve[1:],pull.tail[1:]])
    diff=trimesh.unitize(np.diff(vertices,axis=0))
    tangents=trimesh.unitize(np.vstack([diff[0],diff[1:]+diff[:-1],diff[-1]]))
    cross=trimesh.unitize(np.column_stack([tangents[:,1],-tangents[:,0],np.zeros(len(tangents))]))
    up=np.cross(cross,tangents)
    radial=np.r_[np.ones(len(pull.cord)),np.full(len(pull.sleeve)-1,3.),np.ones(len(pull.tail)-1)]
    n=16
    angles=np.linspace(0,2*math.pi,n,endpoint=False)
    rings=vertices[:,None,:]+radial[:,None,None]*(
        cross[:,None,:]*np.cos(angles)[None,:,None]+up[:,None,:]*np.sin(angles)[None,:,None][None,:,None])
    a=np.arange((len(vertices)-1)*n)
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


def cord_mesh(fit,piece,angle):
    return tube(route(fit,piece.id.startswith("C-G71"),angle)).apply_transform(
        frame(fit,1 if piece.side=="left" else -1))


def build_pulls(reg,sign):
    reg.group("Entry",sign=sign,matrix=frame(reg.fit,sign),move="cord",mount="cord")
    for opening in (True,False):
        label="Opening line" if opening else "Closing line"
        reg.add("G71" if opening else "G72",label+" and guide sleeve","Amber" if opening else "Steel",
                tube(route(reg.fit,opening,0)),printable=False)
