"""C1 geometric optics and hand-assembly trials for the local Workshop."""
from argparse import ArgumentParser
from dataclasses import dataclass
from pathlib import Path
import math

import numpy as np
from scipy.spatial import ConvexHull
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector

from assembly import assembly, shape_id
from check_assembly import overlaps, solid
from fitting import OUT, ROOT, SIDES, save_json, transform_matrix
from geometry import BOTH, MARKS
from hardware import SHIRT_LIGHT
from paper import BOLD, BOOK, COOL, GOLD, INK, MIST, RED, RULE, SOFT, W, Book


CAD_RECIPE = ROOT / 'cad' / 'hand' / 'Lights.scad'
THRESHOLD_MM3 = 0.015
NEAR_MM = 5.0
BEZELS = {'43': '43-R02', '46': '46-R10'}
CHEST = ('C-C01', 'C-R03', *BEZELS.values(), *SHIRT_LIGHT)
PALM = {side: tuple(f'C-D{i}-{side}' for i in (10, 11, 12, 13)) for side in ('L', 'R')}
SHELL = ('Chest', 'Reactor', 'Entry', 'Abdomen')
STEP = 0.5


def intersect_bounds(a, b, margin):
    return np.all(a[0] - margin <= b[1]) and np.all(b[0] - margin <= a[1])


def slide(axis, distance):
    return [(f'offset {mm:g} mm', transform_matrix(np.asarray(axis) * mm))
            for mm in np.linspace(distance, 0, int(distance / STEP) + 1)]


def twist_path(center, forward):
    # The three tabs enter the indexed bridge at -32 degrees, then rotate
    # in the landing grooves at seated depth. Reversing follows the same path.
    at_entry = trimesh.transformations.rotation_matrix(math.radians(-32), forward, center)
    approach = [(label + ' at -32 degrees', place @ at_entry) for label, place in slide(forward, 12)]
    lock = [(f'seated {degree:g} degrees',
             trimesh.transformations.rotation_matrix(math.radians(degree), forward, center))
            for degree in np.linspace(-31.5, 0, 64)]
    return [*approach, *lock]


@dataclass
class Trial:
    name: str
    moving: tuple
    fixed: tuple
    poses: list

    def check(self, cache, parts):
        closest = {}
        collisions = {}
        for index, (step, pose) in enumerate(self.poses):
            for key in self.moving:
                moved = cache[key].transform(pose[:3, :])
                bounds = np.asarray(moved.bounding_box()).reshape(2, 3)
                for other in self.fixed:
                    if not intersect_bounds(bounds, parts[other].mesh.bounds, NEAR_MM):
                        continue
                    gap = float(moved.min_gap(cache[other], NEAR_MM))
                    pair = key, other
                    if gap < NEAR_MM and (pair not in closest or gap < closest[pair]['gapMm']):
                        closest[pair] = dict(moving=key, stationary=other, gapMm=gap, pose=step)
                    if gap > .001:
                        continue
                    volume = float(overlaps(moved, cache[other]))
                    if volume > THRESHOLD_MM3 and (pair not in collisions or
                                                   volume > collisions[pair]['overlapMm3']):
                        collisions[pair] = dict(moving=key, stationary=other, overlapMm3=volume,
                                                pose=step, sample=index + 1)
        near = sorted(closest.values(), key=lambda pair: (pair['gapMm'], pair['stationary']))
        failed = sorted(collisions.values(), key=lambda pair: -pair['overlapMm3'])
        for pair in near:
            pair['gapMm'] = round(pair['gapMm'], 3)
        for pair in failed:
            pair['overlapMm3'] = round(pair['overlapMm3'], 5)
        return dict(trial=self.name, parts=list(self.moving), stations=len(self.poses),
                    obstacleCount=len(self.fixed), nearby=near, overlaps=failed, cleared=not failed)


def insertion_trials(reg):
    p = reg.parts
    forward = np.array([0., -1., 0.])
    center = np.array([0., reg.reactor_y, reg.fit.reactor])
    chest = tuple(q.id for q in p.values() if q.region in SHELL or q.region == 'Power')
    trials = []
    for mark, bezel in BEZELS.items():
        fixed = tuple(k for k in chest if p[k].mark in (BOTH, mark) and k != bezel)
        trials.append(Trial(f'Mark {mark} bezel', (bezel,), fixed, twist_path(center, forward)))
        trials.append(Trial(f'Mark {mark} lens before bezel', ('C-R03',),
                            tuple(k for k in fixed if k != 'C-R03'), slide(forward, 12)))
    # Insert and service the bib with it off the wearer and torso. Leave the
    # guard off to slide the plug-in emitters from the open channel ends.
    for key, other in (('C-R04', 'C-R08'), ('C-R08', 'C-R04')):
        trials.append(Trial(f'{key} emitter side entry', (key,), ('C-R05', other), slide((1, 0, 0), 36)))
    trials.append(Trial('Chest bib guard', ('C-R06',), ('C-R04', 'C-R05', 'C-R08'), slide(forward, 12)))
    for side, (sled, guard, disc, emitter) in PALM.items():
        normal = np.linalg.inv(p[sled].mesh.metadata['print_datum'])[:3, 2]
        nearby = tuple(q.id for q in p.values() if q.side[0:1].upper() == side and
                       q.region in ('Hands', 'Forearms', 'Elbows') and q.id not in (guard, disc))
        trials.append(Trial(f'{side} palm emitter into sled', (emitter,),
                            tuple(k for k in nearby if k != emitter), slide(normal, 12)))
        trials.append(Trial(f'{side} palm lens into detached guard', (disc,), (guard,), slide(-normal, 8)))
        trials.append(Trial(f'{side} palm guard and lens', (guard, disc), nearby, slide(normal, 12)))
    keys = {key for trial in trials for key in (*trial.moving, *trial.fixed)}
    cache = {key: solid(p[key].mesh) for key in keys}
    output = []
    for trial in trials:
        row = trial.check(cache, p)
        print(f"{row['trial']}: {row['stations']} stations, {len(row['overlaps'])} overlapping pair(s)", flush=True)
        output.append(row)
    return output


def center(mesh):
    return np.mean(mesh.bounds, axis=0)


def cast(samples, origins, targets, shadow, apertures):
    """Count unoccluded finite point-to-target segments and axial window dots."""
    origin = np.tile(origins, (len(targets), 1))
    vectors = np.repeat(targets, len(origins), axis=0) - origin
    length = np.linalg.norm(vectors, axis=1)
    directions = vectors / length[:, None]
    hit, index, _ = shadow.intersects_location(origin, directions, multiple_hits=True)
    distance = np.einsum('ij,ij->i', hit - origin[index], directions[index])
    blocked = np.zeros(len(origin), dtype=bool)
    blocked[index[(distance > .02) & (distance < length[index] - .02)]] = True
    hits = (~blocked).reshape((-1, len(origins))).sum(axis=1)
    return dict(points=np.asarray(samples).round(2).tolist(), sourceCount=len(origins),
                counts=hits.tolist(), unlit=int(np.count_nonzero(hits == 0)),
                fractions=dict(anyVisible=round(float(np.mean(hits > 0)), 3),
                               allVisible=round(float(np.mean(hits == len(origins))), 3)),
                stacksTested=apertures, rays=len(hits) * len(origins))


def aperture(reg, lens_id, forward, x_axis, up_axis, obstacles, masks, emitter_ids, long_axis):
    p = reg.parts
    lens = p[lens_id].mesh
    location = center(lens)
    rear_face = (lens.vertices - location) @ forward
    rear = location + forward * rear_face.min()
    radius = float(np.ptp((lens.vertices - location) @ x_axis) / 2)
    step = 2
    extent = int(radius) // step * step
    uv = np.array([(x, y) for x in range(-extent, extent + 1, step)
                   for y in range(-extent, extent + 1, step) if x*x + y*y <= (radius-.8)**2])
    points = rear + uv[:, :1] * x_axis + uv[:, 1:] * up_axis
    aperture_shape = RayMeshIntersector(trimesh.util.concatenate([p[k].mesh for k in masks]))
    keep = ~aperture_shape.intersects_any(points, np.repeat([forward], len(points), axis=0))
    if not np.any(keep):
        raise ValueError(f'No open samples through {masks}')
    opacities = RayMeshIntersector(trimesh.util.concatenate([p[k].mesh for k in obstacles]))
    emit = []
    for key in emitter_ids:
        mesh = p[key].mesh
        middle = center(mesh)
        face = middle + forward * np.max((mesh.vertices - middle) @ forward)
        # A short strip of three points approximates the small frosted center.
        emit.extend(face + d * long_axis for d in (-2.5, 0, 2.5))
    emit = np.asarray(emit)
    result = cast(uv[keep], emit, points[keep], opacities, [lens_id, *masks])
    result['rearFaceGapMm'] = round(float(np.mean((rear - emit) @ forward)), 2)
    return result


def optical(reg):
    fb = np.array([0., -1., 0.])
    across = np.array([1., 0., 0.])
    vertical = np.array([0., 0., 1.])
    result = {mark: aperture(reg, 'C-R03', fb, across, vertical, ('C-C01', 'C-R06'),
                             ('C-C01', bezel), ('C-R04', 'C-R08'), across)
              for mark, bezel in BEZELS.items()}
    for side, (sled, guard, lens, emitter) in PALM.items():
        frame = np.linalg.inv(reg.parts[sled].mesh.metadata['print_datum'])
        x_axis, y_axis, normal = frame[:3, :3].T
        result[side] = aperture(reg, lens, normal, x_axis, y_axis, (sled, guard), (guard,), (emitter,), y_axis)
    return result


def shirt_gaps(reg):
    cloth = solid(trimesh.convex.convex_hull(np.vstack([reg.parts[k].mesh.vertices for k in SHIRT_LIGHT])))
    front = [p for p in reg.parts.values() if p.id not in SHIRT_LIGHT and p.region in SHELL]
    groups = {mark: solid(trimesh.util.concatenate([p.mesh for p in front if p.mark in (BOTH, mark)]))
              for mark in MARKS}
    groups['body'] = solid(reg.fit.body())
    shifts = [(x, y, z) for x in (-5, 0, 5) for y in (-3, 0, 3) for z in (-5, 0, 5)]
    return [dict(offsetMm=pose, gapsMm={key: round(float(cloth.translate(pose).min_gap(hard, 40)), 2)
                                      for key, hard in groups.items()}) for pose in shifts]


def service_probes(reg):
    """Test trial plug corridors and anti-turn holes with simple dead gauges."""
    parts = reg.parts
    results = []

    def probe(label, mesh, nearby):
        shape = solid(mesh)
        vols = {key: round(float(overlaps(shape, solid(parts[key].mesh))), 5) for key in nearby}
        results.append(dict(probe=label, overlapsMm3=vols, cleared=max(vols.values()) <= THRESHOLD_MM3))

    box_size = (8, 12, 4)
    def plug(label, lamp, axes, nearby):
        href = np.eye(4)
        href[:3, :3] = np.column_stack(axes)
        emitter = parts[lamp].mesh
        here = center(emitter)
        depth = max((emitter.vertices - here) @ href[:3, 1])
        href[:3, 3] = here + (depth + box_size[1] / 2) * href[:3, 1]
        part = trimesh.creation.box(box_size).apply_transform(href)
        probe(label, part, nearby)

    for key, sign in (('C-R08', 1), ('C-R08', -1), ('C-R04', -1)):
        plug(f'{key} Belt end {sign:+d}', key, ([0, 0, 1], [sign, 0, 0], [0, -sign, 0]),
             ('C-R05', 'C-R06'))
    for side, (sled, guard, disc, emitter) in PALM.items():
        local = np.linalg.inv(parts[sled].mesh.metadata['print_datum'])
        plug(f'{side} palm Belt end', emitter, local[:3, :3].T, (sled, guard, disc))
    frame = np.linalg.inv(parts['C-C01'].mesh.metadata['print_datum'])
    for mark, bezel in BEZELS.items():
        for x in (-3.5, 3.5):
            pin = trimesh.creation.cylinder(radius=1, height=26, sections=32)
            pin.apply_translation((x, 31.35, 11))
            pin.apply_transform(frame)
            probe(f'Mark {mark} keeper hole {x:+g}', pin, ('C-C01', bezel))
    return dict(plugGaugeMm=list(box_size), keeperGaugeDiameterMm=2, trials=results)


def lens_capture(reg):
    results = {}
    parts = reg.parts

    def measure(key, forward, neighbors, backing):
        original = solid(parts[key].mesh)
        fixed = [(other, solid(parts[other].mesh)) for other in neighbors]
        hits = {}
        for name, sign in (('inward', -1), ('outward', 1)):
            for station in range(1, 51):
                depth = station * .05
                moved = original.translate((sign * depth * forward).tolist())
                obstacles = [other for other, static in fixed if overlaps(moved, static) > THRESHOLD_MM3]
                if obstacles:
                    hits[name] = {'firstContactMm': round(depth, 2), 'parts': obstacles}
                    break
            else:
                hits[name] = {'firstContactMm': None, 'parts': []}
        hits['backedByPrint'] = hits['inward']['parts'] == [backing]
        hits['capturedInModel'] = hits['backedByPrint'] and bool(hits['outward']['parts'])
        return hits

    for mark, bezel in BEZELS.items():
        results[mark] = measure('C-R03', np.array([0., -1., 0.]), ('C-C01', bezel), 'C-C01')
    for side, (sled, guard, disc, emitter) in PALM.items():
        frame = np.linalg.inv(parts[sled].mesh.metadata['print_datum'])
        results[side] = measure(disc, frame[:3, 2], (sled, guard, emitter), sled)
    return results


def projected(book, reg, keys, axes, datum, box, palette):
    x, y, width, height = box
    meshes = [reg.parts[key].mesh.copy().apply_transform(datum) for key in keys]
    points = [mesh.vertices[:, axes] for mesh in meshes]
    each = np.vstack(points)
    center_uv = (each.min(axis=0) + each.max(axis=0)) / 2
    span = np.maximum(np.ptp(each, axis=0), 1)
    scale = min((width - 12) / span[0], (height - 10) / span[1])
    for mesh, pts, color in zip(meshes, points, palette):
        hull = pts[ConvexHull(pts).vertices]
        uv = (hull - center_uv) * [scale, -scale] + [x + width / 2, y + height / 2]
        book.poly(uv, color, .35)
        at = (center(mesh)[list(axes)] - center_uv) * [scale, -scale] + [x + width / 2, y + height / 2]
        book.circle(*at, .9, color, color, .2)


def introduction(book, reg):
    book.start('01 / Stack and service', 'Four plug-in emitters',
               'C1 chest and palms, shared across Mark 43 and Mark 46. Seat the passive lens stack by hand. '
               'The chest power, emitters and all leads stay on the independent fabric bib.')
    book.rect(13, 50, 91, 69, MIST, RULE)
    book.rect(112, 50, 91, 69, MIST, RULE)
    book.txt(17, 57, 'CHEST / SIDE PROJECTION', 8.7, BOLD, SOFT)
    book.txt(116, 57, 'PALM / SIDE PROJECTION', 8.7, BOLD, SOFT)
    chest = ('C-R05', 'C-R04', 'C-R06', 'C-C01', 'C-R03', '43-R02')
    projected(book, reg, chest, (1, 2), np.eye(4), (23, 61, 71, 51), (COOL, GOLD, COOL, SOFT, RED, SOFT))
    palm = PALM['L']
    projected(book, reg, palm, (2, 1), reg.parts[palm[0]].mesh.metadata['print_datum'],
              (122, 61, 71, 51), (COOL, SOFT, RED, GOLD))
    book.txt(17, 114, 'RED: LENS    GOLD: STOCK EMITTER    BLUE: SUPPORT', 7.9, BOLD, SOFT, maxw=82)
    book.txt(116, 114, 'PROJECTIONS SHOW ENVELOPES, NOT SECTIONS', 7.9, BOLD, SOFT, maxw=82)

    rows = [
        ('Chest optics on the armor', 'With the bezel off, place C-R03 (56.8 mm diameter, 1.6 mm rim) '
         'in the C-C01 recess. Align the three tabs of 43-R02 or 46-R10 at the unlocked index and lower '
         'directly onto the socket. Turn to the final upright index, then fit the hand-removable anti-turn keeper. '
         'Test that a light reverse turn cannot undo it with the keeper in place.'),
        ('Light on the bib', 'With C-R06 off, slide the two stock bars C-R04 and C-R08 into the open '
         'channels of C-R05, frosted faces toward the diffuser. Seat the guard by hand. Secure the stack '
         'with the planned fabric keepers in the open slots. Leave both ends free to accept matching stock Belt plugs.'),
        ('Palms', 'Place C-D13 from above into the C-D10 sled on each glove, with its open socket '
         'toward the wrist. Seat C-D12 (26 mm diameter, 1.6 mm thick) from the back of detached C-D11, '
         'then lower the lens and guard together. Fit the keeper through the open side slots. Leave the stock wiring '
         'unloaded by the guard and the glove free to move.'),
    ]
    y = 130
    for title, text in rows:
        book.txt(13, y, title, 11.4, BOLD, RED)
        y = book.para(13, y + 7, text, W - 26, 9.8, 4.7) + 7
    book.note(y + 2, 'Service by hand', 'Keep lugs, sockets and lens seats free of paint. Release the keeper '
              'before reversing a fitted part. Keep plugs isolated while adjusting the holders. The fit trial '
              'checks tool-free engagement with the real print and fabric in place.', 25)


def insertion_page(book, study):
    book.start('02 / Fit checks', 'Seat, turn and lift out',
               'Fitted source geometry. Rigid meshes were checked at intervals along candidate service paths. '
               'Use the results to choose what to test gently on the first print.')
    widths = (13, 93, 115, 177)

    def line(y, row, header=False):
        if header:
            book.rect(13, y - 5.3, W - 26, 8, MIST)
        for x, text, width in zip(widths, row, (80, 22, 62, 25)):
            book.txt(x + 1, y, text, 8.8, BOLD if header else BOOK, INK, maxw=width - 2)
        book.line(13, y + 2.4, W - 13, y + 2.4, .19, RULE)

    y = 55
    line(y, ('MOVE TEST', 'STATIONS', 'CLOSEST RIGID PAIR', 'RESULT'), True)
    for item in study['insertion']:
        y += 9.4
        pair = next(iter(item['nearby']), None)
        proximity = f"{pair['gapMm']:.2f} mm / {pair['stationary']}" if pair else f'>= {NEAR_MM:g} mm'
        line(y, (item['trial'], item['stations'], proximity, 'Clear' if item['cleared'] else 'HOLD'))
    y = book.para(13, y + 12, 'Chest bezels approach 12 mm at the unlocked index, then turn from '
                  '-32 to 0 degrees at seated depth. Lens, bib and palm parts use straight insertion and reverse withdrawal. '
                  'Seat the palm lens in the detached guard before installing the combined stack over the sled.',
                  W - 26, 9.8, 4.7)
    probes = study['serviceProbes']['trials']
    y = book.para(13, y + 2, f"Trial gauges cleared {sum(r['cleared'] for r in probes)} of {len(probes)} port and keeper paths. "
                  'The plug gauge is 8 mm wide, 4 mm thick and 12 mm long. Measure the stock plugs and '
                  'both keeper holes on the print.', W - 26, 9.6, 4.5)
    book.note(y + 5, 'Read the closest pairs',
              'A zero gap on a support or seat is expected. Positive clearance is measured only at sampled CAD stations. '
              'The report records overlaps above 0.015 cubic mm. It does not qualify twist torque, keeper force, '
              'extrusion variation, lens retention or plug fit.', 30)


def appearance_page(book, data):
    book.start('03 / Optical reach', 'Where bare rays can reach',
               'The maps show straight-line visibility to an ideal screen at each diffuser. Use the real lights '
               'and translucent prints to judge how the finished suit looks.')
    for j, (key, label) in enumerate((('43', 'MARK 43 CHEST'), ('46', 'MARK 46 CHEST'),
                                   ('L', 'LEFT PALM'), ('R', 'RIGHT PALM'))):
        x = 60 + j % 2 * 96
        y = 86 + (j // 2) * 69
        item = data['optical'][key]
        ratio = 1 if key in BEZELS else 1.8
        for (u, v), n in zip(item['points'], item['counts']):
            color = RED if not n else COOL if n == item['sourceCount'] else GOLD
            book.circle(x + u * ratio, y - v * ratio, .85, None, color)
        book.txt(x, y + 31, label, 9.3, BOLD, INK, 'center')
        msg = f"{item['rearFaceGapMm']:.1f} mm to diffuser / {len(item['points'])} samples"
        book.txt(x, y + 36, msg, 8.1, BOOK, SOFT, 'center')
    y = book.para(13, 204, 'Teal dots can see every sampled source point. Gold dots can see a subset. '
                  'Red dots have no geometrically open path in this model. The study samples three points per '
                  'frosted emitter window and samples the visible diffuser in 2 mm steps.', W - 26, 9.7, 4.7)
    book.note(y + 5, 'Check the view in person',
              'Use steady white and compare both chest trims and palms in the same room. Light scattering, output, '
              'angle of view, color, glare and surface finish depend on the real parts.', 27)


def guard_page(book, data):
    samples=data["detailOptics"]
    book.start('04 / Chest detail', 'Under the diffuser',
        'These are geometric checks on the printed walls and guard. Verify brightness, visibility, temperature and retention with the finished parts on the bench.')
    wall=samples['reverseWall']
    book.txt(13,54,"C-R03   /   TURN THE PATTERNED SIDE TOWARD THE LIGHTS",10.6,BOLD,RED)
    book.para(13,62,
        f"The {wall['samples']:,} samples on the rear of the disc range from {wall['minimumMm']:.2f} to "
        f"{wall['maximumMm']:.2f} mm thick. Keep the face clean and the lug paths bare. Compare the "
        "printed relief against a flat sample under the same light. Reject thin spots and incomplete walls.",W-26,10.1,4.8)
    book.line(13,81,W-13,81)
    for i,mark in enumerate(MARKS):
        item=samples["windowOffsets"][mark]
        x=13+i*97
        book.rect(x,87,92,43,MIST)
        book.txt(x+5,95,"MARK "+mark,9,BOLD,SOFT)
        book.txt(x+5,106,f"{item['exposedStations']:,} visible points",15,BOLD,INK)
        book.txt(x+5,115,f"{item['rays']:,} rays across {len(item['trials'])} positions",9,BOOK,INK)
        book.txt(x+5,123,f"Most points with no clear path   {item['worstBlocked']}",9.8,BOLD,
                 COOL if item['worstBlocked']==0 else RED)
    book.para(13,138,
        "Each of the two bib lamps has nine sample points. Trace from each source to the rear face of the "
        "disc on a 1 mm grid. Shift the bib by up to 5 mm sideways and vertically and 3 mm in depth. "
        "A clear path means a straight ray could get there. Brightness can still vary across the face.",W-26,9.8,4.65)
    book.txt(13,162,"Guard contact",13.2,BOLD,INK)
    book.para(13,169,
        "A virtual 12 mm ball approaches each lamp at five angles from each target in 0.25 mm steps. "
        "The table counts paths that first touch a guard, socket, rim or lens. The reserve column gives "
        "the smallest remaining distance to the emitter at contact.",W-26,9.6,4.55)
    for x,name in [(13,"Guard set"),(73,"C-R04"),(109,"C-R08"),(143,"Reserve")]:
        book.txt(x,189,name,9.2,BOLD,SOFT)
    for i,label in enumerate(("bibOnly",*MARKS)):
        y=196+7*i
        row=[pair[label] for pair in samples['guard'].values()]
        book.txt(13,y,("Bib alone" if i==0 else "Mark "+label),9.7,BOLD,INK)
        for x,item in zip([73,109],row):
            book.txt(x,y,f"{item['intercepted']} / {item['reachableWithoutGuard']}",9.6)
        book.txt(143,y,f"{min(r['minEmitterReserveMm'] for r in row):.2f} mm",9.6)
    book.note(220,"Confirm by hand, unpowered",
        "These rigid probes do not cover all approach paths, seams, cable openings, soft fingers, flex or "
        "pressure. Leave power out and test the real guard with an adult. Stop if it flexes into a lamp, "
        "moves out of its seat or traps a cable.",32)


def signoff_page(book, data):
    book.start('05 / Bench and wear', 'Witness the first assembly',
               'Keep batteries disconnected for insertion and release trials. Use real parts and a helper before '
               'wearing the lighting.')
    check = [
        'Seat the chest disc flat before rotating the indexed trim. It should stay captive without bowing.',
        'Fit and remove each bezel by hand with its keeper. Check upright trim orientation on both marks.',
        'Dry-seat both chest bars and both palm lamps. Grip each stock plug by its reinforced end.',
        'Seat each palm disc in the detached guard, fit the stack and check secure retention through flex.',
        'Use broad loops and keep all Belt and Flux leads on their own soft supports.',
        'With the banks out, open both G53 and G54 releases in both orders. The bib must clear the rigid shell.',
        'Compare thin diffuse samples face-on and from the side. Look for edge loss, hotspots and stray light.',
        'Exercise each bank button and USB-A cutoff. Finish the C1 Harness record.',
    ]
    y = 55
    for message in check:
        book.rect(13, y - 3.2, 3.8, 3.8, None, SOFT)
        y = book.para(21, y, message, W - 34, 9.8, 4.5) + 5.6
    palms = {side: data['lensCapture'][side] for side in ('L', 'R')}
    if not all(item['capturedInModel'] for item in palms.values()):
        y = book.note(y + 1, 'Palm retention hold',
                      'The nominal palm disc reaches the emitter before the printed sled stops inward movement. '
                      'Support the perimeter independently of the emitter and retest both gloves before wear.', 25) + 2
    else:
        y = book.para(13, y + 1, 'The four D10 lands should back the disc perimeter without loading the emitter. '
                      'Press gently around the real disc edge and confirm it cannot touch the lamp.', W - 26, 9.6, 4.5) + 2
    minimum = data['bibOffsetMinimumMm']
    book.note(y + 1, 'Offset trial near the chest',
              f"Across 27 static shift samples, minimum modeled bib-to-rigid gap was {minimum['43']:.1f} mm on Mark 43 "
              f"and {minimum['46']:.1f} mm on Mark 46. The smallest distance to the body proxy was {minimum['body']:.1f} mm. "
              'Move the soft support by hand to check breath, fabric drift and the actual release path.', 32)
    y += 44
    for label in ('Mark 43 / Mark 46 and serial', 'Disc and guard adjustments', 'Unpowered release / helper', 'Bench observations and date'):
        book.txt(13, y, label, 9.3, BOLD, INK)
        book.line(75, y + 1, W - 13, y + 1)
        y += 10


def validate_active(reg):
    expected = set(CHEST) | {key for parts in PALM.values() for key in parts}
    if not expected.issubset(reg.parts):
        raise ValueError('Expected C1 chest and palm parts: ' + ', '.join(sorted(expected - reg.parts.keys())))
    sources = {'C-R04', 'C-R08', 'C-D13-L', 'C-D13-R'}
    if set(SHIRT_LIGHT) != {'C-R04', 'C-R05', 'C-R06', 'C-R08'}:
        raise ValueError('C1 bib membership changed')
    for key in expected:
        part = reg.parts[key]
        if not part.mesh.is_volume or part.mesh.body_count != 1 or part.printable == (key in sources):
            raise ValueError(f'Unexpected C1 part or stock designation: {key}')
    if not CAD_RECIPE.is_file():
        raise FileNotFoundError(CAD_RECIPE)
    return sorted(expected)


def report(reg):
    from optics import study as chest_detail
    active = validate_active(reg)
    trials = insertion_trials(reg)
    illumination = optical(reg)
    garments = shirt_gaps(reg)
    detail=chest_detail(reg,BEZELS,[v["offsetMm"] for v in garments])
    minimum = {key: min(row['gapsMm'][key] for row in garments) for key in ('body', *MARKS)}
    return dict(revision='C1', shapeId=shape_id(reg), units='mm', activeParts=active, insertion=trials, serviceProbes=service_probes(reg),
                lensCapture=lens_capture(reg),
                insertionOverlapThresholdMm3=THRESHOLD_MM3, optical=illumination,
                bibOffsetTrials=garments, bibOffsetMinimumMm=minimum,
                detailOptics=detail, physicalAcceptance='pending',
                limits=['Nominal meshes, 0.5 mm linear and 0.5 degree rotary samples.',
                        'Overlap check does not verify resistance to withdrawal or friction.',
                        'Lens capture uses 0.05 mm axial steps and checks first material contact, without load.',
                        'The modeled LEDs are centered frosted-window proxies with no emission lobe.',
                        'No radiation, diffusion, finish, heat, plug geometry, fabric or body motion is predicted.'])


def write_packet(reg, study, dest):
    book = Book(dest / 'Light-and-trim.pdf', 'C1 chamber fit and geometric optics', 'Mark 43 / 46   /   C1 optics')
    introduction(book, reg)
    insertion_page(book, study)
    appearance_page(book, study)
    guard_page(book, study)
    signoff_page(book, study)
    book.save()
    study['pdf_pages_by_id'] = {key: [1, 2, 3, 4, 5] for key in study['activeParts']}
    save_json(dest / 'Light-and-trim.json', study)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=OUT,
                        help='Ignored local fitted output directory')
    args = parser.parse_args()
    dest = args.output_dir.resolve()
    if not any(dest.is_relative_to((ROOT / local).resolve()) for local in ('private', 'build')):
        parser.error('Fitted optics reports must stay under private/ or build/')
    reg = assembly()
    study = report(reg)
    write_packet(reg, study, dest)
    print('Chest and palm sample counts:', {key: len(v['counts']) for key, v in study['optical'].items()})
    tested = study['insertion'] + study['serviceProbes']['trials']
    if not study["detailOptics"]["passed"]:
        print("Hold the lamp guard and diffuser for review.")
        return 1
    if not all(row['capturedInModel'] for row in study['lensCapture'].values()):
        print('Hold: a lens lacks an independent printed stop before the emitter.')
        return 1
    return int(any(not row['cleared'] for row in tested))


if __name__ == '__main__':
    raise SystemExit(main())
