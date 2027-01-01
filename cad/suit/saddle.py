"""Tapered rear thigh gaiter. A continuous stretch insert, no rigid knee bridge."""

import numpy as np

from fitting import SIDES, smoothstep, transform_matrix
from geometry import skin
from thigh import Thigh


def build_saddles(reg):
    fit=reg.fit
    mannequin=not hasattr(fit,"scan")
    body=fit.mesh() if mannequin else fit.body()
    for sign,side in SIDES.items():
        model=Thigh(fit,sign)
        knee=model.z0
        base={}
        def fabric(u,v,t):
            z,rx,ry,cx,cy=model.section(v)
            if not np.any(t):
                # The axis comes from the tape profile. The corrected mesh
                # underneath only sets the rear garment contact surface.
                angle=u/78.
                x=cx+rx*np.sin(angle)
                origins=np.c_[sign*x,np.full_like(x,350.),knee+z]
                pts,idx,_=body.ray.intersects_location(origins,np.tile((0.,-1.,0.),(len(u),1)),multiple_hits=False)
                if len(idx)!=len(u):
                    raise ValueError("Missing posterior knee drape "+side+" "+str(np.setdiff1d(np.arange(len(u)),idx).size))
                rear=np.empty_like(x)
                rear[idx]=pts[:,1]
                base.clear()
                base.update(x=x,y=rear)
            # Double folds follow a stack of pointed chevrons, flattening
            # into the unbroken garment near the outer and flexing edges.
            q=np.sqrt(u*u+4.)
            seam=v-.30*q+.00042*u**2
            rim=smoothstep((57.-q)/18.)*smoothstep((v-25.)/22.)*smoothstep((175.-v)/26.)
            run=np.mod(seam-4.,16.)
            roll=(smoothstep((run-1.)/4.)-smoothstep((run-10.5)/4.5))
            band=.71+rim*(1.32*roll+.24*np.cos(.39*(run-4.))**4)
            return np.column_stack((base["x"],base["y"]+1.50+t*band,v))

        frame=transform_matrix((0.,0.,knee),side=sign)
        reg.group("Thighs",sign=sign,matrix=frame,mount="textile")
        shape=[(-53,81),(-49,123),(-36,153),(-10,164),(17,161),(41,145),
               (55,107),(55,60),(47,40),(19,31),(0,24),(-24,30),(-48,41)]
        panel=skin(fabric,shape,offset=0.,wall=.9,radius=3.,area=2.3)
        panel.metadata.update(stockGroup="compression-leggings",textile="knitted rear chevrons",
                              flexible=True,linkedSegment="Thighs",openEnds="taper to the leggings")
        reg.add("YK01","Rear thigh knit return","Garnet",panel,mount="textile",printable=False)
