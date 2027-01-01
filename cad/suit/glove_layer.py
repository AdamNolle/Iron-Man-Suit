"""Soft glove shells for the workbench, never substituted for the fitting mesh.

Use the same measured finger axes as the paper cards. The back of each glove
finger follows the inner edge of its separate textile saddles, even if a
reconstructed fingertip ends early. These surfaces carry no load.
"""
import numpy as np
import trimesh
from scipy.ndimage import gaussian_filter1d

from arms import digit_layout
from fitting import SIDES, hand_frame, transform_matrix, smoothstep


def finger(reg, sign, index):
    fit=reg.fit
    side=SIDES[sign]
    letter=side[0].upper()
    m=lambda key:fit.mm[key+"_"+side]
    info=fit.arm_info[side]
    wrist=info["upper_mockup"]+info["lower_mockup"]
    root=hand_frame(fit,sign) @ transform_matrix((0,0,-wrist))
    palm=min(m("palm_length"),m("hand_length")-m("middle_length"))
    width=m("palm_width")
    name,first,last,at,size=digit_layout(sign)[index]
    length=m(name+"_length")
    thumb=index==0
    start=palm*at
    end=start+length
    # Project narrow central strips of the backing to the finger axis.
    stations=[]
    code=index+4
    count=2 if thumb else 3
    for j in range(1,count+1):
        k=f"C-D{code}{j}T-{letter}" if code<8 else f"C-D9{j}-{letter}"
        mesh=reg.parts[k].mesh
        chart=mesh.metadata["uv"]
        xyz=(mesh.vertices[:len(chart)]-root[:3,3])@root[:3,:3]
        keep=np.abs(chart[:,0])<size*.22
        x,y,z=xyz[keep].T
        y+=.095*chart[keep,0]**2
        for a in np.linspace(-z.max()+1.,-z.min()-1.,max(3,int(np.ptp(z)/3))):
            w=np.exp(-.22*(z+a)**2)
            stations.append((a,np.average(x-chart[keep,0]*1.39,weights=w),
                              np.average(y,weights=w)))
    t,x,y=np.array(sorted(stations)).T
    # The proximal hood disappears inside the palm. On the open grip
    # side the fabric passes over the pad and returns along the thumb.
    lead=36 if thumb else (35 if index==4 else 25)
    origin=start-lead
    dist=np.linspace(origin+.01,end-.01,int((end-origin)/1.12)+1)
    frac=np.clip((dist-start)/length,0.,1.)
    axis=width*(first+(last-first)*frac)
    offset=np.clip(x-width*(first+(last-first)*(t-start)/length),-size*.34,size*.34)
    cx=axis+gaussian_filter1d(np.interp(dist,t,offset),4.)
    back=gaussian_filter1d(np.interp(dist,t,y),1.95)
    rise=smoothstep((start+2.-dist)/(lead+2))
    cx+=rise*(.58*first*width-cx)
    back+=rise*(10.-back)
    # Folds at the two bends, then a rounded cloth seam at the tape end.
    bends=[0.,.55] if thumb else [0.,.43,.74]
    crease=sum(np.exp(-((dist-start-length*a)/2.2)**2) for a in bends)
    edge=np.minimum((dist-origin)/10.,(end-dist)/(size*.54))
    roll=np.sqrt(1.-np.clip(1.-edge,0.,1.)**2)
    rx=size*(.49-.076*frac+.15*rise)-.35*crease
    ry=size*(.66-.105*frac+.07*rise)
    angle=np.linspace(0.,2.*np.pi,32,endpoint=False)
    u,v=np.sin(angle),np.cos(angle)
    px=cx[:,None]+(rx*roll)[:,None]*u
    py=(back-ry)[:,None]+(ry*roll)[:,None]*v
    py+=crease[:,None]*np.where(v<0,-v*.68,-v*.12)
    pz=-np.broadcast_to(dist[:,None],px.shape)
    xyz=np.stack([px,py,pz],axis=-1).reshape(-1,3)
    # Pull the virtual knit under each return, including narrowed little-finger
    # saddles. Intersect rays from the finger's centreline against the actual
    # prints. Extend constraints across the lace slots and soften the joins.
    from scipy.ndimage import gaussian_filter, minimum_filter
    shell=trimesh.util.concatenate([reg.parts[f"C-D{code}{j}-{letter}"].mesh
                                   for j in range(1,count+1)])
    shell.apply_transform(np.linalg.inv(root))
    spine=np.column_stack([cx,back-ry,-dist])
    starts=np.repeat(spine,len(angle),axis=0)
    directions=xyz-starts
    lengths=np.linalg.norm(directions,axis=1)
    directions/=lengths[:,None]
    hits,ix,_=shell.ray.intersects_location(starts,directions,multiple_hits=False)
    budget=np.full(len(xyz),64.)
    budget[ix]=np.linalg.norm(hits-starts[ix],axis=1)-1.00
    shrink=np.maximum(0.,lengths-budget).reshape(px.shape)
    mode=("nearest","wrap")
    shrink=-minimum_filter(-shrink,size=(3,3),mode=mode)
    shrink=gaussian_filter(shrink,sigma=(1.05,.85),mode=mode)
    xyz-=np.minimum(shrink.ravel(),lengths*.60)[:,None]*directions
    rings=np.arange(len(xyz)).reshape(px.shape)
    a,b=rings[:-1].ravel(),rings[1:].ravel()
    c,d=np.roll(rings,-1,axis=1)[:-1].ravel(),np.roll(rings,-1,axis=1)[1:].ravel()
    f=np.vstack([np.c_[a,b,c],np.c_[b,d,c]])
    for ring in [rings[0],rings[-1][::-1]]:
        f=np.vstack([f,np.c_[np.full(len(ring),len(xyz)),ring,np.roll(ring,-1)]])
        xyz=np.vstack([xyz,xyz[ring].mean(axis=0)])
    glove=trimesh.Trimesh(xyz,f,process=False)
    if glove.volume<0: glove.invert()
    if not glove.is_volume: raise ValueError(f"Broken {side} {name} glove")
    return glove.apply_transform(root)


def complete_gloves(reg):
    return [finger(reg,sign,j) for sign in SIDES for j in range(5)]
