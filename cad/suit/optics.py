"""Nominal chest visibility and guard probes. No photometric or safety rating."""
from itertools import product

import igl
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector

from geometry import BOTH
from hardware import SHIRT_LIGHT


SOURCES = ("C-R04", "C-R08")
OUT = np.array([0., -1., 0.])
STEP = .25
RADIUS = 6.


def center(mesh):
    return mesh.bounds.mean(axis=0)


def emitter(mesh):
    c=center(mesh)
    window=c+OUT*np.max((mesh.vertices-c)@OUT)
    return window+np.array(list(product((-3.75,0.,3.75),(0.,),(-1.55,0.,1.55))))


def distances(mesh, points):
    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    triangles = np.asarray(mesh.faces, dtype=np.int64)
    tree = igl.AABB()
    tree.init(vertices, triangles)
    squared, _, _ = tree.squared_distance(vertices, triangles, points)
    return np.sqrt(squared)


def paths(targets, maximum_distance):
    def direction(horizontal, vertical):
        tilt = np.tan(np.deg2rad([horizontal, vertical]))
        unit = OUT + np.array([tilt[0], 0., tilt[1]])
        return unit / np.linalg.norm(unit)

    poses = ((0, 0), (20, 0), (-20, 0), (0, 20), (0, -20))
    directions = np.asarray([direction(x, z) for x, z in poses])
    levels = np.arange(maximum_distance, -5., -STEP)
    return (targets[:, None, None, :] + directions[None, :, None, :] *
            levels[None, None, :, None])


def inspect(source, blockers, targets, maximum_distance):
    stations = paths(targets, maximum_distance)
    shape = stations.shape[:-1]
    sample = stations.reshape(-1, 3)
    src = distances(source, sample).reshape(shape)
    candidate = np.asarray([distances(mesh, sample).reshape(shape) for mesh in blockers.values()])
    block = candidate.min(axis=0)
    report = []
    for target_idx, angle_idx in product(range(shape[0]), range(shape[1])):
        line = (target_idx, angle_idx)
        barriers = np.flatnonzero(block[line] <= RADIUS)
        exposed = np.flatnonzero(src[line] <= RADIUS)
        if not len(exposed):
            continue  # The unprotected trajectory did not reach this emitter.
        if not len(barriers) or exposed[0] <= barriers[0]:
            report.append((False, 0., "none"))
            continue
        hit = (*line, barriers[0])
        margin = float(src[hit]) - RADIUS
        part = list(blockers)[int(np.argmin(candidate[(slice(None), *hit)]))]
        report.append((True, margin, part))
    if not report:
        raise ValueError("No unprotected approach reached the LED proxy.")
    return dict(reachableWithoutGuard=len(report), intercepted=sum(v[0] for v in report),
                minEmitterReserveMm=round(min(v[1] for v in report), 3),
                firstContacts=sorted(set(v[2] for v in report)))


def guard_test(reg,bezels):
    parts = reg.parts
    results = {}
    for key in SOURCES:
        source = parts[key].mesh
        targets = emitter(source)
        tests = {
            "bibOnly": inspect(source, {"C-R06": parts["C-R06"].mesh}, targets, 25.),
        }
        for mark, rim in bezels.items():
            guards = {k: parts[k].mesh for k in ("C-C01", rim, "C-R03", "C-R06")}
            tests[mark] = inspect(source, guards, targets, 75.)
        results[key] = tests
    return results


def reverse_face(lens):
    """Sample the physical rear wall, including the printed diffusion relief."""
    uv=np.array([(x,z) for x,z in product(range(-27,28),repeat=2) if x*x+z*z<=27**2])
    c=center(lens)
    depth=(lens.vertices-c)@OUT
    rays=c+OUT*(depth.min()-1.)+np.column_stack((uv[:,0],np.zeros(len(uv)),uv[:,1]))
    points,ids,_=RayMeshIntersector(lens).intersects_location(
        rays,np.broadcast_to(OUT,rays.shape).copy(),multiple_hits=False)
    if len(np.unique(ids))!=len(uv):
        raise ValueError("The chest lens has an unexpected opening")
    thickness=depth.max()-(points-c)@OUT
    return points[ids.argsort()],dict(
        samples=int(len(points)), minimumMm=round(float(thickness.min()),4),
        maximumMm=round(float(thickness.max()),4), relieved=int(np.count_nonzero(thickness<1.55)))


def obstacles(parts):
    return (RayMeshIntersector(trimesh.util.concatenate([p.mesh for p in parts])),
            np.repeat([p.id for p in parts],[len(p.mesh.faces) for p in parts]))


def visible(starts,ends,scene):
    tree,owner=scene
    origins=np.tile(starts,(len(ends),1))
    delta=np.repeat(ends,len(starts),axis=0)-origins
    span=np.linalg.norm(delta,axis=1)
    direction=delta/span[:,None]
    hits,rays,face=tree.intersects_location(origins,direction,multiple_hits=True)
    depth=np.einsum("ij,ij->i",hits-origins[rays],direction[rays])
    keep=(depth>.025)&(depth<span[rays]-.025)
    free=np.ones(len(origins),dtype=bool)
    free[rays[keep]]=False
    return free.reshape(len(ends),len(starts)),np.unique(owner[face[keep]]).tolist()


def offset_test(reg,bezels,offsets):
    lens=reg.parts["C-R03"].mesh
    points,wall=reverse_face(lens)
    starts=[emitter(reg.parts[key].mesh) for key in SOURCES]
    windows=np.concatenate(starts)
    bib=obstacles([reg.parts["C-R05"],reg.parts["C-R06"]])
    marks={}
    for mark,rim in bezels.items():
        aperture,_=obstacles([reg.parts["C-C01"],reg.parts[rim]])
        clear=~aperture.intersects_any(points,np.broadcast_to(OUT,points.shape).copy())
        target=points[clear]
        if not len(target):raise ValueError("No exposed aperture for "+mark)
        # A straight segment can only meet triangles within the endpoint box.
        limits=np.vstack([windows+shift for shift in offsets]+[target])
        lo,hi=limits.min(axis=0),limits.max(axis=0)
        fixed=obstacles([p for p in reg.parts.values() if p.id not in (*SHIRT_LIGHT,"C-R03")
                         and p.mark in (BOTH,mark) and (p.mesh.bounds[1]>=lo).all()
                         and (p.mesh.bounds[0]<=hi).all()])
        trials=[]
        for shift in offsets:
            outer,occluders=visible(windows+shift,target,fixed)
            inner,guard=visible(windows,target-shift,bib)
            both=outer&inner
            trial=dict(offsetMm=list(shift),blockedStations=int((~both.any(axis=1)).sum()),
                       allClearStations=int(both.all(axis=1).sum()),blockers=sorted(set(occluders+guard)))
            trial["visibleBySource"]={k:int(value.any(axis=1).sum()) for k,value in
                zip(SOURCES,np.split(both,2,axis=1))}
            trials.append(trial)
        marks[mark]=dict(exposedStations=len(target),trials=trials,
                         worstBlocked=max(t["blockedStations"] for t in trials),
                         rays=len(target)*len(windows)*len(trials))
    return marks,wall


def study(reg,bezels,offsets):
    views,wall=offset_test(reg,bezels,offsets)
    probes=guard_test(reg,bezels)
    passed=all(v["worstBlocked"]==0 for v in views.values()) and all(
        p["reachableWithoutGuard"]==p["intercepted"] for tests in probes.values()
        for p in tests.values())
    return dict(passed=passed,windowOffsets=views,reverseWall=wall,guard=probes,
                probeDiameterMm=2*RADIUS,stepMm=STEP,
                limits=["Geometric visibility from two nine-point windows to a 1 mm grid.",
                        "No brightness, refraction, diffusion or thermal calculation.",
                        "Rigid 12 mm sphere on five paths per emitter point, normal and 20 degrees off-axis.",
                        "No flex, seams, wire entry, external pressure or standardized access test."])
