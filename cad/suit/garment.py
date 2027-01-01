"""The visible surface of the two-piece stretch suit, socks and gloves.

A separate glove layer completes the fingers over the unchanged fitting proxy. A common
UV field describes where the continuous cloth shows through flex breaks.
It is a finish study. It adds no rigid volume and grants no extra clearance.
"""
from functools import lru_cache

import numpy as np
from PIL import Image
import trimesh

from fitting import SIDES, hand_frame, smoothstep


def deltoid_ink(across, front, length):
    """Two-tone front socket woven into the continuous upper sleeve."""
    axis=across+53.+.21*length
    half_width=28.-12.*smoothstep((length-10.)/65.)
    panel=(smoothstep((half_width-np.abs(axis))/8.)
           *smoothstep((length+48.)/12.)*smoothstep((81.-length)/16.)
           *smoothstep((-front-34.)/17.))
    stripe_axis=axis-6.+.095*length
    stripe=(smoothstep((8.5-np.abs(stripe_axis))/3.8)
            *smoothstep((length+37.)/9.)*smoothstep((64.-length)/13.))
    return panel,.9-.133*stripe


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
    # In the swept zone of the jaw, two chevrons are woven flat. The
    # raised decorations start higher up the shirt where depth permits.
    v=z-f.notch
    rise=np.interp(side,[0.,31.,64.,96.,124.],[0.,2.3,9.2,15.,25.])
    drape=v-rise
    herring=smoothstep((-y-17.)/33.)*smoothstep((128.-side)/32.)*neck
    herring*=smoothstep((79.-drape)/16.)*smoothstep((drape-21.)/12.)
    piping=(.23*smoothstep((5.-abs(drape-49.))/4.)+
            .28*smoothstep((4.-abs(drape-65.))/4.))
    u=u*(1.-herring)+herring*(.815-piping)
    # A monotone warp keeps the woven ribs from doubling back over
    # the clavicle. Introduce the chevron well below the neckline.
    lead=smoothstep((z-f.notch+139.)/178.)
    phase=phase+lead*(-rise-.23*side+.039*y)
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
        ribs=-length-.1*front+.22*np.abs(inner)
        fan,ink=deltoid_ink(inner,front,length)
        zone=zone*(1.-fan)+ink*fan
        ribs+=fan*(.24*(inner+53.)+.085*(front+62.))
        # The cuff follows the forearm. The glove's continuous dorsal
        # stretch knit and palmar grip run around the rolled hand instead.
        palm_width=f.mm["palm_width_"+name]
        hand=hand_frame(f,sign)
        across,back,along=((vertices-hand[:3,3])@hand[:3,:3]).T
        depth=-along-wrist
        glove=smoothstep((depth+3.)/28.)
        thumb=smoothstep((across-.39*palm_width)/(.22*palm_width))
        median=np.clip(.16*across,-10.,7.)*(1.-.86*thumb)
        dorsal=smoothstep((back-median+8.)/13.)
        edge=smoothstep((np.abs(across)-.13*palm_width)/(.38*palm_width))
        burgundy=.778+.078*edge
        grip=.443+.012*smoothstep((back+27.)/14.)
        zone=zone*(1.-glove)+glove*((1.-dorsal)*grip+dorsal*burgundy)
        hand_ribs=-depth+.21*np.sqrt(across**2+6.**2)+.045*back
        ribs=ribs*(1.-glove)+(-wrist+hand_ribs)*glove
        u[forearm]=zone[forearm]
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


@lru_cache(maxsize=4)
def strap_swatch(name, width):
    """Finished selvedges, short bar tacks and contrasting release indicators."""
    size=448
    dark=name=="P20"
    j,i=np.mgrid[:size,:size]
    x=((i+.5)/size-.5)*width
    # Y runs from the free edge upward on the outer surface, in mm.
    y=60.-(j+.5)*60./size
    edge=width*.5-np.abs(x)
    warp=2*np.pi*(x/.57)
    weft=2*np.pi*(y/.67)
    weave=.92+.087*np.sin(warp)*np.cos(weft)+.056*np.cos(2*weft+.43*warp)
    weave+=.047*np.cos(2*np.pi*(np.abs(x)/1.38+y/2.36))
    border=np.clip((edge-.28)/.80,0,1)
    sew=(.43+.57*border)*(.88+.12*np.sin(3.1*x)**2)
    stripe=(np.abs(edge-1.52)<.25) & ((y/3.4)%1.<.69)
    tacks=((np.abs(y-2.25)<.65)|(np.abs(y-15.1)<.54)) & (edge>1.3)
    stitch=(.92+.19*np.cos(warp))*tacks+.86*stripe
    tone=(44,44,51) if dark else (164,29,38)
    rgb=np.array(tone)*(weave*sew)[:,:,None]
    rgb+=stitch[:,:,None]*np.array([33,29,22] if dark else [59,51,36])
    # The small apron end is flush. The two chest ends echo the molded
    # chevrons without changing their tactile difference.
    if name in ("G55","G56","P20"):
        levels=(5.55,) if name=="G55" else (4.55,8.65)
        for start in levels:
            length=width*(.306 if len(levels)==1 else .318)
            chevron=start+np.abs(x)*(5.75 if len(levels)==1 else 2.8)/length
            on=(np.abs(x)<length) & (np.abs(y-chevron)<(1.26 if len(levels)==1 else .98))
            accent=np.array([102,95,91] if dark else [236,128,80])
            rgb[on]=accent*weave[on,None]
    return Image.fromarray(np.clip(rgb,0,255).astype(np.uint8))


@lru_cache(maxsize=32)
def glove_swatch(code):
    """Dorsal woven stripes and open crease zones on the soft glove."""
    count=256
    r,c=np.mgrid[:count,:count]
    u=2.*(c+.5)/count-1.
    v=1.-(r+.5)/count
    fine=np.sin(2*np.pi*(u*35.+v*52.))*np.cos(2*np.pi*(u*30.-v*49.))
    twill=.93+.07*fine+.028*np.cos(2*np.pi*(u*16.+v*43.))
    wrap=smoothstep((.98-np.abs(u))/.28)
    if code=="D26":
        # Stepped ribs continue the wrist armor into the moving glove cuff.
        step=v+.16*np.abs(u)-.045*u
        silver=sum(smoothstep((.072-np.abs(step-h))/.035) for h in (.33,.60,.84))*wrap
        wine=smoothstep((.73-np.abs(u))/.33)
    elif code=="D28":
        # A broad knuckle web with four small creases in the same cloth.
        step=v+.11*np.abs(u)
        groove=np.maximum(0.,np.cos((u+.08)*np.pi*3.75))**12
        silver=smoothstep((.22-np.abs(step-.56))/.105)*wrap*(1.-.71*groove)
        wine=smoothstep((.88-np.abs(u))/.52)
    elif code=="D27":
        step=v+.20*np.abs(u)
        silver=smoothstep((.09-np.abs(step-.74))/.055)*wrap
        wine=smoothstep((.76-np.abs(u))/.5)
    elif code in ("D29","D30"):
        # Palm-side grip uses matte fabric and a small arcuate topstitch.
        silver=.12*smoothstep((.105-np.abs(v+.15*u*u-.81))/.055)*wrap
        wine=.15*wrap
    else:
        shoulder=smoothstep((np.abs(u)-.21)/.26)*wrap
        crease=smoothstep((v-.10)/.18)*smoothstep((.92-v)/.18)
        silver=.67*shoulder*crease
        wine=wrap*smoothstep((v+.11)/.47)
    silver=np.clip(silver,0.,1.)
    red=np.array([95.,19.,29.])+wine[:,:,None]*[46.,12.,10.]
    pewter=np.array([111.,100.,111.])
    rgb=(red*(1.-silver[:,:,None])+pewter*silver[:,:,None])*twill[:,:,None]
    return Image.fromarray(np.clip(rgb,0.,255.).astype(np.uint8))


def web_dressing(mesh):
    key=mesh.metadata.pop("webCode")
    width=float(mesh.metadata.pop("webWidth"))
    uv=np.asarray(mesh.metadata.pop("webUV"))
    glove=key.startswith("D")
    if glove:
        texture=glove_swatch(key)
        metallic,roughness=(.025,.74) if key in ("D29","D30") else (.22,.48)
    else:
        texture=strap_swatch(key,width)
        metallic,roughness=.045,.72
    mat=trimesh.visual.material.PBRMaterial(name="Weave "+key,baseColorTexture=texture,
                 baseColorFactor=[255,255,255,255],metallicFactor=metallic,roughnessFactor=roughness)
    return trimesh.visual.TextureVisuals(uv=uv,material=mat)


def dressed(mesh,fit,view,neutral=None):
    uv=fabric_uv(np.asarray((mesh if neutral is None else neutral).vertices),fit)
    mesh.metadata.clear()
    mesh.apply_transform(view)
    pbr=trimesh.visual.material.PBRMaterial(name="Ribbed stretch layer",
            baseColorTexture=ribbed_weave(),baseColorFactor=[255,255,255,255],
            metallicFactor=.11,roughnessFactor=.52,doubleSided=True)
    mesh.visual=trimesh.visual.TextureVisuals(uv=uv,material=pbr)
    return mesh
