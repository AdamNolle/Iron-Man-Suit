"""Mirror-paired heel, ankle and instep rails. All stations use the host shell chart."""
import numpy as np


def ribbing(mesh,low,high,pitch,rise):
    """Ribs keep a smooth inner face and die away before the end bands."""
    n=int(mesh.metadata["inner_count"])
    v=np.asarray(mesh.metadata["uv"])[:,1]
    q=mesh.vertices.copy()
    normal=q[n:2*n]-q[:n]
    normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1.e-8)
    fade=np.clip(np.minimum(v-low,high-v)/pitch,0.,1.)
    height=.5*rise*(1.+np.cos(2*np.pi*(v-low)/pitch))*fade
    q[n:2*n]+=normal*height[:,None]
    mesh.vertices=q
    mesh.fix_normals()


def rail(reg,key,label,patch,bounds,offset,*,soft=False,sign=1):
    """Bevel the leading end and seat the metal-look return inside its parent."""
    u0,u1,v0,v1=bounds
    size=u1-u0
    span=v1-v0
    # For children of one mirrored assembly, chart X points to different
    # flanks on the trainer but both still follow their own parent motion.
    def curve(pts):
        return [(sign*(u0+size*a),v0+span*b) for a,b in pts]
    if min(size,span)<17:return
    rail=curve([(0,.23),(.23,0),(.70,.02),(1,.21),(.93,.75),
                (.71,1),(.22,.9),(.04,.70)])
    trim=curve([(.09,.28),(.27,.13),(.67,.13),(.86,.25),(.8,.40),
                (.33,.33),(.18,.44)])
    reg.panel("O18"+key,label,"Garnet",patch,rail,offset=offset,wall=2.0,
              radius=3.6,area=5,mount="spat" if soft else "overlay")
    reg.trim("O19"+key,"Gunmetal return","Pewter",patch,trim,
             offset=offset+2.83,wall=1.72,radius=1.75,area=2.5)


def shoe_rails(reg,shoe,heel,collar,foot,peak,flex):
    for number,direction in enumerate((-1,1),1):
        rail(reg,"H"+str(number),"Flared heel return",heel,
             (56.,91.,55.,collar-29.),2.93,sign=direction)
        rail(reg,"F"+str(number),"Instep rail",shoe,
             (.66*foot,1.08*foot,max(173.,peak+22),flex-26),6.1,sign=direction)


def ankle_rails(reg,spat):
    for number,(u0,u1) in enumerate(((75.,118.),(244.,287.)),1):
        rail(reg,"A"+str(number),"Malleolus cover",spat,
             (u0,u1,106.,157.),3.4,soft=True)


def shoe_apron(reg,foot,heel,flex,shoe,length):
    gap=reg.fit.a["shoe_gap"]
    # Short heel-to-instep returns. Keep the real trainer outsole clear and
    # stop behind the crease. The one-piece return moves with the toe box.
    end=flex-21
    for index,side in enumerate((-1,1),1):
        def quarter(u,v,t):
            edge=np.interp(u,[12,30,59,80,104,139,168,end],
                           [heel-1,heel+9,heel+15,heel+12,foot+11,foot+10,foot+10,foot+9])
            cant=np.interp(v,[24,32,43,52,87],[5.5,3.,.5,0,-1.])
            facet=.9*np.maximum(0,1.-abs((v-((u-90)*-.11+54))/7))
            return np.column_stack((side*(edge+gap-cant+facet+t),-u,v))
        reg.panel(f"O20{index}","Sculpted midfoot quarter","Crimson",quarter,
                  [(12,44),(23,32),(60,28),(99,35),(125,34),(147,29),(end-20,32),
                   (end,35),(end+13,54),(end-32,67),(153,73),(126,91),(117,103),
                   (97,105),(82,100),(68,85),(56,78),(32,64)],
                  area=8,radius=2.6,wall=2.25)
        reg.trim(f"O21{index}","Quarter step","Garnet",quarter,
                 [(25,46),(31,40),(60,34),(96,42),(122,40),
                  (146,36),(end-19,37),(end-9,41),(170,44),(146,42),
                  (112,49),(83,48),(57,43)],area=5,wall=1.93,offset=2.94)
        reg.trim(f"O22{index}","Heel bridge accent","Garnet",quarter,
                 [(66,67),(81,54),(138,54),(162,61),(121,65),
                  (91,89),(83,89),(92,70),(74,69)],offset=2.98,area=6,wall=1.9)

    # A ribbed stretch gaiter dresses the toe crease; no rigid panel spans
    # that hinge. The textile follows the trainer and has to fold at toe-off.
    def hinge(u,v,t):
        # Both ends of the stretch knit drop under adjoining plates. Keep the
        # three free ridges in the gap, clear of the rigid sole and side returns.
        x=np.abs(u)
        aft=np.interp(x,[0,35,61,88],[0,-6,-4,5])
        toe=np.interp(x,[0,36,65,88],[35,30,29,37])
        band=(v-flex-aft)/(toe-aft)
        fold=np.clip((band-.02)*4.9,0.,1.)*np.clip((.97-band)*5.2,0.,1.)
        fold=fold*fold*(3.-2.*fold)
        crest=.5+.5*np.cos((band-.5)*6.*np.pi)
        return shoe(u,v,t-3.6+fold*(3.7+2.7*crest)+2.*np.clip(1.-band*4.,0.,1.))
    gusset=reg.panel("O24","Accordion above shoe flex","Garnet",hinge,
              [(-88,flex-5),(-66,flex-12),(-33,flex-15),(0,flex-10),
               (34,flex-15),(64,flex-12),(88,flex-5),(85,flex+42),
               (61,flex+38),(33,flex+40),(0,flex+44),
               (-35,flex+40),(-63,flex+38),(-86,flex+42)],
              area=1.04,wall=1.48,mount="toe-knit",printable=False)
    gusset.metadata["stockGroup"]="trainer-gusset-pair"
    panel_id=next(reversed(reg.parts))
    # Separate short marks follow the toe gusset and leave its crease open.
    for j,(left,right) in enumerate(((-28.,-14.),(14.,28.)),1):
        u=np.linspace(left,right,11)
        v=flex+18.+2.*np.abs(u)/28.
        band=list(zip(u,v-1.2))+list(zip(u[::-1],v[::-1]+1.2))
        stripe=reg.panel(f"O27{j}","Toe flex ribbon "+str(j),"Pewter" if j==1 else "Gold",
                         hinge,band,offset=2.32,wall=.38,area=.32,radius=.55,
                         mount="toe-knit",printable=False)
        stripe.metadata.update(stockGroup=gusset.metadata["stockGroup"],host=panel_id,
                               textileDecoration={"metallicFinishOptional":True,
                                   "placementRule":"Follow O24. Center 18–20 mm ahead of the toe break."})
