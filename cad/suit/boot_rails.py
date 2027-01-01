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
    # stop behind the crease. The separate toe wraps move with the toe box.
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
        def toe_edge(u,v,t):
            edge=np.interp(u,[flex+24,flex+38,length-29,length-14,length+5,length+gap],
                           [foot+4,foot+7,foot+6,foot,foot-9,foot-19])
            slope=np.interp(v,[23,31,39,57],[-4,-1,1,2])
            return np.column_stack((side*(edge+gap+slope+t),-u,v))
        reg.panel(f"O23{index}","Toe box corner","Crimson",toe_edge,
                  [(flex+30,40),(flex+37,30),(length-5,30),(length+6,35),
                   (length+7,43),(length+3,58),(length-10,66),(flex+34,59)],
                   area=5,wall=2.18,radius=2.5)

    # A ribbed stretch gaiter dresses the toe crease; no rigid panel spans
    # that hinge. The textile follows the trainer and has to fold at toe-off.
    def hinge(u,v,t):
        r=np.sin((v-flex-3)*np.pi/8.)**2
        return shoe(u,v,t+2.2+2.3*r)
    reg.panel("O24","Accordion above shoe flex","Garnet",hinge,
              [(-88,flex+8),(-66,flex+2),(-33,flex-2),(0,flex+3),
               (34,flex-2),(64,flex+2),(88,flex+8),(84,flex+32),
               (61,flex+26),(33,flex+27),(0,flex+25),
               (-35,flex+27),(-63,flex+26),(-86,flex+31)],
              area=2.4,wall=1.65,mount="toe-knit",printable=False)
