"""C1 cut and surface passes over the fitted shell coordinate system.

Keep the inner surface and joint positions. All cuts, bevels and recessed reveals
are real mesh geometry in mm. The reference and the two finishes share the
same placement solver, run independently so no personal geometry enters Pages.
"""
from __future__ import annotations
import math
import trimesh
import numpy as np
from scipy.spatial import cKDTree
import shapely as sh
from shapely import Polygon, Point, LineString
import igl
from geometry import BOTH
from mounts import interface

# Exclude contact faces, metal-look moving surfaces, visors and small finger pads.
# These attach to ready-made soft carriers with peelable tabs.
CLEAR = {"brow","digit","crown-pivot","lift-arm","display"}
VENTS = {"H01":(3,0),"U01A1":(3,-16),"F01A1":(4,-16),"L01A1":(3,12),
         "B41":(3,35),"G46":(2,8),"T08":(2,-5),"B01":(3,-10),"O06":(3,-12),"G40":(2,26)}
GROOVES = {"T08","L06","C31","C44","B41","G46","G47","G57","G62","H01","H02","H03","H04","H10","H20","C02","C04","C05","C10","C11",
           "S10","U01","U10","F01","F10","E01","D01","A01","A02","A03","A11","A12","A13","P01","P03","P04","P05",
           "P11","T10","T02","L01","L10","K01","O01","O03","O06","B01","B10","G40"}


# Relief measured normal to the local panel chart. Thin rims, overlap
# seats and clear parts keep their specified constant interface thickness.
RELIEF={"C14":1.3,"C15":3.15,"C33":1.65,"B13":1.35,"B30":1.45,"B43":1.40,
        "A04":1.3,"A05":1.3,"A06":1.3,"P18":.45,
        "G63":1.5,"G64":1.1,"G58":2.7,"B42":1.1,"P10":2.9,"P02":1.4,"P06":1.6,"H11":2.75,"H13":1.9,
        "H07":1.7,"H24":1.45,"S11":2.4,"S12":1.6,"U11":2.45,"K11":1.85,"F11":2.3,
        "F12":1.55,"T12":1.55,"T13":1.4,"T14":1.9,"T18":1.8,
        "L11":2.7,"L12":1.95,"L13":1.3,"L09":1.1,"O02":1.7,"O04":2.15,
        "D02":0.,"D22":1.2,"D24":1.2,"A21":1.3,"A22":1.3,"A23":1.3}


def style(p):
    shape=p.mesh.metadata["outline"]
    code=p.id.split("-")[1]
    accent=p.mount in ("overlay","digit")
    groove=bool(code[:3] in GROOVES and shape.area>2200 and not accent)
    maxrise=RELIEF.get(code,0) if accent else 0.
    if p.mark=="46" and code in ("C15","F12"):maxrise=0.
    # K11 carries formed ribs. The backs of the reliefs remain flat.
    return dict(code=code,accent=accent,groove=groove,ports=[],vents=[],crown=maxrise)


def add_vents(p,feature):
    spec=VENTS.get(feature["code"])
    if not spec:return
    count,angle=spec
    outline=p.mesh.metadata["outline"]
    center,edge=np.array(sh.maximum_inscribed_circle(outline,tolerance=.4).coords)
    radius=float(np.linalg.norm(center-edge))
    if radius<15:return
    a=math.radians(angle)
    across=np.array([math.cos(a),math.sin(a)])
    up=np.array([-math.sin(a),math.cos(a)])
    for i in range(count):
        c=center+up*(i-(count-1)/2)*4.85
        length=min(26.,radius*.66)*(1-.10*i)
        shape=LineString([c-length*across,c+length*across]).buffer(1.15,quad_segs=4)
        if not outline.buffer(-4.).contains(shape):continue
        feature["vents"].append(np.array(shape.exterior.coords)[:-1].round(6).tolist())


def height(uv,poly,feature,wall):
    # A shallow secondary line sits behind a convex rolled edge on the large
    # armor plates. Do not thin small trims by a full layer at a tilted edge.
    points=sh.points(uv)
    d=sh.distance(poly.boundary,points)
    strength=min(1,max(.24,(wall-1.2)/.8))
    if feature["code"]=="H16":
        return np.interp(d,[0.,.50,1.10],[.064,.022,0])*strength
    if not feature["groove"]:
        return np.interp(d,[0.,.56,1.10],[.32,.08,0])*strength
    rollover=np.interp(d,[0.,.6,1.25],[.40,.14,0])
    # The styling line tracks the plate silhouette. A full ring around
    # every lace hole puffs up the land and distorts nearby reflections.
    line=poly.exterior if feature["code"]=="H10" else panel_line(poly).boundary
    run=sh.distance(line,points)
    if feature["code"]=="H10":
        rollover[run>1.25]*=.40
    profile=np.interp(run,[3.35,3.98,4.93,5.56],[0.,.36,.36,0.])
    return (rollover+profile*np.clip((d-1.2)/1.4,0,1))*strength


def panel_line(poly):
    # Keep window returns around large openings. Small lace bores receive
    # only the local roll above, with a flat seat for the cord.
    return Polygon(poly.exterior,[r for r in poly.interiors if Polygon(r).area>210])


def pierced(shape,feature):
    if feature["vents"]:
        shape=shape.difference(sh.union_all([Polygon(v) for v in feature["vents"]]))
    for port in feature["ports"]+feature["stitches"]+feature["landings"]:
        for rim in port["cuts"]:shape=shape.difference(Polygon(rim))
    if not shape.is_valid or shape.geom_type!="Polygon":
        raise ValueError("C1 port crossed a panel edge "+feature["code"])
    return shape


def cut_detail(shape,feature):
    from recess import constrain
    shape=pierced(shape,feature)
    paths=[]
    # Inner contours constrain the triangulator only, with no double surfaces.
    if feature["landings"]:feature["crown"]=0
    offsets=[1.22,3.35,3.98,4.93,5.56] if feature["groove"] else (
            [.96,3.3,6.6,10.9] if feature["crown"] else [.96])
    for distance in offsets:
        if feature["groove"] and distance>2:
            # Leave a widening return at each eye. These nested contours
            # constrain both shoulders and the floor of the engraved channel.
            shoulder=1.46+.37*(distance-3.35)
            deep=panel_line(shape).buffer(-distance,quad_segs=4).intersection(
                shape.buffer(-shoulder,quad_segs=3)).simplify(.105,preserve_topology=True)
        else:
            deep=shape.buffer(-distance,quad_segs=3,join_style="round").simplify(.16,preserve_topology=True)
        for island in sh.get_parts(deep):
            if island.area<5.0 or not shape.contains(island):continue
            # H10's styling groove follows the *exterior* only. Eye reliefs
            # use the single edge roll. Deeper rings around the two apertures
            # cross the brow ridges and create acute triangulation constraints.
            rings=([island.exterior] if feature["code"]=="H10" and distance>2
                   else [island.exterior,*island.interiors])
            for path in rings:
                pts=np.array(path.coords)
                if len(pts)>3 and np.linalg.norm(np.diff(pts,axis=0),axis=1).min()>.012:
                    paths.append(path)
    return shape,constrain(feature,paths)


def smooth_thin_relief(inner, outer, uv, faces, delta, depth, reverse, wall):
    """Fade steep relief shoulders only where the actual normal wall needs it."""
    def normals(vertices):
        a, b, c = vertices[faces].transpose((1, 0, 2))
        normal = np.cross(b - a, c - a)
        return normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]

    bare_delta = delta[faces].mean(axis=1)
    inner_normal = normals(inner)
    outer_normal = normals(outer)
    inner_projection = np.einsum("ij,ij->i", inner_normal, bare_delta)
    outer_projection = np.einsum("ij,ij->i", outer_normal, bare_delta)
    inner_sign = np.sign(inner_projection)
    outer_sign = np.sign(outer_projection)
    bare = np.minimum(np.abs(inner_projection), np.abs(outer_projection))
    target = np.minimum(1.17, bare - .005)
    gain = np.ones(len(uv))
    # Start close to each affected shoulder and widen the transition if
    # its new slope needs room. No relief vertex moves beyond the bare chart.
    for radius in (1.4, 2.0, 2.8, 3.8, 5.0, 6.5, 8.0, 10., 13.):
        sculpted = outer - delta * (depth * gain / wall)[:, None]
        backing = inner + delta * (reverse * gain / wall)[:, None]
        gap = (sculpted - backing)[faces].mean(axis=1)
        clearance = np.minimum(
            outer_sign * np.einsum("ij,ij->i", normals(sculpted), gap),
            inner_sign * np.einsum("ij,ij->i", normals(backing), gap),
        )
        marginal = clearance < target
        if not np.any(marginal):
            break
        seed = np.unique(faces[marginal])
        distance = cKDTree(uv[seed]).query(uv)[0]
        fade = np.clip(distance / radius, 0., 1.)
        fade = fade * fade * (3. - 2. * fade)
        gain = np.minimum(gain, fade)
    depth *= gain
    reverse *= gain


def facets(inner,outer,uv,faces,poly,feature,wall):
    # A local thickness limit prevents a slanting surface from losing its
    # allowance. Use the shallower profile if steep curvature leaves less room.
    delta=outer-inner
    def separation(v):
        a,b,c=v[faces].transpose((1,0,2))
        n=np.cross(b-a,c-a)
        norm=np.maximum(np.linalg.norm(n,axis=1),1e-12)
        return np.abs((n*delta[faces].mean(axis=1)).sum(axis=1)/norm)
    bare=np.minimum(separation(inner),separation(outer))
    allowed=np.full(len(inner),wall)
    np.minimum.at(allowed,faces.ravel(),np.repeat(bare,3))
    from recess import cut_depth
    wash=np.zeros(len(uv),dtype=np.float32)
    relief=cut_depth(uv,feature,wash=wash)
    reverse=cut_depth(uv,feature,True)
    shaped=height(uv,poly,feature,wall)
    if feature["groove"]:
        d=sh.distance(poly.boundary,sh.points(uv))
        in_reveal=(d>1.35)&(shaped>.05)
        wash[in_reveal]=np.maximum(wash[in_reveal],1.27*shaped[in_reveal])
    depth=shaped+relief
    depth=np.minimum(depth,np.maximum(0,(allowed-1.28)*.75))
    if feature["crown"]:
        # A narrow flat paint land beside each rim, planed shoulder and
        # a crowned field. Fade to zero again at each through-hole.
        # Broad external pressings have no stacked trim landings. Let
        # cord eyes pierce them without dimpling the surrounding surface.
        edge=poly.exterior if feature["code"] in {"K11","L11","L12","U11"} else poly.boundary
        d=sh.distance(edge,sh.points(uv))
        rise=np.interp(d,[0,.95,3.3,6.6,10.9,27],[0,0,.29,.67,.88,1])*feature["crown"]
        depth-=np.minimum(rise, .29*np.maximum(0,d-.92))
    # Blind cuts on the back of the mask preserve the optical openings.
    # Both sides participate in the same normal-wall reserve calculation.
    reverse=np.minimum(reverse,np.maximum(0,(allowed-1.28)*.75-depth))
    reference=depth.copy()
    for _ in range(5):
        shaped=outer-delta*(depth[:,None]/wall)
        unit=separation(shaped)
        if reverse.any():
            unit=np.minimum(unit,separation(inner+delta*(reverse[:,None]/wall)))
        limit=unit*(1-(depth+reverse)[faces].max(axis=1)/wall)
        marginal=limit<np.minimum(bare-.005,1.22)
        if not np.any(marginal):break
        close=np.unique(faces[marginal])
        depth[close]*=.55
        reverse[close]*=.55
    if feature["code"] in {"A03", "B42", "B43"}:
        smooth_thin_relief(inner, outer, uv, faces, delta, depth, reverse, wall)
    if feature.get("reliefCuts"):
        # Report the usable depth after the local wall-thickness pass.
        strength=np.maximum(relief,0.)
        changed=(depth!=reference)&(np.abs(reference)>1e-5)
        strength[changed]*=np.clip(depth[changed]/reference[changed],0,1)
        strength+=reverse
        if reverse.any():
            feature["reversePeak"]=round(float(np.max(reverse)),3)
            inner+=delta*(reverse[:,None]/wall)
        feature["engravingPeak"]=round(float(np.max(strength)),3)
        feature["engravingNodes"]=int(np.count_nonzero(strength>.16))
    # A wash is optional visual guidance. Shallow or absent pockets get
    # little to no pigment where the wall allowance reduced a cut.
    wash*=np.clip(np.maximum(0,1-(np.abs(reference-depth)/.34)),0,1)
    feature["depth"]=round(float(max(0,depth.max())),3)
    feature["raised"]=round(float(max(0,-depth.min())),3)
    return outer-delta*(depth[:,None]/wall),wash


class Surface:
    """Locate a point and its two tangents on the first pass through a patch."""
    def __init__(self,p,feature):
        self.p=p
        self.feature=feature
        d=p.mesh.metadata
        self.polygon=d["outline"]
        self.free=self.polygon
        if feature["vents"]:
            self.free=self.free.difference(sh.union_all([Polygon(v) for v in feature["vents"]]))
        self.uv=d["uv"]
        self.tri=d["uv_faces"]
        n=d["inner_count"]
        self.xyz=(p.mesh.vertices[:n]+p.mesh.vertices[n:2*n])/2
        self.tree=cKDTree(self.uv[self.tri].mean(axis=1))
        self.tree3=cKDTree(self.xyz[self.tri].mean(axis=1))
        self.rim=self.free.boundary

    def chart(self,pts,world=False):
        sample=self.xyz if world else self.uv
        tree=self.tree3 if world else self.tree
        tri=self.tri[tree.query(pts)[1]]
        u=self.uv[tri]
        x=self.xyz[tri]
        g=np.linalg.inv(u[:,1:]-u[:,:1])@(x[:,1:]-x[:,:1])
        inv=np.linalg.pinv(g)
        if world:
            pt=u[:,0]+np.einsum("ij,ijk->ik",pts-x[:,0],inv)
            return pt
        xyz=x[:,0]+np.einsum("ij,ijk->ik",pts-u[:,0],g)
        return xyz,g,inv

    def pocket(self,center):
        return min((np.linalg.norm(np.array(q["point"])-center)
                    for q in self.feature["ports"]),default=1e4)


def port_candidates(s,small=False):
    """Candidate eyelets sit in pairs along each usable lip."""
    distance=5.6 if small else 8.0
    line=s.free.buffer(-distance,quad_segs=3)
    seeds=[]
    for island in sh.get_parts(line):
        length=island.exterior.length
        if length<13 or island.area<12:continue
        vals=np.linspace(0,length,int(max(10,min(length/4,180))),endpoint=False)
        anchors=sh.get_coordinates(sh.line_interpolate_point(island.exterior,vals))
        tangent=np.roll(anchors,-1,axis=0)-np.roll(anchors,1,axis=0)
        tangent/=np.maximum(.001,np.linalg.norm(tangent,axis=1)[:,None])
        seeds.append((anchors,tangent))
    if s.feature["code"]=="K11":
        # Flank the crown centerline above the louver ends on both marks.
        classic=s.p.mark=="43"
        x,z=(22.,9.) if classic else (17.,23.)
        pts=np.array([(-x,z),(x,z)])
        seeds=[(pts,np.tile([0.,1.],(len(pts),1)))]
    if not seeds:return
    uv,tangent=[np.vstack(v) for v in zip(*seeds)]
    pos,grad,inv=s.chart(uv)
    shift=4.1*tangent/np.maximum(.02,np.linalg.norm(np.einsum("ij,ijk->ik",tangent,grad),axis=1)[:,None])
    pair=np.stack((uv-shift,uv+shift),axis=1)
    xyz,g,i=s.chart(pair.reshape(-1,2))
    xyz=xyz.reshape(-1,2,3)
    pts=sh.points(pair.reshape(-1,2))
    rim=sh.distance(pts,s.rim).reshape(-1,2).min(axis=1)
    scales=np.linalg.svd(g,compute_uv=False).reshape(-1,2,2)
    lower=scales.min(axis=(1,2))
    sep=np.linalg.norm(xyz[:,1]-xyz[:,0],axis=1)
    allowed=sh.contains(s.free,pts).reshape(-1,2).all(axis=1)
    ok=allowed&(lower*rim>4.35)&(lower>.66)&(scales.max(axis=(1,2))<1.85)&(sep>7.4)&(sep<9.4)
    return pos[ok],pair[ok],xyz[ok],i.reshape(-1,2,3,2)[ok],rim[ok]


def available(s,items,xyz,skip=()):
    # The eyelet bridge also needs clear space between its two holes.
    pos=s.p.mesh.bounds
    neighbors=[q.mesh for q in items if q.id!=s.p.id and q.id not in skip
               and (BOTH in (q.mark,s.p.mark) or q.mark==s.p.mark)
               and np.min(np.minimum(pos[1],q.mesh.bounds[1])-np.maximum(pos[0],q.mesh.bounds[0]))>-6]
    if not neighbors:return np.full(len(xyz),20.)
    vv=np.vstack([xyz[:,0],xyz.mean(axis=1),xyz[:,1]])
    mesh=trimesh.util.concatenate(neighbors)
    d=igl.point_mesh_squared_distance(np.asfortranarray(vv),np.asfortranarray(mesh.vertices),
                                     np.asfortranarray(mesh.faces))[0]
    return np.sqrt(np.maximum(0,d.reshape(3,-1).min(axis=0)))


def eyes(uv,inv,radius=1.8):
    t=np.linspace(0,2*np.pi,16,endpoint=False)
    circles=np.column_stack((np.cos(t),np.sin(t)))*radius
    # Approximate a true 3.6 mm diameter on the swept part, not in flat UV.
    return [np.round(center+circles @ np.linalg.cholesky(j.T@j).T,6).tolist()
            for center,j in zip(uv,inv)]


def apply_pairs(s,items):
    if s.p.mount in CLEAR|{"overlay"} or s.feature["code"]=="H23" or s.polygon.area<640:return
    result=port_candidates(s)
    if result is None or not len(result[0]):return
    pos,pairs,xyz,inverses,rim=result
    # A textile receiver sits directly against the malleolus cover. Lace
    # to it flat, before fitting to the shoe. Other layers must stay clear.
    backing=(f"C-O12-{s.p.id[-1]}",) if s.p.mount=="spat" else ()
    gap=available(s,items,xyz,skip=backing)
    bbox=s.p.mesh.extents
    length=np.linalg.norm(bbox)
    limit=2 if length<94 else (3 if length<164 else 4)
    valid=(gap>=3.45)
    # The crown tightens abruptly above this latitude. Keep flexible
    # fasteners on the lower band where a straight tie fits the bore.
    if s.feature["code"] in {"H03","H04"}:valid&=(pairs[:,:,1].max(axis=1)<98)
    # Avoid the steep outer rollover on the upper shoulder return. A
    # through-wall tie needs a straight opening on both sides of the lip.
    if s.feature["code"]=="C31":valid&=(pairs[:,:,0].max(axis=1)<184)
    if not valid.any():return
    radius=np.maximum(0,np.minimum(1.,(gap-3.45)/6))
    seed=s.p.mesh.bounds.mean(axis=0)
    center=np.linalg.norm(pos-seed,axis=1)
    distance=np.full(len(pos),1e3)
    for index in range(limit):
        score=(center if index==0 else distance)+radius*6
        pick=int(np.argmax(np.where(valid,score,-1e8)))
        if not valid[pick] or distance[pick]<min(32,max(length*.21,17)):break
        cuts=eyes(pairs[pick],inverses[pick])
        if all(s.free.buffer(-1.7).contains(Polygon(c)) for c in cuts):
            s.feature["ports"].append(dict(point=pos[pick].round(5).tolist(),cuts=cuts,
                       estimatedClearance=round(float(min(gap[pick],20)),2)))
        distance=np.minimum(distance,np.linalg.norm(pos-pos[pick],axis=1))
        valid[pick]=False


def plan(reg):
    items=list(reg.parts.values())
    design={p.id:style(p) for p in items if p.printable and "inner_count" in p.mesh.metadata}
    for key,feature in design.items():
        p=reg.parts[key]
        add_vents(p,feature)
        apply_pairs(Surface(p,feature),items)
    from registration import register
    register(reg,design,items)
    from socket_lace import paths
    paths(reg,design)
    from recess import plan_panel
    for key, feature in design.items():
        p=reg.parts[key]
        plan_panel(p,pierced(p.mesh.metadata["outline"],feature),feature)
    from integral_trim import transfer
    transfer(reg,design,pierced)
    from upper_relief import transfer_upper
    transfer_upper(reg,design,pierced)
    from torso_relief import staged_plan
    staged_plan(reg,design,pierced)
    from pressed import arrange
    arrange(reg, design, pierced)
    return design
