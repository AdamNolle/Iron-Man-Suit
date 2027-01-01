"""Reduce local, model-specific checks to rows for the private workbench."""

from __future__ import annotations


def helmet_path(report):
    """Allow only both marks, both stop angles and the complete pair of sweeps."""
    import math

    front_first=report.get("method")=="front-first"
    if not (report.get("method") in ("separate-nape","front-first") and report.get("passed") is True
            and report.get("bodyTested") is True and report.get("synthetic") is False
            and report.get("physicalTrial") == "hold" and report.get("units") == "mm"):
        return None
    opened = report.get("visorStop")
    if not isinstance(opened, (int,float)) or not 0 < opened < 180:
        return None
    checks = report.get("tests", [])
    expect = {(m,v,s,i) for m in ("43","46") for v in (0,opened)
              for s in ("nape","cap") for i in range(3)}
    if not isinstance(checks,list) or len(checks) != len(expect):
        return None
    limits = {"nape": 1.5, "cap": 3.}
    for row in checks:
        if not isinstance(row, dict):
            return None
        key = tuple(row.get(k) for k in ("mark","visor","stage","probe"))
        if not all(isinstance(k,(str,int,float)) for k in key) or key not in expect:
            return None
        expect.remove(key)
        if (row.get("passed") is not True or row.get("collision") is not False
                or row.get("contacts") != []):
            return None
        for field, floor in (("minimum",limits[key[2]]), ("beyond",5.), ("triangles",1)):
            value = row.get(field)
            if not isinstance(value,(float,int)) or not math.isfinite(value) or value < floor:
                return None
    views = report.get("views")
    if not isinstance(views,dict) or views.get("rear") != ["C-H01-L","C-H01-R"]:
        return None
    if views.get("order","separate-nape")!=report["method"]:
        return None
    frames = views.get("frames")
    if not isinstance(frames,list) or len(frames)!=6:
        return None
    # The renderer uses metres, with Z in CAD becoming Y in the browser.
    # Match each displacement to the exact nominal probe in both marks.
    for stage in ("cap","nape"):
        delta = [x.get("delta") for x in checks if x["stage"]==stage and x["probe"]==0]
        if not delta or any(d != delta[0] for d in delta):
            return None
        if not isinstance(delta[0],list) or len(delta[0])!=3:
            return None
        x,y,z = delta[0]
        if not all(isinstance(k,(float,int)) and math.isfinite(k) for k in delta[0]):
            return None
        if x or (y<=0 if stage=="nape" else y>=0) or z<=0:
            return None
        if front_first:
            scale = [0,0,0,0,.32,1] if stage=="nape" else [0,.18,.56,1,None,None]
        else:
            scale = [0,.32,1,None,None,None] if stage=="nape" else [0,0,0,.18,.56,1]
        for f,amount in zip(frames,scale):
            target = None if amount is None else [round(k*amount*.001,7) for k in (x,z,-y)]
            if not isinstance(f,dict) or stage not in f or f[stage]!=target:
                return None
    return views


def standing_belt_path(report):
    """The standing doff frames have their own sample set, independent of sitting."""
    if not report.get("bodyTested") or report.get("coarse", True):
        return None
    path=report.get("removal", {})
    for name, end, step in (("apron",260,2),("bridge",260,2),("splay",28,1),
                            ("lower",12,1),("withdraw",360,2)):
        phase=path.get(name,{})
        if (not phase.get("passed") or phase.get("first") or
                phase.get("samples")!=list(range(0,end+1,step))):
            return None
    view=report.get("views",{})
    if len(view.get("frames",[]))==6:
        return dict(view, seatedHold=not report.get("passed"))
    return None


def summarize(manifest, read):
    """Hide statistics until the fit, revision and report identity agree."""
    identity = manifest.get("shapeId")
    if not identity:
        return None
    root = {part["id"] for part in manifest["parts"]}
    rows = []

    def current(key):
        survey = read(key + ".json")
        if survey.get("shapeId") == identity and not survey.get("coarse"):
            return survey
        if not survey.get("shapeId") and key in ("Stitches", "Light-and-trim"):
            # Early review kits tagged the joint survey, then wrote both
            # reports from its single immutable registry.
            kit = read("review-kit.json")
            if kit.get("shapeId") == identity and kit.get("passed") and kit.get("state") == "finished":
                return survey
        return {}

    def record(title, passed, line, test, key, sheet=None):
        rows.append(dict(title=title, state="pending" if passed is None else "clear" if passed else "review",
                         result=line if passed is not None else "Awaiting the current model check",
                         verify=test, part=key if key in root else None, sheet=sheet))

    assembly = current("assembly-check")
    mechanisms = assembly.get("sweeps", {})
    mobility = assembly.get("mobility", {})
    samples = [*mechanisms.values(), *mobility.values()]
    count = sum(len(group.get("samples", [])) for group in samples)
    matches = set(assembly.get("parts", {})) == root
    ok = (matches and assembly.get("restAndMechanisms") == "no sampled interference"
          and {"apron", "visor", "rear"} <= mechanisms.keys() and len(mobility) >= 34
          and all(group.get("samples") and not group.get("contacts") for group in samples))
    clashes = [(label, item) for label, group in {**mechanisms, **mobility}.items()
               for item in group.get("contacts", []) if isinstance(item, dict) and item.get("hits")]
    message = f"{len(root):,} items across both suits · {len(samples)} motions · {count:,} positions"
    problem = "C-G69-L"
    if clashes:
        stage, item = clashes[0]
        a, b = item["hits"][0][:2]
        message = f"{a} touches {b} during {stage} · {len(clashes)} positions flagged"
        problem = a
    elif assembly and not matches:
        message = "Part list changed. Repeat the assembly check."
    record("Whole suit", ok if assembly else None,
           message,
           "Check paper overlaps with the arms down, then take one short supported step. Stop on a catch.",
           problem)

    entry = current("entry")
    leave = current("escape")
    number = len(leave.get("splitStopPairs", []))
    good = entry.get("passed") and leave.get("passed") and number == 49
    record("Rear entry and backup exit", bool(good) if entry and leave else None,
           f"{len(entry.get('samples', []))} entry positions · {number} door combinations",
           "Try the separate releases on a bench with the power off. An adult must be able to free the wearer.",
           "C-G53-L")

    helmet = current("Helmet-entry")
    reviewed = (helmet.get("revision") == manifest.get("revision") and bool(helmet_path(helmet)))
    if reviewed:
        tight = min(t["minimum"] for t in helmet["tests"])
        order="front cap first, nape second" if helmet["method"]=="front-first" else "nape first, cap second"
        description = f"24 swept paths · {tight:.2f} mm minimum · {order}"
    elif helmet.get("method") == "vertical":
        description = "The shell catches on a straight lift. Leave it on the fixture."
    else:
        description = "No complete two-piece path verified. Keep both helmets off the wearer."
    record("Putting the helmet on and taking it off", reviewed if helmet else None, description,
           "Use a paper shell on a head form. Check both soft releases and the escape path before fitting.",
           "C-H01-R", "Helmet-entry.pdf" if reviewed else None)

    posture = current("posture")
    head = posture.get("head", {})
    record("Head and collar", bool(posture.get("withinStudy")) if head else None,
           f"{head.get('withinStations', 0)} positions in the study · "
           f"{head.get('exteriorFlags', 0)} shoulder warnings outside it",
           "Remove the eye inserts. Check vision, ventilation and removal with a paper helmet before any wear trial.",
           "C-H20")

    grip = current("Cap-reach")
    links = current("Cap-links")
    count = sum(row.get("samples", 0) for row in grip.get("trials", {}).values())
    record("Visor grip", bool(grip.get("passed") and links.get("passed")) if grip and links else None,
           f"{count} positions across both hands and both suits · first part of lift only",
           "Try the padded tab with both gloves. Check that the floating shoulder returns without pinching.",
           "C-S01-L", "Visor.pdf")

    belt = current("belt")
    loft = belt.get("thigh", {})
    steps = sum(len(sequence["samples"]) for sequence in belt.get("removal", {}).values())
    first = [(stage, name) for stage, sequence in belt.get("removal", {}).items()
             for name in (sequence.get("first") or {})]
    detail = f"{steps} removal positions · {len(loft.get('stations', []))} leg angles per side"
    off=belt.get("seated",{}).get("states",{}).get("beltOff",{})
    seated=next((trial["first"] for trial in off.values() if trial.get("first")),None)
    trouble="C-P11-R"
    if first:
        detail = f"{first[0][1]} · contact during {first[0][0]} removal"
    elif loft and not loft.get("passed"):
        detail = "Thigh clearance needs review before a paper trial."
    elif seated:
        trouble=seated["a"]
        detail=(f"{steps} standing positions clear · {trouble} touches "
                f"{seated['b']} in the seated test with the belt off")
    record("Belt and apron", bool(belt.get("passed") and loft.get("passed")) if loft else None,
           detail,
           "Find both pulls by feel. Remove the apron while standing. Take both belt sections off before sitting.",
           first[0][1].split(" / ")[-1] if first else trouble, "Belt.pdf")

    hands = current("Hand-controls")
    probes = hands.get("controls", [])
    fitted = hands.get("forms", {}).get("fitted", {})
    slots = fitted.get("ribbons", {})
    num = sum(len(row.get("stations", [])) for row in probes)
    stations = sum(len(row.get("samples", [])) for row in fitted.get("motion", {}).values())
    valid = (hands.get("passed") and len(probes) >= 10 and all(t.get("passed") for t in probes)
             and fitted.get("passed") and slots.get("passed") and len(slots.get("plates", [])) == 28)
    record("Gloved controls", bool(valid) if hands else None,
           f"{num} release and unplug positions · {stations} hand and wrist positions",
           "These tests begin with the glove lined up. Check actual reach, grip and pull force with power off.",
           "C-G54-R", "Hand-controls.pdf")

    ties = current("Stitches")
    pairs = [pair for kind in ("base", "trims") for sites in ties.get(kind, {}).values() for pair in sites]
    blocked = sum(not pair.get("clear") for pair in pairs)
    record("Panel lacing", blocked == 0 if pairs else None,
           f"{len(pairs):,} base and trim pairs · {blocked} blocked",
           "Thread the printed coupon. Keep primer out of the holes and check the return on the real garment.",
           "C-B40-L", "Stitches.pdf")

    lights = current("Light-and-trim")
    trials = [*lights.get("insertion", []), *lights.get("serviceProbes", {}).get("trials", [])]
    checks = (trials and all(t["cleared"] for t in trials) and lights.get("detailOptics", {}).get("passed")
              and all(t["capturedInModel"] for t in lights.get("lensCapture", {}).values()))
    record("Lights and lenses", bool(checks) if lights else None,
           f"{len(lights.get('bibOffsetTrials', []))} chest offsets · {len(trials)} insertion and service checks",
           "Keep power off for fitting. Check heat, glare and disconnect access separately on the bench.",
           "C-R03", "Light-and-trim.pdf")
    return dict(model=identity[:8], rows=rows)
