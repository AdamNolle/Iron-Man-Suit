"""Evaluate one private fitting across several studies using a single detailed mesh set.

Each group can run independently. Wait for the manifest before comparing the
groups. No station in these tests establishes human fit, strength or egress.
"""
import argparse
import time
from pathlib import Path

from assembly import assembly, shape_id
from fitting import PRIVATE, save_json


def kit(reg, out):
    import build
    import light_study
    import shoe_trial
    import stitches
    build.export(reg, out=out)
    print("Model and part files written", flush=True)
    geo, stitches_report = stitches.survey(reg)
    stitches.export(geo, stitches_report, out)
    holds = list(stitches.all_holds(stitches_report))
    print("Blocked eye routes", len(holds), flush=True)
    shoes = shoe_trial.generate(out / "Shoes.pdf", reg)
    print("Shoe guide pages", shoes["pages"], flush=True)
    light = light_study.report(reg)
    light_study.write_packet(reg, light, out)
    return (not holds and light["detailOptics"]["passed"]
            and all(row["capturedInModel"] for row in light["lensCapture"].values())
            and all(row["cleared"] for row in light["insertion"] + light["serviceProbes"]["trials"]))


def don(reg, out):
    import helmet_entry
    import helmet_book
    trial = helmet_entry.report(reg)
    save_json(out / "Helmet-entry.json", trial)
    if trial["passed"]:
        helmet_book.build(reg, trial, out / "Helmet-entry.pdf")
    return trial["passed"]


def visor(reg, out):
    import cap_reach
    import shoulder
    import visor_book
    trial = cap_reach.report(reg)
    save_json(out / "Cap-reach.json", trial)
    evidence = shoulder.run(reg, trial)
    save_json(out / "Cap-links.json", evidence)
    visor_book.build(reg, trial, evidence, out / "Visor.pdf")
    return trial["passed"] and evidence["passed"]


def entry(reg, out):
    import entry as boarding
    import belt_access
    import belt_book
    approach = boarding.report(reg)
    save_json(out / "entry.json", approach)
    belt = belt_access.report(reg)
    save_json(out / "belt.json", belt)
    if belt["passed"]:
        belt_book.build(reg, belt, out / "Belt.pdf")
    return approach["passed"] and belt["passed"]


def blocks(reg, out):
    import check_assembly
    check_assembly.OUT = out
    check = check_assembly.Check(reg)
    check.at_rest()
    check.check_poses(1)
    check.motion_studies()
    return not check.finish()


def release(reg, out):
    import escape
    report = escape.report(reg)
    save_json(out / "escape.json", report)
    return report["passed"]


def stance(reg, out):
    import posture
    report = posture.report(reg)
    save_json(out / "posture.json", report)
    return report["withinStudy"]


def hand(reg, out):
    import hand_controls
    import hand_controls_book
    _, report = hand_controls.make_report(reg)
    path = out / hand_controls.FILENAME
    save_json(path.with_suffix(".json"), report)
    hand_controls_book.build(reg, report, path.with_suffix(".pdf"))
    return report["passed"]


GROUPS = dict(kit=kit, don=don, hand=hand, visor=visor, entry=entry, blocks=blocks, release=release, stance=stance)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("groups", choices=GROUPS, nargs="+")
    args = parser.parse_args()
    out = args.out.resolve()
    if out.parent != PRIVATE.resolve() or not out.name.endswith("Review") or not out.name.isalpha():
        parser.error("Use a named review under private/")
    out.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    reg = assembly()
    fingerprint = shape_id(reg)
    print(len(reg.parts), fingerprint, round(time.monotonic() - start, 1), flush=True)
    passed = True
    for name in args.groups:
        stamp = out / ("review-" + name + ".json")
        result = dict(shapeId=fingerprint, passed=False, group=name, state="evaluating")
        save_json(stamp, result)
        begin = time.monotonic()
        result["passed"] = bool(GROUPS[name](reg, out))
        result["state"] = "finished"
        result["elapsed"] = round(time.monotonic() - begin, 1)
        if shape_id(reg) != fingerprint:
            raise RuntimeError("Study mutated the registry")
        save_json(stamp, result)
        print(name, result, flush=True)
        passed &= result["passed"]
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
