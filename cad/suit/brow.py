"""Hand-held lift yokes, with a peel-away pad against the back of either H10.

The axis is shared with the kinematic study. Each hand has one red fixed
support, one dark moving strap and a printed pin with a removable fork. No detent or powered drive.
"""
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon

from fitting import SIDES, transform_matrix

BOSS = 5.6
BORE = 4.1


def footprint(mount, origin, cap):
    # Conform to the wall of the real tessellated shell, in pivot coordinates.
    # Tangential pad dimensions differ from their projections in the XZ plane.
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    xs = np.linspace(8,28,11) if cap else np.linspace(3,22.6,11)
    zs = np.linspace(-3,7.5,11) if cap else np.linspace(-65,-43,12)
    X,Z = np.meshgrid(xs,zs)
    side = 1 if cap else -1
    o = np.column_stack((X.ravel(),np.full(X.size,-55.*side),Z.ravel()))
    pts,i,_ = RayMeshIntersector(mount).intersects_location(
        o+origin, np.tile((0,side,0),(X.size,1)), multiple_hits=False)
    if len(i) != X.size:
        raise ValueError("The brow does not cover the full pad. Review helmet height.")
    y = np.empty(X.size)
    y[i] = pts[:,1]-origin[1]
    # Leave room for the compliant layer. Cap is steep so its offset along Y is larger.
    y -= side*(2.65 if cap else 2.2)
    t = -4.0 if cap else 3.2
    a = np.column_stack((X.ravel(),y,Z.ravel()))
    n = len(a)
    g = np.arange(n).reshape(X.shape)
    faces=[]
    for row in range(len(zs)-1):
        for col in range(len(xs)-1):
            p=int(g[row,col])
            q=p+len(xs)
            faces.extend([[p,p+1,q+1],[p,q+1,q]])
    border=np.r_[g[0,:-1],g[:-1,-1],g[-1,:0:-1],g[:0:-1,0]]
    all_faces = faces + (np.array(faces)[:,::-1]+n).tolist()
    for p,q in zip(border,np.roll(border,-1)):
        all_faces.extend([[p,p+n,q+n],[p,q+n,q]])
    pad = trimesh.Trimesh(np.vstack([a,a+[0,t,0]]), all_faces, process=False)
    if pad.volume<0: pad.invert()
    if not pad.is_volume: raise ValueError("Invalid pad skin")
    return pad


def link(mount,origin,cap):
    # Looking along the hinge. Fastener centers coincide with the CAD rotation axis.
    shape=Point(0,0).buffer(BOSS,quad_segs=20)
    if cap:
        arm=[(0,-4.8),(5,-4.2),(10,-2),(13,2.25),(3,4.65),(0,4.9)]
    else:
        arm=[(-3,0),(-1.5,-8),(-2.2,-26),(-2.,-28),(-3.2,-34),(-3.6,-46.5),
             (-.25,-46.5),(.95,-34),(1.82,-28),(3.33,-18),(4.45,-9),(5.35,0)]
    # Add one axial thrust face per piece, coplanar with the flat edge of its pad.
    outline=shape.union(Polygon(arm)).difference(Point(0,0).buffer(BORE/2,quad_segs=16))
    mesh=trimesh.creation.extrude_polygon(outline,7,engine="earcut")
    mesh.apply_transform([[0,0,1,8 if cap else 15.6],[1,0,0,0],[0,1,0,0],[0,0,0,1]])
    pad=footprint(mount,origin,cap)
    result=trimesh.boolean.union([mesh,pad],engine="manifold")
    if not result.is_volume or result.body_count!=1:
        raise ValueError(f"Disconnected brow yoke {cap=}")
    return result


def printed_pin():
    """A straight journal can actually pass through the pair of 4.1 mm bores."""
    # Model directly from the shared pivot origin. Head-down printing leaves
    # only a 0.4 mm radial ledge on the clip groove. No hidden thrust collar.
    profile=np.array([(0,3.6),(1.18,3.6),(1.75,4.17),(1.75,5.65),
                      (1.35,5.65),(1.35,7.85),(1.75,7.85),(1.75,22.9),
                      (4.65,22.9),(5,23.25),(5,25.1),(0,25.1)])
    pin=trimesh.creation.revolve(profile,sections=64)
    pin.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[0,1,0]))
    if not pin.is_volume or pin.body_count!=1:
        raise ValueError("Printed hand pin must be one solid")
    return pin


def printed_retainer():
    """Radially fitted fork. The throat spreads over the neck, never the shaft."""
    # A captive soft leash runs through the round hole in the tail, off the
    # pivot. The free ends with a short ramp ease the 2.7 mm neck into the seat.
    pad=Polygon([(-3.55,-8),(-2,-9.5),(2,-9.5),(3.55,-8),
                 (3.55,3.6),(2.1,3.6),(1.22,1.98),(1.22,1.24),
                 (1.55,.66),(1.55,0),(-1.55,0),(-1.55,.66),
                 (-1.22,1.24),(-1.22,1.98),(-2.1,3.6),(-3.55,3.6)])
    pad=pad.buffer(-.32,join_style="mitre").buffer(.32,quad_segs=5)
    outline=pad.difference(Point(0,0).buffer(1.55,quad_segs=20)).difference(
            Point(0,-6.15).buffer(1.65,quad_segs=20))
    clip=trimesh.creation.extrude_polygon(outline,1.6,engine="earcut")
    clip.apply_translation((0,0,-.8))
    clip.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2,[0,1,0]))
    clip.apply_transform(trimesh.transformations.rotation_matrix(np.pi,[1,0,0]))
    clip.apply_translation((6.75,0,0))
    if not clip.is_volume or clip.body_count!=1:
        raise ValueError("Printed hand retainer must be one solid")
    return clip


def build_yokes(reg):
    origin=np.array(reg.visor_axis,dtype=float)
    fixed=link(reg.parts["C-H04-L"].mesh,origin,True)
    moving=link(reg.parts["46-H10"].mesh,origin,False)
    axle=printed_pin()
    retainer=printed_retainer()
    for sign in SIDES:
        for code,name,color,move,mount,template in (
            ("H31","Fixed brow support","Garnet","","crown-pivot",fixed),
            ("H32","Peel-away visor arm","Carbon","visor","lift-arm",moving),
            ("H33","Printed hand pin","Pewter","","hand-pin",axle),
            ("H34","Tethered fork retainer","Carbon","","hand-pin",retainer)):
            reg.group("Helmet",sign=sign,move=move,mount=mount,matrix=transform_matrix(origin,side=sign))
            piece=reg.add(code,name,color,template.copy(),printable=True)
            if template is fixed or template is moving:
                # H31 builds from local X=8 and H32 from X=22.6. Both bores print vertically.
                theta=(-1 if template is fixed else 1)*sign*np.pi/2
                piece.metadata["print_datum"]=trimesh.transformations.rotation_matrix(theta,[0,1,0])
            elif template is axle:
                piece.metadata["print_datum"]=trimesh.transformations.rotation_matrix(sign*np.pi/2,[0,1,0])
            elif template is retainer:
                piece.metadata["print_datum"]=trimesh.transformations.rotation_matrix(sign*np.pi/2,[0,1,0])
