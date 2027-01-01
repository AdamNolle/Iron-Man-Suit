"""The visible surface of the two-piece stretch suit, socks and gloves.

The geometry is the unchanged, closed fitting proxy in millimeters. A common
UV field describes where the continuous cloth shows through flex breaks.
It is a finish study. It adds no rigid volume and grants no extra clearance.
"""
from functools import lru_cache

import numpy as np
from PIL import Image
import trimesh

from fitting import SIDES, smoothstep


def fabric_uv(vertices, f):
    """Color across a seam on U. One repeating 24 mm rib pair along V."""
    x,y,z=vertices.T
    side=np.abs(x)
    # Deep wine under the chest. Gunmetal at the center of the lower back,
    # with a narrow woven chevron echoed beneath the detachable apron.
    u=.79-.25*smoothstep((side-100)/80)
    u-=.16*smoothstep((y-60)/42)*smoothstep((60-side)/28)
    phase=(z+.24*side-.065*y)
    # Keep the front of the head and the ear apertures an unlit neutral
    # proxy. The mock neck is an open, soft, vented shirt collar.
    neck=smoothstep((z-f.notch-9)/45)
    # Clavicle panels stop outside the swept jaw. A soft high-neck shirt
    # continues over both shoulders in a deep red herringbone knit.
    seam=side+.34*y-124.
    yoke=.79+.09*smoothstep((side-57)/67)
    yoke-=.20*smoothstep((17.-abs(seam))/12)
    yoke-=.14*smoothstep((57.-side)/24)
    u=u*(1-neck)+neck*yoke
    phase=phase*(1-neck)+(z-.21*side+.14*y+.19*np.abs(seam))*neck
    for sign,name in SIDES.items():
        positive=x*sign>0
        knee=f.mm["knee_height_"+name]
        through=f.joint-knee
        arm=f.arm[sign]
        local=(vertices-arm[:3,3])@arm[:3,:3]
        inner,front,down=local.T
        length=-down
        arm_height=f.arm_info[name]["upper_mockup"]
        wrist=arm_height+f.arm_info[name]["lower_mockup"]
        forearm=positive & (inner>-101) & (length>-82) & (length<wrist+260)
        # Render an uninterrupted sleeve under the floating elbow panels.
        # Follow the same arm axis as the paper fit templates.
        zone=.69+.14*np.tanh(1.4*(inner+12)/37)
        zone-=.14*smoothstep((front-18)/22)
        zone+=.09*np.sin(length*.018)
        gloved=smoothstep((length-wrist-3)/42)
        grip=.59+.18*np.tanh((inner+front)/23)
        zone=zone*(1-gloved)+grip*gloved
        u[forearm]=zone[forearm]
        ribs=-length-.1*front+.22*np.abs(inner)
        phase[forearm]=ribs[forearm]
        leg=positive & ~forearm & (z<f.joint+115)
        # The seat yoke and the upper knee reinforcement are integral
        # panels of the same stretch leggings. Following the fabric UVs
        # avoids duplicating the wearer's surface with a rigid thigh cap.
        outside=smoothstep((side-131)/74)
        inner_hip=smoothstep((side-15)/60)
        base=.58+.22*inner_hip+.05*outside
        rear=smoothstep((y-42.)/67.)
        seam=np.abs((z-f.joint+68.)-.28*side)
        chevron=smoothstep((15.-seam)/12.)
        rear_edge=smoothstep((14.-np.abs(side-95.-.28*(z-f.joint)))/13.)
        base-=rear*(.015+.135*chevron+.06*rear_edge)
        # Free center opening under the removable P01/P02 apron.
        welt=np.abs(side-np.clip(20.+.14*(f.joint-z),18.,46.))
        fly=smoothstep((13.-welt)/10.)*smoothstep((-40.-y)/40.)
        base-=.08*fly*smoothstep((z-f.joint+139.)/58.)
        calf=smoothstep((knee+through*.54-z)/120.)
        crease=abs(z-knee)-.21*np.abs(side-127.)
        rail=smoothstep((11.-np.abs(crease-54.))/9.)
        hamstring=.54+.24*smoothstep((85.-y)/81.)+.095*outside
        hamstring+=rear*(.2-.16*rail)*smoothstep((146.-abs(z-knee))/80.)
        tone=base*(1-calf)+hamstring*calf
        u[leg]=tone[leg]
        ribs=z-(.51-.37*calf)*side+.047*y
        ribs+=rear*((1.-calf)*.07*side+calf*.26*np.abs(side-127.))
        phase[leg]=ribs[leg]
    cap=smoothstep((z-f.eye+122)/27)*smoothstep((135-side)/32)
    u=u*(1-cap)+.06*cap
    return np.column_stack((np.clip(u,.03,.965),phase/24))


@lru_cache(maxsize=1)
def ribbed_weave():
    """Generate a small seamless swatch for the preview material in sRGB."""
    w,h=512,256
    b,a=np.mgrid[0:h,0:w]
    u=(a+.5)/w
    v=(b+.5)/h
    key=[0.,.12,.26,.36,.405,.43,.48,.64,.685,.71,.76,.9,1.]
    palette=np.array([(29,31,37),(26,27,31),(46,44,50),(47,43,51),
                      (84,79,76),(27,25,32),(83,18,30),(110,17,30),
                      (67,11,19),(82,14,24),(146,27,37),(119,16,27),(100,14,21)])
    color=np.stack([np.interp(u,key,row) for row in palette.T],axis=-1)
    # Paired tucks, a needle stripe and diagonally interlocked yarn.
    wave=2*np.pi*(v*2+.11*u)
    furrow=np.maximum(0.,np.cos(wave))**10
    bead=np.maximum(0.,np.cos(wave+.76))**14
    twill=np.sin(2*np.pi*(u*93+v*28))*np.sin(2*np.pi*(u*93-v*28))
    stripe=np.cos(2*np.pi*(v*6+.33*u))
    strength=smoothstep((u-.12)/.27)
    brightness=1+strength*(-.43*furrow+.16*bead+.055*stripe+.075*twill)
    rgb=np.clip(color*brightness[:,:,None],0,255)
    return Image.fromarray(rgb.astype(np.uint8))


def dressed(mesh,fit,view,neutral=None):
    uv=fabric_uv(np.asarray((mesh if neutral is None else neutral).vertices),fit)
    mesh.metadata.clear()
    mesh.apply_transform(view)
    pbr=trimesh.visual.material.PBRMaterial(name="Ribbed stretch layer",
            baseColorTexture=ribbed_weave(),baseColorFactor=[255,255,255,255],
            metallicFactor=.11,roughnessFactor=.52,doubleSided=True)
    mesh.visual=trimesh.visual.TextureVisuals(uv=uv,material=pbr)
    return mesh
