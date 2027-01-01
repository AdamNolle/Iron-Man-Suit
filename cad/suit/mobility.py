"""Coupled motion studies. These screen shell conflicts, not human joint range."""
import math

import numpy as np
import trimesh

from fitting import hand_frame, SIDES, transform_matrix
from continuous_knit import pose_split_panel


def turn(deg,axis,p):
    return trimesh.transformations.rotation_matrix(math.radians(deg),axis,p)


def pitch(deg,p):
    return turn(deg,[1,0,0],p)


def advanced(test):
    f=test.reg.fit
    dims=f.mm
    knee_centers={}
    hip_centers={}
    shoulders={}
    elbows={}
    for sign,side in SIDES.items():
        k=dims["knee_height_"+side]
        s=f.section(k,"leg",sign)
        knee_centers[side]=[s["cx"]*sign,s["cy"],k]
        hip_centers[side]=[s["cx"]*sign,20,f.joint]
        arm=f.arm[sign]
        upper=f.arm_info[side]["upper_mockup"]
        shoulders[side]=arm[:3,3]
        elbows[side]=(arm@np.array([0,0,-upper,1]))[:3]
        wrist=(arm@np.array([0,0,-upper-f.arm_info[side]["lower_mockup"],1]))[:3]
        def hand(p):
            return p.side==side and p.region=="Hands"
        test.travel(side+" wrist",hand,lambda p,d:turn(d,hand_frame(f,sign)[:3,0],wrist),
                    range(-30,31),mobility=True)
        ankle=k-dims["shin_length_"+side]
        foot=f.section(max(ankle,115),"leg",sign)
        center=[sign*foot['cx'],foot['cy'],ankle]
        from legs import ankle_fold
        def shoe(p):
            return p.side==side and p.region=="Boots"
        def foot_group(p):
            chart=p.mesh.metadata.get("gaiter")
            return chart.get("motionLink",p.id) if chart else "boot"
        for label,axis,limit in ((" ankle",[1,0,0],16),(" heel roll",[0,1,0],8)):
            test.travel(side+label,shoe,lambda p,d:turn(d,axis,center),range(-limit,limit+1),
                        mobility=True,link=foot_group,
                        deform=lambda p,d:ankle_fold(p.mesh,d,axis[1]==1)
                        if "gaiter" in p.mesh.metadata else None)
        # Move the cap and full return as one group. The trainer
        # and stretch gusset flex in use. Check that fold on the real shoe.
        toe=[center[0],foot["cy"]+.225*dims["shoe_length_"+side]-dims["bend_set_"+side],16]
        test.travel(side+" toe crease",lambda p:p.side==side and p.id.startswith(("C-O01","C-O02","C-O13","C-O14","C-O27")),
                    lambda p,d:pitch(-d,toe),range(0,31),
                    skip=lambda p:p.side==side and p.mount in ("shoe","toe-knit") and
                        "textileDecoration" not in p.mesh.metadata,mobility=True)
        test.travel(side+" arm raised",lambda p:p.side==side and p.region in
                    ("Shoulders","Upper arms","Elbows","Forearms","Hands"),
                    lambda p,d:turn(-sign*d,[0,1,0],arm[:3,3]),
                    range(0,76),mobility=True)
    def legs(p):
        return p.region in ("Thighs","Knees","Shins","Boots")
    def arms(p):
        return p.region in ("Shoulders","Upper arms","Elbows","Forearms","Hands")
    def leg_link(p):
        return (p.side,p.region in ("Shins","Boots"))
    def arm_link(p):
        return (p.side,p.region in ("Forearms","Hands"))
    def sit(p,d):
        mat=pitch(-d,hip_centers[p.side])
        if p.region in ("Shins","Boots"):
            mat=mat@pitch(d,knee_centers[p.side])
        return mat
    def bath(p):
        return p.region=="Pelvis"
    def knit_pose(p,d):
        if p.id.startswith(("C-KN01-","C-KN02-")):
            return pose_split_panel(p,f,test.body,d,hip_degrees=-d,hip_center=hip_centers[p.side])
        return None
    test.travel("seat transfer",legs,sit,range(0,91),mobility=True,skip=bath,
                link=lambda p:("textile",p.id) if p.id.startswith(("C-KN01-","C-KN02-")) else leg_link(p),
                deform=knit_pose)
    def work(p,d):
        mat=pitch(-d*.6,shoulders[p.side])
        if p.region in ("Forearms","Hands"):
            mat=mat @ pitch(-d,elbows[p.side])
        return mat
    test.travel("reach with bent elbows",arms,work,range(0,91),mobility=True,link=arm_link)
    for lead in SIDES.values():
        def walk(p,d):
            if legs(p):
                mat=pitch(d*(-1 if p.side==lead else .50),hip_centers[p.side])
                if p.region in ("Shins","Boots"):
                    mat=mat@pitch(d*(.30 if p.side==lead else .90),knee_centers[p.side])
            else:
                mat=pitch(d*(.6 if p.side==lead else -.65),shoulders[p.side])
                if p.region in ("Forearms","Hands"):
                    mat=mat@pitch(-.5*d,elbows[p.side])
            return mat
        def knit_walk(p,d):
            if p.id.startswith(("C-KN01-","C-KN02-")):
                hip_deg=d*(-1 if p.side==lead else .50)
                knee_deg=d*(.30 if p.side==lead else .90)
                return pose_split_panel(p,f,test.body,knee_deg,hip_degrees=hip_deg,hip_center=hip_centers[p.side])
            return None
        test.travel(lead+" step with arm swing",lambda p:legs(p) or arms(p),walk,
                    range(0,31),mobility=True,
                    link=lambda p:("textile",p.id) if p.id.startswith(("C-KN01-","C-KN02-")) else ("leg",leg_link(p)) if legs(p) else ("arm",arm_link(p)),
                    deform=knit_walk)
    finger_flex(test)
    center=[0,f.head_y,f.eye-40]
    # Check turns at several chin elevations. The separate centerline
    # sweeps can miss the corner of the open front neck return.
    for tilt in range(5,31,5):
        nod=pitch(tilt,[0,f.head_y,f.eye-39])
        test.travel(f"head turn looking down {tilt} degrees",lambda p:p.region=="Helmet",
                    lambda p,d:turn(d,[0,0,1],center) @ nod,range(-60,61,5),mobility=True)
    def lifted(p,d):
        tilt=turn(d,[0,0,1],center)
        if p.movement=="visor":
            tilt=tilt @ pitch(-f.a["visor_open_degrees"],test.reg.visor_axis)
        return tilt
    test.travel("look with visor open",lambda p:p.region=="Helmet",lifted,
                range(-60,61),mobility=True,link=lambda p:p.movement)


def finger_flex(test):
    from arms import digit_layout
    f=test.reg.fit
    for sign,side in SIDES.items():
        m=lambda k:f.mm[k+"_"+side]
        a=f.arm_info[side]
        reach=m("palm_width")
        wrist=a["upper_mockup"]+a["lower_mockup"]
        frame=hand_frame(f,sign)@transform_matrix((0,0,-wrist))
        palm=min(m("palm_length"),m("hand_length")-m("middle_length"))
        axes=digit_layout(sign)
        def link(p):
            code=p.id.split("-")[1]
            fallback="D8"+code[2:] if code in ("D91","D92","D93") else code
            return p.mesh.metadata.get("digitLink",fallback)
        def phalange(p):
            return p.side==side and (p.mount=="digit" or "digitLink" in p.mesh.metadata
                                    or p.id.split("-")[1] in ("D91","D92","D93"))
        def fingers(p):
            return phalange(p) and not link(p).startswith("D4")
        def thumb(p):
            return phalange(p) and link(p).startswith("D4")
        def bend(p,d):
            code=link(p)
            digit,x,tip,start,_=axes[int(code[1])-4]
            length=m(digit+"_length")
            mat=np.eye(4)
            for j,(v,a) in enumerate([(0,.87),(.43,1),(.74,.5)]):
                if j>=int(code[-1]):break
                ref=[reach*(x+v*(tip-x)),6,-palm*start-v*length,1]
                mat=mat@turn(-d*a,sign*frame[:3,0],(frame@ref)[:3])
            return mat
        test.travel(side+" finger curl",fingers,bend,range(0,76),mobility=True,link=link)

        def thumb_bend(p,d):
            digit,x,tip,start,_=axes[0]
            length=m(digit+"_length")
            mat=np.eye(4)
            axis=sign*(.9*frame[:3,0]+.42*frame[:3,1])
            for j,(v,gain) in enumerate(((0.,.66),(.55,.82))):
                if j>=int(link(p)[-1]):break
                ref=[reach*(x+v*(tip-x)),6,-palm*start-v*length,1]
                mat=mat@turn(-d*gain,axis,(frame@ref)[:3])
            return mat
        test.travel(side+" thumb curl",thumb,thumb_bend,range(0,41),mobility=True,link=link)
