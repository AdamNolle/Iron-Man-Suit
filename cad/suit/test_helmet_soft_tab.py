"""Reproduce the H20 textile-tab reach and helmet-exit proxy checks.

Run from the repository root with
`build/engineering/venv/Scripts/python.exe cad/suit/test_helmet_soft_tab.py`.
Add `--sweep-grip-offsets` to compare 0, 6, 10 and 14 mm on each pad side.
Results go under private/ by default because they include fitted-form
clearances and poses.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import trimesh

from assembly import assembly, shape_id
from cap_reach import Cluster, full_stage, groups as arm_groups, key_link
from fitting import PRIVATE, SIDES, save_json
from geometry import BOTH, MARKS
from helmet_entry import PULLS, report as entry_report
from mannequin import pose_limb
from mobility import pitch
from visor_grip import Pickup, SEAT, hold, joint, swing, twist, portion

APPROACH_MM = (60., 40., 34., 30., 25., 20., 15.)
MAX_ELBOW_BEND_DEG = 125.
MIN_TRUNK_CLEARANCE_MM = .75
TUG_LIFT_DEG = 80.
GRIP_OFFSETS_MM = (14.,)


class TabPickup(Pickup):
    """The existing articulated hand path aimed at a fixed soft-tab proxy."""
    def __init__(self, reg, mark, sign, point_world, normal):
        super().__init__(reg, mark, sign)
        self.point_world = np.asarray(point_world, dtype=float)
        self.normal = np.asarray(normal, dtype=float)
        self.normal /= np.linalg.norm(self.normal)

    def sample(self, distance, lift):
        pull = float(np.clip(lift, 0., 80.)) / 80. * 15.
        target = self.point_world + self.normal * (float(distance) + pull)
        wrist = target - self.hand @ self.grasp["pick"]
        glove = joint(self.hand @ self.palm.T, self.wrist, wrist)
        span = wrist - self.start
        length = float(np.linalg.norm(span))
        a, b = self.upperLength, self.lowerLength
        if not abs(a-b) < length < a+b:
            raise ValueError("Tab pull lies outside taped arm span")
        axial = (a*a-b*b+length*length)/(2.*length)
        shaft = span / length
        outer = np.array([self.sign, 0., 0.]) - shaft[0]*self.sign*shaft
        outer /= np.linalg.norm(outer)
        free = outer*np.cos(self.az) + self.sign*np.cross(shaft,outer)*np.sin(self.az)
        elbow = self.start + shaft*axial + free*np.sqrt(max(0., a*a-axial*axial))
        u, v = elbow-self.start, wrist-elbow
        u /= np.linalg.norm(u)
        v /= np.linalg.norm(v)
        delta = swing(self.axis, u)
        cos_pitch = (u@v-self.axis[0]**2)/(1.-self.axis[0]**2)
        angle = float(np.degrees(np.arccos(np.clip(cos_pitch,-1.,1.))))
        flex = pitch(-angle, self.elbow)
        yaw = twist(u, delta@flex[:3,:3]@self.axis, v)
        upper = joint(delta,self.start) @ hold(self.axis,yaw-self.hinge,self.start)
        lower = upper @ hold(self.axis,self.hinge,self.elbow) @ flex
        dorsal = lower[:3,:3] @ self.palm[:,1]
        spin = twist(v,dorsal,swing(-self.hand[:,2],v)@self.hand[:,1])
        lower = lower @ hold(self.axis,spin,self.elbow)
        basis = trimesh.geometry.align_vectors(self.axis,u)[:3,:3]
        cap = joint(portion(basis,1.1107),self.start)
        cap = hold([0.,1.,0.],self.sign*12.082,self.start) @ cap
        cap = hold(-cap[:3,2],self.sign*14.9879,self.start) @ cap
        cap[:3,3] += np.asarray(SEAT[self.mark])*np.array([self.sign,1.,1.])
        return {"cap":cap,"upper":upper,"lower":lower,"palm":glove,
                "mask":np.eye(4),"angle":angle,"spin":spin,"lift":lift,
                "openMm":distance}


def fixed_cluster(reg, mark, sign):
    side = SIDES[sign]
    pieces = []
    for part in reg.parts.values():
        if part.mark not in (BOTH, mark) or not part.printable or part.mount == "display":
            continue
        if part.movement == "visor" or part.id == "C-H20":
            continue
        if part.side == side and key_link(part):
            continue
        pieces.append(SimpleNamespace(id=part.id, mesh=part.mesh))
    body = [SimpleNamespace(id="wearer-trunk-legs", mesh=reg.fit.mannequin.core)]
    other = -sign
    neutral = pose_limb(reg.fit, other, reg.fit.mannequin.arms[other], reg.fit.arm[other])
    body.extend(SimpleNamespace(id=f"wearer-arm-{SIDES[other]}-{i}", mesh=mesh)
                for i,mesh in enumerate(neutral))
    pieces.extend(body)
    return Cluster(pieces)


def nonattachment_trunk(reg, sign):
    """Body proxy excluding only the arm zone replaced by rigid limb links.

    This follows the articulated-arm test convention: omit core triangles on
    the active side within 50 mm of the shoulder width and 215 mm below the
    shoulder height. Report this filtered trunk separately from raw overlaps.
    """
    body = reg.fit.mannequin.core.copy()
    centers = body.triangles_center
    arm_zone = ((centers[:,0]*sign > reg.fit.shoulder - 50.) &
                (centers[:,2] > reg.fit.shoulder_height - 215.))
    body.update_faces(~arm_zone)
    body.remove_unreferenced_vertices()
    if not len(body.faces):
        raise ValueError("Arm-zone exclusion removed the entire trunk proxy")
    return Cluster([SimpleNamespace(id="trunk-outside-active-arm-zone",mesh=body)])


def actor_clusters(reg, mark, sign):
    grouped = arm_groups(reg, mark, SIDES[sign])
    keep = {"cap", "upper", "lower", "palm"}
    return {key: Cluster(parts) for key,parts in grouped.items()
            if key in keep or key.startswith("D")}


def transformed_actors(rig, actors, frame):
    matrices = full_stage(rig, frame)
    for key,matrix in matrices.items():
        if key in actors:
            actors[key].set(matrix)
    return matrices


def hand_trial(reg, mark, sign, tab, grip_offset_mm=0.):
    proxy = reg.parts["C-H29"].mesh
    meta = proxy.metadata["soft_tab_proxy"]
    point_world = np.asarray(meta["anchor_mm"]) + np.asarray(meta["rise_axis"]) * meta["grip_rise_mm"]
    normal = np.asarray(meta["normal"])
    horizontal = np.cross(np.asarray(meta["rise_axis"]),normal)
    horizontal /= np.linalg.norm(horizontal)
    point_world = point_world + horizontal * sign * grip_offset_mm
    rig = TabPickup(reg,mark,sign,point_world,normal)
    actors = actor_clusters(reg,mark,sign)
    fixed = fixed_cluster(reg,mark,sign)
    trunk = nonattachment_trunk(reg,sign)
    target = Cluster([SimpleNamespace(id="C-H29",mesh=proxy)])
    stations = []
    first = None
    minimum = {"gap_mm":float("inf"),"moving_link":None,"fixed_part":None,"stage":None}
    minimum_nonattachment = {"gap_mm":float("inf"),"moving_link":None,"stage":None}
    by_link_group = {"cap":{"gap_mm":float("inf"),"moving_link":None,"stage":None},
                     "arm":{"gap_mm":float("inf"),"moving_link":None,"stage":None}}
    for distance in APPROACH_MM:
        try:
            frame = rig.sample(distance,0.)
        except ValueError:
            stations.append({"distance_mm":distance,"reachable":False})
            continue
        frame["stage"] = f"approach-{distance:g}"
        matrices = transformed_actors(rig,actors,frame)
        contact = {"gap_mm":float("inf"),"finger":None}
        for key,actor in actors.items():
            gap, moving, obstacle = actor.nearest(fixed)
            if gap < minimum["gap_mm"]:
                minimum = {"gap_mm":round(gap,4),"moving_link":moving,
                           "fixed_part":obstacle,"stage":frame["stage"],
                           "upper_pose":matrices["upper"].round(8).tolist(),
                           "lower_pose":matrices["lower"].round(8).tolist(),
                           "cap_pose":matrices["cap"].round(8).tolist()}
            if key in ("cap","upper","lower","palm"):
                body_gap, body_link, _ = actor.nearest(trunk)
                if body_gap < minimum_nonattachment["gap_mm"]:
                    minimum_nonattachment = {
                        "gap_mm":round(body_gap,4),"moving_link":body_link,
                        "stage":frame["stage"],
                        "upper_pose":matrices["upper"].round(8).tolist(),
                        "lower_pose":matrices["lower"].round(8).tolist(),
                        "cap_pose":matrices["cap"].round(8).tolist()}
                group = "cap" if key == "cap" else "arm"
                if body_gap < by_link_group[group]["gap_mm"]:
                    by_link_group[group] = {
                        "gap_mm":round(body_gap,4),"moving_link":body_link,
                        "stage":frame["stage"],
                        "upper_pose":matrices["upper"].round(8).tolist(),
                        "lower_pose":matrices["lower"].round(8).tolist(),
                        "cap_pose":matrices["cap"].round(8).tolist()}
            if key.startswith("D"):
                touch, finger, _ = actor.nearest(target)
                if touch < contact["gap_mm"]:
                    contact = {"gap_mm":round(touch,4),"finger":finger}
        if contact["gap_mm"] <= .75 and first is None:
            first = {"stage":frame["stage"],**contact}
        stations.append({"distance_mm":distance,"reachable":True,
                         "elbow_bend_deg":round(frame["angle"],3),
                         "finger_gap_mm":contact["gap_mm"],"finger":contact["finger"]})

    tug_direction = np.asarray(PULLS["cap"][0],dtype=float)
    tug_direction /= np.linalg.norm(tug_direction)
    tug = TabPickup(reg,mark,sign,point_world,tug_direction)
    try:
        tug_frame = tug.sample(15.,TUG_LIFT_DEG)
        tug_frame["stage"] = "cap-tug-15mm"
        matrices = transformed_actors(tug,actors,tug_frame)
        moved = proxy.copy()
        moved.apply_translation(tug_direction*15.)
        tug_target = Cluster([SimpleNamespace(id="C-H29-after-pull",mesh=moved)])
        tug_contact = {"gap_mm":float("inf"),"finger":None}
        for key,actor in actors.items():
            if not key.startswith("D"):
                continue
            gap, finger, _ = actor.nearest(tug_target)
            if gap < tug_contact["gap_mm"]:
                tug_contact = {"gap_mm":round(gap,4),"finger":finger}
        tug_result = {"reachable":True,"elbow_bend_deg":round(tug_frame["angle"],3),
                      "finger_gap_mm":tug_contact["gap_mm"],"finger":tug_contact["finger"]}
    except ValueError as exc:
        tug_result = {"reachable":False,"reason":str(exc)}
    return {"mark":mark,"hand":SIDES[sign],"grip_offset_from_center_mm":grip_offset_mm,
            "approach":stations,
            "reach_pass":all(x["reachable"] and x["elbow_bend_deg"] <= MAX_ELBOW_BEND_DEG
                              for x in stations),
            "first_finger_contact":first,"minimum_hard_clearance":minimum,
            "minimum_nonattachment_trunk_clearance":minimum_nonattachment,
            "nonattachment_clearance_by_group":by_link_group,
            "tug":tug_result,
            "limits":["Rigid limb links and a fitted mannequin proxy; no tissue or cloth deformation.",
                      "H29 represents a soft tab envelope, not its attachment or pull strength.",
                      "Reach stations are discrete and do not certify a continuous path."]}


def run(output, sweep_grip_offsets=False):
    reg = assembly()
    tab = reg.parts.get("C-H29")
    if tab is None or tab.printable or tab.mount != "textile":
        raise ValueError("Assembly did not include its non-printable textile H29 proxy")
    entry = entry_report(reg)
    if not entry["passed"]:
        raise ValueError("Helmet entry report failed after adding H29")
    offsets = (0.,6.,10.,14.) if sweep_grip_offsets else GRIP_OFFSETS_MM
    candidates = [hand_trial(reg,mark,sign,tab,offset)
                  for mark in MARKS for sign in SIDES for offset in offsets]
    reach = []
    for mark in MARKS:
        for sign in SIDES:
            rows = [row for row in candidates if row["mark"] == mark and row["hand"] == SIDES[sign]]
            reach.append(min(rows,key=lambda row: (
                not row["reach_pass"],
                not bool(row["first_finger_contact"]),
                not row["tug"].get("reachable",False),
                row["tug"].get("finger_gap_mm",float("inf")))))
    clearance_pass = all(
        group["gap_mm"] > MIN_TRUNK_CLEARANCE_MM
        for r in reach for group in r["nonattachment_clearance_by_group"].values())
    natural_contact = any(r["minimum_hard_clearance"]["gap_mm"] <= 0.0 and
                          r["minimum_hard_clearance"]["fixed_part"] == "wearer-trunk-legs"
                          for r in reach)
    result = {"schema":"helmet-soft-tab-reach-v2","units":"mm",
              "shapeId":shape_id(reg),"shapeIdSource":"assembly.shape_id(reg)",
              "tab":tab.mesh.metadata["soft_tab_proxy"],
              "helmet_entry":entry,"hand_candidates":candidates,"hand_trials":reach,
              "clearance_review":{"threshold_mm":MIN_TRUNK_CLEARANCE_MM,
                                   "nonattachment_trunk_clearance_passed":clearance_pass,
                                   "natural_shoulder_contact_detected":natural_contact,
                                   "status":"hold" if natural_contact or not clearance_pass else "screen-pass"},
              "reach_and_exit_passed":entry["passed"] and all(
                  r["reach_pass"] and r["first_finger_contact"] and r["tug"].get("reachable")
                  and r["tug"].get("finger_gap_mm",float("inf")) <= .75 for r in reach),
              "passed":entry["passed"] and clearance_pass and not natural_contact and all(
                  r["reach_pass"] and r["first_finger_contact"] and r["tug"].get("reachable")
                  and r["tug"].get("finger_gap_mm",float("inf")) <= .75 for r in reach)}
    save_json(output,result)
    print("shapeId",result["shapeId"],"entry",entry["passed"],
          "hand trials",len(reach),"passed",result["passed"],"output",output,flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=PRIVATE/"Helmet-soft-tab-reach.json")
    parser.add_argument("--sweep-grip-offsets",action="store_true",
                        help="compare 0, 6, 10 and 14 mm offsets on each pad side")
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to(PRIVATE.resolve()):
        parser.error("Output must stay under private/")
    run(out,args.sweep_grip_offsets)


if __name__ == "__main__":
    main()
