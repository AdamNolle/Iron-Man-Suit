"""Check the exported controller meshes, mounting pockets and service openings."""

import json
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import box


HERE = Path(__file__).resolve().parent
BOARD_CENTERS = [(x, y) for x in (-38.5, 38.5) for y in (-23.5, 23.5)]
LID_CENTERS = [(x, y) for x in (-45.4, 45.4) for y in (-29.1, 29.1)]
GRILLE_CENTERS = [(x, y) for x in (-32, 32) for y in (-12, 12)]


def intersection(a, b):
    return float(trimesh.boolean.intersection([a, b], engine='manifold').volume)


def require(test, message):
    if not test:
        raise SystemExit(message)


def main():
    names = ('controller-base', 'controller-cover-red', 'controller-grill')
    expected = ((101, 71, 41.6), (101, 71, 8.02), (73, 34, 1.42))
    report = {}
    solids = []
    for name, extents in zip(names, expected):
        mesh = trimesh.load_mesh(HERE / f'{name}.stl')
        require(mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1,
                f'{name} must be one watertight solid')
        require(np.allclose(mesh.extents, extents, atol=0.05), f'{name} envelope changed')
        report[name] = {'sizeMm': list(extents), 'volumeMm3': round(float(mesh.volume), 2)}
        solids.append(mesh)

    base, cover, grille = solids
    grille.apply_translation((0, 0, 44))
    for label, first, second in (('base / cover', base, cover), ('cover / grille', cover, grille)):
        require(intersection(first, second) < 0.05, f'{label} interfere')

    rounded_board = trimesh.creation.extrude_polygon(box(-40.5, -25.5, 40.5, 25.5).buffer(2), 1.6)
    rounded_board.apply_translation((0, 0, 9))
    for raise_mm in (0, 3, 15, 25):
        moved = rounded_board.copy()
        moved.apply_translation((0, 0, raise_mm))
        require(intersection(base, moved) < 0.05, 'Board cannot lower directly onto its posts')

    for x, y in BOARD_CENTERS:
        checks = base.contains([(x, y, 3.8), (x + 2.8, y, 7.5), (x, y, 7.5), (x, y, 9.5)])
        require(checks.tolist() == [True, True, False, False], 'Missing post or wrong PCB screw pocket')
    for x, y in LID_CENTERS:
        checks = base.contains([(x, y, 34.7), (x, y, 35.9), (x, y, 41.8), (x - np.sign(x) * 2.9, y, 37)])
        require(checks.tolist() == [True, False, False, True], 'Missing lid boss or wrong lid insert pocket')
        shaft = trimesh.creation.cylinder(radius=1.5, height=8, sections=48)
        shaft.apply_translation((x, y, 40))
        require(intersection(cover, shaft) < 0.01, 'M3 lid screw binds in the cover lip')

    for x, y in GRILLE_CENTERS:
        probe = trimesh.creation.cylinder(radius=0.8, height=6.2, sections=48)
        probe.apply_translation((x, y, 40.9))
        require(intersection(cover, probe) < 0.01, 'Blocked M2 grille screw pilot')

    # A block samples the usable wire corridor and the worst point of the inset lip.
    for center_x in (-29, -11, 6, 23):
        port = trimesh.creation.box((8, 8, 7))
        port.apply_translation((center_x, 34, 36))
        require(intersection(base, port) < 0.05 and intersection(cover, port) < 0.05,
                'Top port wire corridor is blocked')
    mode = trimesh.creation.box((8, 8, 7))
    mode.apply_translation((49, 16.8, 36))
    require(intersection(base, mode) < 0.05 and intersection(cover, mode) < 0.05,
            'Mode port wire corridor is blocked')
    usb = trimesh.creation.box((8, 14, 9))
    usb.apply_translation((-49, -7.1, 15.8))
    require(intersection(base, usb) < 0.05, 'USB plug corridor is blocked')

    report['checks'] = ('Board insertion, four PCB posts, four blind lid inserts, four lid screw shafts, '
                        'four grille pilots, both mating seams and six service access corridors passed.')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
