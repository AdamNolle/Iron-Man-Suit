"""Cut lines for the high-stretch hip yokes of the continuous leggings.

Each mapped fold is part of the same fabric. The front and rear leave the
fly, seat crease and inseam free. The armor terminates on either side of
the seam, so a crease can flatten without loading a hard bridge.
"""
import numpy as np

from fitting import SIDES, transform_matrix, smoothstep
from geometry import skin


# Coordinates on a half-front or half-back. X is distance from the midline.
# The leading tips interlock in projection, with a narrow reveal of knit.
FRONT=(
    ("Crimson",[(49,-63),(77,-45),(116,-43),(149,-62),(166,-78),(139,-72),
                (108,-71),(73,-79),(48,-93),(36,-100),(37,-88)]),
    ("Garnet",[(21,-117),(44,-98),(77,-83),(113,-76),(155,-79),(176,-95),
               (148,-91),(118,-93),(81,-104),(52,-119),(28,-139),(19,-139)]),
    ("Crimson",[(23,-144),(45,-129),(92,-104),(132,-96),(151,-98),(123,-110),
                (95,-123),(71,-143),(50,-164),(35,-171),(24,-162)]),
    ("Garnet",[(40,-176),(56,-163),(76,-143),(116,-118),(104,-151),(80,-175),
               (64,-205),(53,-211),(46,-199)]),
    ("Crimson",[(38,-22),(78,2),(113,3),(150,-11),(171,-24),(186,-50),
                (147,-34),(106,-30),(65,-36),(34,-55)]),
    ("Garnet",[(29,11),(65,41),(109,52),(156,37),(176,18),(184,-24),
               (158,-5),(116,11),(77,9),(44,-9),(26,-18)]),
)
REAR=(
    ("Crimson",[(10,12),(59,27),(108,22),(157,6),(180,-27),(149,-16),
                (105,-10),(67,-15),(30,-26),(9,-28)]),
    ("Garnet",[(8,-33),(34,-31),(83,-17),(132,-17),(170,-27),(187,-45),
               (166,-45),(121,-38),(77,-42),(28,-59),(9,-60)]),
    ("Crimson",[(9,-66),(32,-64),(78,-47),(122,-44),(172,-51),(179,-68),
                (141,-64),(100,-68),(72,-74),(31,-96),(12,-91)]),
    ("Garnet",[(16,-100),(31,-102),(69,-79),(108,-72),(152,-69),(166,-83),
               (129,-86),(101,-96),(68,-112),(48,-134),(29,-130)]),
    ("Garnet",[(34,-136),(51,-139),(76,-113),(115,-93),(128,-94),
               (92,-123),(73,-148),(54,-177),(41,-165)]),
)


def garment_fields(body,fit,sign,direction,patterns):
    width=(.903 if hasattr(fit,"outline") else float(np.clip(fit.mm["hip_width"]/400.,.95,1.04)))
    from thigh import Thigh
    tape=Thigh(fit,sign)
    state={}
    def field(u,v,t):
        x=u*width
        if hasattr(fit,"outline"):
            x+=.63*np.maximum(0.,83.-x)*smoothstep((-v-63.)/112.)
        elif not hasattr(fit,"scan"):
            # Keep the pattern over the leg of the separate public mannequin.
            x=x+.55*np.maximum(0.,84.-x)*smoothstep((-v-90.)/52.)
        if not np.any(t):
            # Only use the shorts-corrected, tape-aligned reference as the
            # drape. Hit the outermost layer even on the segmented sample.
            origin=np.column_stack((sign*x,np.full_like(u,direction*500.),v+fit.joint))
            rays=np.tile([0.,-direction,0.],(len(u),1))
            pts,ix,_=body.ray.intersects_location(origin,rays,multiple_hits=False)
            if len(ix)!=len(u):
                missed=np.setdiff1d(np.arange(len(u)),ix)
                raise ValueError(f"Check knit boundary {sign}, {direction}, {(u[missed[0]],v[missed[0]])}")
            contour=np.empty(len(u))
            contour[ix]=pts[:,1]
            _,rw,rd,cx,cy=tape.section(v+tape.length)
            # Do not pull the garment inside the nominal standing loop.
            rad=1.-np.square((x-cx)/rw)
            ellipse=cy+direction*rd*np.sqrt(np.maximum(0.,rad))
            delta=direction*(ellipse-contour)
            contour+=direction*(delta+np.hypot(delta,2.0))*.5*smoothstep(rad/.1)
            state["edge"]=contour
        # Paired tucks and a narrow woven rib across each lifted field.
        phase=v-.4*u+.0028*(u-78.)**2
        roll=(.5+.5*np.cos(phase*.51))**4
        piping=(.5+.5*np.cos(phase*.51+.98))**5
        relief=t*(1.+.48*roll+.22*piping)
        return np.column_stack((x,state["edge"]+direction*(1.65+relief),v))
    for finish,pattern in patterns:
        yield finish,skin(field,pattern,offset=0.,wall=.8,radius=2.1,area=4.)


def build_hip_folds(reg):
    fit=reg.fit
    body=fit.body() if hasattr(fit,"scan") else fit.mesh()
    coords=body.vertices
    active=(np.abs(coords[:,0])<260.)&(np.abs(coords[:,2]-fit.joint)<256.)
    body=body.submesh([np.flatnonzero(active[body.faces].any(axis=1))],append=True,repair=False)
    for sign,side in SIDES.items():
        reg.group("Thighs",sign=sign,matrix=transform_matrix((0.,0.,fit.joint),side=sign),mount="textile")
        for direction,prefix,desc,pats in ((-1,"YF","Front hip pleat",FRONT),(1,"YR","Rear hip pleat",REAR)):
            for index,(finish,mesh) in enumerate(garment_fields(body,fit,sign,direction,pats),1):
                mesh.metadata.update(stockGroup="compression-leggings",textile="stretch jacquard",
                                     flexible=True,linkedSegment="Thighs",openEnds="clear center line")
                reg.add(prefix+f"{index:02}",desc+f" {index}",finish,mesh,mount="textile",printable=False)
