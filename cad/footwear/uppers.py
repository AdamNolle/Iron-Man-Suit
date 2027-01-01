"""Enclosed TPU upper, formed directly from the same flat printable patterns."""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.affinity import rotate
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
import trimesh

from bootsole import band_paths, hole, soles, upper
from footwear import Dimensions, envelope, outer_at, slab, sole_top
from layout import worn_band


IDS = {'heel-sole':'WF01','toe-sole':'WF02','vented-toe-vamp':'WF10','heel-cup':'WF11',
       'medial-quarter':'WF12','lateral-quarter':'WF13','instep-band':'WF14',
       'medial-seam-link':'WF15','lateral-seam-link':'WF16','toe-bumper':'WF17'}
THICKNESS = {'toe':1.60,'heel':1.80,'quarter':1.65}


def arclen(points):
    return np.r_[0.,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]


def unit(vector):
    return vector/np.maximum(1e-9,np.linalg.norm(vector,axis=-1,keepdims=True))


def contour_surface(layout, wrap, thickness):
    from patterns import _boundary_loops, _lscm
    flat=slab(layout,lambda x,y:np.zeros_like(x),lambda x,y:np.full_like(x,thickness))
    flat_copy=flat.copy()
    uv=flat.vertices[:,:2]
    xy=wrap(uv[:,0],uv[:,1])
    u=wrap(uv[:,0]+.025,uv[:,1])-wrap(uv[:,0]-.025,uv[:,1])
    v=wrap(uv[:,0],uv[:,1]+.025)-wrap(uv[:,0],uv[:,1]-.025)
    normal=unit(np.cross(u,v))
    # Some mirrored strip layouts intentionally have their outer side along
    # the opposite normal. Orient the thin stock using the wrap's flange.
    inside=float(normal[np.argmin(uv[:,1]),2])<-.25
    if inside:
        normal *= -1
    flat.vertices=xy+normal*flat.vertices[:,2:3]
    n=int(flat_copy.metadata['inner_count'])
    faces=np.asarray(flat_copy.metadata['uv_faces'])
    mid=(flat.vertices[:n]+flat.vertices[n:2*n])/2
    flat_uv=_lscm(mid,faces)
    def signed_area(chart):
        triangles=chart[faces]
        u2,v2=triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]
        return u2[:,0]*v2[:,1]-u2[:,1]*v2[:,0]
    orient=signed_area(flat_uv)
    if np.median(orient)<0:
        flat_uv[:,1]*=-1
        orient*=-1
    authoring=uv[:n]
    source_area=signed_area(authoring)
    loop_ids=_boundary_loops(faces)
    f0=flat_uv-flat_uv.mean(axis=0)
    source=authoring-authoring.mean(axis=0)
    l, _, r=np.linalg.svd(f0.T@source)
    aligned=f0@(l@r)
    # An articulated TPU pattern may distribute a little forming strain.
    # Keep the print pattern globally orientation-preserving and retain an
    # independently reported strain value instead of preserving a flipped fit.
    blend=1.
    for weight in np.linspace(1.,0.,31):
        chart=weight*aligned+(1-weight)*source
        orient=signed_area(chart)
        if np.min(orient/source_area)>.001:
            loops=[(np.asarray(uv[which]),np.asarray(chart[which])) for which in loop_ids]
            perimeter=sorted((Polygon(loop) for _,loop in loops),key=lambda q:-q.area)
            boundary=Polygon(perimeter[0].exterior.coords,[p.exterior.coords for p in perimeter[1:]])
            if not boundary.is_valid or abs(float(orient.sum())*.5-boundary.area)>.002:
                continue
            flat_uv=chart
            blend=float(weight)
            break
    else:
        raise ValueError('Unrolling the TPU surface folds the cutting pattern')
    flat_copy.vertices[:n,:2]=flat_uv
    flat_copy.vertices[n:2*n,:2]=flat_uv
    strain=[]
    tri0=flat_copy.triangles
    tri1=flat.triangles
    select=tri0[:,:,2].max(axis=1)<1e-5
    of=(tri0[select,1:,:2]-tri0[select,:1,:2]).transpose((0,2,1))
    after=(tri1[select,1:]-tri1[select,:1]).transpose((0,2,1))
    safe=(np.abs(np.linalg.det(of))>.03)&(np.linalg.norm(of,axis=1).min(axis=1)>.20)
    singular=np.linalg.svd(after[safe] @ np.linalg.inv(of[safe]),compute_uv=False)
    strain={'faceCount':int(len(singular)),'unrollBlend':round(blend,3),
            'maxStretchPct':round(float(100*(singular[:,0].max()-1)),2),
            'stretch99Pct':round(float(100*(np.percentile(singular[:,0],99)-1)),2),
            'stretch95Pct':round(float(100*(np.percentile(singular[:,0],95)-1)),2),
            'shrink05Pct':round(float(100*(1-np.percentile(singular[:,1],5))),2)}
    return flat_copy,flat,strain,loops


def clean_geometry(outside, openings):
    layout=outside.difference(unary_union(openings))
    if not layout.is_valid or layout.geom_type!='Polygon':
        raise ValueError('One enclosing TPU sheet per part is required')
    return layout


def capsule(u,v,length,width,angle=0.):
    # Round ends with a capsule of the given overall width.
    from shapely.geometry import LineString
    middle=LineString([(u-length/2+width/2,v),(u+length/2-width/2,v)])
    return rotate(middle.buffer(width/2,quad_segs=7),angle,origin=(u,v))


def toe_vamp(dim, shape, seats, seam, roomier=False):
    low=seam-33.
    tip=dim.length-10.2
    stations=np.linspace(low,tip,240)
    registers=np.array([seats['toeRear'],seats['toeFront']])
    measured_y=registers[:,0,1]
    centres=registers.mean(axis=1)[:,0]
    widths=np.ptp(registers[:,:,0],axis=1)
    length=float(np.diff(measured_y)[0])
    rise=max(17.,dim.toe-sole_top(dim,dim.bend)-8.0)
    zreg=sole_top(dim,measured_y)+.73
    frac=np.linspace(0.,1.,121)
    sin=np.sin(np.pi*frac)**1.3

    def curves(y):
        y=np.clip(np.atleast_1d(y),low,tip)
        s=(y-measured_y[0])/length
        center=(centres[0]+s*(centres[1]-centres[0]))
        width=widths[0]+s*(widths[1]-widths[0])
        elev=rise*width/widths[0]
        x=center[:,None]+width[:,None]*(frac-.5)
        z=(zreg[0]+s*(zreg[1]-zreg[0]))[:,None]+elev[:,None]*sin
        delta=np.sqrt(np.diff(x,axis=1)**2+np.diff(z,axis=1)**2)
        u=np.c_[np.zeros(len(x)),np.cumsum(delta,axis=1)]
        u-=u[:,-1:]*.5
        return x,z,u

    def wrap(u,y):
        y=np.clip(np.asarray(y),low,tip)
        x,z,l=curves(y)
        pos=[]
        for k,p in enumerate(u):
            q,r=l[k,0],l[k,-1]
            w=np.interp(p,l[k],x[k])+min(0.,p-q)+max(0.,p-r)
            h=np.interp(p,l[k],z[k])
            pos.append((w,y[k],h))
        points=np.array(pos)
        # Free toe edge sits inside the independently mounted bumper. This
        # leaves a positive sheet stack without moving either roof stud row.
        from fitting import smoothstep
        taper=smoothstep((y-(dim.length-34.))/8.)
        points[:,0]*=1.-.15*taper
        points[:,2]-=1.5*taper
        mid_foot=smoothstep(1.-np.abs(y-(dim.instep_at+10.))/79.)
        width_ratio=(np.abs(u)/np.maximum(.5,l[:,-1])).clip(0.,1.)
        points[:,2]+=15.0*mid_foot*(1.-width_ratio**2)**1.40
        return points

    _,_,u=curves(stations)
    raw_half=u[:,-1]
    # Narrow flexible instep tongue flares into the closed forefoot. It slides
    # under the side quarters as the forefoot bends. Slots start well forward
    # of the bend, leaving the entire proximal tongue free to flex.
    tongue=np.interp(stations,[low,low+7,dim.bend-17,dim.bend+5,dim.bend+12,dim.length-24.,tip],
                   [.48,.57,.63,.81,1.,1.,.75])
    wing=np.interp(stations,[low,dim.bend+7,dim.bend+15,dim.length-35.,dim.length-28.,tip],
                   [0.,0.,6.8,6.8,-6.2,-6.2])
    wide=raw_half*tongue+wing
    outside=Polygon(np.r_[np.c_[-wide,stations],np.c_[wide,stations][::-1]])
    outside=outside.buffer(-1.2,quad_segs=6).buffer(1.2,quad_segs=6)
    cuts=[]
    lugs=[]
    for family in ('toeRear','toeFront'):
        for j,anchor in enumerate(seats[family]):
            y=float(anchor[1])
            _,_,u=curves([y])
            at=float(u[0,0 if j==0 else -1])
            direction=1 if j==0 else -1
            opening=hole((at,y),capture=5.85,opening=9.18,direction=direction)
            shift=np.array([direction*4.4,0.])
            if roomier:
                opening=rotate(hole((at,y),capture=6.35,opening=10.45,direction=direction),
                               90.*direction,origin=(at,y))
                shift=np.array([0.,4.4])
            # Flare only the neighborhood of each exact seat. This avoids
            # adding an oversized flange to the rest of the rounded toe.
            if not outside.buffer(-1.4).contains(opening):
                outside=outside.union(opening.buffer(1.8)).buffer(.6).buffer(-.6)
            cuts.append(opening)
            lugs.append((family,j,at,y,anchor,shift))
    core=outside.buffer(-7.0)
    for y in np.arange(dim.bend+18,dim.length-10,12.5):
        for x in (-23.,-11.5,0.,11.5,23.):
            vent=capsule(x,y,8.5,3.1,angle=np.sign(x)*12)
            if core.contains(vent) and not any(c.distance(vent)<2.7 for c in cuts):
                cuts.append(vent)
    pattern=clean_geometry(outside,cuts)
    flat,form,strain,loops=contour_surface(pattern,wrap,THICKNESS['toe'])
    return flat,form,strain,lug_report(lugs,wrap,loops),len(cuts)-len(lugs)


class Wall:
    def __init__(self,dim,xy,orientation=1,quarter=None):
        parameter=arclen(xy)
        curve=PchipInterpolator(parameter,xy,axis=0)
        sample=curve(np.linspace(0.,parameter[-1],200))
        by_arc=arclen(sample)
        self.length=float(by_arc[-1])
        self.route=PchipInterpolator(by_arc,sample,axis=0)
        self.dim=dim
        self.orientation=orientation
        self.quarter=quarter

    def coordinate(self,xy):
        from scipy.optimize import minimize_scalar
        span=np.linspace(0,self.length,201)
        likelihood=np.sum((self.route(span)-xy)**2,axis=1)
        i=likelihood.argmin()
        a,b=span[max(0,i-1)],span[min(len(span)-1,i+1)]
        return float(minimize_scalar(lambda n:np.sum((self.route(n)-xy)**2),bounds=(a,b),method='bounded').x)

    def wrap(self,u,v):
        mapped=np.clip(u,0,self.length)
        trace=self.route(mapped)
        tangent=unit(self.route.derivative()(mapped))
        trace+=tangent*(u-mapped)[:,None]
        out=self.orientation*np.column_stack([tangent[:,1],-tangent[:,0]])
        # The circular neck and the larger entry bulb sit in an undistorted
        # horizontal flange. Begin bending the TPU farther out than the
        # forward rim of the entry bulb.
        p=np.maximum(0,v)
        start=4.65
        radius=2.1
        blend=np.clip((p-start)/radius,0,np.pi/2)
        rad=np.minimum(v,start)+radius*np.sin(blend)
        if self.quarter is not None:
            from fitting import smoothstep
            rear,front=self.quarter
            y=trace[:,1]
            above=smoothstep((v-4.6)/5.5)
            rad-=above*5.3*smoothstep((rear-2.-y)/11.)
            rad-=above*4.9*smoothstep((y-front-5.)/12.)
        lift=radius*(1-np.cos(blend))+np.maximum(0.,p-start-radius*np.pi/2)
        z=sole_top(self.dim,trace[:,1])+.72+lift
        return np.c_[trace+rad[:,None]*out,z]


def lug_report(lugs, wrap, loops):
    locations=[]
    for label,side,s,v,anchor,shift in lugs:
        center=wrap(np.array([s]),np.array([v]))[0]
        offset=float(np.linalg.norm(center[:2]-anchor))
        src, dest=next((points,opened) for points,opened in loops
                      if Polygon(points).contains(Point(s,v)) and Polygon(points).area<180.)
        core=np.c_[src,np.ones(len(src))]
        map2=np.linalg.lstsq(core,dest,rcond=None)[0]
        mapped=np.array([s,v,1.]) @ map2
        bulb=np.r_[np.array([s,v])+shift,1.] @ map2
        aperture=Polygon(dest)
        def diameter(xy):
            p=Point(xy)
            if not aperture.covers(p):
                return 0.
            return round(2*aperture.boundary.distance(p),3)
        locations.append(dict(group=label,sideIndex=side,unrolledHoleSeatMm=np.round(mapped,3).tolist(),
                              nominalSeatDiameterMm=diameter(mapped),nominalEntryDiameterMm=diameter(bulb),
                              assembledXYOffsetMm=round(offset,4)))
    return locations


def wall_panel(dim, shape, seats, heel=False, side=0, toe=False):
    if heel or toe:
        family='toeSling' if toe else 'heel'
        a,b=seats[family]
        ys=([a[1],dim.length-18.,dim.length-13.,dim.length-9.,dim.length-7.] if toe
            else [a[1], .12*dim.length, .07*dim.length, .038*dim.length, 6.4])
        left=[]; right=[]
        for y in ys:
            x0,x1=outer_at(shape,y)
            left.append((x0+5.7,y)); right.append((x1-5.7,y))
        pole=dim.length-4.3 if toe else 5.6
        x0,x1=outer_at(shape,pole)
        path=np.array(left+[(.5*(x0+x1),pole)]+right[::-1])
        wall=Wall(dim,path,orientation=-1 if toe else 1)
        candidates=[(family,0,a),(family,1,b)]
        kind='heel'
    else:
        a,b=[seats[name][side] for name in ('quarterRear','quarterFront')]
        orientation=-1 if side==0 else 1
        reach=min(dim.bend+27., b[1]+58.)
        ys=np.r_[a[1]-31.,a[1]-18.,a[1],np.linspace(a[1]+11,b[1]-13,6),b[1],b[1]+10.,
                 b[1]+21.,reach]
        path=np.array([(outer_at(shape,y)[side]-orientation*5.7,y) for y in ys])
        wall=Wall(dim,path,orientation,quarter=(a[1],b[1]))
        candidates=[('quarterRear',side,a),('quarterFront',side,b)]
        kind='quarter'
    s=wall.length
    if toe:
        crown=max(15.,dim.toe-sole_top(dim,dim.bend)-12.)
        heights=[13.,18.,crown, crown+4.,crown,18.,13.]
    elif heel:
        heights=[21.,31.,45.,48.,45.,31.,21.]
    else:
        heights=[25.,35.,44.,52.,45.,33.,22.]
    u=np.linspace(0.,s,60)
    h=PchipInterpolator(np.linspace(0.,s,len(heights)),heights)(u)
    # 8 mm end tabs extend past the seats, then feather down into the hem.
    if toe:
        # The unfastened bumper wings taper sharply. Their short flanges
        # still carry both holes while the rounded centre covers the tip.
        outline=Polygon(np.r_[np.c_[u,h],[[s+7.,5.2],[s+7.,-1.1],[-7.,-1.1],[-7.,5.2]]])
    else:
        outline=Polygon(np.r_[np.c_[u,h],[[s+7.,12.],[s+7.,-1.1],[-7.,-1.1],[-7.,12.]]])
    if not heel and not toe and side==0:
        # The flexible upper lip overlaps the vamp. Scallop only its
        # floating bottom edge so it never rides on the roof attachment.
        notch_y=dim.bend+14.
        notch=wall.coordinate(np.array([outer_at(shape,notch_y)[0]+5.7,notch_y]))
        notch=np.clip(notch,wall.coordinate(b)+11.,s-5.)
        outline=outline.difference(capsule(notch,3.2,36.,18.0))
    outline=outline.buffer(-1.7).buffer(1.7)
    cuts=[]; lugs=[]
    for index,(name,hand,anchor) in enumerate(candidates):
        at=wall.coordinate(anchor)
        direction=1 if index==0 else -1
        opening=hole((at,0.),capture=5.98 if kind=='heel' else 6.21 if kind=='quarter' else 5.55,
                     opening=9.64 if kind=='heel' else 9.72 if kind=='quarter' else 8.85,direction=direction)
        outline=outline.union(opening.buffer(2.05)).buffer(.5).buffer(-.5)
        cuts.append(opening)
        lugs.append((name,hand,at,0.,anchor,np.array([direction*4.4,0.])))
    if not all(outline.buffer(-1.3).contains(c) for c in cuts):
        raise ValueError('Wall flange cannot retain its underside opening')
    core=outline.buffer(-7.)
    for u in np.arange(14,s-10,13):
        for v in (12.,24.,34.5):
            vent=capsule(u,v,10.,3.0,angle=-12. if heel else 17.)
            if core.contains(vent) and not any(c.distance(vent)<2.5 for c in cuts):
                cuts.append(vent)
    pattern=clean_geometry(outline,cuts)
    flat,form,strain,loops=contour_surface(pattern,wall.wrap,THICKNESS[kind])
    return flat,form,strain,lug_report(lugs,wall.wrap,loops),len(cuts)-len(lugs)


def prototype_enclosed(fit,side,*,roomier=False):
    dim=Dimensions.from_fit(fit,side)
    shape=envelope(dim)
    base,seats,seam=soles(dim,shape,enclosed=True,roomier=roomier)
    flat=dict(base)
    formed=dict(base)
    results={}
    for name, constructor in (('vented-toe-vamp',lambda:toe_vamp(dim,shape,seats,seam,roomier=roomier)),
                              ('heel-cup',lambda:wall_panel(dim,shape,seats,heel=True)),
                              ('toe-bumper',lambda:wall_panel(dim,shape,seats,toe=True)),
                              ('medial-quarter',lambda:wall_panel(dim,shape,seats,side=0)),
                              ('lateral-quarter',lambda:wall_panel(dim,shape,seats,side=1))):
        flat[name],formed[name],strain,anchors,vents=constructor()
        results[name]=dict(formingStrain=strain,anchorHoles=anchors,ventCount=vents)
    dress_laps(dim,formed,seats,results)
    if roomier:
        results['vented-toe-vamp']['roomierFormingTrial']=vamp_shoulder_relief(dim,formed['vented-toe-vamp'],seats)
        from fitting import smoothstep
        quarter=formed['medial-quarter']
        bound=quarter.vertices.copy()
        x,y,z=bound.T
        floor=sole_top(dim,y)
        edge_fit=5.3*smoothstep((y-dim.bend+7.)/6.0)*smoothstep((z-floor-2.1)/3.4)
        bound[:,0]-=edge_fit
        quarter.vertices=bound
        results['medial-quarter']['outboardRoomierDrapeMm']=round(float(edge_fit.max()),4)
    printed,layouts=upper(dim,seats,enclosed=True,roomier=roomier)
    for name in ('instep-band','medial-seam-link','lateral-seam-link'):
        flat[name]=printed[name]
        points,_,_,facing=band_paths(dim,seats,enclosed=True,roomier=roomier)[name]
        formed[name],span,stretch=worn_band(printed[name],layouts[name],points,rise_band=facing)
        results[name]=dict(nominalStretchPct=round(stretch*100,3))
        if roomier and name=='instep-band':
            from fitting import smoothstep
            mesh=formed[name]
            x,y,z=mesh.vertices.T
            height=z-sole_top(dim,y)
            shoulders=smoothstep((np.abs(x)-23.)/8.)*smoothstep((height-14.)/10.)
            extra=np.c_[np.sign(x)*.72*shoulders,np.zeros(len(x)),.40*shoulders]
            mesh.vertices=mesh.vertices+extra
            results[name]['fittedShoulderOffsetMm']=round(float(np.linalg.norm(extra,axis=1).max()),4)
    return dim,shape,flat,formed,seats,seam,results


def vamp_shoulder_relief(dim,mesh,seats):
    """Test a higher adjustable crease while keeping the relocated pilot holes seated."""
    from fitting import smoothstep
    coords=mesh.vertices.copy()
    x,y,z=coords.T
    high=z-sole_top(dim,y)
    shape=smoothstep((y-(dim.bend-12.))/15.)*smoothstep((dim.length-12.-y)/15.)
    curve=1.-.55*smoothstep((np.abs(x)-16.)/19.)
    flank=smoothstep((np.abs(x)-14.)/15.)
    seating=1.
    for family in ('toeRear','toeFront'):
        for i,at in enumerate(seats[family]):
            # Protect both the narrow bearing neck and the full return bulb.
            bulb=at+[0.,4.4]
            d1=np.linalg.norm(coords[:,:2]-at,axis=1)
            d2=np.linalg.norm(coords[:,:2]-bulb,axis=1)
            dist=np.minimum(d1-3.7,d2-5.4)
            seating=seating*smoothstep((dist-.20)/2.2)
    toe=smoothstep(1.-np.abs(y-(dim.bend+36.))/11.)*smoothstep((high-1.9)/3.4)*flank
    rear=smoothstep(1.-np.abs(y-(dim.bend+14.))/9.5)*smoothstep((high-4.0)/2.)*flank
    narrow=smoothstep(1.-np.abs(y-(dim.bend+51.))/8.)*smoothstep((np.abs(x)-26.)/9.)
    relief=np.c_[np.sign(x)*(3.6*flank*shape+2.25*toe+2.1*rear-1.45*narrow)*seating,
                 np.zeros_like(x),(10.4*curve*shape*smoothstep((high-.88)/2.0)+3.8*toe+2.8*rear)*seating]
    mesh.vertices=coords+relief
    return {'maximumPositioningOffsetMm':round(float(np.linalg.norm(relief,axis=1).max()),3),
            'sameManufacturingPattern':True}


def dress_laps(dim,formed,seats,results):
    """Pose the free ends as separate TPU layers, leaving the keyholes fixed.

    The pose represents hand positioning after stretching onto the stud. Print
    patterns are fixed. Contact near the resulting folds is measured separately.
    """
    from fitting import smoothstep
    yq=seats['quarterRear'][1][1]
    lat='lateral-quarter'
    mesh=formed[lat]
    before=smoothstep((yq-8.-mesh.vertices[:,1])/6.)
    seated=np.column_stack([-6.0*before,np.zeros_like(before),4.0*before])
    mesh.vertices=mesh.vertices+seated
    size=np.linalg.norm(seated,axis=1)
    details={lat:{'maximumPositioningOffsetMm':round(float(size.max()),3)}}
    roof='vented-toe-vamp'
    toe_delta=outside_lap(formed[roof],formed['toe-bumper'],2,1.,lambda y:y>=dim.length-35.)
    details[roof]={'maximumPositioningOffsetMm':round(float(toe_delta),3)}
    for key,data in details.items():
        results[key]['dressedLap']=data


def outside_lap(outer, inner, axis, direction, unlocked):
    """Lay a floating sheet outside the neighboring sheet at its free edge."""
    from scipy.sparse import coo_matrix
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    coords=outer.vertices.copy()
    near=unlocked(coords[:,1]); box=inner.bounds
    perps=[i for i in range(3) if i!=axis]
    near &= np.all((coords[:,perps]>=box[0,perps]-2.)&(coords[:,perps]<=box[1,perps]+2.),axis=1)
    ids=np.flatnonzero(near)
    start=coords[ids].copy()
    start[:,axis]=box[int(direction>0),axis]+direction*20.
    gaze=np.zeros_like(start); gaze[:,axis]=-direction
    points,found,_=RayMeshIntersector(inner).intersects_location(start,gaze,multiple_hits=False)
    which=ids[found]
    deficit=(points[:,axis]-coords[which,axis])*direction+.42
    deficit=np.where(deficit<6.8,deficit,0.) # ignore the unrelated far side of a curved panel
    strict=np.zeros(len(coords)); strict[which]=np.clip(deficit,0.,6.8)
    pairs=outer.edges_unique
    connect=coo_matrix((np.ones(len(pairs)*2),(np.r_[pairs[:,0],pairs[:,1]],np.r_[pairs[:,1],pairs[:,0]])),shape=(len(coords),len(coords))).tocsr()
    degree=np.asarray(connect.sum(axis=1)).ravel().clip(1)
    displacement=strict.copy()
    allowed=unlocked(coords[:,1])
    for i in range(8):
        displacement=np.maximum(strict,.80*(connect @ displacement)/degree)
        displacement*=allowed
    coords[:,axis]+=direction*displacement
    outer.vertices=coords
    return displacement.max(initial=0.)
