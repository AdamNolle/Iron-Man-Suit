"""Single source of truth shared by exports, clearance checks and fitting sheets."""
from pathlib import Path
import hashlib
import math
import os

import numpy as np
import trimesh

from fitting import Fit, PRIVATE, ROOT, SIDES
from geometry import Registry
from torso import build_chest, build_back, build_waist
from helmet import build_helmet
from helmet_soft_tab import build_helmet_soft_tab
from arms import build_arms
from legs import build_legs
from hipfold import build_hip_folds
from collar import build_collar
from continuous_knit import build_continuous_knit
from hardware import build_hardware
from liners import build_layers
from banks import build_banks
from infill import build_shields


def source_scan():
    options = [PRIVATE / "fullbody-smooth.ply",Path.home()/"Desktop"/"fullbody-smooth.ply"]
    return next((p for p in options if p.is_file()),options[0])


def populate(fit,details=None):
    reg = Registry(fit,details)
    for step in (build_chest,build_back,build_waist,build_helmet,build_helmet_soft_tab,build_arms,build_legs,build_collar,build_continuous_knit,build_hip_folds,build_hardware,build_layers,build_shields,build_banks):
        step(reg)
    if details:
        from keepers import build_keepers
        build_keepers(reg)
    return reg


def finish_form(fit):
    from machined import plan
    from integral_trim import remove_realized
    draft=populate(fit)
    features=plan(draft)
    detailed=populate(fit,features)
    remove_realized(detailed)
    return detailed


def assembly(scan=None, measurement=None, *, detailed=True):
    fit=Fit(measurement or PRIVATE/"mark46-fit.json",scan)
    return finish_form(fit) if detailed else populate(fit)


def shape_id(reg):
    """Pair local motion results with precisely the same ordered assembly."""
    from stance import Stance
    import json
    records=hashlib.sha256()
    # The local checks also depend on the garment, the entry reach and the
    # rigid presentation poses. The archived scan is not used for any shape.
    for form in (reg.fit.body(),reg.fit._reach):
        records.update(np.asarray(form.faces,dtype="<i4").tobytes())
        records.update(np.rint(form.vertices*1000).astype("<i4").tobytes())
    rig=Stance(reg.fit,reg.parts)
    presentation=rig.view(VIEW)
    # The soft folds also move, independently of the rigid transforms.
    # Keep their posed geometry paired with each fitted report and image.
    worn=rig.model(reg.fit.body())
    records.update(np.rint(worn.vertices*1000).astype("<i4").tobytes())
    records.update(json.dumps(presentation,sort_keys=True,allow_nan=False).encode())
    for key,p in sorted(reg.parts.items()):
        records.update(f"{key}|{p.mount}|{p.movement}|{p.mark}|{int(p.printable)}\n".encode())
        records.update(np.asarray(p.mesh.faces,dtype="<i4").tobytes())
        # Floating round-off below a micron has no bearing on the print.
        records.update(np.rint(p.mesh.vertices*1000).astype("<i4").tobytes())
        if rig.is_draped(p):
            records.update(np.rint(rig.drape(p).vertices*1000).astype("<i4").tobytes())
    return records.hexdigest()


def movement(reg,piece,deg=None):
    """Rigid candidate poses for the two passive mechanisms. Never drives hardware."""
    if piece.movement=="wing":
        sign = 1 if piece.side=="left" else -1
        x,y,z=reg.fit.pivot
        angle=reg.fit.a["rear_open_degrees"] if deg is None else deg
        return trimesh.transformations.rotation_matrix(math.radians(-sign*angle),[0,0,1],(x*sign,y,z))
    if piece.movement=="visor":
        angle=reg.fit.a["visor_open_degrees"] if deg is None else deg
        return trimesh.transformations.rotation_matrix(math.radians(-angle),[1,0,0],reg.visor_axis)
    return np.eye(4)


# GLB uses meters, Y up, front toward +Z. All shop dimensions and print files stay in mm.
VIEW = trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0])
VIEW[:3,:3]*=.001
