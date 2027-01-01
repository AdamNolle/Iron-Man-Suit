"""Posterior knee trim on the stretch leggings. Free at the flexing edge."""
from __future__ import annotations

import math

import numpy as np
import trimesh

from fitting import SIDES, transform_matrix
from geometry import Sweep, skin


def _patch_surface(rows, radius, body, offset):
    """Wrap a soft panel around the posterior arc of the leg.

    Low, continuous ribs run along the leg. They are part of the textile mesh,
    not separate rigid bars, and fade at both tucked edges.
    """
    sweep = Sweep(rows, radius)

    def cloth(u, v, t):
        guide = sweep(u, v, np.zeros_like(u))
        origins = np.column_stack((guide[:, 0],
                                   np.full(len(guide), body.bounds[1, 1] + 120.0),
                                   guide[:, 2]))
        directions = np.tile((0.0, -1.0, 0.0), (len(guide), 1))
        locations, ray_ids, hit_faces = body.ray.intersects_location(
            origins, directions, multiple_hits=False)
        points = np.empty_like(guide)
        faces = np.empty(len(guide), dtype=int)
        points[ray_ids] = locations
        faces[ray_ids] = hit_faces
        missed = np.setdiff1d(np.arange(len(guide)), ray_ids, assume_unique=False)
        if len(missed):
            near, _, near_faces = trimesh.proximity.closest_point(body, guide[missed])
            points[missed] = near
            faces[missed] = near_faces
        triangles = body.faces[faces]
        bary = trimesh.triangles.points_to_barycentric(body.triangles[faces], points)
        normals = (body.vertex_normals[triangles] * bary[:, :, None]).sum(axis=1)
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
        z0, z1 = rows[0][0], rows[-1][0]
        edge = np.clip(np.minimum((v-z0)/18.0, (z1-v)/18.0), 0.0, 1.0)
        fade = edge*edge*(3.0-2.0*edge)
        outer = (np.asarray(t) > offset+.2).astype(float)
        rib = .40 * (.5+.5*np.cos(2.0*math.pi*u/8.0)) * fade * outer
        return points + normals * (np.asarray(t + rib).reshape(-1, 1))

    return cloth


def _textile_patch(fit, sign, knee, radius, body, z0, z1, half_angle, offset=0.7):
    rows = []
    for z in np.linspace(z0, z1, max(7, int((z1-z0)/8)+1)):
        section = fit.section(knee + float(z), "leg", sign)
        rows.append((float(z), section["width"] / 2.0,
                     section["depth"] / 2.0, section["cx"], section["cy"]))
    center = radius * math.pi
    half = radius * math.radians(half_angle)
    span = z1-z0
    inset = min(14.0, span*.20)
    shoulder = min(32.0, span*.34)
    outline = [
        (center-half*.22,z1-3.5),(center-half*.75,z1),(center-half,z1-shoulder),
        (center-half*.87,z0+inset),(center-half*.38,z0),(center,z0+1.1),
        (center+half*.38,z0),(center+half*.87,z0+inset),
        (center+half,z1-shoulder),(center+half*.75,z1),(center+half*.22,z1-3.5),
    ]
    if not hasattr(fit,"scan"):
        # The reference mannequin is a set of overlapping ellipsoids.
        # Stay on a continuous cross section across their knee junction.
        # Keep the fitted textile on its own leg surface.
        sweep=Sweep([(z,rw,rd+1.5,x,y) for z,rw,rd,x,y in rows],radius)
        return skin(sweep,outline,offset=offset,wall=.6,radius=2.5,area=7.)
    return skin(_patch_surface(rows, radius, body, offset), outline, offset=offset,
                wall=0.6, radius=2.5, area=7.0)


def build_knee_folds(reg):
    """Drape the calf folds on the continuous leggings.

    The insert follows the shin link and tucks under the upper calf bell. The
    continuous compression layer provides the remaining soft coverage; this
    part does not bridge the knee or add a strap.
    """
    fit = reg.fit
    for sign, side in SIDES.items():
        knee = fit.mm["knee_height_" + side]
        radius = max(
            fit.mm["knee_width_" + side] / 2.0,
            fit.mm["knee_bent_" + side] / (2.0*math.pi),
        )
        frame = transform_matrix((0, 0, knee), side=sign)
        body_source = fit.body if hasattr(fit,'scan') else fit.mesh
        body = body_source().apply_transform(np.linalg.inv(frame))
        body.fix_normals()
        shin_length = fit.mm["shin_length_" + side]
        z0, z1 = -min(66.0, max(40.0, shin_length*.14)), -15.0
        offset = 0.7 if hasattr(fit, "scan") else 3.5
        mesh = _textile_patch(fit,sign,knee,radius,body,z0,z1,45.0,offset)
        mesh.metadata.update({
            "stockGroup": "compression-leggings",
            "textile": "dark ribbed stretch knit",
            "flexible": True,
            "datums": "knee_height and shin_length; mm",
            "openEnds": "tucked under upper calf bell; no closed knee band",
            "linkedSegment": "Shins",
            "softMotion": "continuous stretch layer carries the knee crease",
        })
        reg.group("Shins", sign=sign, matrix=frame, mount="textile")
        reg.add("KF01", "Knit insert below the knee", "Carbon", mesh,
                mount="textile", printable=False)
        # Three knitted flaps over the upper calf. Their roots follow
        # the shin. The trousers carry the uninterrupted hamstring motif
        # so nothing has to pass between the calf bell and the thigh.
        spacing = 0 if hasattr(fit,"scan") else 3.35
        for i,(lo,hi,lift) in enumerate([(-69,-39,2.9),(-42,-15,5.0),(-18,10,7.1)],2):
            scale=_textile_patch(fit,sign,knee,radius,body,lo,hi,48,offset=lift+spacing)
            scale.metadata.update({"stockGroup":"compression-leggings","linkedSegment":"Shins",
                                   "flexible":True,"openEnds":"rear calf, free overlap"})
            reg.add(f"KF0{i}","Calf knit fold "+str(i-1),"Garnet",scale,
                    mount="textile",printable=False)


__all__ = ["build_knee_folds"]
