"""Independent ridges in the open mock neck of the garment.

All coordinates are millimeters in the shirt pattern, relative to the
sternal notch. The front and back pieces end on the cloth. No hoop,
closure, adhesive, plastic or strap encircles the neck.
"""
import numpy as np
from fitting import smoothstep
from geometry import skin

STOCK="mock-neck-shirt"

# Line of the centre front is turned down. The notch in each wing
# keeps the transition onto the trapezius clear of the top stitch.
FRONT=(
    ("Crimson",[(0,67),(28,69),(48,75),(63,80),(66,85),(58,89),
                (43,86),(31,83),(0,82)]),
    ("Garnet",[(0,85),(33,86),(63,94),(87,97),(79,103),(64,105),
               (40,100),(22,99),(0,97)]),
    ("Crimson",[(0,100),(19,102),(39,103),(54,108),(49,113),
                (37,115),(19,111),(0,111)]),
)
BACK=(
    ("Garnet",[(0,37),(29,40),(59,49),(91,58),(99,67),(96,72),(84,74),
               (58,67),(29,58),(0,54)]),
    ("Crimson",[(0,57),(28,61),(57,70),(82,77),(93,83),(87,92),(70,91),
                (43,83),(25,76),(0,73)]),
    ("Garnet",[(0,76),(23,79),(42,86),(69,94),(79,97),(71,106),
               (52,104),(24,96),(0,93)]),
    ("Crimson",[(0,96),(24,99),(52,107),(53,114),(37,115),
                (15,111),(0,110)]),
)

def build_collar(reg):
    f=reg.fit
    # Develop both folds on a constant normal allowance. An axial
    # offset alone leaves too little ease beside steep neck sections.
    body=f.mannequin.core.copy()
    body.vertices=body.vertices+2.75*body.vertex_normals
    width=np.clip(f.mm["neck_loop"]/404.,.93,1.07)
    rise=np.clip(f.mm["chin_clearance"]/135.,.88,1.035)
    reg.group("Chest", move="textile", mount="textile")
    pieces=[]
    for direction,family in ((-1,FRONT),(1,BACK)):
        for index,(color,leaf) in enumerate(family,1):
            vertices=leaf+ [(-x,z) for x,z in reversed(leaf) if x!=0]
            # The edge rows define local rib height. Use a single sheet of
            # soft fabric on each face to avoid a stack of stiff rings.
            split=int(np.argmax(np.asarray(leaf)[:,0]))
            low=leaf[:split+1]
            top=sorted(leaf[split+1:])
            cache={}
            def textile(u,v,t):
                if "surface" not in cache:
                    origins=np.column_stack((u*width,np.full_like(u,direction*380.),f.notch+v*rise))
                    hits,rows,_=body.ray.intersects_location(origins,np.tile((0.,-direction,0.),(len(u),1)),multiple_hits=False)
                    if len(rows)!=len(u):
                        raise ValueError("Recheck mock neck outline against the paper trial")
                    origins[rows]=hits
                    cache["surface"]=origins
                au=np.abs(u)
                base=np.interp(au,*zip(*low))
                limit=np.interp(au,*zip(*top))
                q=np.clip((v-base)/np.maximum(limit-base,1.),0.,1.)
                dome=np.interp(q,[0.,.13,.29,.36,.62,.86,1.],[0.,.8,3.9,4.1,3.,1.8,.25])
                # Raised double welt with a central dart and two short
                # hems that trace the fold without enclosing the throat.
                peak=(dome+.54*np.exp(-((q-.71)/.075)**2))
                peak*=smoothstep((max(x for x,_ in leaf)-au)/17.)
                peak*=.6+.4*smoothstep((au-1.)/4.)
                surface=cache["surface"].copy()
                surface[:,1]+=direction*(t+peak)
                return surface
            mesh=skin(textile,vertices,0.,.82,radius=1.75,area=1.65)
            tag="NK"+str(index+(0 if direction<0 else len(FRONT))).zfill(2)
            name="Chest" if direction<0 else "Nape"
            mesh.metadata.update(stockGroup=STOCK,flexible=True,
                                 construction="Sewn relief in two open mock-neck panels")
            pieces.append(reg.add(tag,name+" collar fold "+str(index),color,
                                  mesh,mount="textile",printable=False))
    return pieces

def neck_field(fit, points, matrix, *, gradients=False):
    """Drape the shirt with a nod followed by a twist about the neck.

    The side mask on the nod depends only on X. The twist weight is
    constant along each circle about Z. Its Jacobian determinant is one,
    including in the falloff region near the shoulder. For the nod the
    determinant is 1 + (y - pivot_y) * d(pitch)/dz by the rank-one
    determinant formula. This lets the pose test flag local inversions.
    """
    nod=np.arctan2(matrix[2,1],matrix[2,2])
    yaw=np.arctan2(matrix[1,0],matrix[0,0])
    pivot_z=fit.eye-39.
    x=points[:,0]
    y=points[:,1]-fit.head_y
    z=points[:,2]-pivot_z
    height=np.clip((z+156.)/90.,0.,1.)
    reach=smoothstep((161.-np.abs(x))/68.)
    pitch=nod*smoothstep(height)*reach
    c,s=np.cos(pitch),np.sin(pitch)
    pitched_y=c*y-s*z
    pitched_z=s*y+c*z
    radius=np.hypot(x,pitched_y)
    lift=smoothstep((pitched_z+154.)/92.)
    turning=yaw*lift*smoothstep((153.+31.*lift-radius)/58.)
    c,s=np.cos(turning),np.sin(turning)
    draped=np.column_stack((c*x-s*pitched_y, s*x+c*pitched_y+fit.head_y,
                             pitched_z+pivot_z))
    if not gradients:
        return draped
    slope=nod*6.*height*(1-height)*reach/90.
    return draped, 1.+y*slope
