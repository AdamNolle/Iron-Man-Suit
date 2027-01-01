"""Single source of truth shared by exports, clearance checks and fitting sheets."""
from pathlib import Path
import math
import os

import numpy as np
import trimesh

from fitting import Fit, PRIVATE, ROOT, SIDES
from geometry import Registry
from torso import build_chest, build_back, build_waist
from helmet import build_helmet
from arms import build_arms
from legs import build_legs
from hardware import build_hardware
from liners import build_layers


def source_scan():
    options = [PRIVATE / "fullbody-smooth.ply",Path.home()/"Desktop"/"fullbody-smooth.ply"]
    return next((p for p in options if p.is_file()),options[0])


def assembly(scan=None, measurement=None):
    fit = Fit(measurement or PRIVATE/"mark46-fit.json",scan or source_scan())
    reg = Registry(fit)
    for step in (build_chest,build_back,build_waist,build_helmet,build_arms,build_legs,build_hardware,build_layers):
        step(reg)
    return reg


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
