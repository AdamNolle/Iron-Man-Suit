"""Audit both removable shoulder links while trying the visor. Private fittings only."""

import argparse
import json
from pathlib import Path
from assembly import assembly, shape_id
from fitting import OUT, PRIVATE, SIDES, save_json
from geometry import MARKS
from cap_links import retainer_trial
from cap_reach import full_stage, groups
from visor_grip import Pickup


def run(reg,trials):
    paths={}
    for mark in MARKS:
        for sign,side in SIDES.items():
            key=f"{mark}-{side}"
            rig=Pickup(reg,mark,sign)
            road=[dict(stage=f["stage"],liftDegrees=f["lift"],**full_stage(rig,f)) for f in rig.stages()]
            saved=trials["trials"][key]
            if len(road)!=saved["samples"] or any(
                    v["stage"]!=road[v["step"]]["stage"] for v in saved["views"]):
                raise ValueError("Run the matching cap_reach.py first.")
            paths[key]=retainer_trial(reg,mark,sign,groups(reg,mark,side),road)
            print(key,[(name,row["minimumHard"],row["minimumBody"],row["minimum"],row["maximum"])
                      for name,row in paths[key]["routes"].items()],flush=True)
    return dict(revision="C1",units="mm",shapeId=trials["shapeId"],paths=paths,passed=bool(trials["passed"] and all(
        path["passed"] for path in paths.values())),
        limits=["Line between guide centres only. Soft tabs, mouths and cloth outside the line are not solved.",
                "No simulated force, return, wear, release, or motion of a living wearer."])


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out",type=Path,default=OUT)
    cli.add_argument("--guide-only",action="store_true")
    args=cli.parse_args()
    if not args.out.resolve().is_relative_to(PRIVATE.resolve()):
        cli.error("Use a private fitting folder.")
    target=args.out/"Cap-links.json"
    trials=json.loads((args.out/"Cap-reach.json").read_text(encoding="utf8"))
    reg=assembly()
    if trials.get("shapeId")!=shape_id(reg):
        raise ValueError("Visor sweep belongs to a different build. Run cap_reach.py.")
    if args.guide_only:
        evidence=json.loads(target.read_text(encoding="utf8"))
        if evidence.get("shapeId")!=trials["shapeId"]:
            raise ValueError("Recheck the shoulder links first.")
    else:
        evidence=run(reg,trials)
        save_json(target,evidence)
    from visor_book import build
    build(reg,trials,evidence,args.out/"Visor.pdf")
    raise SystemExit(int(not evidence["passed"]))


if __name__=="__main__":
    main()
