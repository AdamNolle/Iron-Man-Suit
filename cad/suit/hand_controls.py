"""Reproduce the C1 red-peel and exposed chest-plug witness poses."""
from argparse import ArgumentParser
from dataclasses import dataclass
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import fcl
import igl
import numpy as np
from scipy.spatial.transform import Rotation
import trimesh

from arms import digit_layout
from assembly import assembly, finish_form, shape_id
from banks import support_frames
from cap_reach import Cluster
from check_assembly import Check, candidates, matches, overlaps, solid
from chest_cutoff import plug_boxes
from display_form import DisplayForm
from fitting import OUT, PRIVATE, ROOT, SIDES, hand_frame, transform_matrix
from geometry import BOTH, MARKS
from mobility import advanced
from reach import PHASES, Surfaces, Target, controls, norm, sweep, unit, wrist_elbows
from stitches import Geometry
from visor_grip import joint, key_link, key_pose, point


TITLE = "Hand control setup"
FILENAME = "Hand-controls"
LIMIT = .75
ADJACENT = 4.
GAP_VOLUME = .01
RIBBON = (4.05, .76)
APPROACH = 25.
STEP = 2.5
ARCHITECTURE = {"Chest", "Entry", "Back", "Abdomen", "Power", "Reactor", "Helmet", "Pelvis"}
WEB = {"G53": "G55", "G54": "G56"}


@dataclass(frozen=True)
class Alignment:
    lateral: float
    vertical: float
    roll: float
    elbow_azimuth: float


LOWER = Alignment(0., 0., -90., -15.)
UPPER = Alignment(0., 0., -60., 0.)
CUTOFF = Alignment(15., -15., 60., 45.)


def orientation(direction, alignment, sign):
    vertical = np.array([0., 0., 1.])
    up = unit(vertical - direction * (vertical @ direction))
    cross = unit(np.cross(direction, up))
    current = unit(direction + np.tan(np.radians(alignment.lateral)) * cross
                   + np.tan(np.radians(alignment.vertical)) * up)
    base = unit(up - current * (up @ current))
    phi = np.radians(alignment.roll)
    dorsal = base * np.cos(phi) + sign * np.cross(current, base) * np.sin(phi)
    return np.column_stack((sign * np.cross(current, dorsal), dorsal, -current))


def shoulder_witness(fit, sign, basis, grasp, location, alignment):
    side = SIDES[sign]
    dim = fit.arm_info[side]
    upper, lower = dim["upper_mockup"], dim["lower_mockup"]
    arm = fit.arm[sign]
    shoulder = arm[:3, 3]
    center = location - basis @ grasp["pick"]
    forearm = np.asarray(hand_frame(fit, sign))[:3, :3]
    rest = shoulder - arm[:3, 2] * (upper + lower)
    elbows, bends, span = wrist_elbows(shoulder, center[None], upper, lower, sign)
    if not abs(upper-lower) < span[0] < upper+lower:
        raise ValueError("Target lies outside the taped arm reach")
    phase = int(np.argmin(np.abs(PHASES - np.deg2rad(alignment.elbow_azimuth))))
    elbow = elbows[0, phase]
    wrist_bend = np.degrees(np.arccos(np.clip(unit(center - elbow) @ -basis[:, 2], -1., 1.)))
    fore_limit = (elbow[0] * sign >= fit.shoulder - 45.
                  and elbow[1] <= shoulder[1] + 110. and elbow[2] <= shoulder[2] + 50.)
    if not fore_limit or bends[0] > 125. or wrist_bend > 30.:
        raise ValueError("Sample falls outside the selected elbow or wrist envelope")
    return joint(basis @ forearm.T, rest, center), shoulder, elbow, center, bends[0], wrist_bend


def hook_pose(fit, sign):
    grip = key_pose(fit, sign, 1., bend=28., stow=69.)
    thumb = key_pose(fit, sign, .23)
    for code in ("D41", "D42"):
        grip["skins"][code] = thumb["skins"][code]
    _, root_x, tip_x, start, width = digit_layout(sign)[1]
    side = SIDES[sign]

    def measure(key):
        return fit.mm[key + "_" + side]

    palm = min(measure("palm_length"), measure("hand_length") - measure("middle_length"))
    fraction = .88
    fingertip = [measure("palm_width") * (root_x + fraction * (tip_x-root_x)),
                 6. - width * .43,
                 -palm * start - fraction * measure("index_length")]
    grip["pick"] = point(grip["local"]["D53"], fingertip)
    return grip


def peel_target(reg, mark, sign, code):
    target = next(t for t in controls(reg, sign, mark) if t.code == code)
    suffix = SIDES[sign][0].upper()
    cloth = "C-" + WEB[code] + "-" + suffix
    mesh = reg.parts[cloth].mesh
    lower = mesh.bounds[0, 2]
    tail = mesh.vertices[mesh.vertices[:, 2] < lower + 6.5]
    tangent = -np.cross([0., 0., 1.], target.normal) * sign
    across = (tail - tail.mean(axis=0)) @ tangent
    selected = tail[across > np.percentile(across, 58)]
    target.point = selected.mean(axis=0) + target.normal * .75
    return target, cloth


def plug_target(reg):
    gauges, out = plug_boxes(reg, (18., 12., 29.), (24., 18., 22.))
    frame, _ = support_frames(reg, 0)
    center = gauges[0].bounds.mean(axis=0)
    # Choose the exposed lower, outboard portion of the molded head.
    contact = center + frame[:3, :3] @ [5., 12., -4.]
    target = Target("C-Q05", "Chest plug after front removal", contact, out, 20., "CUT", 20.)
    return target, frame, center


def hard_environment(reg, mark, chest_off):
    relevant = []
    for item in reg.parts.values():
        if (item.mark not in (BOTH, mark) or item.region not in ARCHITECTURE
                or item.mount == "display"):
            continue
        if not item.printable and item.mount not in ("cell", "lighting", "diffuser"):
            continue
        if chest_off and (item.id.startswith(("C-G53", "C-G54")) or
                          (item.region in ("Chest", "Reactor") and item.mount not in ("bib", "lighting"))):
            continue
        relevant.append(item)
    return Cluster(relevant)


def hand_clusters(reg, mark, sign):
    groups = {}
    for item in reg.parts.values():
        if item.region == "Hands" and item.side == SIDES[sign] and item.mark in (BOTH, mark) and item.printable:
            groups.setdefault(key_link(item), []).append(item)
    if len([k for k in groups if k != "palm"]) != 14:
        raise ValueError("All 14 digital links are required for this study")
    return {k: Cluster(v) for k, v in groups.items()}


def nearest_glove(hand, fixed, palm, digits):
    nearest = dict(gapMm=30., moving=None, fixed=None)
    for key, actor in hand.items():
        actor.set(palm if key == "palm" else palm @ digits[key])
        hits = fcl.DistanceResult()
        distance = float(fcl.distance(actor.solid, fixed.solid, fcl.DistanceRequest(False), hits))
        if not np.isfinite(distance):
            raise ValueError("Invalid assembled glove clearance")
        if distance < nearest["gapMm"]:
            a, b = max(0, hits.b1), max(0, hits.b2)
            nearest = dict(gapMm=distance,
                           moving=actor.ids[np.searchsorted(actor.ends, a, side="right")],
                           fixed=fixed.ids[np.searchsorted(fixed.ends, b, side="right")])
    return nearest


def relative_transform(matrix, origin):
    shifted = transform_matrix(-origin) @ matrix @ transform_matrix(origin)
    return shifted.round(7).tolist()


def web_gap(reg, piece, point_world):
    mesh=reg.parts[piece].mesh
    square, _, _ = igl.point_mesh_squared_distance(
        np.asfortranarray(point_world[None]), np.asfortranarray(mesh.vertices, dtype=float),
        np.asfortranarray(mesh.faces, dtype=np.int64))
    return round(float(np.sqrt(square[0])), 4)


def witness(reg, mark, sign, target, grip, alignment, hand, fixed, space, *, cloth=None,
            reference_mark=None):
    base = sweep(reg.fit, space, sign, target, "sleeves")
    approach = np.linspace(-APPROACH, 0., 1 + math.ceil(APPROACH / STEP))
    withdrawal = np.linspace(0., target.stroke, 1 + math.ceil(target.stroke / STEP))
    samples = np.r_[approach[:-1], withdrawal]
    direction = unit(np.asarray(base["grip"])[0] - np.asarray(base["elbow"])[0])
    basis = orientation(direction, alignment, sign)
    origin = np.array([0., 0., reg.fit.waist])
    rows = []
    for travel in samples:
        contact = target.point + abs(travel) * target.normal
        try:
            model, shoulder, elbow, wrist, bend, angle = shoulder_witness(
                reg.fit, sign, basis, grip, contact, alignment)
        except ValueError as issue:
            rows.append(dict(stationMm=round(float(travel), 4), state="hold", reason=str(issue)))
            continue
        nearest = nearest_glove(hand, fixed, model, grip["skins"])
        if nearest["gapMm"] < LIMIT:
            state = "hold"
        else:
            state = "clear"
        rows.append(dict(stationMm=round(float(travel), 4),
                         contactMm=(contact-origin).round(5).tolist(),
                         shoulderMm=(shoulder-origin).round(5).tolist(),
                         elbowMm=(elbow-origin).round(5).tolist(),
                         wristMm=(wrist-origin).round(5).tolist(),
                         palmTransform=relative_transform(model, origin),
                         bendDeg=round(float(bend), 4), wristDeg=round(float(angle), 4),
                         state=state, **nearest))
    lowest = min((r for r in rows if "gapMm" in r), key=lambda r: r["gapMm"], default=None)
    for row in rows:
        if "gapMm" in row:
            row["gapMm"] = round(row["gapMm"], 5)
    touch = web_gap(reg, cloth, target.point) if cloth else None
    details = dict(mark=mark, hand=SIDES[sign], controlId=target.key, control=target.code,
                   targetMm=(target.point-origin).round(5).tolist(),
                   outward=target.normal.round(7).tolist(), releaseWebId=cloth,
                   webContactGapMm=touch, referenceAimMark=reference_mark or mark,
                   adaptedReachGapMm=base["gap"], modeledStrokeMm=target.stroke,
                   approachMm=APPROACH, nearest=lowest, stations=rows,
                   gripDigits={k:relative_transform(t, origin) for k,t in grip["skins"].items()},
                   passed=bool(lowest and all(r["state"] == "clear" for r in rows)
                               and (touch is None or touch <= 2.)))
    print(mark, SIDES[sign], target.key, len(rows), "clear" if details["passed"] else "hold",
          lowest and lowest["gapMm"], flush=True)
    return details


def controls_report(reg):
    rows = []
    # The cutoff witness has the same bank and axis on both suits. Its
    # heading was selected in Mark 46 and evaluated independently on both.
    cutoff, plug_frame, plug_center = plug_target(reg)
    cutoff_aim = Surfaces(reg, "46")
    for mark in MARKS:
        fixed = hard_environment(reg, mark, False)
        closed_space = Surfaces(reg, mark)
        for sign in SIDES:
            grip = hook_pose(reg.fit, sign)
            hand = hand_clusters(reg, mark, sign)
            for kind, alignment in (("G54", LOWER), ("G53", UPPER)):
                target, cloth = peel_target(reg, mark, sign, kind)
                rows.append(witness(reg, mark, sign, target, grip, alignment, hand, fixed,
                                    closed_space, cloth=cloth))
        backup = witness(reg, mark, -1, cutoff, key_pose(reg.fit, -1, 1.), CUTOFF,
                         hand_clusters(reg, mark, -1), hard_environment(reg, mark, True), cutoff_aim,
                         reference_mark="46")
        origin = [0., 0., reg.fit.waist]
        backup["plugHeadCenterMm"] = (plug_center-origin).round(5).tolist()
        backup["plugHeadAxes"] = plug_frame[:3, :3].round(7).tolist()
        rows.append(backup)
    return rows


class GloveCheck(Check):
    def travel(self, label, group, pose, steps, **options):
        if label.rsplit(" ", 1)[-1] == "wrist" or label.endswith(
                ("finger curl", "thumb curl", "thumb opposition")):
            return super().travel(label, group, pose, steps, **options)
        return None


def opposition(reg, check):
    for sign, side in SIDES.items():
        end = key_pose(reg.fit, sign, 1.)
        extent = max(np.degrees(Rotation.from_matrix(matrix[:3, :3]).magnitude())
                     for matrix in end["local"].values())
        count = math.ceil(extent)
        poses = [key_pose(reg.fit, sign, i / count)["skins"] for i in range(count + 1)]

        def link(item):
            return item.mesh.metadata.get("digitLink", item.id.split("-")[1])

        check.travel(side + " thumb opposition",
                     lambda item: item.side == side and (item.mount == "digit" or "digitLink" in item.mesh.metadata),
                     lambda item, i: poses[i][link(item)], range(count + 1), mobility=True, link=link)


def adjacent(reg, check):
    pairs = []
    overlap = []
    seen = set()
    for i, part in enumerate(check.pieces):
        if part.region != "Hands" or part.mount == "display":
            continue
        bb = check.bounds[i] + np.array([[-ADJACENT], [ADJACENT]])
        for j in candidates(check.bounds, bb):
            other = check.pieces[j]
            pair = tuple(sorted((i, j)))
            if i == j or pair in seen or not matches(part, other) or other.mount == "display":
                continue
            seen.add(pair)
            gap = check.solids[i].min_gap(check.solids[j], ADJACENT)
            if gap < ADJACENT:
                pairs.append(dict(a=part.id, b=other.id, gapMm=round(float(gap), 5)))
            if gap < .0001:
                v = overlaps(check.solids[i], check.solids[j])
                if v > GAP_VOLUME:
                    overlap.append(dict(a=part.id, b=other.id, volumeMm3=round(v, 5)))
    return dict(nearest=sorted(pairs, key=lambda data:data["gapMm"]), intersections=overlap)


def flat_probe(eye):
    center = (eye.outermost + eye.innermost) * .5
    normal = eye.axis()
    rim = np.concatenate((eye.inner_rim, eye.outer_rim)) - center
    rim -= np.outer(rim @ normal, normal)
    _, _, axes = np.linalg.svd(rim)
    tangential = axes[0] - (axes[0] @ normal) * normal
    tangential = unit(tangential)
    side = np.cross(normal, tangential)
    orientation = np.eye(4)
    orientation[:3, :3] = np.column_stack((tangential, side, normal))
    orientation[:3, 3] = center
    strip = solid(trimesh.creation.box((*RIBBON, 7.)).apply_transform(orientation))
    extents = []
    for wall, eye_center in ((eye.inner_rim, eye.innermost), (eye.outer_rim, eye.outermost)):
        extents.append(np.ptp((wall-eye_center) @ orientation[:3, :2], axis=0))
    return strip, np.min(extents, axis=0)


def ribbon_report(reg):
    geometry = Geometry(reg)
    parts = {}
    for key, item in reg.parts.items():
        if item.mount != "digit":
            continue
        cuts = item.mesh.metadata.get("ribbonPass", ())
        entry = dict(mark=item.mark, side=item.side, slots=[], passed=False)
        if len(cuts) == 2:
            solid_part = geometry.body(key)
            for eye in geometry.eyes(key, {"cuts": cuts}):
                gauge, size = flat_probe(eye)
                gap = gauge.min_gap(solid_part, 2.5)
                overlap = 0. if gap > .0001 else overlaps(gauge, solid_part)
                entry["slots"].append(dict(uv=eye.center_uv.round(6).tolist(), mouthMm=size.round(4).tolist(),
                                           gapMm=round(float(gap),5), intersectionMm3=round(overlap,6)))
            entry["passed"] = all(row["intersectionMm3"] <= .0001 for row in entry["slots"])
        parts[key] = entry
    if len(parts) != 28:
        raise ValueError("Each hand needs its fourteen existing finger scales")
    return dict(gaugeMm=list(RIBBON), plates=parts, passed=all(q["passed"] for q in parts.values()))


def glove_report(reg, form):
    check = GloveCheck(reg, motion_only=True)
    advanced(check)
    opposition(reg, check)
    mesh = adjacent(reg, check)
    ribbon = ribbon_report(reg)
    motion = check.report["mobility"]
    print(form, "adjacent clear" if not mesh["intersections"] else "adjacent hold",
          "ribbon clear" if ribbon["passed"] else "ribbon hold", flush=True)
    return dict(shapeId=shape_id(reg), motion=motion, adjacent=mesh, ribbons=ribbon, passed=bool(
        not mesh["intersections"] and ribbon["passed"] and all(not row["contacts"] for row in motion.values())))


def make_report(reg=None, display=None):
    """Use an existing finished registry when called from the workshop build."""
    reg = assembly() if reg is None else reg
    display = finish_form(DisplayForm()) if display is None else display
    witnesses = controls_report(reg)
    forms = {"fitted": glove_report(reg, "fitted"), "display": glove_report(display, "display")}
    return reg, dict(schemaVersion=1, revision="C1", units="mm", shapeId=shape_id(reg),
        origin="Fitting waist in assembly coordinates, X sideways, Y to the rear, Z up",
        transform="Row-major affine acting on a neutral waist-relative point, applied digits before palm",
        clearanceLimitMm=LIMIT, modeledStepMm=STEP, fixedEnvironmentForControlWitness=True, controls=witnesses, forms=forms,
        physicalAcceptance="pending", limits=[
            "The witnesses begin in a prepared alignment at 25 mm from the control. Raising, opening or closing the grip from rest is unmodeled.",
            "The elbow and wrist angles describe the linkage. Control witnesses check the hard glove against the fixed suit, with no moving sleeve or posed skin contact model.",
            "The cloth target indicates a contact location. Pull force, cloth stretch, pressure, grip retention, reach after fatigue and the wearer response are unmeasured.",
            "The cutoff witness is a right-hand bench case with the front off and the bib installed. No plug engagement, force, arm holding the bank or powered use is certified.",
            "Finger and wrist screens pose the printed and modeled textile parts through the complete assembly. Skin and folded textile compliance require a physical fitting."
        ], passed=bool(all(case["passed"] for case in witnesses) and all(x["passed"] for x in forms.values())))


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument("--output-dir", type=Path, default=OUT)
    args.add_argument("--json-only", action="store_true", help="Write motion evidence without the paper guide")
    op = args.parse_args()
    dest = op.output_dir.resolve()
    if not any(dest.is_relative_to(base.resolve()) for base in (PRIVATE, ROOT/"build")):
        args.error("Write the fitted report under private/ or build/.")
    dest.mkdir(parents=True, exist_ok=True)
    reg, data = make_report()
    with TemporaryDirectory(dir=dest, prefix=".hand-controls-") as sandbox:
        stage = Path(sandbox)
        json_path = stage/(FILENAME+".json")
        json_path.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n", encoding="utf-8")
        if not op.json_only:
            from hand_controls_book import build
            pdf = stage/(FILENAME+".pdf")
            build(reg, data, pdf)
            pdf.replace(dest/pdf.name)
        json_path.replace(dest/json_path.name)
    print("Hand controls", "clear" if data["passed"] else "check holds", flush=True)
    return int(not data["passed"])


if __name__=="__main__":
    raise SystemExit(main())
