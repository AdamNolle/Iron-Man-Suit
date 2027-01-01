"""Model the narrowest moving part-to-part gaps using the existing assembly studies."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import tempfile

os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

import numpy as np

from assembly import assembly
from check_assembly import Check, matches, overlaps, solid
from controls import cord_mesh
from fitting import OUT
from geometry import BOTH, MARKS


CAP_MM = 8.0
CONTACT_TOL_MM = 0.002
VOLUME_TOL_MM3 = 0.01
TOP_PER_JOINT = 12
STUDY_DISPLAY = {'reach bent elbows': 'reach with bent elbows',
                 'left step arm swing': 'left step with arm swing',
                 'right step arm swing': 'right step with arm swing'}
EXPECTED = 'intended-interface'
GENERAL = 'moving-neighbor'
TEXTILE = 'flexible-envelope'
SOFT_MOUNTS = {'textile', 'cord', 'digit', 'peel', 'tear'}
COAT_PAINT_MM_PER_FACE = 0.2
PRINT_POSITION_MM_PER_FACE = 0.3
STRAP_TEST_MM = 3.0
FLEX_MOTION_MM = 1.0


def code(piece):
    return piece.id.split('-')[1]


def contact_class(left, right):
    if left.side == right.side and left.side:
        ids = frozenset((code(left), code(right)))
        if ids in (frozenset(('H31', 'H32')), frozenset(('H32', 'H33'))):
            return EXPECTED, 'Visor pivot bearing / installed axle'
        if ids in (frozenset(('G21', 'G31')), frozenset(('G22', 'G32'))):
            return EXPECTED, 'Rear moving hinge leaf and matching hinge pin'
        if ids in (frozenset(('G11', 'G21')), frozenset(('G12', 'G22'))):
            return EXPECTED, 'Fixed and moving halves of the same rear hinge'
        if ids in (frozenset(('G71', 'G07')), frozenset(('G72', 'G08'))):
            return EXPECTED, 'Draw cord and its own roller'
        if ids in (frozenset(('G71', 'G05')), frozenset(('G72', 'G06'))):
            return EXPECTED, 'Draw cord and its own guide'
        if 'G04' in ids and ids.intersection(('G71', 'G72')):
            return EXPECTED, 'Own cord attachment at the moving pull horn'
    if {left.mount, right.mount}.intersection(SOFT_MOUNTS):
        return TEXTILE, 'Flex, seam, trim or cord proxy. Confirm its installed route and compression.'
    if 'bolts' in (left.mount, right.mount):
        return GENERAL, 'Stock hardware envelope adjacent to a separate moving link'
    return GENERAL, 'Separate links. Verify finish, alignment and pressure-free travel.'


def classification(kind, gap, volume):
    if kind == EXPECTED:
        return 'intended-overlap-check' if volume > VOLUME_TOL_MM3 else 'intended-contact-check'
    if volume > VOLUME_TOL_MM3:
        return 'review-overlap' if kind == GENERAL else 'review-flex-overlap'
    if gap <= CONTACT_TOL_MM:
        return 'near-touch'
    if gap < 1.0:
        return 'finish-and-fit'
    if gap < 3.0:
        return 'finish-and-flex'
    if gap < 5.0:
        return 'soft-stack-check'
    return 'neighbor'


def vector_num(value):
    return int(value) if float(value).is_integer() else float(value)


@dataclass
class Pair:
    left: object
    right: object
    kind: str
    use: str
    min_gap: float = CAP_MM
    at_min: float | None = None
    closest: dict[float, float] = field(default_factory=dict)
    max_overlap: float = 0.0
    at_overlap: float | None = None
    narrow_stations: int = 0

    def record(self, station, gap, volume):
        if gap < 1.0:
            self.narrow_stations += 1
        if gap < self.min_gap or gap == self.min_gap and (self.at_min is None or station < self.at_min):
            self.min_gap, self.at_min = gap, station
        if volume > self.max_overlap:
            self.max_overlap, self.at_overlap = volume, station
        self.closest[station] = gap

    def row(self, study, unit, poses):
        l_feature = self.left.mount
        r_feature = self.right.mount
        classes = set((l_feature, r_feature))
        finish_layers = sum(piece.printable for piece in (self.left, self.right)
                            if piece.mount not in SOFT_MOUNTS)
        fab_margin = finish_layers * (COAT_PAINT_MM_PER_FACE + PRINT_POSITION_MM_PER_FACE)
        textile_budget = STRAP_TEST_MM if classes.intersection({'carrier', 'textile', 'cord', 'wing', 'cuff', 'float',
                                                                  'hand', 'peel', 'belt', 'rail', 'controls'}) else 0
        planning_margin = round(fab_margin + FLEX_MOTION_MM + textile_budget, 2)
        return {'study': study, 'unit': unit, 'idA': self.left.id, 'idB': self.right.id,
                'nameA': self.left.name, 'nameB': self.right.name, 'mountA': l_feature, 'mountB': r_feature,
                'regionA': self.left.region, 'regionB': self.right.region, 'sideA': self.left.side, 'sideB': self.right.side,
                'marks': [mark for mark in MARKS if self.left.mark in (mark, BOTH) and self.right.mark in (mark, BOTH)],
                'interface': self.kind, 'risk': classification(self.kind, self.min_gap, self.max_overlap),
                'minGapMm': round(self.min_gap, 4), 'atMin': vector_num(self.at_min),
                'maxOverlapMm3': round(self.max_overlap, 6),
                'atMaxOverlap': vector_num(self.at_overlap) if self.at_overlap is not None else None,
                'restGapMm': round(self.closest[0], 4) if 0 in self.closest else None,
                'stationsUnder1Mm': self.narrow_stations, 'totalStations': poses,
                'finishAndFitMarginMm': round(fab_margin, 2), 'softRoutingMarginMm': textile_budget,
                'combinedWorkshopMarginMm': planning_margin,
                'remainingAfterAllowanceMm': round(self.min_gap - planning_margin, 4) if self.kind != EXPECTED else None,
                'note': self.use}


def box_gap(a, b):
    separation = np.maximum(np.maximum(a[0] - b[1], b[0] - a[1]), 0)
    return float(np.dot(separation, separation))


def danger(row):
    return (row['maxOverlapMm3'] <= VOLUME_TOL_MM3, -row['maxOverlapMm3'],
            row['minGapMm'], row['idA'], row['idB'])


class ClearanceRecorder:
    """Delegate pose selection and matrix definitions to Check, record gaps here."""

    def __init__(self, reg):
        self.reg = reg
        self.pieces = list(reg.parts.values())
        self.solids = tuple(solid(part.mesh) for part in self.pieces)
        self.bounds = np.asarray([shape.bounding_box() for shape in self.solids]).reshape((-1, 2, 3))
        self.rows = []
        self.studies = {}

    def travel(self, label, group, pose, steps, *, mobility=False, body=False, skip=None, link=None):
        label = STUDY_DISPLAY.get(label, label)
        moving, fixed = [], []
        for i, part in enumerate(self.pieces):
            if skip is not None and skip(part):
                continue
            (moving if group(part) else fixed).append(i)
        if not moving:
            raise ValueError(f'No moving parts for {label}')
        stations = list(steps)
        masked = np.asarray(fixed)
        fixed_boxes = self.bounds[masked]
        pairs = {}
        checked = 0

        def inspect(i, j, a, b, station):
            nonlocal checked
            p, q = self.pieces[i], self.pieces[j]
            if not matches(p, q):
                return
            checked += 1
            gap = float(a.min_gap(b, CAP_MM))
            if gap >= CAP_MM:
                return
            volume = overlaps(a, b) if gap <= CONTACT_TOL_MM else 0.0
            key = tuple(sorted((i, j)))
            if key not in pairs:
                kind, use = contact_class(p, q)
                pairs[key] = Pair(p, q, kind, use)
            pairs[key].record(station, gap, volume)

        for d in stations:
            moved = []
            for i in moving:
                p = self.pieces[i]
                if label == 'rear' and p.movement == 'cord':
                    shape = solid(cord_mesh(self.reg.fit, p, d))
                    part_link = p.id
                else:
                    shape = self.solids[i].transform(pose(p, d)[:3])
                    part_link = link(p) if link is not None else (p.side if label == 'rear' else None)
                bounds = np.asarray(shape.bounding_box()).reshape((2, 3))
                distances = np.maximum(np.maximum(bounds[0] - fixed_boxes[:, 1], fixed_boxes[:, 0] - bounds[1]), 0)
                nearby = masked[np.einsum('ij,ij->i', distances, distances) < CAP_MM ** 2]
                for j in nearby:
                    inspect(i, int(j), shape, self.solids[j], d)
                for j, other, other_link, other_bounds in moved:
                    if part_link != other_link and box_gap(bounds, other_bounds) < CAP_MM ** 2:
                        inspect(i, j, shape, other, d)
                moved.append((i, shape, part_link, bounds))

        unit = 'mm' if label == 'apron' else 'degrees'
        subset = [pair.row(label, unit, len(stations)) for pair in pairs.values()]
        subset.sort(key=danger)
        self.rows.extend(subset)
        rigid = [row for row in subset if row['interface'] == GENERAL]
        flexible = [row for row in subset if row['interface'] == TEXTILE]
        intended = [row for row in subset if row['interface'] == EXPECTED]
        self.studies[label] = {'unit': unit, 'stations': list(map(vector_num, stations)), 'movingParts': len(moving),
                               'fixedParts': len(fixed), 'queries': checked,
                               'candidatePairs': len(subset), 'riskCounts': dict(Counter(row['risk'] for row in subset)),
                               'rigidPriorities': rigid[:TOP_PER_JOINT], 'softPriorities': flexible[:TOP_PER_JOINT],
                               'intendedInterfaces': intended[:TOP_PER_JOINT]}
        print(f'{label}: {len(stations)} stations, {len(subset)} pairs, '
              f'{sum(row["maxOverlapMm3"] > VOLUME_TOL_MM3 for row in rigid)} rigid overlaps', flush=True)
        for row in rigid[:4]:
            print(f'  {row["idA"]} / {row["idB"]}  {row["risk"]}  {row["minGapMm"]:.3f} mm', flush=True)


def atomic(path, write):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile('w', dir=path.parent, encoding='utf-8', newline='', delete=False) as handle:
            temporary = Path(handle.name)
            write(handle)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--step', type=int, choices=range(1, 11), default=1,
                        help='Rear and visor angular increment. Apron and body studies keep their existing stations.')
    parser.add_argument('--skip-mobility', action='store_true', help='Generate a mechanism-only triage report')
    arguments = parser.parse_args()
    path = OUT / 'manifest.json'
    snapshot = path.read_bytes()
    revision = json.loads(snapshot)['revision']
    recorder = ClearanceRecorder(assembly())
    Check.check_poses(recorder, arguments.step)
    if not arguments.skip_mobility:
        Check.motion_studies(recorder)
    if path.read_bytes() != snapshot:
        raise SystemExit('Assembly changed while measuring gaps. Rerun after the export finishes.')
    metadata = {'schema': 1, 'manifestRevision': revision, 'units': 'mm', 'pairSearchRadiusMm': CAP_MM,
                'contactNumericalToleranceMm': CONTACT_TOL_MM, 'overlapNumericalToleranceMm3': VOLUME_TOL_MM3,
                'allowancesAreWorkshopTrials': {'paintPerRigidFaceMm': COAT_PAINT_MM_PER_FACE,
                    'partAlignmentPerRigidFaceMm': PRINT_POSITION_MM_PER_FACE, 'sharedMovingFlexMm': FLEX_MOTION_MM,
                    'possibleSoftStrapStackMm': STRAP_TEST_MM},
                'studies': recorder.studies, 'rows': recorder.rows}
    atomic(OUT / 'Clearances.json', lambda f: json.dump(metadata, f, indent=2, ensure_ascii=False))

    def write_csv(stream):
        stream.write('\ufeff')
        writer = csv.DictWriter(stream, fieldnames=list(recorder.rows[0]))
        writer.writeheader()
        writer.writerows(dict(row, marks='/'.join(row['marks'])) for row in recorder.rows)

    atomic(OUT / 'Clearances.csv', write_csv)
    print(f'Wrote fitted clearances for {len(recorder.rows)} pairs across {len(recorder.studies)} studies.', flush=True)


if __name__ == '__main__':
    main()
