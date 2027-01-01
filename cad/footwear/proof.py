"""Sample registered shoe, O-shell and glove-probe clearances."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import trimesh

from footwear import frame, manifold, register_to_trainer, sole_top
from fitting import smoothstep
from uppers import prototype_enclosed

ROOT=Path(__file__).resolve().parents[2]


def bounds_close(a,b,margin):
    return np.all(a[1]+margin>=b[0]) and np.all(b[1]+margin>=a[0])


def compare(mesh_g, meshes, cutoff=3.):
    from collections import defaultdict
    matches=defaultdict(list)
    overlaps=[]
    for name, mesh in mesh_g.items():
        nearby=[(key, p, solid) for key,p,solid in meshes if bounds_close(mesh.bounds,p.bounds,cutoff)]
        if not nearby:
            continue
        source=manifold(mesh)
        for key, m, existing in nearby:
            gap=float(source.min_gap(existing,cutoff))
            if gap >= cutoff:
                continue
            overlap=float((source^existing).volume()) if gap < 1e-5 else 0.
            pair=dict(print=name,armor=key,clearanceMm=round(gap,4),overlapVolumeMm3=round(overlap,5))
            matches[name].append(pair)
            if overlap>.0001:
                overlaps.append(pair)
    closest={k:sorted(v,key=lambda r:r['clearanceMm'])[:3] for k,v in matches.items()}
    return overlaps,closest


def bend_sole(mesh,dim,angle):
    x,y,z = mesh.vertices.T.copy()
    yf = dim.bend
    zf = float(sole_top(dim,yf))+6
    a=np.radians(angle)*smoothstep((y-(yf-12))/26.)
    dy,dz=y-yf,z-zf
    moved=mesh.copy()
    moved.vertices=np.c_[x,yf+np.cos(a)*dy-np.sin(a)*dz,zf+np.sin(a)*dy+np.cos(a)*dz]
    return moved


def ribbon_checks(ribbons, armor):
    contacts=[]
    for name, mesh in ribbons.items():
        points=np.vstack([mesh.vertices,mesh.triangles_center])
        for key, part in armor.items():
            lo,hi=part.bounds
            near=points[np.all((lo-1e-6<=points)&(points<=hi+1e-6),axis=1)]
            if len(near):
                from trimesh.proximity import signed_distance
                inside=near[part.contains(near)]
                if not len(inside):
                    continue
                depths=signed_distance(part,inside)
                count=int((depths>.05).sum())
                if count:
                    contacts.append(dict(print=name,armor=key,insideSamples=count,
                                         maximumSampleDepthMm=round(float(depths.max()),4)))
    return contacts


def sample_roof_section(armored, attached):
    """Measure empty room at roof-to-shell neighbors for the paper review."""
    if 'vented-toe-vamp' not in attached:
        return []
    mesh=attached['vented-toe-vamp']
    gap=[]
    for name, outer, _ in armored:
        if not bounds_close(outer.bounds,mesh.bounds,2.):
            continue
        points=mesh.vertices
        low,high=outer.bounds
        overlap=np.all((low-2<=points)&(points<=high+2),axis=1)
        if overlap.any():
            from trimesh.proximity import closest_point
            _,d,_=closest_point(outer,points[overlap])
            gap.append({'part':name,'minimumSampleDistanceMm':round(float(d.min()),4)})
    return gap


def shell_clearance(reg, side, *, roomier=False):
    dim,_,_,attached,anchors,_,model=prototype_enclosed(reg.fit,side,roomier=roomier)
    orientation=frame(reg.fit,side)
    trainer=reg.parts.get('C-O09-'+side[0].upper())
    registration=register_to_trainer(reg.fit,side,trainer.mesh) if trainer is not None else {}
    if registration and not registration['trainerFrameMatches']:
        raise ValueError('Footwear does not share the real trainer heel datum')
    # Footwear boundary is distinct from the printed outers. Their stock
    # trainer display aid is omitted since its volume is being replaced.
    armor = {p.id:p.mesh for p in reg.parts.values()
             if p.region=='Boots' and p.side==side and p.printable}
    # Some deformed ribbons are naturally pressed or folded on the outsole.
    # Restrict the collision solids to the exact post-boolean sole bodies.
    stiff = {i:p for i,p in attached.items() if i.endswith('-sole')}
    soft_neutral = {i:mesh for i,mesh in attached.items() if i not in stiff}
    positions={k:v.copy().apply_transform(orientation) for k,v in stiff.items()}
    shapes=[(k,p,manifold(p)) for k,p in armor.items()]
    resting,near=compare(positions,shapes)
    neutral_mapped={n:p.copy().apply_transform(orientation) for n,p in soft_neutral.items()}
    soft_at_rest=ribbon_checks(neutral_mapped,armor)
    ground_deck=int(sum(np.count_nonzero(v.vertices[:,2]<0) for v in soft_neutral.values()))
    intervals=[]
    anchor=np.array([0,dim.bend,float(sole_top(dim,dim.bend))+6.,1.])
    pivot=(orientation@anchor)[:3]
    from trimesh.transformations import rotation_matrix
    front={key for key in armor if key.startswith(('C-O01','C-O02','C-O13','C-O14'))}
    caps=[]
    for group, points in sorted(anchors.items()):
        for i,point in enumerate(points):
            xy=np.asarray(point)
            z=float(sole_top(dim,xy[1]))
            # Small clearance gauge represents the installed cap. The larger
            # temporary reach gauge screens access with O armor present.
            findings={}
            for kind, length, radius, center in (('cap',2.55,4.25,z+4.45),
                                                  ('finger',11.0,7.0,z+12.0)):
                probe=trimesh.creation.cylinder(radius,length,sections=20)
                probe.apply_translation([*xy,center])
                probe.apply_transform(orientation)
                touch, nearby=compare({kind:probe},shapes,cutoff=1.5)
                findings[kind]=dict(interference=touch,nearest=nearby.get(kind,[]))
            caps.append(dict(group=group,sideIndex=i,**findings))
    for d in range(0,31,3):
        moved={key:bend_sole(mesh,dim,d).apply_transform(orientation) for key,mesh in stiff.items()}
        rotation=rotation_matrix(np.radians(-d),[1,0,0],pivot)
        deformed = {k:(p.copy().apply_transform(rotation) if k in front else p)
                    for k,p in armor.items()}
        candidates=[(k,p,manifold(p)) for k,p in deformed.items()]
        contacts, close=compare(moved,candidates)
        soft={k:bend_sole(p,dim,d).apply_transform(orientation) for k,p in soft_neutral.items()}
        intervals.append(dict(angleDeg=d,overlapPairs=contacts,nearest=close,
                              ribbonContactSamples=ribbon_checks(soft,deformed)))
    return dict(resting=resting,nearestAtRest=near,fasteningStrainPct=model,
                softProxyVerticesBelowSole=ground_deck,
                sampledToeArticulation=intervals,partsCompared=sorted(armor),
                ribbonContactsAtRest=soft_at_rest,anchors=caps,registration=registration,
                nearestRoofSamplesAtRest=sample_roof_section(shapes,neutral_mapped),
                sourceSHA256={k:sha256((ROOT/'cad'/'suit'/k).read_bytes()).hexdigest()
                              for k in ('legs.py','liners.py','mobility.py')})


def nearest_probe(probe, shapes, radius=2.):
    geometry=manifold(probe)
    bounds=probe.bounds
    contacts=[]; minimum=radius
    for name,(other,shape) in shapes.items():
        if np.any(other[0]>bounds[1]+radius) or np.any(other[1]<bounds[0]-radius):
            continue
        distance=geometry.min_gap(shape,radius)
        minimum=min(float(distance),minimum)
        if distance<.0001:
            volume=float((geometry^shape).volume())
            if volume>.0001:
                contacts.append((name,round(volume,4)))
    return dict(gapMm=round(minimum,4),armorContacts=contacts)


def thumb(pose):
    # Conservative 14 mm wide, 19 mm long enclosed thumb tip. It approaches
    # from above and rides the release while the other hand supports the shoe.
    pad=trimesh.creation.capsule(radius=7.0,height=5.0,count=[8,16])
    pad.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2.,[0,1,0]))
    pad.apply_translation(pose)
    return pad


def release_checks(fit, side, roomier, armor):
    dim,_,_,_,sites,_,info=prototype_enclosed(fit,side,roomier=roomier)
    pose=frame(fit,side)
    reports={}
    # Test the two free ends of the instep band. Both halves can be removed
    # with one arm supporting the shoe. A rigid clip is not the test target.
    for i,(x,y) in enumerate(sites['instep']):
        start=sole_top(dim,y)
        inward=1. if i==0 else -1.
        poses=[]
        for path_case,stations in (('approach',[(0.,0.,h) for h in np.linspace(30.,12.,8)]),
                                   ('pull',[(shift,0.,12.+shift*.30) for shift in np.linspace(0.,4.4,7)]),
                                   ('lift',[(4.4,0.,h) for h in np.linspace(13.32,31.,8)])):
            for station,(across,long,height) in enumerate(stations):
                grasp=thumb([x+inward*across,y+long,start+height]).apply_transform(pose)
                poses.append(dict(station=station,step=path_case,**nearest_probe(grasp,armor)))
        reports['medial' if i==0 else 'lateral']=poses
    # Exercise a second path along the roof's local keyed-release axis. Its
    # fastener positions are inherited exactly from the original geometry.
    for label,yield_pairs in (('toeRear',sites['toeRear']),('toeFront',sites['toeFront'])):
        for i,(x,y) in enumerate(yield_pairs):
            sign=1. if i==0 else -1.
            z=float(sole_top(dim,y))
            stages=[]
            for index, t in enumerate(np.linspace(0.,1.,9)):
                move=(np.array([0.,4.4*t,1.4*t]) if roomier
                      else np.array([sign*4.4*t,0.,1.4*t]))
                check=thumb(np.array([x,y,z+12.])+move).apply_transform(pose)
                stages.append(dict(station=index,step='vamp fastener seat',**nearest_probe(check,armor)))
            reports[label+('-medial' if i==0 else '-lateral')]=stages
    openings={k:v.get('anchorHoles',[]) for k,v in info.items() if 'anchorHoles' in v}
    return {'sampledThumbPullPaths':reports,'openingRegistration':openings,
            'studs':{k:np.asarray(v).tolist() for k,v in sites.items()}}
