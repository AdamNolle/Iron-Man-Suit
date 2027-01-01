"""Fit the paper trial from the workbook. The optional scan is a read-only comparison."""
from pathlib import Path
import json
import math

import numpy as np
from plyfile import PlyData
import trimesh
from scipy.interpolate import PchipInterpolator
from scipy.spatial import ConvexHull

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "private"
OUT = PRIVATE / "Workshop"
DESIGN = Path(__file__).with_name("allowances.json")
SIDES = {1: "left", -1: "right"}


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8")


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def ellipse_length(w, d):
    a, b = w / 2, d / 2
    return math.pi * (3*(a + b) - math.sqrt((3*a + b)*(a + 3*b)))


def transform_matrix(position=(0, 0, 0), angle=0, side=1):
    c, s = math.cos(angle), math.sin(angle)
    result = np.eye(4)
    result[:3, :3] = [[side*c, 0, -side*s], [0, 1, 0], [s, 0, c]]
    result[:3, 3] = position
    return result


def hand_frame(f, sign):
    """Apply the glove roll in the mirrored local forearm frame."""
    return f.arm[sign] @ trimesh.transformations.rotation_matrix(
        math.radians(f.a["palm_roll_degrees"]),(0,0,1))


class Fit:
    def __init__(self, source, scan=None):
        raw = json.loads(source.read_text(encoding="utf8"))
        if raw["unit"] != "mm" or raw["format"] != "mark46-fit-v1":
            raise ValueError("Use the millimeter fitting form or the workbook importer.")
        self._layout(raw["measurements"])
        if scan is not None and scan.is_file():
            self._observation(scan)

    def _layout(self,mm):
        self.mm = m = dict(mm)
        if any(not math.isfinite(i) or i <= 0 for i in m.values()):
            raise ValueError("All supplied measurements must be positive finite values.")
        self.a = a = json.loads(DESIGN.read_text())
        self.stature = h = m["stature"]
        self.scale = h / 1800  # Layout reference only. Component clearances stay in mm.
        self.joint = np.mean([m["knee_height_" + s] + m["thigh_length_" + s] for s in SIDES.values()])
        self.waist = self.joint + np.mean([m["waist_joint_" + s] for s in SIDES.values()])
        self.notch = h - m["head_height"] - m["chin_clearance"]
        self.eye = h - m["eye_drop"]
        self.reactor = self.notch - 112 * self.scale
        self.shoulder = m.get("shoulder_span", m["outer_shoulders"] * .82) / 2
        self.growth = a["torso_gap"] + a["torso_growth"]
        self.axis = m["chest_width"] / 2 + self.growth + 9
        from tailor import RAIL
        self.pivot = (self.axis - 9 + a["pivot_outset"]+RAIL[0], a["pivot_backset"]+RAIL[1], self.waist + 107)
        self.arm_root = m["outer_shoulders"] / 2 + a["arm_outset"]
        self.shoulder_height = self.notch + a['shoulder_rise'] * self.scale
        self.head_x = 0.
        self.head_y = a["head_set"]*self.scale
        self.arm_info = {}
        self.scan=None
        self.estimate=np.zeros(0,dtype=bool)
        self.raw=np.empty((0,3))
        self.raw_height=None
        self.scale_scan=None
        for sign, side in SIDES.items():
            upper=m["upper_arm_"+side]
            lower=m["forearm_"+side]
            self.arm_info[side]=dict(reported_segment_sum=upper+lower,upper_mockup=upper,
                    lower_mockup=lower,source="workbook · provisional paper trial",
                    scan_shoulder_to_wrist_proxy=None,proxy_adjustment=None)
        self.arm = {s: transform_matrix((s*self.arm_root, 13, self.shoulder_height),
                    math.radians(a["arm_pose_degrees"]), s) for s in SIDES}
        from mannequin import Mannequin, torso_stations, leg_stations
        self.outline=dict(torso_stations(self))
        # End the two femur lines inside the pelvic width, with the thigh
        # loops tangent to the intended seat around its fullest section.
        self.hip_center=self.outline["hip"]["width"]*.25+3.
        self.legs={s:leg_stations(self,s) for s in SIDES}
        self._leg={s:PchipInterpolator(q[:,0],q[:,1:]) for s,q in self.legs.items()}
        self.mannequin=Mannequin(self)
        self._body=self.mannequin.neutral()
        self._reach=self.mannequin.extended()
        self.faces=np.asarray(self._reach.faces)
        self.aligned=np.asarray(self._reach.vertices)
        self.reference=self.aligned

    def _observation(self, scan):
        """Only the local audit reads the optional upright reference."""
        d=PlyData.read(scan,known_list_len={"face":{"vertex_indices":3}})["vertex"]
        xyz=np.column_stack([d["x"],-d["z"],d["y"]]).astype(float)*1000
        self.raw_height=float(np.ptp(xyz[:,2]))
        self.scale_scan=self.stature/self.raw_height
        if not .85<self.scale_scan<1.15:
            raise ValueError("Expected the Y-up, metre-based upright comparison.")
        xyz[:,2]-=xyz[:,2].min()
        xyz*=self.scale_scan
        self.raw=xyz
        self.estimate=(d["red"]==136)&(d["green"]==72)&(d["blue"]==225)
        self.scan=scan.name
        x,_,z=xyz.T
        for sign,side in SIDES.items():
            arm=(x*sign>self.shoulder)&(z>self.shoulder_height-125)
            if arm.any():
                proxy=float(np.max(x[arm]*sign))-self.mm["hand_length_"+side]-self.shoulder
                self.arm_info[side].update(scan_shoulder_to_wrist_proxy=round(proxy,2),
                    proxy_adjustment=round(self.arm_info[side]["reported_segment_sum"]-proxy,2))

    def body(self):
        return self._body.copy()

    def section(self,level,segment="trunk",side=1):
        if segment=="leg":
            z=np.clip(level,*self.legs[side][[0,-1],0])
            w,d,x,y=self._leg[side](z)
            return dict(width=2.*w,depth=2.*d,cx=x,cy=y)
        if segment=="head":
            return dict(width=self.mm["head_width"],depth=self.mm["head_depth"],cx=0.,cy=self.head_y)
        levels=sorted(self.outline.values(),key=lambda q:q["z"])
        def field(k):return float(np.interp(level,[q["z"] for q in levels],[q[k] for q in levels]))
        return dict(width=field("width"),depth=field("depth"),cx=0.,cy=field("cy"))

    def observed(self,level,segment):
        if not len(self.raw):return None
        x,_,z=self.raw.T
        mask=(np.abs(z-level)<5)&(np.abs(x)<(138 if segment=="head" else self.axis))
        cross=self.raw[mask,:2]
        if len(cross)<4:return None
        width,depth=np.ptp(cross,axis=0)
        cx,cy=(cross.min(0)+cross.max(0))/2
        return dict(width=float(width),depth=float(depth),cx=float(cx),cy=float(cy),
                    hull=float(ConvexHull(cross).area),estimated_pct=float(self.estimate[mask].mean()*100))

    def report(self):
        m = self.mm
        rows = []
        for part, level, loop, width, depth in [
            ("Head", self.eye + 23, "head_loop", "head_width", "head_depth"),
            ("Chest", self.reactor, "chest_full", "chest_width", "chest_depth"),
            ("Waist", self.waist, "waist_loop", "waist_width", "waist_depth"),
            ("Hips", self.waist - m["waist_hip"], "hip_loop", "hip_width", "hip_depth")]:
            cross = self.observed(level, "head" if part == "Head" else "trunk")
            rows.append(dict(part=part, level=level, tape=m[loop], width=m[width], depth=m[depth],
                             ellipse=ellipse_length(m[width], m[depth]), scan=cross))
        return {
            "scan": self.scan, "raw_height_mm": self.raw_height, "reference_scale": self.scale_scan,
            "reference_vertices": int(len(self.raw)), "estimated_vertices": int(self.estimate.sum()),
            "dimension_basis": "Workbook-only fitting form. Torso loops constrain breadth at measured depth. Raw widths retained as paper holds. No scan samples set the CAD, posture, garment or stance. Arm lengths and ankle breadth remain provisional.",
            "torso_stations": self.outline, "scan_used_for_cad": False,
            "arm_basis": self.arm_info, "sections": rows, "provisional_axes": {
                "waist": self.waist, "hip": self.joint, "notch": self.notch, "reactor": self.reactor,
                "eye": self.eye, "hinge": self.pivot, "shoulder_half_span": self.shoulder,
            }, "allowances": self.a,
        }
