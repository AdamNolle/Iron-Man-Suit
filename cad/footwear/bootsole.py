"""Tool-free TPU sole and closure construction for the optional footwear."""
from __future__ import annotations

import manifold3d as md
import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from footwear import manifold, outer_at, slab, sole_top, solid_shape, trimesh_solid

LAP_HALF = 7.5


def along_side(shape, y, side, inset):
    lo, hi = outer_at(shape, y)
    return np.array([lo+inset if side < 0 else hi-inset, y])


def rib_cut(shape, dim, top_y, t):
    lo, hi = outer_at(shape, top_y)
    edge = max(abs(lo),abs(hi))
    angle = t*5
    cut = Polygon([(-edge-8,top_y-angle-1), (0,top_y-1), (edge+8,top_y+angle-1),
                   (edge+8,top_y+angle+1), (0,top_y+1), (-edge-8,top_y-angle+1)])
    # Keep one narrow connected bed-contact spine. The two halves of each
    # groove stay open at the sides for dust removal by hand.
    drains=cut.difference(box(-3.7,top_y-9.,3.7,top_y+9.))
    return md.Manifold.batch_boolean([solid_shape(d,-2.,2.7) for d in drains.geoms],md.OpType.Add)


def stud(anchor, base):
    x,y = anchor
    # Under-head taper to print without support. Rounded load pad is well
    # inside the enclosed sleeve. Rail slots face away from the skin.
    rounds = [md.Manifold.cylinder(1.15, 5.0, 2.65, 36).translate((x,y,base-.45)),
              md.Manifold.cylinder(2.48, 2.65, 2.65, 36).translate((x,y,base+.69)),
              md.Manifold.cylinder(2.0, 2.65, 4.20, 36).translate((x,y,base+3.16)),
              md.Manifold.cylinder(.65, 4.20, 3.5, 36).translate((x,y,base+5.15))]
    return md.Manifold.batch_boolean(rounds, md.OpType.Add)


def soles(dim, shape, enclosed=False, roomier=False):
    length = dim.length
    seam = min(dim.bend-49, max(dim.instep_at+10, .49*length))
    half_lap = LAP_HALF
    loft = 16.8
    scissor = .55
    heel_shape = shape.intersection(box(-300,0,300,seam+half_lap))
    toe_shape = shape.intersection(box(-300,seam-half_lap,300,length+2))
    # Upper heel and lower toe overlap in the midfoot. A continuous perimeter
    # load path is supplied by one independent link along each side of the lap.
    # The ramp gives the heel shelf a supported rise during sole-down printing.
    rear_z = lambda x,y: loft*np.clip((y-(seam-half_lap))/(2*half_lap),0,1)
    front_z = lambda x,y: rear_z(x,y)-scissor
    # A fixed shoulder at the back of the overlap avoids nearly zero thickness.
    # Move the front edge away where the heel ramp is below its 2 mm lip.
    start = seam-half_lap+2.8*(2*half_lap)/loft
    toe_shape = toe_shape.intersection(box(-300,start,300,length+2))
    grade_start = seam-half_lap
    heel_rear = heel_shape.intersection(box(-300,0,300,grade_start+.10))
    heel_wedge = heel_shape.intersection(box(-300,grade_start,300,seam+half_lap))
    top = lambda x,y: sole_top(dim,y)
    floor = lambda x,y: np.zeros_like(y)
    heel = manifold(slab(heel_rear,floor,top)) + manifold(slab(heel_wedge,rear_z,top))
    boundary = seam+half_lap
    toe_tongue = toe_shape.intersection(box(-300,start,300,boundary+.83))
    toe_body = toe_shape.intersection(box(-300,boundary+.65,300,length+2))
    front = (manifold(slab(toe_tongue, floor, front_z)) +
             manifold(slab(toe_body, floor, lambda x,y: sole_top(dim,y))))
    cuts = [rib_cut(shape,dim,y,(-1)**i) for i,y in enumerate(np.arange(17,length-10,12))
            if abs(y-seam)>19]
    # Shorter blind grooves at the actual trainer bend station lighten the sole.
    # No slit divides the toe below the wearer.
    cuts += [rib_cut(shape,dim,dim.bend+dy,0) for dy in (-6,0,6)]
    cut = md.Manifold.batch_boolean(cuts, md.OpType.Add)
    heel,front = heel-cut,front-cut
    supports = {'heel':[], 'instep':[], 'toeRear':[], 'toeFront':[], 'toeSling':[],
                'joinHeel':[], 'joinToe':[]}
    seats=[('heel',(.17 if enclosed else .21)*length,5.7),('instep',seam-31,3.7 if roomier else 5.7),
           ('joinHeel',seam-15.7,5.6),('joinToe',seam+21.5,5.6),('toeRear',dim.bend+15,1.9 if roomier else 5.7),
           ('toeFront',length-(40 if enclosed else 36),2.6 if roomier else 5.7),
           ('toeSling',length-(23 if enclosed else 19),5.7)]
    if enclosed:
        seats += [('quarterRear',.26*length,5.7),('quarterFront',min(dim.bend-16,seam+35.),5.7)]
        supports.update(quarterRear=[],quarterFront=[])
    for side in (-1,1):
        for name, y, inset in seats:
            location = along_side(shape, y, side, inset)
            supports[name].append(location)
            shape_stud = stud(location, sole_top(dim,y))
            if name in ('heel','instep','joinHeel','quarterRear'):
                heel += shape_stud
            else:
                front += shape_stud
    return {'heel-sole':trimesh_solid(heel),'toe-sole':trimesh_solid(front)}, supports, seam


def hole(centre, capture=5.55, opening=8.85, direction=1):
    u,v = centre
    a = Point(u,v).buffer(capture/2, quad_segs=12)
    b = Point(u+direction*4.4,v).buffer(opening/2, quad_segs=12)
    return a.union(b).union(box(min(u,u+direction*4.4),v-capture/2,
                               max(u,u+direction*4.4),v+capture/2)).buffer(.0)


def strap(span, width, teeth, name, relief=False):
    # Two small capture seats hold each lug under tension. The pull tab extends
    # past the entry bulb so hands can unhook one side while sitting.
    if span < 35:
        raise ValueError(f'{name} span too short for separated closure holes')
    adjust = 14.0
    end = span+adjust*(teeth-1)
    outside = box(-8,-width/2,end+8.,width/2).buffer(-2.5).buffer(2.5)
    if relief:
        from shapely.affinity import scale
        notch=scale(Point(span*.36,width/2+1.2).buffer(1.,quad_segs=24),12.,5.0)
        notch2=scale(Point(span*.64,width/2+1.2).buffer(1.,quad_segs=24),12.,5.0)
        outside=outside.difference(notch.union(notch2))
    cutouts = [hole((0.,0.))]
    for q in range(teeth):
        u = span+q*adjust
        cutouts.append(hole((u,0.),direction=-1))
    shape = outside.difference(unary_union(cutouts))
    return trimesh_solid(solid_shape(shape,0.,2.4)), shape


def band_paths(dim, anchors, enclosed=False, roomier=False):
    paths = {}
    t = np.linspace(0,1,21)
    for key, station in (('fore-band-rear','toeRear'),('fore-band-front','toeFront'),('instep-band','instep')):
        lo,hi = anchors[station]
        y = lo[1]
        clearance = sole_top(dim,y)
        A = (max(25.,min(78.,(.69 if enclosed else .56)*(dim.instep-clearance))) if station=='instep'
             else max(10.,dim.toe-clearance-12.))
        xr = lo[0]+(hi[0]-lo[0])*t
        arc=np.sin(np.pi*t).clip(0.,1.)
        if enclosed and station=='instep':
            # The soft band uses the longer setting and routes forward over
            # the tongue instead of spanning the widest part of the ankle.
            if roomier:
                shoulder=17.2*np.sin(2*np.pi*t)**2*arc**.30
                center=np.c_[xr,y+18.5*arc,clearance+.75+(A+6.7)*arc**.76+shoulder]
            else:
                center=np.c_[xr,y+13.*arc,clearance+.75+A*arc**.94]
        else:
            center=np.c_[xr,np.full_like(t,y),clearance+.75+A*arc**1.36]
        paths[key] = (center,22.,3,False)
    for key, station, heel in (('heel-sling','heel',True),('toe-sling','toeSling',False)):
        lo,hi = anchors[station]
        rung = np.array([lo,lo+[-2.,0.],[(lo[0]+hi[0])*.27,9. if heel else dim.length-8.],hi+[2.,0.],hi])
        z = sole_top(dim,lo[1])+.75+np.array([0.,4.,21. if heel else 13.,4.,0.])
        paths[key] = (np.column_stack([rung,z]),29. if heel else 25.,3,True)
    for i, hand in enumerate(('medial','lateral')):
        xy=np.array([anchors[key][i] for key in ('joinHeel','joinToe')])
        z=sole_top(dim,xy[:,1])+.75
        paths[hand+'-seam-link'] = (np.column_stack([xy,z]),18.,1,False)
    return paths


def path_width(points):
    ts=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
    blend=PchipInterpolator(ts,points,axis=0)(np.linspace(0,ts[-1],240))
    return float(np.linalg.norm(np.diff(blend,axis=0),axis=1).sum())


def upper(dim, anchors, enclosed=False, roomier=False):
    records, layouts = {}, {}
    for key, (points, width, choices, _) in band_paths(dim,anchors,enclosed=enclosed,roomier=roomier).items():
        span = path_width(points)
        length = span * .972 - 14. if choices > 1 else span
        records[key],layouts[key] = strap(length, width, choices, key,relief=roomier and key=='instep-band')
    return records,layouts
