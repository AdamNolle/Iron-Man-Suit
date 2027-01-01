"""Audit private normalized fitting inputs against current C1 CAD geometry."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "private"
SUIT = Path(__file__).resolve().parent
sys.path.insert(0, str(SUIT))

from fitting import Fit, ellipse_length, save_json  # noqa: E402
from paper import Book, W, H, INK, RED, SOFT, RULE, MIST, COOL, GOLD, WHITE, BOOK, BOLD, TITLE  # noqa: E402


SIDES = ("left", "right")
DIRECT_GROUPS = {
    "Vertical datums / joints": {
        "stature", "inseam", "head_height", "chin_clearance", "eye_drop", "outer_shoulders",
        "waist_joint_left", "waist_joint_right", "knee_height_left", "knee_height_right",
        "thigh_length_left", "thigh_length_right", "shin_length_left", "shin_length_right",
    },
    "Head and face envelope": {
        "neck_loop", "jaw_span", "ear_span", "nose_depth", "head_width", "head_depth", "chin_depth", "talk_height",
        "ear_drop_left", "ear_drop_right", "ear_set_left", "ear_set_right", "pupil_distance",
    },
    "Chest and torso shell": {"chest_width", "chest_depth", "waist_loop", "hip_loop", "chest_loop", "chest_full", "waist_hip", "waist_width", "waist_depth", "hip_width", "hip_depth"},
    "Arms / cuffs": {
        *{f"{key}_{side}" for key in ("upper_arm", "forearm", "arm_relaxed", "elbow_width", "elbow_loop", "arm_flexed", "forearm_loop", "forearm_peak", "wrist_width", "wrist_depth") for side in SIDES},
    },
    "Hands / fingers": {
        *{f"{key}_{side}" for key in ("hand_length", "palm_length", "palm_width", "middle_length", "thumb_length", "index_length", "ring_length", "little_length") for side in SIDES},
        "hand_depth_left", "hand_depth_right",
    },
    "Thighs / knees / calves": {
        *{f"{key}_{side}" for key in ("lower_thigh", "thigh_loop", "seated_thigh", "knee_width", "knee_loop", "knee_bent", "calf_loop", "calf_peak") for side in SIDES},
    },
    "Boot / shoe envelope": {
        *{f"{key}_{side}" for key in ("ankle_loop", "heel_width", "instep_height", "collar_height", "shoe_length", "shoe_width", "toe_height", "instep_set", "bend_set") for side in SIDES},
    },
}
DIRECT_USE = {key: group for group, keys in DIRECT_GROUPS.items() for key in keys}
CHECK_ONLY = {
    "head_loop": "Compare with the perimeter from the measured head spans.",
    "waist_seated": "Repeat the full seated loop. The belt remains adjustable.",
}
OPTIONAL = {"shoulder_span":"Optional pivot span", "ankle_width_left":"Left ankle breadth",
            "ankle_width_right":"Right ankle breadth"}
SPECIAL_IGNORED = {"ankle_height_"+side: "Measured in shoes. CAD uses knee height minus shin length." for side in SIDES}
REQUIRED_KEYS = set(DIRECT_USE) | {"head_loop"}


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


def validate(raw: dict, form_fields: dict, scan_path: Path | None) -> dict:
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
    return {"status": "HOLD" if issues else "INPUTS VALID / FIT REVIEW REQUIRED",
            "issues": issues, "missingRequiredKeys": missing_required,
            "invalidKeys": sorted(invalid), "unknownKeys": unknown,
            "scanAvailable": bool(scan_path and scan_path.is_file()), "measurementCount": len(measurements),
            "fitNotesIncluded": False}


def field_audit(measurements: dict, form_fields: dict) -> list[dict]:
    rows = []
    for key in sorted(set(measurements) | (set(form_fields) & (set(DIRECT_USE) | set(CHECK_ONLY) | set(SPECIAL_IGNORED) | set(OPTIONAL)))):
        form = form_fields.get(key, {})
        if key in DIRECT_USE:
            use, basis = "GEOMETRY INPUT", DIRECT_USE[key]
        elif key in OPTIONAL:
            use, basis = ("GEOMETRY INPUT" if key in measurements else "PAPER TRIAL"), OPTIONAL[key]
        elif key in CHECK_ONLY:
            use, basis = "CHECK ONLY", CHECK_ONLY[key]
        elif key in SPECIAL_IGNORED:
            use, basis = "NOT USED / REVIEW", SPECIAL_IGNORED[key]
        else:
            use, basis = "RECORDED ONLY", "Retained on the fitting record."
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


def back_checks(fit: Fit) -> list[dict]:
    """Keep the direct tape, CAD section and optional archive observations separate."""
    rows = []
    for section in fit.report()["sections"]:
        zone = section["part"]
        key = {"Head": "head", "Chest": "chest", "Waist": "waist", "Hips": "hip"}[zone]
        station = fit.outline.get(key)
        width = station["inhaledWidth"] if station else section["width"]
        depth = station["inhaledDepth"] if station else section["depth"]
        p = station["power"] if station else 1.
        from mannequin import perimeter
        girth = float(perimeter(width,depth,p))
        rows.append({
            "part": zone, "levelMm": section["level"], "tapeMm": section["tape"],
            "measuredWidthMm": section["width"], "measuredDepthMm": section["depth"],
            "measuredEllipseMm": section["ellipse"],
            "sheetEllipseMinusTapeMm": round(section["ellipse"]-section["tape"],2),
            "sectionMm":{"width":width,"depth":depth,"exponent":p,"loop":girth},
            "modeledWidthMinusSheetMm": round(width-section["width"],2),
            "modeledDepthMinusSheetMm": round(depth-section["depth"],2),
            "formLoopMinusTapeMm": round(girth-section["tape"],2),
            "referenceBand": section["scan"],
            "method": "Straight spans under the hood" if not station else
                    "Loop-constrained section at full inhale" if zone=="Chest" else
                    "Loop-constrained section using adjusted depth" if zone=="Hips" else
                    "Loop-constrained section at sheet depth",
        })
    return rows


def driver_groups(fit: Fit) -> list[dict]:
    a = fit.a
    groups = [
        ("Standing landmarks", "Stature and knee height set the vertical scale. Knee height plus thigh length locates the hip pivot. Add the hip-to-waist distance for the natural waist. Check the inseam on the base suit."),
        ("Hood and helmet", f"Head spans, jaw, talking clearance, ears and eyes set the envelope. Leave the liner at {a['head_liner']} mm, the crown at {a['crown_gap']} mm and the face allowance at {a['face_gap']} mm for the paper trial."),
        ("Chest", f"The relaxed loop sets the torso. Inhale, depth and width set the trial section and chest plate. Nominal spacing includes {a['torso_gap']} mm clearance plus {a['torso_growth']} mm for growth."),
        ("Belt and hips", f"The waist loop sets the belt profile. The hip calculation applies {a['hip_depth_share']:.0%} of the relative loop correction to depth, then solves for width. Keep the seated setting adjustable."),
        ("Arms", f"Shoulder placement uses a proxy until both pivots are marked. Arm lengths come straight from the workbook. Start with {a['limb_gap']} mm of limb clearance and {a['limb_growth']} mm for growth."),
        ("Hands", "The palm, wrist and five finger lengths position the gauntlet. Palm thickness and grip angle affect the hand controls. Test with the actual glove."),
        ("Legs", "Standing thigh loops shape the leg. The larger seated or standing loop sets the upper shell. Calf height and circumference set the taper. Check the ankle breadth on paper."),
        ("Footwear", f"Outside shoe dimensions and the crease station set the armor. Start with {a['shoe_gap']} mm of clearance and a {a['sole_rise']} mm heel rise. The inset and crown belong to a provisional foot form."),
    ]
    return [dict(area=name,description=description) for name,description in groups]


def build_data(input_path: Path, scan_path: Path | None, form_path: Path) -> dict:
    raw = json.loads(input_path.read_text(encoding="utf-8-sig"))
    fields = read_form_fields(form_path)
    measurements = raw.get("measurements") if isinstance(raw.get("measurements"), dict) else {}
    checks = validate(raw, fields, scan_path)
    result = {
        "schemaVersion": 2, "revision": "C1", "inputFormat": raw.get("format"),
        "units": "mm", "inputFile": input_path.name,
        "sourceScan": scan_path.name if checks["scanAvailable"] else None,
        "scanUsedForCad": False, "validation": checks,
        "measurementAudit": field_audit(measurements, fields), "directMeasurementNotesExcluded": True,
        "principle": "The workbook is the dimensional record. Poses, implied spans and CAD allowances are derived separately.",
        "geometryDrivers": [], "sectionChecks": [], "armLengthChecks": [],
        "unusedOrConflictWarnings": [], "derivedAxesMm": {},
    }
    if checks["status"] == "HOLD":
        return result
    fit = Fit(input_path,scan_path)
    report = fit.report()
    result["geometryDrivers"] = driver_groups(fit)
    result["sectionChecks"] = back_checks(fit)
    result["derivedAxesMm"] = {key: round(float(value), 3) for key, value in report["provisional_axes"].items()
                               if isinstance(value, (int, float))}
    result["allowances"] = fit.a
    result["stationProfiles"] = fit.outline
    result["footAssumptions"] = fit.mannequin.shoes
    for side, row in report["arm_basis"].items():
        result["armLengthChecks"].append({
            "side": side, "upperArmTapeMm": row["upper_mockup"], "forearmTapeMm": row["lower_mockup"],
            "tapeSegmentSumMm": row["reported_segment_sum"], "adjustmentMm": 0.,
            "archiveProxyMm": row["scan_shoulder_to_wrist_proxy"],
            "status": "Paper trial required",
        })
    warnings = result["unusedOrConflictWarnings"]
    if "shoulder_span" not in measurements:
        warnings.append("The shoulder pivot span is estimated at 82% of outside shoulder width. Mark both pivots before fixing the arm carriers.")
    if any("ankle_width_"+s not in measurements for s in SIDES):
        warnings.append("Check the ankle breadth on both legs. The provisional section uses a width-to-depth ratio of 0.90 where breadth is absent.")
    warnings.extend([
        "Confirm the full seated waist over the base layer. The existing seated reading has no effect on belt size.",
        "Measure the ankle from the floor in the intended footwear. CAD uses knee height minus shin length and treats shoe rise separately.",
        "Trace both loaded feet. Check heel width, arch, ball crease and toe height before testing a flexible upper on a last.",
    ])
    for row in result["sectionChecks"]:
        if abs(row["modeledWidthMinusSheetMm"])>8. or abs(row["modeledDepthMinusSheetMm"])>8.:
            warnings.append(f"{row['part']} spans differ from the loop-derived section. Repeat width, depth and loop at one height.")
    result["validation"]["status"] = "REVIEW REQUIRED"
    return result


def write_pdf(data: dict, output: Path):
    b = Book(output, "C1 fit source audit", "Fit source audit", footer="PRIVATE FIT   /   PAPER TRIAL   /   DIMENSIONS IN MM")
    v = data["validation"]
    b.start("01   /   Source map", "What sets the fit",
            "The recorded values stay in the workbook. The form uses those readings, with separate entries for estimated spans and room inside the armor.")
    b.note(47,v["status"]," ".join(v["issues"]) if v["issues"] else
           "Each allowance is a starting value. Make the paper trial before the full print. A body scan contributes no points to the fitted shape, movement or garment.",26)
    b.txt(14,83,f"{data['inputFile']}   /   {v['measurementCount']} fields   /   Measurements in mm",9.6,BOLD,INK,maxw=W-28)
    for i,group in enumerate(data["geometryDrivers"]):
        y=92+20.2*i
        b.rect(13,y,W-26,19,WHITE if i%2 else MIST,RULE)
        b.txt(16,y+7,group["area"],9.,BOLD,RED,maxw=42)
        b.para(61,y+5.8,group["description"],W-79,8.5,3.8,INK)
    b.start("02   /   Section checks", "Straight spans and loops",
            "The first shape uses the measured spans. The second shows the calculated form at that station. Compare both with the full-size quarter sections in the fitting packet.")
    headers=[("Section",16),("Tape",45),("Sheet W × D",66),("Ellipse − loop",105),("Form W × D",139),("Δ width",178)]
    b.rect(13,52,W-26,10,COOL)
    for title,x in headers:
        b.txt(x,59,title,8.2,BOLD,WHITE)
    for i,row in enumerate(data["sectionChecks"]):
        y=62+20*i
        b.rect(13,y,W-26,20,WHITE if i%2 else MIST,RULE)
        form=row["sectionMm"]
        values=[row["part"],f"{row['tapeMm']:.1f}",f"{row['measuredWidthMm']:.1f} × {row['measuredDepthMm']:.1f}",
                f"{row['sheetEllipseMinusTapeMm']:+.1f}",f"{form['width']:.1f} × {form['depth']:.1f}",
                f"{row['modeledWidthMinusSheetMm']:+.1f}"]
        for (_,x),value in zip(headers,values):
            b.txt(x,y+7,value,8.4,BOLD,INK)
        b.txt(16,y+15,row["method"]+f"   /   Height {row['levelMm']:.1f}   /   Depth change {row['modeledDepthMinusSheetMm']:+.1f}",8.,BOOK,SOFT,maxw=W-34)
    b.note(155,"Reading the differences",
           "Ellipse minus loop compares the perimeter from the sheet spans with the tape loop. A positive result means the two straight spans imply a larger loop. The last column shows how much the calculated width differs from the sheet.",31)
    b.note(195,"Paper check",
           "Use the full-inhale chest loop here. The mannequin relaxes to the normal-breath loop in the standing view. Repeat width, depth and loop at the same mark and breathing state. The hip section excludes any flare from loose clothing.",31)
    b.txt(14,246,"Repeated on   ___________________     Checked by   _________________________",9.6,BOOK,SOFT)
    b.start("03   /   Open checks", "Before fixing the joint positions",
            "Use the workbook lengths as written. A second person should mark shoulder, elbow and wrist centers while the arm hangs naturally.")
    b.rect(13,49,W-26,10,COOL)
    headers=[("Side",16),("Upper",49),("Forearm",84),("Total",120),("Trial correction",155)]
    for title,x in headers:
        b.txt(x,56,title,8.3,BOLD,WHITE)
    for i,row in enumerate(data["armLengthChecks"]):
        y=59+i*12
        b.rect(13,y,W-26,12,WHITE if i%2 else MIST,RULE)
        for (_,x),value in zip(headers,[row["side"].title(),row["upperArmTapeMm"],row["forearmTapeMm"],
                                       row["tapeSegmentSumMm"],row["adjustmentMm"]]):
            b.txt(x,y+8,str(value),9.,BOOK,INK)
    b.txt(14,97,"Open measurements and assumptions",12,BOLD,INK)
    y=108
    for i,warning in enumerate(data["unusedOrConflictWarnings"],1):
        b.txt(14,y,f"{i:02}",9.,BOLD,RED)
        y=b.para(27,y,warning,W-43,9.6,4.6,INK)+5
    b.note(232,"Fit still needs a trial",
           "Dry-fit each region to both neighbors. Stop on pressure, pinching or a trapped pull. Check the mask, quick releases and power disconnect on a supported form before a supervised fitting.",24)

    b.start("04 / field inventory", "Measurement source inventory",
            "Values are private and copied only to this local audit. The labels come from the blank form. Personal comments stay in the source.")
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
            b.txt(121,yy+.35,row["label"],7.65,BOLD,INK,maxw=79)
            b.para(121,yy+4.35,row["sourceAndUse"],79,7.15,3.3,SOFT)
            yy+=16
        b.txt(14,252,"Private worksheet output only. Keep the blank template separate from this completed local audit.",8.1,BOLD,RED,maxw=W-28)
    b.save()


def main(argv=None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=PRIVATE/"mark46-fit.json")
    parser.add_argument("--scan",type=Path,help="Optional private comparison bands for JSON only")
    parser.add_argument("--form",type=Path,default=ROOT/"fit"/"measurements.html")
    parser.add_argument("--output-dir",type=Path,default=PRIVATE/"Workshop")
    args=parser.parse_args(argv)
    try:
        if not args.output_dir.resolve().is_relative_to(PRIVATE.resolve()):
            parser.error("Store fitted source reports under private/.")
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
