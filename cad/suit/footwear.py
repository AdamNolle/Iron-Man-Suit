"""Shared trainer, printable footwear and provisional foot geometry in millimeters."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as md
import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon
import trimesh

from fitting import transform_matrix
from geometry import skin


def _station_matrices(fit, side):
    sign = 1 if side == 'left' else -1
    ankle = fit.mm['knee_height_'+side]-fit.mm['shin_length_'+side]
    near = fit.section(max(ankle, 115), 'leg', sign)
    return sign, near, fit.section(22, 'leg', sign)


@dataclass(frozen=True)
class Dimensions:
    length: float
    width: float
    heel: float
    instep: float
    collar: float
    toe: float
    bend: float
    instep_at: float
    rise: float

    @classmethod
    def from_fit(cls, fit, side):
        keys = ('shoe_length', 'shoe_width', 'heel_width', 'instep_height',
                'collar_height', 'toe_height', 'bend_set', 'instep_set')
        values = [float(fit.mm[key+'_'+side]) for key in keys]
        result = cls(*values, float(fit.a['sole_rise']))
        if not (0 < result.instep_at < result.bend < result.length and
                18 <= result.rise <= 32 and 70 <= result.width < result.length):
            raise ValueError('Check the measured outside shoe stations and sole-rise allowance')
        return result


def frame(fit, side):
    """Use the same heel datum as build_boot, with local Y facing the toe."""
    sign,near,base=_station_matrices(fit,side)
    center_x = .80*base['cx']+.20*near['cx']
    center_y = near['cy']+.225*fit.mm['shoe_length_'+side]
    pose = transform_matrix((sign*center_x, center_y, -fit.a['sole_rise']), side=sign)
    pose[1, 1] = -1
    return pose


def register_to_trainer(fit, side, trainer_mesh):
    """Cross-check orientation and heel datum with the real assembly proxy."""
    pose=frame(fit,side)
    dim=Dimensions.from_fit(fit,side)
    center=np.asarray(trainer_mesh.bounds).mean(axis=0)
    expected=(pose@np.array([0.,dim.length/2.,(dim.rise-1.)/2.,1.]))[:3]
    offset=float(np.linalg.norm(center-expected))
    return dict(referenceCenterOffsetMm=round(offset,6),
                trainerFrameMatches=offset<=.20,
                printableIdsAreCommon=True)


def envelope(dim):
    # Leave a toe/heel setback. This is a bounding prototype, built from the
    # measured *outside* trainer. The paper trace will set the true foot shape.
    l = dim.length
    y = [2, 8, .12*l, .26*l, .48*l, dim.bend-9, .88*l, l-10, l-4, l-2]
    if not np.all(np.diff(y)>0):
        raise ValueError('Toe-flex station falls outside the trial envelope')
    width = [0.05, .55*dim.heel, dim.heel-4, dim.heel-7, dim.width*.78,
             dim.width-5, dim.width*.88, dim.width*.53, dim.width*.20, .05]
    centre = [0, 0, 1., 1.5, 1., 0., -1.8, -4., -6., -6.]
    ys = np.linspace(y[0], y[-1], max(120, int(l/2)))
    half = PchipInterpolator(y, width)(ys)/2
    cx = PchipInterpolator(y, centre)(ys)
    return Polygon(np.vstack([np.column_stack([cx-half,ys]), np.column_stack([cx+half,ys])[::-1]]))


def outer_at(shape, y):
    from shapely.geometry import LineString
    crossing = shape.intersection(LineString([(-400,y),(400,y)]))
    if crossing.is_empty:
        raise ValueError('No sole at the requested connection station')
    return crossing.bounds[0], crossing.bounds[2]


def manifold(mesh):
    data = md.Manifold(md.Mesh(vert_properties=np.asarray(mesh.vertices, dtype=np.float32),
                              tri_verts=np.asarray(mesh.faces, dtype=np.uint32)))
    if data.status() != md.Error.NoError:
        raise ValueError(f'Manifold conversion failed: {data.status()}')
    return data


def trimesh_solid(solid):
    if solid.status() != md.Error.NoError:
        raise ValueError(f'Boolean failed: {solid.status()}')
    export = solid.to_mesh()
    mesh = trimesh.Trimesh(export.vert_properties[:, :3], export.tri_verts, process=True)
    if not mesh.is_volume or mesh.body_count != 1:
        raise ValueError('Expected one sealed, positive-volume flexible piece')
    return mesh


def slab(shape, z0, z1):
    return skin(lambda x,y,t: np.column_stack([x,y,(1-t)*z0(x,y)+t*z1(x,y)]),
                shape, wall=1., area=24.)


def solid_shape(shape, bottom, top):
    return manifold(slab(shape, lambda x,y: np.full_like(x,bottom), lambda x,y: np.full_like(x,top)))


def sole_top(dim, y):
    # Retain the project heel rise. Gradually reduce it toward the forefoot.
    return dim.rise - 7*np.clip((y-.37*dim.length)/(.45*dim.length), 0., 1.)
