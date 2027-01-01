"""Build the fixed, passive torso dock and verify its registered entry geometry."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import csv
import itertools
import json
import math
from pathlib import Path
import sys

import manifold3d as manifold
import numpy as np
import trimesh


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILD = ROOT / 'build' / 'dock'
WORKSHOP = ROOT / 'private' / 'Workshop'
MIN_FOOT_ROOM = 80
LIFT = 120
BODY_PRESENT_COLOR = (78, 151, 158, 68)
WOOD = (204, 160, 105, 255)
PLYWOOD = (165, 124, 81, 255)
PAD = (48, 95, 98, 255)
SOFT = (60, 124, 124, 255)


@dataclass(frozen=True)
class Stock:
    name: str
    grade: str
    size: tuple[float, float, float]
    mesh: trimesh.Trimesh
    color: tuple[int, int, int, int]
    blank: bool = False


def cuboid(name, grade, size, center, color, *, blank=False):
    mesh = trimesh.creation.box(size)
    mesh.apply_translation(center)
    return Stock(name, grade, size, mesh, color, blank)


def brace(name, start, end, width_axis):
    direction = np.subtract(end, start)
    length = np.linalg.norm(direction)
    cut_stock = (38, 89, math.ceil((length + 60) / 5) * 5)
    timber = trimesh.creation.box((38, 89, length))
    length_axis = direction / length
    rotation = np.eye(4)
    rotation[:3, :3] = np.column_stack((width_axis, np.cross(length_axis, width_axis), length_axis))
    rotation[:3, 3] = (np.asarray(start) + np.asarray(end)) / 2
    timber.apply_transform(rotation)
    return Stock(name, '38 x 89 structural timber', cut_stock, timber, WOOD, blank=True)


@dataclass(frozen=True)
class Geometry:
    bearing_z: float
    pad_tip_y: float
    deck_rear_y: float

    @property
    def post_y(self):
        return self.pad_tip_y - 180


def pieces(g):
    """The contact surfaces are soft. All load-bearing stock is metal or timber."""
    rear = g.deck_rear_y
    rail_top = g.bearing_z - 46
    deck_top = 56
    posts_top = g.bearing_z + 54
    posts_length = posts_top - deck_top
    parts = [cuboid('Front base deck', '18 mm structural plywood', (900, 650, 18),
                    (0, rear - 325, 47), PLYWOOD)]

    for side in (-1, 1):
        x = 335 * side
        parts.extend((
            cuboid('Deck sleeper', '38 x 89 structural timber', (89, 650, 38),
                   (x, rear - 325, 19), WOOD),
            cuboid('Indexed upright', '38 x 89 structural timber', (89, 38, posts_length),
                   (x, g.post_y, (deck_top + posts_top) / 2), WOOD),
            brace('Side diagonal brace', (x, rear - 510, 77), (x, g.post_y - 25, g.bearing_z - 305), (1, 0, 0)),
            cuboid('Side gusset', '18 mm structural plywood', (18, 255, 240),
                   (x + 35 * side, g.post_y - 76, 176), PLYWOOD, blank=True),
        ))
        for offset in (-38, 38):
            parts.append(cuboid('Through-bolted bearing cleat', '38 x 89 structural timber', (89, 38, 89),
                                 (x, g.post_y + offset, rail_top - 133.5), WOOD))

    for offset in (-38, 38):
        parts.append(cuboid('Transverse head rail', '38 x 89 structural timber', (800, 38, 89),
                             (0, g.post_y + offset, rail_top - 44.5), WOOD))
    parts.append(brace('Fixed front-plane anti-rack brace', (-335, g.post_y - 38, 149),
                       (335, g.post_y - 38, g.bearing_z - 315), (0, 1, 0)))

    for x in (-155, 155):
        parts.extend((
            cuboid('Landing beam', '38 x 89 hardwood', (89, 245, 38),
                   (x, g.pad_tip_y - 122.5, g.bearing_z - 27), WOOD),
            cuboid('Replaceable landing pad', '8 mm closed-cell foam', (89, 92, 8),
                   (x, g.pad_tip_y - 46, g.bearing_z - 4), PAD),
            cuboid('Soft index stop', '10 mm closed-cell foam', (89, 10, 10),
                   (x, g.pad_tip_y - 86, g.bearing_z + 5), SOFT),
            cuboid('Soft rear stop', '6 mm closed-cell foam', (68, 8, 6),
                   (x, g.pad_tip_y - 4, g.bearing_z + 3), SOFT),
        ))
        for edge in (-1, 1):
            parts.append(cuboid('Soft side guide', '10 mm closed-cell foam', (10, 72, 10),
                                 (x + 39.5 * edge, g.pad_tip_y - 42, g.bearing_z + 5), SOFT))
    return parts


def inputs(reg, shell_rows, drop):
    frontmost_torso = min(float(mesh.bounds[0, 1]) for _, mesh in shell_rows)
    feet = reg.fit.raw[reg.fit.raw[:, 2] < 180]
    foot_front = min(feet[:, 1])
    pad_tip = frontmost_torso - 45
    deck_rear = min(pad_tip - 20, foot_front - MIN_FOOT_ROOM)
    if deck_rear < pad_tip - 95:
        raise ValueError('The fitted foot corridor exceeds the current base placement. Extend the front head support and verify again.')
    bearing = round((reg.fit.reactor - 88 - drop) / 5) * 5
    if bearing <= 700:
        raise ValueError('The candidate fixture needs a lower bearing structure for this fitting.')
    return Geometry(bearing, pad_tip, deck_rear)


def tint(mesh, color):
    copy = mesh.copy()
    copy.visual.face_colors = color
    return copy


def render_scene(parts, output, view, *, shells=(), wearer=None):
    scene = trimesh.Scene()
    pieces_and_shells = [*((piece.name, piece.mesh, piece.color) for piece in parts), *shells]
    for index, (label, mesh, color) in enumerate(pieces_and_shells, start=1):
        mesh = tint(mesh, color)
        mesh.apply_transform(view)
        scene.add_geometry(mesh, node_name=f'{index} {label}')
    if wearer is not None:
        proxy = wearer.simplify_quadric_decimation(face_count=18000)
        proxy = tint(proxy, BODY_PRESENT_COLOR).apply_transform(view)
        scene.add_geometry(proxy, node_name='Optional private approach proxy')
    output.write_bytes(scene.export(file_type='glb'))


def stock_csv(parts, filename, params=None):
    grouped = itertools.groupby(sorted(parts, key=lambda p: (p.name, p.size)), key=lambda p: (p.name, p.grade, p.size, p.blank))
    with filename.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('Stock', 'Qty', 'Material', 'Finished bounding mm (X x Y x Z)', 'Notes'))
        for (name, grade, size, blank), group in grouped:
            writer.writerow((name, sum(1 for _ in group), grade, ' x '.join(f'{dim:g}' for dim in size),
                             'Cut blank, then trim on frame' if blank else 'Ease and pad edges where exposed'))
        writer.writerow(('Anchors', 'Site-specific', 'Verified floor or bench substrate', '', 'Mechanically anchor before a wearer trial'))
        writer.writerow(('Fasteners', 'Site-specific', 'M8/M10 through-bolts, wood washers, locknuts, steel angles', '', 'Positive bolt/cleat bearing. Select lengths to suit actual joined thickness'))
        writer.writerow(('Landing shoes', 2, '50 mm woven polyester/webbing over padded radiused insert', '', 'Closed sewn pockets on front carrier risers'))
        if params is not None:
            writer.writerow(('Bearing surface at rest', '', 'Fitted setup only', f'{params.bearing_z:g} above floor', 'Check wear datum and physical string route before final install'))
            writer.writerow(('Base to upright axis', '', 'Fitted setup only', f'{params.deck_rear_y - params.post_y:g} forward from base rear edge', 'Mark both posts at X ±335 mm'))
            writer.writerow(('Base to bearing tip', '', 'Fitted setup only', f'{params.pad_tip_y - params.deck_rear_y:g} rearward from base rear edge', 'Keep both tips level. The pad centers are X ±155 mm before adjustment.'))


def union(items, solid):
    return manifold.Manifold.batch_boolean([solid(item) for item in items], manifold.OpType.Add)


def check(reg, g, parts, shell_rows, *, solid, entry, marks):
    stand = union((part.mesh for part in parts), solid)
    if stand.is_empty():
        raise RuntimeError('No dock geometry was available for the clearance check')
    body_result = {}
    shell_result = {}
    tolerance = 0.01
    query_cap = 60.0

    def gap(a, b):
        distance = a.min_gap(b, query_cap)
        if distance < tolerance:
            overlap = abs((a ^ b).volume())
            return {'gapMm': round(float(distance), 3), 'intersectionMm3': round(overlap, 6)}
        return {'gapMm': round(float(distance), 3), 'intersectionMm3': 0.0}

    def phase(values):
        return {'samples': len(values), 'minGapMmCapped': min(row['gapMm'] for row in values),
                'maxIntersectionMm3': max(row['intersectionMm3'] for row in values)}

    pod = solid(entry.shirt_envelope(reg))
    # Rigid travel of the shirt light through approach, shoulder settling,
    # lift and retreat. No lamp is fixed to the docked outer shell.
    shirt_path = [(y, 0) for y in range(entry.START, entry.SETBACK - 1, -10)]
    shirt_path += [(entry.SETBACK*f, entry.DROP*(f - 1)) for f in np.linspace(1, 0, 25)]
    shirt_path += [(0, -entry.DROP+r) for r in range(0, LIFT + 1, 5)]
    shirt_path += [(b, -entry.DROP + LIFT) for b in range(0, entry.SETBACK + 1, 10)]
    body_result['lamp'] = phase([gap(stand, pod.translate((0, y, z))) for y,z in shirt_path])
    arm_up = solid(entry.entry_arm(reg.fit))
    body_result['approach'] = phase([gap(stand, arm_up.translate((0, y, 0)))
                                     for y in range(entry.START, entry.SETBACK - 1, -10)])
    body_result['settle'] = phase([gap(stand, arm_up.translate((0, entry.SETBACK * fraction, entry.DROP * (fraction - 1))))
                                  for fraction in np.linspace(1, 0, 25)])
    body_result['lowerArms'] = phase([gap(stand, solid(entry.entry_arm(reg.fit, fraction)).translate((0, 0, -entry.DROP)))
                                      for fraction in np.linspace(0, 1, 37)])
    neutral = solid(reg.fit.body())
    body_result['lift'] = phase([gap(stand, neutral.translate((0, 0, -entry.DROP + rise)))
                                 for rise in range(0, LIFT + 1, 5)])
    body_result['clearRear'] = phase([gap(stand, neutral.translate((0, back, -entry.DROP + LIFT)))
                                      for back in range(0, entry.SETBACK + 1, 10)])

    for mark in marks:
        common = union((mesh for part, mesh in shell_rows if part.mark in ('Common', mark)), solid)
        open_at_dock = common.translate((0, 0, -entry.DROP))
        lift = [gap(stand, open_at_dock.translate((0, 0, rise))) for rise in range(0, LIFT + 1, 5)]
        clear = [gap(stand, open_at_dock.translate((0, back, LIFT))) for back in range(10, entry.SETBACK + 1, 10)]
        shell_result[mark] = phase(lift + clear)

    foot_room = float(reg.fit.raw[reg.fit.raw[:, 2] < 180, 1].min() - g.deck_rear_y)
    all_rows = [*body_result.values(), *shell_result.values()]
    passed = all(row['maxIntersectionMm3'] < 0.01 and row['minGapMmCapped'] >= 15 for row in all_rows)
    return {'passed': passed and foot_room >= MIN_FOOT_ROOM - tolerance, 'minFootRoomMm': round(foot_room, 3),
            'body': body_result, 'openShells': shell_result, 'dropMm': entry.DROP, 'liftMm': LIFT,
            'openingDegrees': reg.fit.a['rear_open_degrees'], 'queryCapMm': query_cap,
            'limits': 'Modelled rigid furniture, fitted bare torso, staged scan proxy. Textile bearing and physical load remain to verify.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fitted', action='store_true', help='Use the local fitted assembly and export private copies')
    parser.add_argument('--preview-scan', action='store_true', help='Include the wearer proxy in private preview geometry')
    options = parser.parse_args()
    if options.preview_scan and not options.fitted:
        parser.error('--preview-scan requires --fitted')
    BUILD.mkdir(parents=True, exist_ok=True)
    view = trimesh.transformations.rotation_matrix(-math.pi / 2, (1, 0, 0))
    view[:3, :3] *= 0.001
    if not options.fitted:
        parts = pieces(Geometry(1050, -245, -295))
        render_scene(parts, BUILD / 'dock-template.glb', view)
        stock_csv(parts, BUILD / 'dock-template-cuts.csv')
        print('Wrote generic stand preview and illustrative cut list to build/dock.')
        return

    sys.path.insert(0, str(ROOT / 'cad' / 'suit'))
    from assembly import assembly
    from check_assembly import solid
    import entry
    from geometry import MARKS

    WORKSHOP.mkdir(parents=True, exist_ok=True)
    reg = assembly()
    shells = entry.dock_installation(reg)
    config = inputs(reg, shells, entry.DROP)
    stock = pieces(config)
    report = check(reg, config, stock, shells, solid=solid, entry=entry, marks=MARKS)
    (WORKSHOP / 'Dock.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    stock_csv(stock, WORKSHOP / 'Dock.csv', config)
    render_scene(stock, WORKSHOP / 'Dock.glb', view)
    body = entry.entry_arm(reg.fit).apply_translation((0, entry.SETBACK, 0)) if options.preview_scan else None
    for mark in MARKS:
        visual = [(f'{piece.id} {piece.name}', mesh.copy().apply_translation((0, 0, -entry.DROP)),
                   (155, 39, 54, 255) if piece.mark != 'Common' else (155, 157, 166, 255))
                  for piece, mesh in shells if piece.mark in (mark, 'Common')]
        render_scene(stock, WORKSHOP / f'Dock.Mark{mark}.glb', view, shells=visual, wearer=body)
    status = 'passed' if report['passed'] else 'needs clearance rework'
    print(f'Wrote fitted Dock assets under the local Workshop. Geometric check {status}.')
    raise SystemExit(not report['passed'])


if __name__ == '__main__':
    main()
