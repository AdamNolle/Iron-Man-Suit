"""Provisional solo-control reach study. Write fitted coordinates only to the local workshop.

This screens a family of elbow positions and clearance envelopes. It cannot establish
what the wearer can reach, how much force a peel takes or whether the rig will release.
"""
import argparse
import math
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import igl
import trimesh
from assembly import assembly, movement
from fitting import OUT, SIDES, save_json
from controls import route, TAB_YAW
from geometry import MARKS, BOTH

EXCLUDE = {"Shoulders", "Upper arms", "Elbows", "Forearms", "Hands"}
EPS=1e-8
PHASES=np.deg2rad(np.arange(-85,86,5))
VISOR_PEEL = 24.
VISOR_STATION = 20.
VISOR_PICKUP = 24.
VISOR_LIFT = 9
VISOR_GAP = 3.


def norm(v):
    return np.linalg.norm(v,axis=-1)


def unit(v):
    return v / np.maximum(EPS,norm(v))[...,None]


@dataclass
class Target:
    key:str
    title:str
    point:np.ndarray
    normal:np.ndarray
    stroke:float
    code:str
    cord:float=0.


def visor_rim(reg, mark, sign):
    mesh = reg.parts[mark + "-H10"].mesh
    meta = mesh.metadata
    edge = mesh.vertices[meta["edge_vertices"] + meta["inner_count"]]
    lower = edge[(edge[:, 0] * sign >= 0) & (edge[:, 2] < reg.fit.eye - 66)]
    return lower[np.argmin(abs(lower[:, 0] - sign * VISOR_STATION))].copy()


def controls(reg,sign,mark):
    letter=SIDES[sign][0].upper()
    f=reg.fit
    for key,title,yaw,travel in [
            ("G53","Upper peel",24,55),("G54","Red lower peel",33,35),
            ("G51","Ribbed OPEN",TAB_YAW,1),("G52","Smooth CLOSE",TAB_YAW,1),
            ("P16","Apron tab",9,40),("P17","Belt peel",75,55),
            ("H10","Peel visor",0,0)]:
        twin=key!="H10"
        pid=(mark if key=="H10" else "C")+"-"+key+("-"+letter if twin else "")
        mesh=reg.parts[pid].mesh
        theta=math.radians(yaw*(sign if twin else 1))
        direction=np.array([math.sin(theta),-math.cos(theta),0.])
        center=mesh.bounds.mean(axis=0)
        if key=="P16":
            center=mesh.vertices[mesh.vertices[:,2]<=mesh.bounds[0,2]+10].mean(axis=0)+direction*1.5
        elif key in ("G53","G54","P17"):
            # The free textile extends 25 mm below the raised hand stop.
            center+=direction*((mesh.vertices-center)@direction).max()
            center[2]=mesh.bounds[0,2]-12
        elif key=="H10":
            center=visor_rim(reg,mark,sign)
        else:
            center+=direction*((mesh.vertices-center)@direction).max()
        stroke=0.
        if key in ("G51","G52"):
            a,b=[route(f,key=="G51",deg) for deg in [0,f.a["rear_open_degrees"]]]
            stroke=abs(a.length-b.length)
            travel=a.hand_draw(stroke,key=="G51")
        yield Target(pid,title,center,direction,travel,key,stroke)


class Surfaces:
    def __init__(self,reg,mark,omit=(),visor=None):
        parts=[p for p in reg.parts.values() if p.mark in (BOTH,mark) and
               p.mount!="display" and p.mount not in omit and p.region not in EXCLUDE and (p.region not in ("Shins","Boots","Knees")) and
               (visor is None or (p.movement=="visor")==visor)]
        mesh=trimesh.util.concatenate([p.mesh for p in parts])
        self.names=np.repeat([p.id for p in parts],[len(p.mesh.faces) for p in parts])
        self.v=np.array(mesh.vertices,order='F')
        self.f=np.array(mesh.faces,order='F')
        self.bvh=igl.AABB()
        self.bvh.init(self.v,self.f)

    def gaps(self,points,radii):
        count=points.shape[:-1]
        d,face,_=self.bvh.squared_distance(self.v,self.f,np.asfortranarray(points.reshape(-1,3)))
        return np.sqrt(d).reshape(count)-radii,self.names[face].reshape(count)


def sweep(f,space,sign,target,case):
    arm=SIDES[sign]
    def m(key):return f.mm[key+"_"+arm]
    upper=f.arm_info[arm]["upper_mockup"]
    lower=f.arm_info[arm]["lower_mockup"]
    glove=case=="sleeves"
    S=f.arm[sign][:3,3].copy()
    if case=="inset": S[0]=sign*f.shoulder
    hand=min(m("palm_length"),m("hand_length")-m("middle_length"))
    hook=target.code in ("P16",)
    lower_grip=lower+(hand+.40*m("index_length") if hook else hand*.58)
    stroke=np.linspace(0,target.stroke,1+math.ceil(target.stroke/10))
    grip=target.point[None,:]+(stroke+((33 if glove else 22) if hook else (64 if glove else 40)))[:,None]*target.normal
    Sp=grip-S
    d=norm(Sp)
    axis=unit(Sp)
    along=(upper**2-lower_grip**2+d**2)/(2*d)
    h=np.sqrt(np.maximum(upper**2-along**2,0))
    angle=np.degrees(np.arccos(np.clip((d**2-upper**2-lower_grip**2)/(2*upper*lower_grip),-1,1)))
    n=np.array([sign,0.,0.])
    outward=unit(n-(axis@n)[:,None]*axis)
    swing=np.cross(axis,outward)*sign
    bend=outward[:,None,:]*np.cos(PHASES)[None,:,None]+swing[:,None,:]*np.sin(PHASES)[None,:,None]
    E=(S+along[:,None]*axis)[:,None,:]+h[:,None,None]*bend
    # Look for one continuous elbow branch for the whole stroke. Don't put
    # it through the torso or turn it far behind the shoulder.
    usable=(E[:,:,0]*sign>f.shoulder-45)&(E[:,:,1]<S[1]+110)&(E[:,:,2]<S[2]+50)
    in_reach=(d<upper+lower_grip-1)&(d>abs(upper-lower_grip)+1)
    flags=[]
    if not in_reach.all(): flags.append("span")
    if angle.max()>125:flags.append("bend")
    if not usable.all(axis=0).any():flags.append("posture")
    # Closely spaced balls along each link. The upper shoulder seat and
    # fingertips are omitted. Radii are design probes, not body measurements.
    arm_r=max(72,m("arm_flexed")/(2*np.pi)+18) if glove else m("arm_flexed")/(2*np.pi)+2
    fore_r=max(63,m("forearm_loop")/(2*np.pi)+17) if glove else m("forearm_loop")/(2*np.pi)+2
    wrist_r=m("wrist_width")*.5+(19 if glove else 2)
    palm_r=50 if glove else m("hand_depth")*.5+10
    x=np.linspace(90,upper,1+math.ceil((upper-90)/11))
    y=np.linspace(0,lower_grip,1+math.ceil(lower_grip/11))
    u=S+(E-S)[:,:,None,:]*(x/upper)[None,None,:,None]
    v=E[:,:,None,:]+(grip[:,None,:]-E)[:,:,None,:]*(y/lower_grip)[None,None,:,None]
    radii=np.r_[np.full(len(x),arm_r),np.interp(y,[0,m("forearm_peak"),lower,lower+hand*.55,lower_grip],[fore_r,fore_r,wrist_r,palm_r,(18 if glove else 12) if hook else palm_r])]
    points=np.concatenate((u,v),axis=2)
    gaps,names=space.gaps(points,radii)
    best=gaps.min(axis=(0,2))
    best[~usable.all(axis=0)]=-1e5
    idx=best.argmax()
    low,ball=np.unravel_index(gaps[:,idx].argmin(),gaps[:,idx].shape)
    if best[idx]<3:flags.append("clearance")
    return dict(case=case,hand=arm,cord=round(target.cord,2),id=target.key,code=target.code,title=target.title,
        start=np.round(target.point,1).tolist(),stroke=round(target.stroke,2),
        samples=len(stroke),maxAngle=round(float(angle.max()),1),minAngle=round(float(angle.min()),1),
        extension=round(float(upper+lower_grip-d.max()),1),
        gap=round(float(gaps[low,idx,ball]),1),near=str(names[low,idx,ball]),
        elbow=np.round(E[:,idx],1).tolist(),grip=np.round(grip,1).tolist(),shoulder=S.round(1).tolist(),flags=flags)


class VisorSpace:
    def __init__(self, reg, mark):
        self.fixed = Surfaces(reg, mark, visor=False)
        self.visor = Surfaces(reg, mark, visor=True)
        self.transforms = [movement(reg, reg.parts[mark + "-H10"], angle)
                           for angle in range(VISOR_LIFT + 1)]

    def gaps(self, points, radii, angle):
        a, fixed = self.fixed.gaps(points, radii)
        transform = self.transforms[angle]
        local = (points - transform[:3, 3]) @ transform[:3, :3]
        b, visor = self.visor.gaps(local, radii)
        return np.minimum(a, b), np.where(a <= b, fixed, visor)


def finger_joint(root, tip, first, second):
    """Two straight phalange links with the middle joint opening forward."""
    span = tip - root
    reach = norm(span)
    axis = unit(span)
    along = (first**2 - second**2 + reach**2) / (2 * np.maximum(reach, 1))
    bow = np.sqrt(np.maximum(0, first**2 - along**2))
    front = np.array([0., -1., 0.])
    direction = unit(front - (axis @ front)[:, None] * axis)
    return root + axis * along[:, None] + direction * bow[:, None], reach


def pinch_hand(states, hand):
    wrist, knuckle, pinch, fingers, dorsal, across = np.moveaxis(states, 1, 0)
    palm, width, depth, index, thumb, sleeve = hand
    ir, tr = (8.5, 9.5) if sleeve else (6., 7.)
    index_tip = pinch - [0., 0., ir]
    thumb_tip = pinch + [0., 0., tr]
    index_root = knuckle - across * (width * .24)
    thumb_root = wrist + fingers * (palm * .82) - across * (width * .35) + dorsal * (depth * .12)
    index_mid, idist = finger_joint(index_root, index_tip, index * .46, index * .54)
    thumb_mid, tdist = finger_joint(thumb_root, thumb_tip, thumb * .55, thumb * .45)
    valid = (idist <= index - 2) & (idist > .43 * index) & (tdist <= thumb - 1) & (tdist > .46 * thumb)

    length = np.linspace(.16, 1, 12)
    cross = np.linspace(-1, 1, 7) * (width * .5 - depth * .23)
    surface = wrist[:, None, None, :] + (knuckle - wrist)[:, None, None, :] * length[None, :, None, None]
    surface = surface + across[:, None, None, :] * cross[None, None, :, None]
    ball = np.interp(length, [.16, .5, 1], [depth * .45, depth * .5, depth * .44])
    points = [surface.reshape(len(states), -1, 3)]
    radii = [np.repeat(ball, len(cross))]

    def link(begin, end, start_radius, end_radius):
        step = np.linspace(0, 1, 9)
        points.append(begin[:, None, :] + (end - begin)[:, None, :] * step[None, :, None])
        radii.append(np.linspace(start_radius, end_radius, len(step)))

    link(index_root, index_mid, ir + 2, ir + 1)
    link(index_mid, index_tip, ir + 1, ir)
    link(thumb_root, thumb_mid, tr + 2, tr + 1)
    link(thumb_mid, thumb_tip, tr + 1, tr)
    # Approximate the curled middle, ring and little fingers behind the pinch.
    for offset, length in ((-.06, 17), (.13, 19), (.32, 23)):
        root = knuckle + across * (width * offset)
        curl = unit(.52 * fingers - dorsal * .15 + [0., -.78, 0.])
        link(root, root + curl * length, ir + 1, ir)
    bones = np.stack((wrist, knuckle, index_root, index_mid, index_tip, thumb_root, thumb_mid, thumb_tip), axis=1)
    return np.concatenate(points, axis=1), np.concatenate(radii), valid, bones


def pinch_candidates(space, sign, contact, hand):
    palm, width, _, index, _, _ = hand
    yaw, tilt, roll = np.meshgrid((0, 24, 48, 65, 82, 100, 118, 140, 165, 180, 205, 226),
                                  (-35, -15, 0, 20, 38, 57, 76),
                                  (-120, -86, -53, -18, 18, 54, 87, 119, 155, 180), indexing="ij")
    yaw, tilt, roll = np.deg2rad(np.array([yaw.ravel(), tilt.ravel(), roll.ravel()]))
    fingers = np.c_[-sign * np.cos(yaw) * np.cos(tilt), np.sin(yaw) * np.cos(tilt), np.sin(tilt)]
    upwards = unit([0., 0., 1.] - fingers[:, 2, None] * fingers)
    dorsal = upwards * np.cos(roll)[:, None] + np.cross(fingers, upwards) * np.sin(roll)[:, None]
    # Across points toward the little finger on either hand. The
    # thumb is on positive local X in both mirrored modeling frames.
    across = -sign * np.cross(fingers, dorsal)
    results = []
    for reach in (.43, .56, .67, .77, .87):
        for drift in (34, 24, 14, 4):
            knuckle = contact - fingers * (reach * index) + across * (width * .25) + [0., drift, 0.]
            wrist = knuckle - fingers * palm
            states = np.stack((wrist, knuckle, np.broadcast_to(contact, wrist.shape), fingers, dorsal, across), axis=1)
            points, radii, valid, _ = pinch_hand(states, hand)
            if valid.any():
                gap, _ = space.gaps(points[valid], radii, 0)
                min_gap = gap.min(axis=1)
                results.extend(zip(min_gap[min_gap >= VISOR_GAP], states[valid][min_gap >= VISOR_GAP]))
    return [state for _, state in sorted(results, key=lambda result: -result[0])[:240]]


def wrist_elbows(shoulder, wrist, upper, lower, sign):
    span = wrist - shoulder
    reach = norm(span)
    axis = unit(span)
    along = (upper**2 - lower**2 + reach**2) / (2 * np.maximum(reach, 1))
    radius = np.sqrt(np.maximum(0, upper**2 - along**2))
    outward = unit([sign, 0., 0.] - axis[:, :1] * sign * axis)
    swing = np.cross(axis, outward) * sign
    bend = outward[:, None, :] * np.cos(PHASES)[None, :, None] + swing[:, None, :] * np.sin(PHASES)[None, :, None]
    elbows = (shoulder + axis * along[:, None])[:, None, :] + bend * radius[:, None, None]
    angle = np.degrees(np.arccos(np.clip((reach**2 - upper**2 - lower**2) / (2 * upper * lower), -1, 1)))
    return elbows, angle, reach


def test_pinch_batch(fit, space, poses, hand, shoulder, sign, upper, lower, arm_r, forearm_r, wrist_r, peak):
    contact = poses[0, 2]
    path = [(np.array([0., -d, 0.]), 0) for d in np.arange(VISOR_PICKUP, 0, -3)]
    path.extend((contact @ t[:3, :3].T + t[:3, 3] - contact, angle)
                for angle, t in enumerate(space.transforms))
    valid = np.ones((len(poses), len(PHASES)), dtype=bool)
    lowest = np.full(valid.shape, np.inf)
    near = np.full(valid.shape, "", dtype="U32")
    trace = []
    upper_step = np.linspace(90, upper, 1 + math.ceil((upper - 90) / 7))
    lower_step = np.linspace(0, lower, 1 + math.ceil(lower / 7))
    arm_radii = np.r_[np.full(len(upper_step), arm_r), np.interp(lower_step, [0, peak, lower], [forearm_r, forearm_r, wrist_r])]
    for delta, opening in path:
        hand_pose = poses.copy()
        hand_pose[:, :3] += delta
        wrist = hand_pose[:, 0]
        fingers = hand_pose[:, 3]
        hand_points, radii, fingers_ok, bones = pinch_hand(hand_pose, hand)
        hand_gaps, names = space.gaps(hand_points, radii, opening)
        hand_point = hand_gaps.argmin(axis=1)
        hand_gap = hand_gaps.min(axis=1)
        hand_near = names[np.arange(len(poses)), hand_point]

        elbows, angle, extension = wrist_elbows(shoulder, wrist, upper, lower, sign)
        wrist_angle = np.degrees(np.arccos(np.clip(np.sum(unit(wrist[:, None, :] - elbows) * fingers[:, None, :], axis=-1), -1, 1)))
        valid &= (elbows[:, :, 0] * sign > fit.shoulder - 45) & (elbows[:, :, 1] < shoulder[1] + 110)
        valid &= (elbows[:, :, 2] < shoulder[2] + 50) & (wrist_angle <= 65)
        valid &= (fingers_ok & (hand_gap >= VISOR_GAP) & (angle <= 125) &
                  (extension > abs(upper - lower) + 1) & (extension < upper + lower - 1))[:, None]
        i, j = np.where(valid)
        if not len(i):
            return None
        bend = elbows[i, j]
        u = shoulder + (bend - shoulder)[:, None, :] * upper_step[None, :, None] / upper
        v = bend[:, None, :] + (wrist[i] - bend)[:, None, :] * lower_step[None, :, None] / lower
        gaps, names = space.gaps(np.concatenate((u, v), axis=1), arm_radii, opening)
        arm_point = gaps.argmin(axis=1)
        arm_gap = gaps.min(axis=1)
        valid[i, j] &= arm_gap >= VISOR_GAP
        station_gap = np.minimum(arm_gap, hand_gap[i])
        station_near = np.where(arm_gap < hand_gap[i], names[np.arange(len(i)), arm_point], hand_near[i])
        lower_at_station = station_gap < lowest[i, j]
        lowest[i, j] = np.minimum(lowest[i, j], station_gap)
        near[i[lower_at_station], j[lower_at_station]] = station_near[lower_at_station]
        trace.append((elbows, hand_pose, bones, angle, wrist_angle, upper + lower - extension))
    if not valid.any():
        return None
    i, j = np.unravel_index(np.where(valid, lowest, -np.inf).argmax(), valid.shape)
    elbow, state, fingers, angles, wrists, extension = zip(
        *((e[i, j], q[i], b[i], a[i], w[i, j], d[i]) for e, q, b, a, w, d in trace))
    return dict(gap=round(float(lowest[i, j]), 2), near=str(near[i, j]),
                maxAngle=round(max(angles), 1), minAngle=round(min(angles), 1), maxWrist=round(max(wrists), 1),
                extension=round(min(extension), 1), samples=len(path),
                elbow=np.round(elbow, 2).tolist(), grip=np.round(np.array(state)[:, 2], 2).tolist(),
                digits=np.round(fingers, 2).tolist(), liftBySample=[angle for _, angle in path],
                wristCenter=np.round(np.array(state)[:, 0], 4).tolist(),
                knuckleCenter=np.round(np.array(state)[:, 1], 4).tolist(),
                handAcross=np.round(np.array(state)[:, 5], 5).tolist(),
                handDorsal=np.round(np.array(state)[:, 4], 5).tolist(),
                elbowDegreesBySample=np.round(angles, 3).tolist(),
                wristDegreesBySample=np.round(wrists, 3).tolist(),
                elbowAzimuthDeg=round(float(np.rad2deg(PHASES[j])), 3))


def visor_sweep(f, space, sign, target, case):
    side = SIDES[sign]
    sleeve = case == "sleeves"

    def m(key):
        return f.mm[key + "_" + side]

    shoulder = f.arm[sign][:3, 3].copy()
    if case == "inset":
        shoulder[0] = sign * f.shoulder
    palm = min(m("palm_length"), m("hand_length") - m("middle_length"))
    hand = (palm, m("palm_width") + (16 if sleeve else 2), m("hand_depth") + (16 if sleeve else 3),
            m("index_length"), m("thumb_length"), sleeve)
    arm_r = m("arm_flexed") / (2 * np.pi)
    fore_r = m("forearm_loop") / (2 * np.pi)
    upper = f.arm_info[side]["upper_mockup"]
    lower = f.arm_info[side]["lower_mockup"]
    contact = target.point + target.normal * VISOR_PEEL
    opening = space.transforms[-1]
    travel = norm(contact @ opening[:3, :3].T + opening[:3, 3] - contact)
    row = dict(case=case, hand=side, cord=0., id=target.key, code=target.code, title=target.title,
               start=target.point.round(2).tolist(), stroke=round(float(travel), 2),
               shoulder=shoulder.round(2).tolist(), contact=contact.round(2).tolist(),
               peelDepth=VISOR_PEEL, approach=VISOR_PICKUP, liftDegrees=VISOR_LIFT)
    states = pinch_candidates(space, sign, contact, hand)
    for start in range(0, len(states), 30):
        trial = test_pinch_batch(f, space, np.stack(states[start:start + 30]), hand, shoulder, sign, upper, lower,
                                 max(72, arm_r + 18) if sleeve else arm_r + 2,
                                 max(63, fore_r + 17) if sleeve else fore_r + 2,
                                 m("wrist_width") * .5 + (19 if sleeve else 2), m("forearm_peak"))
        if trial:
            return dict(row, **trial, flags=[])
    return dict(row, gap=0., near="unsolved", maxAngle=0., minAngle=0., extension=0.,
                samples=0, elbow=[], grip=[], flags=["pinch path"])


def examine(reg):
    result={}
    for mark in MARKS:
        space=Surfaces(reg,mark)
        visor=VisorSpace(reg,mark)
        rows=[]
        for sign in SIDES:
            for target in controls(reg,sign,mark):
                solve, view = (visor_sweep, visor) if target.code == "H10" else (sweep, space)
                results=[solve(reg.fit,view,sign,target,case) for case in ("plain","inset","sleeves")]
                rows.extend(results)
                print(mark,target.key,SIDES[sign]," ".join(f"{r['gap']} at {r['near']} ({r['maxAngle']}) {','.join(r['flags']) or 'ok'}" for r in results),flush=True)
        result[mark]=rows
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args = parser.parse_args()
    reg=assembly()
    result=examine(reg)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    save_json(args.output_dir/"reach.json",result)


if __name__=="__main__":
    main()
