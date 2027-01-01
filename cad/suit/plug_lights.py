"""Plan the C1 plug-in lighting routes from the local fitted assembly."""

from argparse import ArgumentParser, ArgumentTypeError
from dataclasses import dataclass
from pathlib import Path
import json
import math
from tempfile import TemporaryDirectory

import numpy as np
from scipy.spatial import ConvexHull

from assembly import assembly
from fitting import hand_frame, OUT, ROOT, SIDES
from mobility import turn
from paper import BOLD, BOOK, COOL, GOLD, INK, MIST, RED, RULE, SOFT, W, WHITE, Book


CATALOG = ROOT / 'electronics' / 'tool-free.json'
LOCAL_OUTPUTS = (ROOT / 'private', ROOT / 'build')
WRIST_ANGLES = tuple(range(-30, 31))
WRIST_RESERVE = 35
POWER_RESERVE = 35
BIB_RESERVE = 25


def vector(value):
    return np.asarray(value, dtype=float)


def point(matrix, xyz):
    return (matrix @ np.r_[xyz, 1.0])[:3]


def length(points):
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


@dataclass(frozen=True)
class Link:
    key: str
    branch: str
    kind: str
    start: str
    end: str
    stock: int
    reserve: int
    route: dict

    def report(self):
        spans = {angle: length(points) for angle, points in self.route.items()}
        worst = max(spans, key=spans.get)
        budget = self.stock - spans[worst] - self.reserve
        return dict(id=self.key, branch=self.branch, product=self.kind, fromPort=self.start, toPort=self.end,
                    stockMm=self.stock, reserveMm=self.reserve, maxGuidedMm=round(spans[worst], 1),
                    worstWristDegrees=worst if len(spans) > 1 else None,
                    remainingAfterReserveMm=round(budget, 1), withinStock=bool(budget >= 0),
                    restWaypointsMm=np.round(self.route[0], 1).tolist(),
                    stationLengthsMm=[{'wristDegrees': angle, 'lengthMm': round(value, 1)}
                                      for angle, value in spans.items()] if len(spans) > 1 else [])


def branch_ports(reg, suffix):
    bank = reg.parts['C-Q05' + suffix].mesh.metadata
    dock = reg.parts['C-Q09' + suffix].mesh.metadata
    bank_port = vector(bank['port_center'])
    bank_dir = vector(bank['port_normal'])
    outs = np.asarray(dock['belt_port_centers'])
    dock_out = vector(dock['lamp_port_center'])
    available = [p for p in outs if not np.allclose(p, dock_out)]
    if len(available) != 1:
        raise ValueError('Dock needs exactly two distinct Belt ports')
    return bank_port, bank_dir, available[0], dock_out, vector(dock['port_normal'])


def power_link(reg, side, suffix, stock):
    source, out, sink, _, entry = branch_ports(reg, suffix)
    if suffix:
        # The two sleeve outlets face the wrist. Bring both leads to the
        # same distal station so the return can turn in a broad soft loop.
        dock_guide = 22.
        bank_guide = dock_guide + float((sink - source) @ out)
        path = (source, source + bank_guide * out, sink + dock_guide * entry, sink)
    else:
        path = (source, source + 25 * out, sink + 12 * entry, sink)
    return Link(f'{side}-F', side, 'Flux Belt', f'C-Q05{suffix} USB-A', f'C-Q09{suffix} spare Belt port',
                stock, POWER_RESERVE, {0: path})


def chest_links(reg, stock, lamp_length):
    _, _, _, dock, outward = branch_ports(reg, '')
    body = reg.parts['C-R05'].mesh.bounds
    a = vector(reg.parts['C-R08'].mesh.centroid)
    b = vector(reg.parts['C-R04'].mesh.centroid)
    shift = np.array([lamp_length / 2, 0, 0])
    incoming = a + shift
    lower = a - shift
    upper = b - shift
    # Pass around the perimeter of the tray. The two interconnects enter a
    # port in line with its short end, rather than diagonally through the bar.
    right = body[1, 0] + 9
    inflow = (dock, dock + 12 * outward, [right, dock[1], incoming[2] - 15],
              [right, incoming[1], incoming[2]], incoming)
    # Drop the lower branch of the U on the bib before turning the return.
    # The short ends stay axial beside the bought emitter connectors.
    lane = lower[0] - 42.
    drop = lower[2] - 6.
    loop = (lower, [lower[0] - 16., lower[1], lower[2]],
            [lower[0] - 31., lower[1], drop], [lane, lower[1], drop],
            [lane, upper[1], upper[2]], upper)
    return (
        Link('C-1', 'C', 'Belt', 'C-Q09 lamp Belt port', 'C-R08 wearer-left end', stock, BIB_RESERVE, {0: inflow}),
        Link('C-2', 'C', 'Belt', 'C-R08 wearer-right end', 'C-R04 wearer-right end', stock, BIB_RESERVE, {0: loop}),
    )


def wrist_link(reg, sign, side, stock, lamp_length):
    fit = reg.fit
    suffix = '-' + side
    measures = fit.arm_info[SIDES[sign]]
    wrist = measures['upper_mockup'] + measures['lower_mockup']
    matrix = fit.arm[sign]
    wrist_center = point(matrix, (0, 0, -wrist))
    wrist_radius = max(fit.mm[k + '_' + SIDES[sign]] for k in ('wrist_width', 'wrist_depth')) / 2
    wrist_radius += fit.a['limb_gap'] + fit.a['limb_growth']

    _, _, _, dock, out = branch_ports(reg, suffix)
    palm = np.linalg.inv(reg.parts['C-D10' + suffix].mesh.metadata['print_datum'])
    port_axis = palm[:3, 1]
    lamp = reg.parts['C-D13' + suffix].mesh.centroid + port_axis * (lamp_length / 2)
    guides = (dock, dock + 12 * out, point(matrix, (wrist_radius + 18, 4, -wrist + 38)),
              point(matrix, (wrist_radius + 8, -32, -wrist + 17)),
              point(matrix, (27, -wrist_radius - 6, -wrist + 4)))
    # The sleeve-side stops are fixed to the forearm. Move the glove guide
    # and entry to the lamp together under the same wrist motion as the armor.
    frame=hand_frame(fit,sign)
    # Keep the glove-side keeper close to the wrist crease and inside the
    # thumb-wing return. The final guide approaches the stock socket axially.
    glove = (point(frame, (wrist_radius - 11, -34, -wrist - 8)),
             lamp + 10 * port_axis, lamp)
    routes = {angle: (*guides, *(point(turn(angle, frame[:3, 0], wrist_center), p) for p in glove))
              for angle in WRIST_ANGLES}
    return Link(f'{side}-P', side, 'Belt', f'C-Q09{suffix} lamp Belt port', f'C-D13{suffix} wrist end',
                stock, WRIST_RESERVE, routes)


def nominal_crossings(reg, branch, points):
    """Screen ray segments against nearby rigid print surfaces at rest."""
    if branch == 'C':
        regions = {'Abdomen', 'Back', 'Chest', 'Entry', 'Pelvis', 'Power', 'Reactor'}
        side = None
    else:
        regions = {'Elbows', 'Forearms', 'Hands', 'Upper arms'}
        side = 'left' if branch == 'L' else 'right'
    points = np.asarray(points)
    low, high = points.min(axis=0), points.max(axis=0)
    starts = points[:-1]
    deltas = np.diff(points, axis=0)
    lengths = np.linalg.norm(deltas, axis=1)
    if min(lengths) < 0.01:
        raise ValueError('Routing guides need distinct waypoints')
    directions = deltas / lengths[:, None]
    contacts = []
    for part in reg.parts.values():
        if not part.printable or part.region not in regions or (side and part.side != side):
            continue
        bottom, top = part.mesh.bounds
        if np.any(top < low) or np.any(bottom > high):
            continue
        hits, rays, _ = part.mesh.ray.intersects_location(starts, directions, multiple_hits=True)
        distance = np.einsum('ij,ij->i', hits - starts[rays], directions[rays])
        segments = rays[(distance > 0.05) & (distance < lengths[rays] - 0.05)]
        if len(segments):
            contacts.append(dict(part=part.id, segmentIndices=np.unique(segments).tolist()))
    return contacts


def wrist_clearance(reg, link):
    """Lower-bound the line-to-shell gap on each represented wrist pose.

    All guide points are in world coordinates. Inverse articulation puts
    each guide into the matching glove space without meshing moving poses.
    A distance function varies by at most the distance travelled. Subtract
    half the actual sample spacing to bound the complete straight spans.
    """
    import igl
    import trimesh

    sign=1 if link.branch=='L' else -1
    f=reg.fit
    side=SIDES[sign]
    lengths=f.arm_info[side]
    reach=lengths["upper_mockup"]+lengths["lower_mockup"]
    frame=hand_frame(f, sign)
    origin=point(frame,(0,0,-reach))
    result=[]
    for group in ('Forearms','Hands'):
        parts=[p for p in reg.parts.values()
               if p.region==group and p.side==side and p.printable]
        surface=trimesh.util.concatenate([p.mesh for p in parts])
        v=np.asfortranarray(surface.vertices)
        t=np.asfortranarray(surface.faces)
        labels=np.repeat([p.id for p in parts],[len(p.mesh.faces) for p in parts])
        index=igl.AABB()
        index.init(v,t)
        for angle,path in link.route.items():
            coords=np.array(path)
            if group=='Hands':
                coords=trimesh.transform_points(coords,turn(-angle,frame[:3,0],origin))
            samples=[]
            allowances=[]
            for a,b in zip(coords,coords[1:]):
                span=math.dist(a,b)
                divisions=max(1,math.ceil(span/.5))
                samples.append(np.linspace(a,b,divisions+1))
                allowances.extend([span/(2*divisions)]*(divisions+1))
            gaps,ids,_=index.squared_distance(v,t,np.asfortranarray(np.vstack(samples)))
            margins=np.sqrt(gaps)-np.array(allowances)
            i=np.argmin(margins)
            result.append(dict(wristDeg=angle,group=group,near=str(labels[ids[i]]),
                               lowerBoundMm=math.floor(float(margins[i])*1000)/1000))
    return result


def needs_review(link):
    return (not link['withinStock'] or bool(link['nominalMeshCrossings'])
            or any(row['lowerBoundMm']<=0 for row in link.get('wristClearance',[])))


def plan(reg, catalog):
    products = {item['id']: item for item in catalog['parts']}
    stock = {key: products[key]['nominalCableLengthMm'] for key in ('flux-belt-300', 'belt-150', 'belt-300')}
    lamp_length = products['meteor-micro-white']['bodyLwhMm'][0]
    feeds = tuple(power_link(reg, side, suffix, stock['flux-belt-300'])
                  for side, suffix in (('C', ''), ('L', '-L'), ('R', '-R')))
    chest = chest_links(reg, stock['belt-150'], lamp_length)
    wrists = tuple(wrist_link(reg, sign, side[0].upper(), stock['belt-300'], lamp_length)
                   for sign, side in SIDES.items())
    output = []
    for link in (*feeds, *chest, *wrists):
        row = link.report()
        row['nominalMeshCrossings'] = nominal_crossings(reg, link.branch, link.route[0])
        if link in wrists:
            row["wristClearance"]=wrist_clearance(reg,link)
        output.append(row)
    return tuple(output)


def row(book, y, values, columns, *, heading=False):
    if heading:
        book.rect(13, y - 5.6, W - 26, 8, MIST)
    for x, width, label in zip(columns, (*np.diff(columns), W - 13 - columns[-1]), values):
        book.txt(x + 1.5, y, label, 8.8, BOLD if heading else BOOK, INK, maxw=width - 3)
    book.line(13, y + 2.55, W - 13, y + 2.55, .18, RULE)


def connector(book, x, y, width, title, subtitle):
    book.rect(x, y, width, 17, WHITE, RULE, .35)
    book.txt(x + width / 2, y + 6.7, title, 9.2, BOLD, INK, 'center', maxw=width - 5)
    book.txt(x + width / 2, y + 12.1, subtitle, 8.2, BOOK, SOFT, 'center', maxw=width - 5)


def chain_page(book, report):
    book.start('01 / Topology', 'Three lighting branches',
               'C1 / Mark 43 and Mark 46. Use these branch labels on the printed trays and soft keepers. '
               'Three USB feeds remain separate. Install and remove each branch by hand.')
    for j, (label, lamp_id, link) in enumerate((('CHEST', 'C-R08', '150 mm'),
                                               ('WEARER LEFT', 'C-D13-L', '300 mm'),
                                               ('WEARER RIGHT', 'C-D13-R', '300 mm'))):
        y = 50 + 27 * j
        book.txt(13, y, label, 8.6, BOLD, RED)
        connector(book, 13, y + 2.2, 38, 'USB bank', 'USB-A output')
        connector(book, 71, y + 2.2, 39, 'Dock 3', 'Outer Belt ports')
        connector(book, 130, y + 2.2, 32, lamp_id, 'White emitter')
        book.line(51.5, y + 11, 70.5, y + 11, .5, COOL)
        book.txt(61, y + 9.1, '300 mm', 8.0, BOLD, COOL, 'center')
        book.line(110.5, y + 11, 129.5, y + 11, .5, GOLD)
        book.txt(120, y + 9.1, link, 8.0, BOLD, GOLD, 'center')
        if j == 0:
            connector(book, 177, y + 2.2, 25.5, 'C-R04', 'White emitter')
            book.line(162.5, y + 11, 176.5, y + 11, .5, GOLD)
            book.txt(169.5, y + 9.1, '150', 8.0, BOLD, GOLD, 'center')

    y = 141
    columns = (13, 27, 91, 110, 130, 150, 176)
    row(book, y, ('ID', 'CONNECTION', 'STOCK', 'GUIDED', 'RESERVE', 'MARGIN', 'REAL'), columns, heading=True)
    for j, link in enumerate(report['links']):
        y += 8.7
        name = ('USB-A to Dock 3' if link['product'] == 'Flux Belt'
                else {'C-1': 'Dock to lower chest bar', 'C-2': 'Lower to upper chest bar'}.get(link['id'], 'Dock to palm'))
        marker = ' HOLD' if needs_review(link) else ''
        row(book, y, (link['id'], name, link['stockMm'], link['maxGuidedMm'], link['reserveMm'],
                      f"{link['remainingAfterReserveMm']:.1f}{marker}", '_______'), columns)
    book.note(213, 'How to read the lengths',
              'GUIDED is the longest sampled path through planning waypoints. MARGIN is stock less this path and '
              'the service reserve. HOLD also flags a centerline that crosses a rigid print in the nominal pose. '
              'String the real route from seated plug to seated plug. Include connector exits and preserve the reserve. '
              'Keep excess in a broad supported loop.', 33)


def route_map(book, series, outlines, x, y, width, height, axes, label_offsets):
    raw = [np.asarray(points)[:, axes] for _, points, _ in series]
    bodies = [(label, points[:, axes]) for label, points in outlines]
    everything = np.concatenate([*raw, *(points for _, points in bodies)])
    low = everything.min(axis=0)
    extent = np.maximum(everything.max(axis=0) - low, 1)
    scale = min((width - 21) / extent[0], (height - 19) / extent[1])
    offset = np.asarray([x + width / 2, y + height / 2])

    def project(points):
        return offset + (points - low - extent / 2) * scale * [1, -1]

    for label, points in bodies:
        uv = project(points[ConvexHull(points).vertices])
        book.poly(uv, RULE, .34, close=True, fill=WHITE)
        px, py = (uv.min(axis=0) + uv.max(axis=0)) / 2
        book.txt(px, py + 1.1, label, 9, BOLD, SOFT, 'center')
    for j, ((name, _, color), points) in enumerate(zip(series, raw)):
        uv = project(points)
        book.poly(uv, color, .48)
        for item in uv[1:-1]:
            book.circle(*item, .95, color, WHITE, .24)
        for item in (uv[0], uv[-1]):
            book.circle(*item, 1.5, color, color, .2)
        dx, dy = label_offsets[j]
        pivot = uv[(len(uv) - 1) // 2]
        book.txt(pivot[0] + dx, pivot[1] + dy, name, 8.4, BOLD, color)


def chest_page(book, reg, links):
    book.start('02 / Bib', 'Chest on the undersuit',
               'Put both lamps, the Dock 3 and its bank on the same removable bib. The rigid case '
               'carries passive optics and its mechanical releases.')
    book.rect(13, 50, W - 26, 115, MIST, RULE)
    book.txt(17, 57, 'FRONT VIEW / WEARER LEFT AT RIGHT', 8.5, BOLD, SOFT)
    book.txt(W - 17, 57, 'NOMINAL GUIDE PATHS', 8.5, BOLD, SOFT, 'right')
    series = [(key, links[key]['restWaypointsMm'], COOL if key.endswith('-F') else GOLD)
              for key in ('C-F', 'C-1', 'C-2')]
    outlines = [(label, reg.parts[key].mesh.vertices) for label, key in
                (('B', 'C-Q05'), ('D', 'C-Q09'), ('1', 'C-R08'), ('2', 'C-R04'))]
    route_map(book, series, outlines, 40, 60, 133, 95, (0, 2), ((3, 4), (2, 4), (-12, -4)))
    book.txt(17, 160, 'B / BANK     D / DOCK     1 AND 2 / LAMPS     OPEN CIRCLES / GUIDES', 8.2, BOLD, SOFT)
    y = book.para(13, 176, 'C-F. Point the bank USB end toward its accessible opening. Keep roughly 25 mm '
                  'for the plug and bend. Use the spare outer Dock 3 port and preserve about 12 mm in front of '
                  'the dock face for seating and a straight pull.', W - 26, 9.8, 4.8)
    y = book.para(13, y + 3, 'C-1. Use the dock’s closer outer port. Park slack at the bib guide. Enter the wearer-left '
                  'end of the lower bar C-R08. C-2. Run around the wearer-right edge from C-R08 to C-R04. '
                  'Leave the unused upper wearer-left port recessed and protected by the printed tray.', W - 26, 9.8, 4.8)
    book.note(y + 5, 'Keep the release sweep empty',
              'Fit the bank and dock in their strap-in trays. Retainers and wiring remain on the bib. Use the finished '
              'soft pocket and check the lens gap with padding compressed. Remove the chest bank with the torso open.', 27)


def forearm_page(book, reg, links):
    book.start('03 / Wrists', 'Dress each forearm',
               'Bank and dock stay on the soft forearm sleeve. Only the reversible Belt link crosses the wrist. '
               'Keep the glove and sleeve removable by hand. Check the routing on each actual glove.')
    for j, (sign, side) in enumerate(SIDES.items()):
        cap = side[0].upper()
        x = 13 + j * 96
        book.rect(x, 50, 92, 102, MIST, RULE)
        book.txt(x + 5, 58, f'WEARER {side.upper()}', 8.8, BOLD, RED)
        arm = np.linalg.inv(reg.fit.arm[sign])
        series = []
        for link_id in (f'{cap}-F', f'{cap}-P'):
            path = [point(arm, p) for p in links[link_id]['restWaypointsMm']]
            series.append((link_id, path, COOL if link_id.endswith('-F') else GOLD))
        outlines = []
        for label, key in (('B', 'C-Q05'), ('D', 'C-Q09'), ('P', 'C-D13')):
            shape = reg.parts[f'{key}-{cap}'].mesh.copy().apply_transform(arm)
            outlines.append((label, shape.vertices))
        route_map(book, series, outlines, x + 5, 62, 82, 74, (0, 2), ((3, 2), (-11, 5)))
        book.txt(x + 5, 141, 'SIDE VIEW / DISTAL DOWN', 8.1, BOLD, SOFT)
        button = links[f'{cap}-P']
        book.txt(x + 5, 147, f"{button['maxGuidedMm']:.1f} mm at {button['worstWristDegrees']}° wrist", 8.1, BOLD, INK)

    y = book.para(13, 163, 'B is the bank, D the dock and P the palm emitter. Use two hand-operated keepers '
                  'up to 15 mm wide for the bank and one up to 7 mm at the back of the dock. '
                  'Leave the USB and long dock connector faces open. Route the wrist lead toward the outside of '
                  'the cuff, then around to the palm. Stop the fixed sleeve guides before the wrist. The glove guide '
                  'must follow the hand without pulling the seated plugs.', W - 26, 9.8, 4.8)
    y = book.para(13, y + 4, 'With the bank off and USB removed, unplug the wrist Belt at the dock by its '
                  'reinforced end. Open the hand-removable soft keepers and park the lead on the detached glove '
                  'without folding or pulling it. Use the stock 500 mm Belt if the full string path and slack exceed 300 mm. '
                  'Secure surplus on the sleeve.', W - 26, 9.8, 4.8)
    book.note(y + 4, 'Wrist slack is a physical fit check',
              'Check both gloves separately from open hand through full flex and rotation. Keep the moving loop broad '
              'and clear of the cuff edge and releases. Reject a lead that straightens, rubs or loads either plug.', 26)


def guide_page(book,reg,links):
    book.start("04   /   Wrist routing","Follow the glove around the cuff",
               "Use a loose string to test each guide. Both wrists use the same mirrored frame. "
               "Keep the glove and upper sleeve detachable. Record the string length on the first sheet.")
    roll=abs(reg.fit.a["palm_roll_degrees"])
    book.note(51,"Start at the wrist crease",
              f"Turn the palm inward by the provisional {roll:g}° in this study. For each wrist, X is outboard, "
              "Y points back and Z runs up the forearm. Use the projection onto the center of the cuff as zero. "
              "All coordinates below are in mm, rounded to a whole mm.",32)
    names=("Dock socket","Lead out","Cuff · outer","Cuff · lower","Last sleeve guide",
           "Glove guide","Palm lead","Lamp socket")
    cols=(13,69,92,115,138,162,185)
    row(book,97,("REST GUIDE","LEFT X","Y","Z","RIGHT X","Y","Z"),cols,heading=True)
    table=[]
    for sign,side in SIDES.items():
        m=reg.fit.arm_info[side]
        limits=m["upper_mockup"]+m["lower_mockup"]
        link=links[side[0].upper()+"-P"]
        path=[point(np.linalg.inv(reg.fit.arm[sign]),p)+[0,0,limits] for p in link["restWaypointsMm"]]
        table.append(path)
    if not all(len(path)==len(names) for path in table):
        raise ValueError("Revise the wrist guide labels to match the new route")
    for i,name in enumerate(names):
        row(book,106+8*i,(name,*(int(round(d)) for pts in table for d in pts[i])),cols)
    row(book,179,("SLEEVE","WRIST","REGION","NEAREST PRINT","GAP, AT LEAST"),(13,46,72,109,158),heading=True)
    for i,key in enumerate(('L-P','R-P')):
        q=min(links[key]['wristClearance'],key=lambda r:r['lowerBoundMm'])
        row(book,188+9*i,("Left" if not i else "Right",str(q['wristDeg'])+"°",q["group"],
                         q["near"],f"{q['lowerBoundMm']:.3f} mm"),(13,46,72,109,158))
    book.para(13,209,f"The gap is from an ideal centerline to rigid prints, for {len(WRIST_ANGLES)} modeled wrist angles "
              "from −30° to 30°. It excludes the thickness of the cable, sleeve, connectors and skin. "
              "Positions between angles and loop movement remain untested.",W-26,9.7,4.6,SOFT)
    book.note(227,"Check the real cable without power",
              "Sweep each hand slowly with the cable in place. Keep the loop clear of every hard edge. "
              "If the lead rubs, pinches, pulls a connector or catches a tab, stop and reroute it.",28)


def acceptance_page(book):
    book.start('05 / Sign-off', 'Bench and release checks',
               'Record actual behavior before powered fitting. All three banks and the wrist leads must be '
               'reachable by hand on the finished suit.')
    columns = (13, 101, 135, 169)
    y = 53
    row(book, y, ('ACCEPTANCE / INITIAL OR MEASURE', 'CHEST', 'LEFT', 'RIGHT'), columns, heading=True)
    for action in ('Bank and dock retained without obstructing ports',
                   'Seat outer Belt plugs straight and release by hand',
                   'Nominal current on bench (A, if measured)',
                   'Stable white startup and ON/Standby operation',
                   'Actual runtime or powered bench duration',
                   'No uncommanded bank standby / no flicker',
                   'No unusual heat, odor, rub or deformation',
                   'Gloved access to USB-A physical cutoff',
                   'Full motion and strain check with no load on plugs'):
        y += 10
        row(book, y, (action, '___________', '___________', '___________'), columns)
    y = book.para(13, 153, 'Test one palm with the actual bank and a single emitter first. Keep the white lamp '
                  'on for the planned time. Repeat with the second wrist and the two-lamp chest. A bank that '
                  'sleeps at the single-lamp load requires rework before wear.', W - 26, 9.8, 4.8)
    y = book.para(13, y + 3, 'Press each reachable ON/Standby button. To isolate a branch, hold the bank or pouch '
                  'and pull the USB-A connector body straight. Disconnect and remove the banks before charging.', W - 26, 9.8, 4.8)
    y = book.para(13, y + 3, 'With banks removed, do a supported dummy test on both shells. Run G53 and G54 '
                  'on both sides, each side first, and confirm the independent bib and wiring clear the torso. '
                  'The hip and apron must remain independent of the lighting. Hold powered wear on any snag.', W - 26, 9.8, 4.8)
    book.txt(13, y + 5, 'Mark 43 release   ________________    Mark 46 release   ________________    Date   ____________',
             9.5, BOLD, INK, maxw=W - 26)
    book.note(y + 10, 'Scope of this worksheet',
              'A CAD waypoint estimate checks stock cable reach. It does not predict sharp creases, sliding fabric, '
              'plug engagement, cord friction, live flex durability, battery shutoff or human reach. Check real hardware.', 26)


def usb_access_page(book, case, service, index):
    def dimensions(values):
        return ' × '.join(f'{value:g}' for value in values) + ' mm'

    book.start(f'A{index:02d} / Access gauges', 'USB-A removal and approach',
               'Boxes represent the entered sizes. Width × thickness × projection. '
               'Review the contacts and repeat this check on the supported carrier with the stock parts.')
    book.txt(13, 45, f"Plug {dimensions(case['plugMm'])}    Grip {dimensions(case['gripMm'])}",
             10.3, BOLD, INK)
    columns=(13,32,100,129,166)
    y=56
    row(book,y,('MARK','TRIAL','GAP','NEAREST PRINT','SCREEN'),columns,heading=True)
    labels=(('chestFromRight','Chest approach from wearer-right'),
            ('chestClosed','Chest unplug, carrier closed'),
            ('chestPeeled','Chest unplug, front removed'),
            ('leftForearm','Wearer-left forearm, seated plug'),
            ('rightForearm','Wearer-right forearm, seated plug'))
    for mark,results in case['marks'].items():
        for name,label in labels:
            sample=results[name]
            close=sample['minimum']
            gap=f"{close['gapMm']:.2f} mm" if close['fixed'] else f"≥{close['gapMm']:g} mm"
            y+=10.2
            row(book,y,(mark,label,gap,close['fixed'] or 'Outside probe range',
                        'Clear in CAD' if sample['passed'] else 'Review'),columns)
    book.note(177,'Run the physical check',
              'Gauge lengths are entered by the operator. A clear result describes only the tested straight path '
              'with the current printed shells. Verify the whole gloved hand, nearby cloth, button travel, '
              'retention and the unpowered manual exit before attempting powered wear.',32)
    book.para(13,216,f"Straight withdrawal: {service['withdrawalMm']:g} mm. "
              f"Right-side approach: {service['rightApproachMm']:g} mm. "
              f"Distances capped at {service['clearanceCapMm']:g} mm.",W-26,9.1,4.6)


def write_packet(reg, report, destination):
    book = Book(destination, 'C1 plug-in lighting routes and acceptance', 'Mark 43 / 46   /   C1 lighting')
    links = {link['id']: link for link in report['links']}
    chain_page(book, report)
    chest_page(book, reg, links)
    forearm_page(book, reg, links)
    guide_page(book, reg, links)
    acceptance_page(book)
    if service:=report.get('usbService'):
        for i,case in enumerate(service['scenarios'],1):
            usb_access_page(book,case,service,i)
    book.save()


def parse_service_size(text):
    fields=text.split(',')
    try:
        values=tuple(float(value) for value in fields)
    except ValueError as exc:
        raise ArgumentTypeError('Enter width,thickness,projection in mm') from exc
    if len(values)!=3 or any(not np.isfinite(value) or value<=0 for value in values):
        raise ArgumentTypeError('Enter three finite positive dimensions in mm')
    return values


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=OUT, help='Local ignored output folder')
    parser.add_argument('--usb-fit',nargs=2,action='append',type=parse_service_size,
                        metavar=('PLUG_MM','GRIP_MM'),
                        help='Add one USB access trial. Use width,thickness,projection for each envelope. Repeat to compare.')
    args = parser.parse_args()
    destination = args.output_dir.resolve()
    if not any(destination.is_relative_to(path.resolve()) for path in LOCAL_OUTPUTS):
        parser.error('Fitted routes must stay under private/ or build/')
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    if catalog['revision'] != 'C1':
        raise ValueError('This worksheet describes the C1 stock plug-in lighting')
    reg = assembly()
    links = plan(reg, catalog)
    report = dict(schemaVersion=1, revision='C1', units='mm', physicalAcceptance='pending',
                  modeledWristAnglesDegrees=list(WRIST_ANGLES), links=links,
                  limits=['Port centers are estimated from stock envelopes and service metadata.',
                          'Polylines represent routing guides. Cable curvature, cloth and hand access are unmodeled.',
                          'At each wrist station the line-to-print lower bound subtracts half the probe spacing.',
                          'All links screen nominal centerline crossings. No cable radius or bend is modeled.',
                          'No plug, flex, power, temperature, wear or egress approval follows from route length.'])
    if args.usb_fit:
        from chest_cutoff import connector_access
        report['usbService']=connector_access(reg,args.usb_fit)
    scratch = ROOT / 'build'
    scratch.mkdir(exist_ok=True)
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='c1-plug-lights-', dir=scratch) as temp:
        staging = Path(temp)
        write_packet(reg, report, staging / 'Harness.pdf')
        (staging / 'Harness.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
        for filename in ('Harness.pdf', 'Harness.json'):
            (staging / filename).replace(destination / filename)
    print(f"{sum(link['withinStock'] for link in links)}/{len(links)} guided paths within nominal stock after service reserve")
    print(f"{sum(bool(link['nominalMeshCrossings']) for link in links)} nominal centerlines cross rigid print meshes")
    return int(any(needs_review(link) for link in links))


if __name__ == '__main__':
    raise SystemExit(main())
