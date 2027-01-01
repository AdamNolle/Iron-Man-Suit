"""Audit private normalized fitting inputs against current C1 CAD geometry."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "private"
SUIT = Path(__file__).resolve().parent
sys.path.insert(0, str(SUIT))

from fitting import Fit, ellipse_length, save_json  # noqa: E402
from assembly import source_scan  # noqa: E402
from paper import Book, W, H, INK, RED, SOFT, RULE, MIST, COOL, GOLD, WHITE, BOOK, BOLD, TITLE  # noqa: E402


SIDES = ("left", "right")
LOOP_CHECKS = (
    ("Head", "head_loop", "head_width", "head_depth", "head"),
    ("Full-inhale chest", "chest_full", "chest_width", "chest_depth", "trunk"),
    ("Natural waist", "waist_loop", "waist_width", "waist_depth", "trunk"),
    ("Full hip", "hip_loop", "hip_width", "hip_depth", "trunk"),
)

DIRECT_GROUPS = {
    "Vertical datums / joints": {
        "stature", "head_height", "chin_clearance", "eye_drop", "outer_shoulders",
        "waist_joint_left", "waist_joint_right", "knee_height_left", "knee_height_right",
        "thigh_length_left", "thigh_length_right", "shin_length_left", "shin_length_right",
    },
    "Head and face envelope": {
        "ear_span", "nose_depth", "head_width", "head_depth", "chin_depth", "talk_height",
        "ear_drop_left", "ear_drop_right", "ear_set_left", "ear_set_right", "pupil_distance",
    },
    "Chest and torso shell": {"chest_width", "chest_depth", "waist_width", "waist_depth", "hip_width", "hip_depth"},
    "Arms / cuffs": {
        *{f"{key}_{side}" for key in ("upper_arm", "forearm", "arm_flexed", "forearm_loop", "forearm_peak", "wrist_width", "wrist_depth") for side in SIDES},
    },
    "Hands / fingers": {
        *{f"{key}_{side}" for key in ("hand_length", "palm_length", "palm_width", "middle_length", "thumb_length", "index_length", "ring_length", "little_length") for side in SIDES},
        "hand_depth_left", "hand_depth_right",
    },
    "Thighs / knees / calves": {
        *{f"{key}_{side}" for key in ("lower_thigh", "thigh_loop", "seated_thigh", "knee_width", "knee_bent", "calf_loop", "calf_peak") for side in SIDES},
    },
    "Boot / shoe envelope": {
        *{f"{key}_{side}" for key in ("ankle_loop", "heel_width", "instep_height", "collar_height", "shoe_length", "shoe_width", "toe_height", "instep_set", "bend_set") for side in SIDES},
    },
}
DIRECT_USE = {key: group for group, keys in DIRECT_GROUPS.items() for key in keys}
CHECK_ONLY = {
    "head_loop": "head loop is compared with an ellipse from measured head width/depth; it does not set the shell",
    "chest_loop": "normal-breath loop is recorded but does not set the chest shell",
    "chest_full": "full-inhale loop is reported as a cross-check; chest width/depth set the shell",
    "waist_loop": "natural-waist loop is compared with the section; width/depth set the band",
    "hip_loop": "hip loop is compared with the section; width/depth set the band",
    "waist_hip": "sets the reference height for a reported hip section check; it does not set a CAD solid",
}
SPECIAL_IGNORED = {
    "ankle_height_left": "direct ankle height is measured in shoes; current CAD ankle datum is knee_height - shin_length (barefoot), so this value is not used by geometry",
    "ankle_height_right": "direct ankle height is measured in shoes; current CAD ankle datum is knee_height - shin_length (barefoot), so this value is not used by geometry",
    "shoulder_span": "optional field is absent; shoulder axis falls back to 0.88 × outer_shoulders for scan registration (12% below the directly measured total width), while arm roots use outer_shoulders/2 plus a CAD allowance",
}
REQUIRED_KEYS = set(DIRECT_USE) | set(CHECK_ONLY) - {"chest_loop", "shoulder_span"}


def read_form_fields(path: Path) -> dict[str, dict[str, str]]:
    source = path.read_text(encoding="utf-8-sig")
    pattern = re.compile(r'\["([^"\n]+)","([^"\n]+)","([^"\n]+)"(,true)?\]')
    fields = {}
    for key, label, instruction, paired in pattern.findall(source):
        keys = [f"{key}_{side}" for side in SIDES] if paired else [key]
        for expanded in keys:
            fields[expanded] = {"label": label, "formInstruction": instruction}
    # The blank form generates these paired finger keys from a JavaScript map
    # instead of listing each row as a literal array.
    for digit in ("thumb", "index", "middle", "ring", "little"):
        for side in SIDES:
            fields[f"{digit}_length_{side}"] = {
                "label": f"{digit.title()} length",
                "formInstruction": "Measure on the back from the main joint to the fingertip.",
            }
    return fields


def validate(raw: dict, form_fields: dict, scan_path: Path) -> dict:
    issues = []
    measurements = raw.get("measurements")
    if raw.get("format") != "mark46-fit-v1":
        issues.append("Input format is not mark46-fit-v1.")
    if raw.get("unit") != "mm":
        issues.append("Input unit is not millimeters.")
    if not isinstance(measurements, dict):
        issues.append("Measurements object is missing.")
        measurements = {}
    unknown = sorted(set(measurements) - set(form_fields))
    if unknown:
        issues.append("Measurement keys are not present in the current blank form.")
    missing_required = sorted(REQUIRED_KEYS - set(measurements))
    if missing_required:
        issues.append("Required geometry inputs are absent; CAD must be held until reviewed.")
    invalid = []
    for key, value in measurements.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            invalid.append(key)
    if invalid:
        issues.append("One or more supplied dimensions are non-numeric, non-finite, zero, or negative.")
    if not scan_path.is_file():
        issues.append("The local upright body scan is unavailable; scan-aligned checks cannot run.")
    return {"status": "HOLD" if issues else "INPUTS VALID / FIT REVIEW REQUIRED",
            "issues": issues, "missingRequiredKeys": missing_required,
            "invalidKeys": sorted(invalid), "unknownKeys": unknown,
            "scanAvailable": scan_path.is_file(), "measurementCount": len(measurements),
            "fitNotesIncluded": False}


def field_audit(measurements: dict, form_fields: dict) -> list[dict]:
    rows = []
    for key in sorted(set(measurements) | (set(form_fields) & (set(DIRECT_USE) | set(CHECK_ONLY) | set(SPECIAL_IGNORED)))):
        form = form_fields.get(key, {})
        if key in DIRECT_USE:
            use, basis = "GEOMETRY INPUT", f"{DIRECT_USE[key]}: {key} is read by the current fit/shape code."
        elif key in CHECK_ONLY:
            use, basis = "CHECK ONLY", CHECK_ONLY[key]
        elif key in SPECIAL_IGNORED:
            use, basis = "NOT USED / REVIEW", SPECIAL_IGNORED[key]
        else:
            use, basis = "RECORDED ONLY", "No use was found in current C1 fit/shape geometry. Keep the source value; do not infer a CAD allowance from it."
        value = measurements.get(key)
        numeric_ok = (isinstance(value, (int, float)) and not isinstance(value, bool)
                      and math.isfinite(value) and value > 0)
        rows.append({"key": key, "label": form.get("label", key),
                     "valueMm": value if numeric_ok else None,
                     "formInstruction": form.get("formInstruction", ""),
                     "geometryUse": use, "sourceAndUse": basis,
                     "present": key in measurements,
                     "measurementStatus": "missing" if key not in measurements else "valid" if numeric_ok else "invalid"})
    return rows


def mesh_section(mesh, level: float, *, head: bool, axis: float) -> dict | None:
    points = np.asarray(mesh.vertices)
    x, y, z = points.T
    mask = np.abs(z - level) <= 5
    mask &= np.abs(x) <= 138 if head else np.abs(x) <= axis
    cross = points[mask, :2]
    if len(cross) < 4:
        return None
    width, depth = np.ptp(cross, axis=0)
    return {"widthMm": float(width), "depthMm": float(depth), "sampleCount": int(len(cross))}


def back_checks(fit: Fit) -> list[dict]:
    report = fit.report()
    body = fit.body()
    rows = []
    for section in report["sections"]:
        item = {"part": section["part"], "levelMm": section["level"],
                "tapeKey": {"Head": "head_loop", "Chest": "chest_full", "Waist": "waist_loop", "Hips": "hip_loop"}[section["part"]],
                "tapeMm": section["tape"], "measuredWidthMm": section["width"],
                "measuredDepthMm": section["depth"],
                "measuredEllipseMm": section["ellipse"],
                "scanSectionRaw": section["scan"]}
        adjusted = mesh_section(body, section["level"], head=section["part"] == "Head", axis=fit.axis)
        item["alignedMeshSection"] = adjusted
        if adjusted:
            scan_ellipse = ellipse_length(adjusted["widthMm"], adjusted["depthMm"])
            item["alignedMeshEllipseMm"] = round(scan_ellipse, 2)
            item["ellipseMinusTapeMm"] = round(section["ellipse"] - section["tape"], 2)
            item["alignedMeshEllipseMinusTapeMm"] = round(scan_ellipse - section["tape"], 2)
            item["widthDeltaScanMinusTapeSpanMm"] = round(adjusted["widthMm"] - section["width"], 2)
            item["depthDeltaScanMinusTapeSpanMm"] = round(adjusted["depthMm"] - section["depth"], 2)
            item["interpretation"] = "Comparison only: tape loop, straight spans, and a 10 mm scan slice are different proxies; this is not a fit pass. Negative perimeter residual means the ellipse estimate is shorter than the tape loop."
        else:
            item["interpretation"] = "HOLD: too few aligned scan vertices in this section band."
        rows.append(item)
    return rows


def driver_groups(fit: Fit) -> list[dict]:
    a = fit.a
    m = fit.mm
    return [
        {"area": "Vertical datums / joints", "inputs": "stature; head_height; chin_clearance; eye_drop; knee_height L/R; thigh_length L/R; waist_joint L/R", "scanRole": "Upright scan is normalized to stature; knee and hip/waist axes are calculated from the tape marks.", "allowances": "C1 growth, liner, joint, and feature offsets are separate CAD values."},
        {"area": "Helmet / faceplate", "inputs": "head_width/depth; ear_span/drop/set; nose_depth; chin_depth; talk_height; pupil_distance; eye_drop; head_height; chin_clearance", "scanRole": "Scaled scan section can enlarge the head envelope when wider/deeper than the tape inputs.", "allowances": f"head_liner {a['head_liner']} mm; ear_gap {a['ear_gap']} mm; crown_gap {a['crown_gap']} mm; face_gap {a['face_gap']} mm; jaw_gap {a['jaw_gap']} mm."},
        {"area": "Chest / upper torso", "inputs": "chest_width; chest_depth; outer_shoulders", "scanRole": "Scan supplies reference surface/pose; chest shell section dimensions are driven by straight tape spans.", "allowances": f"torso_gap {a['torso_gap']} mm + torso_growth {a['torso_growth']} mm applied around width/depth."},
        {"area": "Waist / hip shell", "inputs": "waist_width/depth; hip_width/depth; knee_height + thigh_length + waist_joint for vertical position", "scanRole": "Waist depth uses the larger of the direct depth and aligned scan section; waist/hip loops are not the shell sizing input.", "allowances": f"growth {fit.growth:.2f} mm per side; scan-derived depth can supersede a shorter direct waist depth."},
        {"area": "Shoulder / upper arm / forearm", "inputs": "upper_arm; forearm; arm_flexed; forearm_loop; forearm_peak; wrist_width/depth; hand_length", "scanRole": "Scan supplies arm centerline and surface proxy, then arm axis is adjusted to the upper+forearm tape sum.", "allowances": f"limb_gap {a['limb_gap']} mm + limb_growth {a['limb_growth']} mm; arm_outset {a['arm_outset']} mm."},
        {"area": "Hands / fingers", "inputs": "hand_length; palm_length/width; middle_length; thumb/index/middle/ring/little lengths; hand_depth for entry/reach proxy", "scanRole": "Scan hand remains the display reference; finger lengths and palm measures drive modeled digits and placement.", "allowances": "Cuff/rail and finger clearances are separate design values; no glove assumption is added here."},
        {"area": "Thigh / knee / calf", "inputs": "thigh_length; knee_height; shin_length; lower_thigh; thigh_loop; seated_thigh; knee_width; knee_bent; calf_loop; calf_peak; ankle_loop; heel_width", "scanRole": "Thigh shell follows the tape loops with seated ease. The scan locates the knee, never the shorts hem. Knee and calf profiles combine working slices and tape minima.", "allowances": f"limb gap + growth {a['limb_gap'] + a['limb_growth']} mm; joint and shell offsets are separate."},
        {"area": "Boot / shoe", "inputs": "shoe_length/width; heel_width; toe_height; instep_height/set; bend_set; collar_height", "scanRole": "Shoe placement uses the leg scan section as a center estimate; the trainer/paper trial remains the final reference.", "allowances": f"shoe_gap {a['shoe_gap']} mm; sole_rise {a['sole_rise']} mm."},
    ]


def build_data(input_path: Path, scan_path: Path, form_path: Path) -> dict:
    raw = json.loads(input_path.read_text(encoding="utf-8-sig"))
    fields = read_form_fields(form_path)
    measurements = raw.get("measurements") if isinstance(raw.get("measurements"), dict) else {}
    checks = validate(raw, fields, scan_path)
    result = {"schemaVersion": 1, "revision": "C1", "inputFormat": raw.get("format"),
              "units": "mm", "inputFile": input_path.name, "sourceScan": scan_path.name,
              "validation": checks, "measurementAudit": field_audit(measurements, fields),
              "directMeasurementNotesExcluded": True,
              "principle": "The normalized measurement file is the direct dimensional record. Scan is a shape/pose proxy. CAD allowances are separate and never substituted for a measurement.",
              "geometryDrivers": [], "sectionChecks": [], "armLengthChecks": [],
              "unusedOrConflictWarnings": [], "derivedAxesMm": {}}
    if checks["status"] == "HOLD":
        return result
    fit = Fit(input_path, scan_path)
    report = fit.report()
    result["geometryDrivers"] = driver_groups(fit)
    result["sectionChecks"] = back_checks(fit)
    result["derivedAxesMm"] = {key: round(float(value), 3) for key, value in report["provisional_axes"].items() if isinstance(value, (int, float))}
    result["scanAlignment"] = {"scanReferenceScale": report["reference_scale"],
                               "rawScanHeightMm": report["raw_height_mm"],
                               "meaning": "Reference scan height is normalized to the direct stature tape value; this does not validate body-shape fit."}
    for side, row in report["arm_basis"].items():
        correction = float(row["proxy_adjustment"])
        result["armLengthChecks"].append({"side": side,
             "upperArmTapeMm": float(measurements[f"upper_arm_{side}"]),
             "forearmTapeMm": float(measurements[f"forearm_{side}"]),
             "tapeSegmentSumMm": float(row["reported_segment_sum"]),
             "scanShoulderToWristProxyMm": float(row["scan_shoulder_to_wrist_proxy"]),
             "scanAxisCorrectionMm": round(correction, 3),
             "status": "REVIEW: scan proxy is compressed to match direct tape sum" if correction < 0 else "REVIEW: scan proxy is extended to match direct tape sum",
             "tipDriftMm": row["tip_drift"],
             "meaning": "The model changes the scan arm axis by this correction. It is a registration check, not a strength or range-of-motion pass."})
    warnings = []
    if "shoulder_span" not in measurements:
        warnings.append("No direct shoulder_span is present. The scan-registration shoulder threshold falls back to 0.88 × outer_shoulders, which is 12% below the directly measured total shoulder width; arm roots use outer_shoulders/2 plus arm_outset. The narrowed threshold is a provisional proxy, not a measured shoulder landmark span, so review it before accepting arm placement.")
    if {"ankle_height_left", "ankle_height_right"} <= set(measurements):
        warnings.append("The supplied ankle_height values are not used by current CAD. They are shoe-on checks; the CAD ankle datum is knee_height minus shin_length, whose sheet landmarks are barefoot. The differing baselines can undercut or overrun the shoe-on ankle check and require a same-baseline remeasure.")
    for row in result["sectionChecks"]:
        mesh = row.get("alignedMeshSection")
        if not mesh:
            warnings.append(f"{row['part']} aligned scan section had too few points; no comparison was made.")
            continue
        if row.get("alignedMeshEllipseMinusTapeMm", 0) < 0:
            warnings.append(f"{row['part']} adjusted-scan ellipse perimeter is shorter than its direct tape loop. This is a shape/proxy conflict, not a fit failure or pass; recheck the same landmark and layer condition.")
        if row["part"] in {"Chest", "Waist", "Hips"}:
            # Approximate section target sizes; these do not model local panel edges.
            if row["part"] == "Chest":
                target_w = measurements["chest_width"] + 2 * fit.growth
                target_d = measurements["chest_depth"] + 2 * fit.growth
            elif row["part"] == "Waist":
                target_w = measurements["waist_width"] + 2 * fit.growth
                target_d = max(measurements["waist_depth"], mesh["depthMm"]) + 2 * fit.growth
            else:
                target_w = measurements["hip_width"] + 2 * fit.growth
                target_d = measurements["hip_depth"] + 2 * fit.growth
            row["nominalCadTargetWidthMm"] = round(float(target_w), 2)
            row["nominalCadTargetDepthMm"] = round(float(target_d), 2)
            row["scanExceedsNominalTarget"] = {
                "width": bool(mesh["widthMm"] > target_w),
                "depth": bool(mesh["depthMm"] > target_d),
            }
            if row["scanExceedsNominalTarget"]["width"] or row["scanExceedsNominalTarget"]["depth"]:
                warnings.append(f"{row['part']} aligned scan slice exceeds the nominal span target on at least one axis. The section and sweep are not identical surfaces; keep this as a manual review, not a pass.")
    result["unusedOrConflictWarnings"] = warnings
    result["validation"]["status"] = "REVIEW REQUIRED" if warnings else "INPUTS VALID / FIT REVIEW REQUIRED"
    return result


def write_pdf(data: dict, output: Path):
    b = Book(output, "C1 fit source audit", "Fit source audit", footer="PRIVATE FIT / NOT A FIT APPROVAL / DIMENSIONS IN MM")
    v = data["validation"]
    b.start("01 / source map", "Fit inputs and CAD drivers",
            "Private normalized measurement audit. Tape/straight-span inputs, scan proxy, and CAD allowances are shown separately.")
    b.note(47, v["status"],
           "Numeric/schema checks only. A valid file is not a body-fit pass. Scan comparisons below are dimensional cross-checks, not clearance tests.", 25)
    b.txt(14, 80, f"Input {data['inputFile']} | {v['measurementCount']} normalized fields | unit mm | direct notes excluded", 9.2, BOLD, INK)
    b.txt(14, 91, "Basis: form measurements remain authoritative; scan controls reference shape and pose only; CAD allowances stay separate.", 9.2, BOOK, SOFT, maxw=W-28)
    y = 103
    for group in data["geometryDrivers"]:
        b.rect(13, y, W-26, 16, MIST, RULE)
        b.txt(16, y+6.5, group["area"], 8.4, BOLD, RED, maxw=51)
        summary = f"Tape: {group['inputs']} | Scan: {group['scanRole']} | CAD: {group['allowances']}"
        b.para(70, y+5.2, summary, W-86, 7.2, 3.1, INK)
        y += 17
    b.note(240, "Review check-only inputs", "Some direct measures are check-only or bypassed by current solids. Review page 3 and JSON before fit approval.", 19)

    b.start("02 / checks", "Back-calculated section checks",
            "Scan slice is +/-5 mm around the listed level. Ellipse perimeter is only a proxy for a taped loop.")
    headers = [("Section",14,34),("Tape key",50,28),("Tape",80,13),("W x D",96,23),
               ("Scan W x D",122,25),("Ellipse - tape",150,25),("Review",178,25)]
    b.rect(13,51,W-26,10,COOL)
    for label,x,width in headers:
        b.txt(x,58,label,7.2,BOLD,WHITE,maxw=width)
    y=68
    for index,row in enumerate(data["sectionChecks"]):
        b.rect(13,y-5,W-26,20,WHITE if index%2 else MIST,RULE)
        scan=row.get("alignedMeshSection") or {}
        delta=row.get("alignedMeshEllipseMinusTapeMm")
        label="below tape" if delta is not None and delta < 0 else "above tape"
        b.txt(14,y+2,f"{row['part']} / {row['levelMm']:.0f}",7.2,BOLD,INK,maxw=34)
        b.txt(50,y+2,row["tapeKey"],7.2,BOOK,INK,maxw=28)
        b.txt(80,y+2,f"{row['tapeMm']:.1f}",7.2,BOOK,INK)
        b.txt(96,y+2,f"{row['measuredWidthMm']:.1f} x {row['measuredDepthMm']:.1f}",7.2,BOOK,INK)
        if scan:
            b.txt(122,y+2,f"{scan['widthMm']:.1f} x {scan['depthMm']:.1f}",7.2,BOOK,INK)
            b.txt(150,y+2,f"{delta:+.1f}",7.2,BOLD,RED if delta < 0 else COOL)
            b.txt(178,y+2,label,7.2,BOLD,GOLD,maxw=25)
        else:
            b.txt(122,y+2,"NO SECTION",7.2,BOLD,RED)
            b.txt(150,y+2,"-",7.2,BOOK,INK)
            b.txt(178,y+2,"HOLD",7.2,BOLD,RED)
        y += 22
    b.note(y+6,"How to read this", "The direct width/depth pair generates the ellipse estimate; the adjusted mesh section is a 10 mm scan band after the same body alignment used by CAD. Differences are not pass/fail. A negative residual means the ellipse proxy is shorter than the direct tape loop. Verify landmarks and the physical mock-up.", 32)

    b.start("03 / direct-use audit", "Arm registration and ignored measurements",
            "Negative arm correction compresses the scan proxy to the measured upper-arm + forearm sum. Positive correction extends it.")
    b.rect(13,49,W-26,10,COOL)
    for label,x,width in [("Side",15,20),("Upper",38,20),("Forearm",62,22),("Tape sum",87,20),("Scan proxy",111,27),("Correction",141,24),("Result",168,35)]:
        b.txt(x,56,label,7.4,BOLD,WHITE,maxw=width)
    y=67
    for index,row in enumerate(data["armLengthChecks"]):
        b.rect(13,y-5,W-26,13,WHITE if index%2 else MIST,RULE)
        b.txt(15,y+2,row["side"],7.4,BOLD,INK)
        b.txt(38,y+2,f"{row['upperArmTapeMm']:.1f}",7.2,BOOK,INK)
        b.txt(62,y+2,f"{row['forearmTapeMm']:.1f}",7.2,BOOK,INK)
        b.txt(87,y+2,f"{row['tapeSegmentSumMm']:.1f}",7.2,BOOK,INK)
        b.txt(111,y+2,f"{row['scanShoulderToWristProxyMm']:.1f}",7.2,BOOK,INK)
        b.txt(141,y+2,f"{row['scanAxisCorrectionMm']:+.1f}",7.2,BOLD,RED if row["scanAxisCorrectionMm"] < 0 else COOL)
        b.txt(168,y+2,"compressed" if row["scanAxisCorrectionMm"] < 0 else "extended",7.2,BOLD,GOLD)
        y+=15
    y += 7
    b.txt(14,y,"Direct values recorded but not used to size current solids",9.4,BOLD,RED)
    y += 7
    for warning in data["unusedOrConflictWarnings"]:
        end = b.para(17,y,warning,W-34,7.8,3.8,INK)
        y = end + 2
    not_used=[r for r in data["measurementAudit"] if r["geometryUse"] in {"CHECK ONLY","NOT USED / REVIEW","RECORDED ONLY"} and r["present"]]
    listed={"ankle_height_left","ankle_height_right","shoulder_span"}
    not_already=[r for r in not_used if r["key"] not in listed]
    if not_already and y < 223:
        compact=", ".join(f"{r['key']} ({r['geometryUse'].lower()})" for r in not_already)
        b.para(17,y,"Other retained fields: " + compact,W-34,7.3,3.6,SOFT)
    b.note(235,"No fit approval", "This audit reports what the code consumes and what its scan proxies imply. It does not clear breathing, movement, visibility, entry, or wearer comfort. Resolve every warning in a paper/bench trial before accepting C1 dimensions.", 22)

    b.start("04 / field inventory", "Measurement source inventory",
            "Values are private and copied only to this local audit. The form instruction is the source description; notes and personal comments are omitted.")
    rows=data["measurementAudit"]
    page_rows=11
    for page_start in range(0,len(rows),page_rows):
        if page_start:
            b.start(f"04 / fields {page_start+1}", "Measurement source inventory (continued)", bookmark=False)
        yy=49
        b.rect(13,yy,W-26,10,COOL)
        for label,x,width in [("Key",15,42),("Value mm",60,23),("Use",86,32),("Form source / CAD use",121,85)]:
            b.txt(x,yy+7,label,7.5,BOLD,WHITE,maxw=width)
        yy+=14
        for index,row in enumerate(rows[page_start:page_start+page_rows]):
            b.rect(13,yy-5,W-26,14,WHITE if index%2 else MIST,RULE)
            value=("MISSING" if row["measurementStatus"] == "missing" else
                   "INVALID" if row["measurementStatus"] == "invalid" else f"{row['valueMm']:.2f}")
            b.txt(15,yy+2,row["key"],7.2,BOLD,INK,maxw=42)
            b.txt(60,yy+2,value,7.2,BOOK,RED if row["valueMm"] is None else INK,maxw=23)
            b.txt(86,yy+2,row["geometryUse"],7.2,BOLD,RED if row["geometryUse"] in {"NOT USED / REVIEW","RECORDED ONLY"} else INK,maxw=32)
            description=row["label"] + " / " + row["geometryUse"]
            b.txt(121,yy+2,description,7.2,BOOK,INK,maxw=85)
            yy+=16
        b.txt(14,252,"Private worksheet output only. Keep the blank template separate from this completed local audit.",8.1,BOLD,RED,maxw=W-28)
    b.c.save()


def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=PRIVATE/"mark46-fit.json")
    parser.add_argument("--scan",type=Path,default=source_scan())
    parser.add_argument("--form",type=Path,default=ROOT/"fit"/"measurements.html")
    parser.add_argument("--output-dir",type=Path,default=PRIVATE/"Workshop")
    args=parser.parse_args(argv)
    try:
        data=build_data(args.input,args.scan,args.form)
        args.output_dir.mkdir(parents=True,exist_ok=True)
        json_path=args.output_dir/"Fit-sources.json"
        pdf_path=args.output_dir/"Fit-sources.pdf"
        save_json(json_path,data)
        write_pdf(data,pdf_path)
        print(json.dumps({"status":data["validation"]["status"],
                          "measurementCount":data["validation"]["measurementCount"],
                          "sectionChecks":len(data["sectionChecks"]),
                          "armChecks":len(data["armLengthChecks"]),
                          "warnings":len(data["unusedOrConflictWarnings"]),
                          "outputs":{"pdf":str(pdf_path),"json":str(json_path)}},indent=2))
        return 0 if data["validation"]["status"] != "HOLD" else 2
    except Exception as exc:
        print(f"fit source audit failed: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
