"""Read the private fit, orient the reference, and record how the mock-up was sized."""
from pathlib import Path
import json
import math

import numpy as np
from plyfile import PlyData
import trimesh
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
    def __init__(self, source, scan):
        raw = json.loads(source.read_text(encoding="utf8"))
        if raw["unit"] != "mm" or raw["format"] != "mark46-fit-v1":
            raise ValueError("Use the millimeter fitting form or the workbook importer.")
        self.mm = m = raw["measurements"]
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
        self.shoulder = m.get("shoulder_span", m["outer_shoulders"] * .88) / 2
        self.growth = a["torso_gap"] + a["torso_growth"]
        self.axis = m["chest_width"] / 2 + self.growth + 9
        self.pivot = (self.axis - 9 + a["pivot_outset"], a["pivot_backset"], self.waist + 107)
        self.arm_root = m["outer_shoulders"] / 2 + a["arm_outset"]
        self.shoulder_height = self.notch + 72 * self.scale
        self.faces = None
        v = PlyData.read(scan, known_list_len={"face": {"vertex_indices": 3}})
        d = v["vertex"]
        # Kinectic exports meters with vertical Y. Viewer's right is wearer's left.
        xyz = np.column_stack([d["x"], -d["z"], d["y"]]).astype(float) * 1000
        self.raw_height = float(np.ptp(xyz[:, 2]))
        self.scale_scan = self.stature / self.raw_height
        if not 0.85 < self.scale_scan < 1.15:
            raise ValueError("Expected the Y-up, meter-based upright fullbody-smooth.ply export.")
        xyz[:, 2] -= xyz[:, 2].min()
        xyz *= self.scale_scan
        self.estimate = (d["red"] == 136) & (d["green"] == 72) & (d["blue"] == 225)
        self.raw = xyz
        self.faces = np.ascontiguousarray(v["face"]["vertex_indices"])
        self.scan = scan.name
        self.arm_info = {}
        from thigh import reference_form
        self.reference = reference_form(self)
        self.aligned = self.reference.copy()
        for sign, side in SIDES.items():
            # In the open-hand scan the elbow and wrist creases are indistinct.
            # The workbook owns both segment lengths. The scan supplies an axis and a shape check only.
            xx, yy, zz = xyz.T
            arm = (xx * sign > self.shoulder) & (zz > self.shoulder_height - 125)
            extent = float(np.max(xx[arm] * sign))
            wrist = extent - m["hand_length_" + side]
            dist = wrist - self.shoulder
            upper = m["upper_arm_" + side]
            lower = m["forearm_" + side]
            if dist <= 0 or upper <= 0 or lower <= 0:
                raise ValueError(f"Check the {side} arm landmarks before fitting.")
            # Translate the hand intact. Along the arm only, register the shoulder and
            # wrist to the tape length with a smooth transition at the armpit.
            extra = upper + lower - dist
            along = np.clip((xx * sign - self.shoulder) / dist, 0., 1.)
            weight = smoothstep((zz-self.shoulder_height+188)/69)
            self.aligned[:, 0] += sign * extra * along * weight
            # Record the tip center strictly for display alignment. Do not substitute it for finger lengths.
            tip = xyz[arm & (xx*sign > extent-9)]
            fore = xyz[arm & (abs(xx * sign - wrist)<9),1:]
            cy,cz = (fore.min(0)+fore.max(0))/2
            self.arm_info[side] = {
                "tip_drift": np.round(tip[:,1:].mean(0)-[cy,cz],2).tolist(),
                "scan_shoulder_to_wrist_proxy": round(dist, 2),
                "reported_segment_sum": upper + lower,
                "upper_mockup": upper, "lower_mockup": lower,
                "source": "workbook · provisional paper trial",
                "proxy_adjustment": round(extra, 3),
                "measured_tip_offset": extent
            }
        self.arm = {s: transform_matrix((s*self.arm_root, 13, self.shoulder_height),
                                       math.radians(a["arm_pose_degrees"]), s) for s in SIDES}
        head = xyz[(xyz[:, 2] > self.eye - 20) & (xyz[:, 2] < self.eye + 20) & (abs(xyz[:, 0]) < 135)]
        self.head_x = float((head[:, 0].max() + head[:, 0].min()) / 2)
        self.head_y = float((head[:, 1].max() + head[:, 1].min()) / 2)

    def body(self):
        points = self.aligned.copy()
        x, y, z = self.aligned.T
        # Recenter the slight head tilt for the helmet study. Source points are immutable.
        points[:, 0] -= self.head_x * smoothstep((z - self.notch - 40) / 125) * (abs(x) < 155)
        for sign in SIDES:
            extent = x * sign
            keep = (extent > self.shoulder - 41) & (z > self.shoulder_height - 189)
            u = extent[keep]
            # Estimate each arm axis from median slice bounds, leaving digit shape intact.
            sample = np.linspace(self.shoulder + 25, self.shoulder + sum(
                self.arm_info[SIDES[sign]][key] for key in ("upper_mockup", "lower_mockup")), 19)
            centers = []
            for v in sample:
                band = (np.abs(u - v) < 9)
                cross = self.aligned[keep][band, 1:]
                centers.append((cross.max(0) + cross.min(0)) / 2)
            cy, cz = np.array(centers).T
            lateral = z[keep] - np.interp(u, sample, cz)
            fore = y[keep] - np.interp(u, sample, cy)
            info = self.arm_info[SIDES[sign]]
            flip = np.clip((u - self.shoulder - info["upper_mockup"] - info["lower_mockup"]) /
                           self.mm["hand_length_" + SIDES[sign]], 0, 1)
            drift_y, drift_x = info["tip_drift"]
            lateral -= flip * drift_x
            fore -= flip * drift_y
            down = -(u - self.shoulder)
            # Roll is distributed along the forearm. Keep the wrist center and
            # all measured segment lengths fixed, with the hand rotating rigidly.
            twist=math.radians(self.a["palm_roll_degrees"])*smoothstep(
                (-down-info["upper_mockup"])/info["lower_mockup"])
            c,s=np.cos(twist),np.sin(twist)
            local = np.column_stack([lateral*c-fore*s,lateral*s+fore*c,down])
            rotated = trimesh.transform_points(local, self.arm[sign])
            weight = (smoothstep((u - self.shoulder + 40) / 100)
                      * smoothstep((z[keep] - self.shoulder_height + 188) / 69))[:, None]
            points[keep] = self.aligned[keep] * (1 - weight) + rotated * weight
        return trimesh.Trimesh(points, self.faces, process=False)

    def section(self, level, segment="trunk", side=1):
        # Knee anchoring happens before the corrected proxy exists. All later
        # leg slices use the working copy. Other source audits remain raw.
        pts = getattr(self,"reference",self.raw) if segment=="leg" else self.raw
        x, y, z = pts.T
        band = np.abs(z - level) < 5
        if segment == "head":
            band &= np.abs(x) < 138
        elif segment == "leg":
            band &= side*x > 0
        else:
            band &= np.abs(x) <= self.axis
        cross = pts[band, :2].copy()
        if len(cross) < 4:
            raise ValueError(f"Missing cross-section near {level} mm.")
        if segment == "leg":
            cross[:, 0] *= side
        hull = ConvexHull(cross)
        width, depth = np.ptp(cross, axis=0)
        cx, cy = (cross.min(0) + cross.max(0)) / 2
        return dict(width=float(width), depth=float(depth), cx=float(cx), cy=float(cy),
                    hull=float(hull.area), estimated_pct=float(self.estimate[band].mean() * 100))

    def report(self):
        m = self.mm
        rows = []
        for part, level, loop, width, depth in [
            ("Head", self.eye + 23, "head_loop", "head_width", "head_depth"),
            ("Chest", self.reactor, "chest_full", "chest_width", "chest_depth"),
            ("Waist", self.waist, "waist_loop", "waist_width", "waist_depth"),
            ("Hips", self.waist - m["waist_hip"], "hip_loop", "hip_width", "hip_depth")]:
            cross = self.section(level, "head" if part == "Head" else "trunk")
            rows.append(dict(part=part, level=level, tape=m[loop], width=m[width], depth=m[depth],
                             ellipse=ellipse_length(m[width], m[depth]), scan=cross))
        return {
            "scan": self.scan, "raw_height_mm": self.raw_height, "reference_scale": self.scale_scan,
            "reference_vertices": int(len(self.raw)), "estimated_vertices": int(self.estimate.sum()),
            "dimension_basis": "Workbook first. Original stature-scaled reference preserved. Shorts flare removed from the working form. Thigh shells follow the tape, including seated ease. Reposed arm lengths from tape. Missing ankle breadth stays provisional.",
            "arm_basis": self.arm_info, "sections": rows, "provisional_axes": {
                "waist": self.waist, "hip": self.joint, "notch": self.notch, "reactor": self.reactor,
                "eye": self.eye, "hinge": self.pivot, "shoulder_half_span": self.shoulder,
            }, "allowances": self.a,
        }
