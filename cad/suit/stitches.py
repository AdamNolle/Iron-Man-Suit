"""Check and plot the fitted C1 lacing holes and registered trim pairs."""

from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import math

import numpy as np
from shapely import Polygon
import trimesh
from reportlab.lib.units import mm

from assembly import assembly, shape_id
from check_assembly import overlaps, solid
from fitting import OUT, ROOT, save_json
from geometry import BOTH, MARKS
from mounts import interface
from paper import BOLD, BOOK, COOL, GOLD, INK, MIST, RED, RULE, SOFT, W, WHITE, Book
from patterns import _boundary_loops


LACE_DIAMETER = 2.1
STITCH_DIAMETER = 1.1
MOUTH_EXTENSION = 1.5
LOOKUP_MM = 2.5
OVERLAP_MM3 = .0001
HARD_STOCK = {'cell', 'diffuser', 'lighting', 'shoe', 'window'}


def unit(direction):
    size = np.linalg.norm(direction)
    if size < 1e-8:
        raise ValueError('Degenerate eyelet direction')
    return direction / size


def segment_probe(a, b, diameter):
    """A round swept envelope including the ends of the modeled line."""
    axis = b - a
    mesh = trimesh.creation.capsule(height=float(np.linalg.norm(axis)), radius=diameter / 2, count=[8, 20])
    mesh.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], unit(axis)))
    mesh.apply_translation((a + b) / 2)
    return solid(mesh)


@dataclass
class Eye:
    innermost: np.ndarray
    outermost: np.ndarray
    inner_rim: np.ndarray
    outer_rim: np.ndarray
    center_uv: np.ndarray

    def axis(self):
        return unit(self.outermost - self.innermost)

    def within(self):
        return self.outermost + self.axis() * MOUTH_EXTENSION, self.innermost - self.axis() * MOUTH_EXTENSION

    def record(self):
        def minimum(rim, point):
            after = np.roll(rim, -1, axis=0)
            along = after - rim
            fraction = ((point - rim) * along).sum(axis=1) / (along * along).sum(axis=1)
            projected = rim + fraction.clip(0, 1)[:, None] * along
            return round(float(np.linalg.norm(point - projected, axis=1).min()), 4)

        return dict(insideMm=self.innermost.round(4).tolist(), outsideMm=self.outermost.round(4).tolist(),
                    uv=self.center_uv.round(6).tolist(),
                    insideRimRadiusMm=minimum(self.inner_rim, self.innermost),
                    outsideRimRadiusMm=minimum(self.outer_rim, self.outermost))


class Geometry:
    """Recover hole loops from the triangulated second pass, not from ideal circles."""

    def __init__(self, reg):
        self.reg = reg
        self.parts = list(reg.parts.values())
        self.bounds = np.array([part.mesh.bounds for part in self.parts])

    @lru_cache(maxsize=None)
    def loops(self, key):
        if key=="C-C01":
            from socket_lace import socket_loops
            return socket_loops(self.reg.parts[key])
        mesh = self.reg.parts[key].mesh
        data = mesh.metadata
        count = int(data['inner_count'])
        inside = np.asarray(mesh.vertices[:count])
        outside = np.asarray(mesh.vertices[count:2 * count])
        uv = np.asarray(data['uv'])
        loops = _boundary_loops(np.asarray(data['uv_faces']))
        rows = [(Polygon(uv[loop]), loop) for loop in loops]
        rows.sort(key=lambda row: row[0].area)
        return inside, outside, uv, rows

    def eyes(self, key, site):
        inside, outside, uv, loops = self.loops(key)
        eyes = []
        for cut in site['cuts']:
            poly = Polygon(cut)
            at = poly.centroid
            found = [(shape, ids) for shape, ids in loops if shape.contains(at)]
            if not found or found[0][0].symmetric_difference(poly).area > .02:
                raise ValueError(f'{key} lacks matching as-built cut near {list(at.coords)[0]}')
            shape, ids = found[0]
            # Weight each edge midpoint by its UV length to avoid bias when
            # constrained triangulation inserts extra points on one edge.
            common = uv[ids]
            weight = np.linalg.norm(np.roll(common, -1, axis=0) - common, axis=1)
            rings = [points[ids] for points in (inside, outside)]
            centers = [np.average((r + np.roll(r, -1, axis=0)) / 2, axis=0, weights=weight)
                       for r in rings]
            eyes.append(Eye(*centers, *rings, np.asarray(shape.centroid.coords[0])))
        if len(eyes) != 2:
            raise ValueError(f'{key} does not have a two-hole pair')
        return eyes

    @lru_cache(maxsize=None)
    def body(self, key):
        return solid(self.reg.parts[key].mesh)

    def neighbors(self, vertices, margin, marks):
        around = np.asarray(vertices)
        low, high = around.min(axis=0) - margin, around.max(axis=0) + margin
        indices = np.flatnonzero(np.all(self.bounds[:, 0] <= high, axis=1) &
                                 np.all(self.bounds[:, 1] >= low, axis=1))
        return [self.parts[i] for i in indices if self.parts[i].mark in (BOTH, *marks) and
                (self.parts[i].printable or self.parts[i].mount in HARD_STOCK)]

    def route(self, points, diameter, marks, *, skip=()):
        closest = {}
        hits = {}
        for i, (a, b) in enumerate(zip(points, points[1:]), 1):
            if np.linalg.norm(b - a) < 1e-7:
                continue
            nearby = self.neighbors([a, b], LOOKUP_MM + diameter / 2, marks)
            probe = segment_probe(a, b, diameter)
            for part in nearby:
                if part.id in skip:
                    continue
                body = self.body(part.id)
                gap = float(probe.min_gap(body, LOOKUP_MM))
                if gap < LOOKUP_MM:
                    closest[part.id] = min(closest.get(part.id, LOOKUP_MM), gap)
                if gap > .0001:
                    continue
                overlap = overlaps(probe, body)
                if overlap > OVERLAP_MM3 and overlap > hits.get(part.id, {}).get('overlapMm3', 0):
                    hits[part.id] = dict(segment=i, overlapMm3=overlap)
        return dict(clearanceMm=round(min(closest.values(), default=LOOKUP_MM), 4),
                    blockers=[dict(part=key, segment=hit['segment'], overlapMm3=round(hit['overlapMm3'], 6))
                              for key, hit in sorted(hits.items(), key=lambda item: -item[1]['overlapMm3'])],
                    nearest=[{'part': key, 'gapMm': round(gap, 4)}
                             for key, gap in sorted(closest.items(), key=lambda it: it[1])[:4]])


def matching_landing(features, key, p):
    match = [s for s in features['landings'] if s['other'] == key and
             s['fromCenters'] == p['fromCenters'] and s['toCenters'] == p['toCenters']]
    if len(match) != 1:
        raise ValueError(f"{key} has {len(match)} reverse eyelet pairs on {p['other']}")
    return match[0]


def applicable(a, b=None):
    return tuple(mark for mark in MARKS if a.mark in (BOTH, mark) and (b is None or b.mark in (BOTH, mark)))


def path_result(geo, a, b, mark):
    top, _ = a.within()
    _, bottom = b.within()
    direct = geo.route((top, bottom), STITCH_DIAMETER, (mark,))
    # A flexible end may be guided through the separate holes, especially
    # on curved trim. Enclose every intervening segment with the same probe.
    guided = bool(direct['blockers'])
    path = (top, a.outermost, a.innermost, b.outermost, b.innermost, bottom) if guided else (top, bottom)
    final = geo.route(path, STITCH_DIAMETER, (mark,)) if guided else direct
    return dict(straight=direct, guided=final, needsGuide=guided and not final['blockers'],
                clear=not final['blockers'], probeWaypointsMm=np.round(path, 4).tolist())


def seat_alignment(a, b):
    normal = unit(a.axis() + b.axis())
    delta = a.innermost - b.outermost
    depth = float(delta @ normal)
    cross = float(np.linalg.norm(delta - depth * normal))
    return {'normalGapMm': round(depth, 3), 'lateralOffsetMm': round(cross, 3)}


def survey(reg):
    geo = Geometry(reg)
    trims = {}
    base = {}
    tabs = {}
    for key, data in sorted(reg.details.items()):
        part = reg.parts[key]
        eyes_rec = []
        for i, entry in enumerate(data['ports'], 1):
            eyes = geo.eyes(key, entry)
            marks = {m: [geo.route(eye.within(), LACE_DIAMETER, (m,)) for eye in eyes]
                     for m in applicable(part)}
            eyes_rec.append(dict(pair=i, ports=[eye.record() for eye in eyes], byMark=marks,
                                 clear=not any(leg['blockers'] for legs in marks.values() for leg in legs)))
        if eyes_rec:
            base[key] = eyes_rec
        rows = []
        for i, entry in enumerate(data['stitches'], 1):
            neighbor = entry['other']
            mate = reg.parts[neighbor]
            if mate.movement != part.movement or mate.side not in ('', part.side):
                raise ValueError(f'Stitch crosses a motion or side boundary: {key} and {neighbor}')
            # The common OpenSCAD socket uses identical paired coordinates for
            # both ornaments. Geometry.eyes verifies its STL independently.
            reverse = entry if neighbor=="C-C01" else matching_landing(reg.details[neighbor], key, entry)
            a = geo.eyes(key, entry)
            b = geo.eyes(neighbor, reverse)
            marks = {m: [path_result(geo, x, y, m) for x, y in zip(a, b)] for m in applicable(part, mate)}
            rows.append(dict(pair=i, mate=neighbor, trimPorts=[x.record() for x in a],
                             matePorts=[x.record() for x in b], byMark=marks,
                             alignment=[seat_alignment(x, y) for x, y in zip(a, b)],
                             clear=all(leg['clear'] for legs in marks.values() for leg in legs)))
        if rows:
            trims[key] = rows
        if part.mount in ('overlay', 'digit') and not rows and not eyes_rec:
            tabs[key] = dict(region=part.region, mount=part.mount,
                             candidateMates=[p.id for p in interface(reg, part)] if part.mount == 'overlay' else [])
        if (len(base) + len(trims)) % 40 == 0 and (eyes_rec or rows):
            print(f'{len(base)} base panels, {len(trims)} registered trims checked', flush=True)
    return geo, dict(schemaVersion=1, shapeId=shape_id(reg), revision='C1', units='mm', stitchProbeDiameterMm=STITCH_DIAMETER,
                     baseProbeDiameterMm=LACE_DIAMETER, scanRadiusMm=LOOKUP_MM,
                     base=base, trims=trims, tabsOnly=tabs)


def indexes(reg, report):
    receiving = defaultdict(list)
    for key, rows in report['trims'].items():
        for item in rows:
            receiving[item['mate']].append(dict(trim=key, pair=item['pair'], ports=item['matePorts'], clear=item['clear']))
    names = set(report['base']) | set(report['trims']) | set(receiving)
    groups = defaultdict(list)
    region_order = ('Chest', 'Reactor', 'Entry', 'Back', 'Abdomen', 'Pelvis', 'Thighs', 'Knees', 'Shins',
                    'Boots', 'Shoulders', 'Upper arms', 'Elbows', 'Forearms', 'Hands', 'Helmet')
    for key in sorted(names, key=lambda k: (region_order.index(reg.parts[k].region)
                                            if reg.parts[k].region in region_order else len(region_order), k)):
        groups[reg.parts[key].region].append(key)
    return receiving, groups


def all_holds(report):
    for label, rows in (('Base', report['base']), ('Trim', report['trims'])):
        for part, pairs in rows.items():
            for pair in pairs:
                for mark, legs in pair['byMark'].items():
                    for eye, leg in enumerate(legs, 1):
                        blockers = leg.get('guided', leg)['blockers']
                        if blockers:
                            yield label, part, pair['pair'], eye, mark, pair.get('mate'), blockers


def window(book, report, groups, pages):
    bases = sum(len(r) for r in report['base'].values())
    trims = sum(len(r) for r in report['trims'].values())
    book.start('01 / Read first', 'C1 panel lacing',
               f'{bases} two-hole base ties and {trims} registered trim pairs. Use the drawings to match existing '
               'cutouts on loose prints before attaching them to the soft carrier.')
    book.txt(13, 53, 'REGION', 8.9, BOLD, SOFT)
    book.txt(98, 53, 'PANELS SHOWN', 8.9, BOLD, SOFT, 'right')
    book.txt(155, 53, 'DRAWING PAGES', 8.9, BOLD, SOFT, 'right')
    for j, (region, keys) in enumerate(groups.items()):
        y = 61 + j * 6.0
        if j % 2 == 0:
            book.rect(13, y - 4, W - 26, 6, MIST)
        start, stop = pages[keys[0]], pages[keys[-1]]
        book.txt(16, y, region, 9.2, BOOK)
        book.txt(98, y, len(keys), 9.1, BOOK, INK, 'right')
        book.txt(155, y, f'{start} to {stop}' if start != stop else start, 9.0, BOLD, COOL, 'right')
        book.c.linkRect('', f'p{start:03d}', (13 * mm, (book.height - y - 2) * mm,
                        (W - 13) * mm, (book.height - y + 4) * mm), relative=0, thickness=0)
    y = 65 + len(groups)*6.0
    y = book.para(13, y + 2, 'Base ties: thread one end through each existing 3.6 mm nominal cutout. '
                  'Use two soft round ends about 2 mm in diameter, from precut 150 to 200 mm ties. '
                  'Use a separate soft support for each shell. Finish and check the knot with the bare panel off the wearer.',
                  W - 26, 9.7, 4.5)
    y = book.para(13, y + 3, 'Registered trim: align the matching ID and both eyes on the receiving plate. '
                  'Use a soft strand about 1 mm in diameter and about 150 mm long. The trim opens nominally at 2.7 mm '
                  'and the receiver at 3.1 mm. Close with a removable tie by hand. Keep excess flat against the same panel.',
                  W - 26, 9.7, 4.5)
    y = book.para(13, y + 3, 'Blue B is a base tie. Gold S is a trim pair. Red R is a receiving pair. '
                  'GUIDE means thread into the two layers in sequence. The view is the print chart and may be rotated. '
                  'Match the outline and existing holes. Routing exceptions and tabs-only pieces follow the drawings.', W - 26, 9.7, 4.5)
    book.note(y + 4, 'Check a piece in hand', 'Keep holes and moving seats clear of paint. Guide the soft end '
              'through one hole at a time. Work on loose prints with the actual trim facing its mate. Stop and '
              'record a snag, crossed seam or strand that does not slide with light finger pressure.', 28)


def face_diagram(book, geo, key, routes, top):
    _, _, uv, loops = geo.loops(key)
    frame = uv[loops[-1][1]]
    axes = np.linalg.svd(frame - frame.mean(axis=0), full_matrices=False)[2].T
    if np.linalg.det(axes) < 0:
        axes[:, 1] *= -1
    spun = frame @ axes
    bounds = np.vstack((spun.min(axis=0), spun.max(axis=0)))
    scale = min(65 / max(np.ptp(spun[:, 0]), 1), 27 / max(np.ptp(spun[:, 1]), 1))

    def onto(xy):
        return (np.asarray(xy) @ axes - bounds.mean(axis=0)) * [scale, -scale] + [51, top + 21]

    book.rect(13, top + 5, 76, 32, MIST)
    for _, ids in loops:
        book.poly(onto(uv[ids]), SOFT, .27, close=True)
    pairs = [onto([port['uv'] for port in entry]) for _, _, entry in routes]
    dots = np.vstack(pairs)
    anchors = []
    angles = np.arange(12) * math.pi / 6
    rays = np.column_stack((np.cos(angles), np.sin(angles)))
    for (label, color, _), points in zip(routes, pairs):
        book.line(*points[0], *points[1], .35, color)
        for x, y in points:
            book.circle(x, y, .62, color, WHITE, .25)
        here = points.mean(axis=0)
        options = np.vstack([here + radius * rays for radius in (3.2, 5.4, 8, 11)])
        usable = options[(options[:, 0] > 16.5) & (options[:, 0] < 85.5) &
                         (options[:, 1] > top + 6.8) & (options[:, 1] < top + 35.5)]
        d_dots = np.linalg.norm(usable[:, None] - dots, axis=2).min(axis=1)
        if anchors:
            d_text = np.linalg.norm(usable[:, None] - np.asarray(anchors), axis=2).min(axis=1)
        else:
            d_text = np.full(len(usable), 10.0)
        penalty = np.linalg.norm(usable - here, axis=1) * .14
        score = np.minimum(d_dots, 2.6) + np.minimum(d_text, 5.0) - penalty
        target = usable[np.argmax(score)]
        anchors.append(target)
        if np.linalg.norm(target - here) > 4:
            tail = target - unit(target - here) * 2.1
            book.line(*here, *tail, .19, color)
        book.txt(target[0], target[1] + .9, label, 7.3, BOLD, color, 'center')


def drawing(book, geo, report, receiving, key, top):
    p = geo.reg.parts[key]
    book.txt(13, top + 1, key, 10.1, BOLD, RED, maxw=28)
    book.txt(44, top + 1, p.name, 9.7, BOLD, INK, maxw=103)
    book.txt(W - 13, top + 1, p.mark, 8.8, BOLD, SOFT, 'right', maxw=43)
    routes = []
    lines = []
    base = report['base'].get(key, [])
    if base:
        for row in base:
            routes.append((f"B{row['pair']}", COOL, row['ports']))
        limit = ' / HOLD' if any(not row['clear'] for row in base) else ''
        lines.append((COOL, f"Base B1 to B{base[-1]['pair']}{limit}" if len(base) > 1 else f'Base B1{limit}'))
    for row in report['trims'].get(key, []):
        label = f"S{row['pair']}"
        routes.append((label, GOLD, row['trimPorts']))
        marker = ''
        if not row['clear']:
            marker = ' / HOLD'
        elif any(leg['needsGuide'] for legs in row['byMark'].values() for leg in legs):
            marker = ' / GUIDE'
        lines.append((GOLD if row['clear'] else RED,
                      f"{label} to {row['mate']}{marker}"))
    for j, row in enumerate(receiving[key], 1):
        label = f'R{j}'
        routes.append((label, RED, row['ports']))
        lines.append((RED, f"{label} from {row['trim']} S{row['pair']}" + ('' if row['clear'] else ' / HOLD')))
    face_diagram(book, geo, key, routes, top)
    count = math.ceil(len(lines) / 2)
    for i, (color, text) in enumerate(lines):
        if i >= 12:
            break
        book.txt(93 + (55 if i >= count else 0), top + 9 + i % count * 4.65, text, 8.0, BOLD, color, maxw=54)
    if len(lines) > 12:
        book.txt(93, top + 36, 'Extra receiving pairs are listed in the data file.', 7.8, BOOK, SOFT, maxw=108)
    book.line(13, top + 39, W - 13, top + 39, .21, RULE)


def exceptions(book, report):
    holds = list(all_holds(report))
    per_page = 24
    for offset in range(0, max(1, len(holds)), per_page):
        book.start('Checks / Hold list', 'Blocked lacing routes',
                   'The probe touches solid material on these routes. Identify the blocker before fitting. '
                   'The JSON lists the affected segment and overlap volume.')
        if not holds:
            book.para(13, 56, 'All modeled passages passed their probe checks in the assembled pose. '
                      'Test real printed holes, retention and textile motion before wear.', W - 26, 10, 4.7)
            break
        for i, (kind, part, pair, eye, mark, mate, blocks) in enumerate(holds[offset:offset + per_page]):
            y = 53 + i * 8.4
            if i % 2 == 0:
                book.rect(13, y - 4.3, W - 26, 7.8, MIST)
            book.txt(16, y, f'{kind} {part} / pair {pair}.{eye}', 8.8, BOLD, RED, maxw=78)
            book.txt(95, y, mark, 8.8, BOLD, SOFT)
            blocked = ', '.join(item['part'] for item in blocks)
            book.txt(109, y, f'{mate} / {blocked}' if mate else blocked, 8.7, BOOK, INK, maxw=92)

    entries = sorted(report['tabsOnly'].items(), key=lambda row: (row[1]['region'], row[0]))
    for offset in range(0, max(1, len(entries)), 25):
        book.start('Reference / Soft tabs', 'Trim without paired cord routes',
                   'Thread each finger scale through its two ribbon slots. Use a removable fabric tab '
                   'on the glove. Leave the joint free and keep ribbon off the inside of the finger.')
        for i, (key, info) in enumerate(entries[offset:offset + 25]):
            y = 54 + i * 7.8
            book.txt(13, y, key, 9, BOLD, RED, maxw=40)
            book.txt(56, y, info['region'], 8.6, BOOK, INK, maxw=34)
            mates = ', '.join(info['candidateMates']) if info['candidateMates'] else 'Support on soft layer'
            if info['mount'] == 'digit':
                mates = '4 mm ribbon through both slots on a removable fabric tab'
            book.txt(94, y, mates, 8.5, BOOK, SOFT, maxw=107)
            book.line(13, y + 2, W - 13, y + 2, .17, RULE)


def export(geo, report, destination):
    receiving, groups = indexes(geo.reg, report)
    pages = {}
    number = 2
    per_page = 5
    for region, keys in groups.items():
        for j, key in enumerate(keys):
            pages[key] = number + j // per_page
        number += math.ceil(len(keys) / per_page)
    book = Book(destination / 'Stitches.pdf', 'C1 fitted lacing and trim registration', 'Mark 43 / 46    /    C1 lacing')
    window(book, report, groups, pages)
    for region, keys in groups.items():
        for offset in range(0, len(keys), per_page):
            book.start('C1 / Registered eyes', region,
                       'Match both eyes to the labeled panel. Blue B shows a base tie, gold S a trim pair, red R a receiving pair.')
            for j, key in enumerate(keys[offset:offset + per_page]):
                drawing(book, geo, report, receiving, key, 47 + j * 41)
    exceptions(book, report)
    book.save()
    report['pdf_pages_by_id'] = pages
    report['receiving'] = dict(receiving)
    report['limits'] = [
        'The cut mouths come from boundary vertices of the triangulated fitted assembly.',
        'A 2.1 mm sphere-swept segment tests each base hole independently.',
        'A 1.1 mm sphere-swept path tests each eye through trim and receiver.',
        'Registered paths may require hand guiding through both sets of eyes. Slack, head clearance and textile retention are unmodeled.',
        'The screen checks assembled hard surfaces and nearby variants separately. It does not test a cloth bridge, knot force, chafe, layers under load or release motion.',
    ]
    save_json(destination / 'Stitches.json', report)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--output-dir', type=Path, default=OUT, help='Ignored fitted output folder')
    args = cli.parse_args()
    destination = args.output_dir.resolve()
    if not any(destination.is_relative_to((ROOT / name).resolve()) for name in ('private', 'build')):
        cli.error('Fitted lacing guides stay under private/ or build/')
    reg = assembly()
    if not reg.details:
        raise ValueError('No second-pass registration details found')
    geo, report = survey(reg)
    export(geo, report, destination)
    holds = list(all_holds(report))
    print('Blocked wearer-mark eye routes:', len(holds))
    return int(bool(holds))


if __name__ == '__main__':
    raise SystemExit(main())
