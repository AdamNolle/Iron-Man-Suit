"""Generate the private rear-carrier sewing, rigging and fit worksheet."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys

import numpy as np
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph
from scipy.spatial import ConvexHull


ROOT = Path(__file__).resolve().parents[2]
WORKSHOP = ROOT / 'private' / 'Workshop'
sys.path.insert(0, str(ROOT / 'cad' / 'suit'))
from assembly import assembly, movement
from controls import route
import entry


@dataclass(frozen=True)
class Cut:
    key: str
    item: str
    qty: int
    stock: str
    routed: float
    extra: int
    comment: str

    @property
    def blank(self):
        return 5 * math.ceil((self.routed + self.extra) / 5)


@dataclass(frozen=True)
class Side:
    letter: str
    front: np.ndarray
    side: np.ndarray
    shoulder: np.ndarray
    fixed_top: np.ndarray
    fixed_low: np.ndarray
    moving_top: np.ndarray
    moving_low: np.ndarray
    open_tab: np.ndarray
    close_tab: np.ndarray
    release: np.ndarray
    dock: np.ndarray
    pivot: np.ndarray
    stop_fixed: np.ndarray
    stop_moving: np.ndarray
    stop_open: np.ndarray
    guard: tuple[int, int]
    pulls: tuple[tuple[float, float, float], ...]
    cuts: tuple[Cut, ...]


def length(points):
    array = np.asarray(points)
    return float(np.linalg.norm(np.diff(array, axis=0), axis=1).sum())


def at(mesh, height):
    center = mesh.bounds.mean(axis=0)
    center[2] = mesh.bounds[0, 2] + (mesh.bounds[1, 2] - mesh.bounds[0, 2]) * height
    return center


def apply(matrix, point):
    return (matrix @ np.r_[point, 1])[:3]


def around(center, sign, x, y, z):
    return np.asarray(center) + (x * sign, y, z)


def near_mount(reg, survey, key, point=None):
    mesh = reg.parts[key].mesh
    points = [np.array(row['point'], dtype=float) for row in survey.get(key, {}).get('pads', [])]
    points = [p for p in points if np.all(p >= mesh.bounds[0] - 1)
              and np.all(p <= mesh.bounds[1] + 1)] or [mesh.bounds.mean(axis=0)]
    if point is None:
        return max(points, key=lambda p: p[2])
    return min(points, key=lambda p: np.linalg.norm(p - point))


def stock_bridge(reg):
    dock_path = WORKSHOP / 'Dock.csv'
    put_in_front = min(float(mesh.bounds[0, 1]) for _, mesh in entry.dock_installation(reg)) - 45
    if dock_path.is_file():
        with dock_path.open(newline='', encoding='utf-8-sig') as stream:
            for row in csv.reader(stream):
                if row and row[0] == 'Bearing surface at rest':
                    return put_in_front, float(row[3].split()[0]) + entry.DROP
    return put_in_front, 5 * round((reg.fit.reactor - 88 - entry.DROP) / 5) + entry.DROP


def side_plan(reg, survey, sign, letter, dock_datum):
    f = reg.fit
    def p(code):
        return reg.parts[f'C-{code}-{letter}']

    front = near_mount(reg, survey, p('C04').id, p('G52').mesh.bounds.mean(axis=0))
    side = near_mount(reg, survey, p('G40').id, p('G43').mesh.bounds.mean(axis=0))
    approach = near_mount(reg, survey, p('C02').id, front)
    shoulder = near_mount(reg, survey, p('C05').id)
    fixed_top, fixed_low = at(p('G01').mesh, .78), at(p('G01').mesh, .24)
    moving_top, moving_low = at(p('G02').mesh, .78), at(p('G02').mesh, .24)
    open_tab, close_tab = at(p('G51').mesh, .5), at(p('G52').mesh, .5)
    release = at(p('G53').mesh, .5)
    dock = np.array((155 * sign, dock_datum[0] - 46, dock_datum[1]))
    pivot = np.array((sign * f.pivot[0], f.pivot[1], f.pivot[2]))

    # The endpoints refer to soft anchor extensions from each side of the joint.
    # Physically route beside the pinch plane and adjust on the empty open carrier.
    stop_fixed = around(pivot, sign, -15, -55, -35)
    stop_moving = around(pivot, sign, -72, 0, -35)
    angles = np.linspace(0, f.a['rear_open_degrees'], 49)
    sampled = [apply(movement(reg, p('G02'), angle), stop_moving) for angle in angles]
    stop_lengths = [np.linalg.norm(point - stop_fixed) for point in sampled]
    if not all(a <= b + .001 for a, b in zip(stop_lengths, stop_lengths[1:])):
        raise ValueError('The stop anchor sketch needs a fresh travel study for this hinge opening')

    guard_mesh = p('G44').mesh
    boundary = float(guard_mesh.extents[2])
    guard = (math.ceil((max(stop_lengths) + 55) / 5) * 5, math.ceil((boundary + 36) / 5) * 5)

    cuts = [
        Cut('R1', 'Shoulder riser', 1, '50 mm polyester webbing', length((release, approach, shoulder, fixed_top)), 200,
            'Two 50 mm turns plus 100 mm setup/slider tail.'),
        Cut('R2', 'Red buckle fixed landing', 1, '50 mm polyester webbing', length((front, release)), 120,
            'Two 50 mm turns plus 20 mm handling.'),
        Cut('R3', 'Fixed underarm sling tie', 1, '25 mm polyester webbing', length((front, side, fixed_low)), 180,
            'Two 50 mm turns plus 80 mm for adjustment.'),
        Cut('R4', 'Rail capture tabs, top/bottom', 2, '25 mm polyester webbing', max(p('G01').mesh.extents[:2]) * 2 + 30, 100,
            'Envelope for an unloaded mock wrap. Keep clear of pins and roller.'),
        Cut('R5', 'Moving liner capture tabs', 2, '25 mm polyester webbing', max(p('G02').mesh.extents[:2]) * 2 + 30, 100,
            'Same wing only; replace after any fabric fray.'),
        Cut('R6', 'Front waist peel tail', 1, '25 mm polyester webbing', length((front, side)), 115,
            'Seam turn and 70 mm loose end for fitting.'),
        Cut('R7', 'Open travel stop', 1, '25 mm nonelastic polyester', float(stop_lengths[-1]), 160,
            'Two turnbacks and 60 mm at the adjuster. Set bearing length at the open stop on the fixture.'),
        Cut('R8', 'Dock shoe tether', 1, '50 mm polyester webbing', length((release, dock)), 145,
            'Two 50 mm turns and 45 mm local fit/seat allowance.'),
        Cut('R9', 'Red tactile squeeze surround', 1, '50 mm red webbing or twill', 85, 35,
            'Mount behind release. Both squeeze ears stay exposed.'),
        Cut('R10', 'Tail keepers', 3, '25 mm soft elastic', 65, 25,
            'Close over folded excess. One keeper per separate tail.'),
    ]

    pulls = []
    for key, opening in (('O', True), ('C', False)):
        routed = [route(f, opening, angle) for angle in angles]
        active = [row.length for row in routed]
        fixed = length(routed[0].sleeve)
        lead = length(routed[0].tail) + 6
        stroke = max(active) - min(active)
        pulls.append((fixed, min(active), max(active)))
        cuts.extend((
            Cut(key + '1', ('OPEN' if opening else 'CLOSE') + ' moving cord', 1, '2 mm low-stretch braided cord',
                max(active) + fixed + lead, 150, f'Includes {lead:.1f} mm to the parked tab. Add two 50 mm terminations and 50 mm fitting reserve.'),
            Cut(key + '2', ('OPEN' if opening else 'CLOSE') + ' fixed sleeve', 1, 'Separate fabric or smooth cord sheath',
                fixed, 40, '20 mm folding at each fixed end. Never extend over the moving roller throat.'),
        ))
        if stroke <= 0 or min(row.bend for row in routed) <= 0:
            raise ValueError('The cord path did not produce a valid travel sample')

    return Side(letter, front, side, shoulder, fixed_top, fixed_low, moving_top, moving_low, open_tab, close_tab,
                release, dock, pivot, stop_fixed, stop_moving, sampled[-1], guard, tuple(pulls), tuple(cuts))


INK = HexColor('#16293b')
MUTED = HexColor('#425b6e')
RULE = HexColor('#aebbc6')
TINT = HexColor('#f0f4f7')
PANEL = HexColor('#edf0f2')
PANEL_EDGE = HexColor('#b8c4cc')
TEAL = HexColor('#076e68')
RED = HexColor('#a32632')
AMBER = HexColor('#97631b')
SLATE = HexColor('#465a6a')
PURPLE = HexColor('#6f4a8e')
LEFT = 42
INSIDE = 528


class CarrierPDF:
    def __init__(self, out, reg, sides, revision):
        self.c = Canvas(str(out), pagesize=letter, invariant=1)
        self.c.setTitle('Rear-entry torso carrier fitting worksheets')
        self.c.setAuthor('Mark 43 and Mark 46 costume build')
        self.reg = reg
        self.sides = sides
        self.revision = revision
        self.page = 0

    def text(self, x, y, value, size=9.4, bold=False, color=INK):
        self.c.setFillColor(color)
        self.c.setFont('Helvetica-Bold' if bold else 'Helvetica', size)
        self.c.drawString(x, y, str(value))

    def paragraph(self, x, y, string, width=INSIDE, *, size=9.6):
        style = ParagraphStyle('body', fontName='Helvetica', fontSize=size, leading=size * 1.35,
                               textColor=INK, spaceBefore=0, spaceAfter=0)
        text = Paragraph(string, style)
        _, height = text.wrap(width, 792)
        text.drawOn(self.c, x, y - height)
        return y - height

    def line(self, x, y, end_x, end_y, color=RULE, width=0.65, dashed=False):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(width)
        self.c.setDash(4, 3) if dashed else self.c.setDash()
        self.c.line(x, y, end_x, end_y)
        self.c.setDash()

    def polyline(self, points, color, width=2.4, dashed=False):
        for a, b in zip(points, points[1:]):
            self.line(*a, *b, color=color, width=width, dashed=dashed)

    def box(self, x, y, width, height, *, fill=None, edge=RULE):
        if fill is not None:
            self.c.setFillColor(fill)
        self.c.setStrokeColor(edge)
        self.c.setLineWidth(.65)
        self.c.rect(x, y, width, height, stroke=1, fill=fill is not None)

    def start(self, title, subtitle):
        self.page += 1
        self.c.setFillColor(INK)
        self.c.rect(0, 784, 612, 8, stroke=0, fill=1)
        self.text(LEFT, 753, 'REAR-ENTRY CARRIER  /  MARK 43 + MARK 46', 9.4, True, TEAL)
        self.text(398, 753, 'PRIVATE FITTED WORKSHEET', 8.5, True, MUTED)
        self.text(LEFT, 716, title, 28, True)
        self.text(LEFT, 693, subtitle, 10, color=MUTED)
        self.line(LEFT, 678, 570, 678)

    def finish(self):
        self.line(LEFT, 40, 570, 40)
        self.text(LEFT, 25, f'LOCAL CAD {self.revision}  /  MILLIMETERS  /  BENCH THEN HELPER FIT', 8, True, MUTED)
        self.text(548, 25, f'{self.page} / 7', 8, True, MUTED)
        self.c.showPage()

    def legend(self, y, items, step=175):
        for index, (color, label) in enumerate(items):
            x = LEFT + index % 3 * step
            height = y - 22 * (index // 3)
            self.line(x, height + 3, x + 15, height + 3, color, 3)
            self.text(x + 21, height, label, 9, True)

    def dot(self, point, label, color):
        x, y = point
        self.c.setFillColor(color)
        self.c.circle(x, y, 7.0, stroke=0, fill=1)
        self.c.setFont('Helvetica-Bold', 7.5)
        self.c.setFillColor(white)
        self.c.drawCentredString(x, y - 2.7, label)

    def shape(self, key, to_screen, axes=(0, 2), transform=None):
        mesh = self.reg.parts[key].mesh
        if transform is not None:
            mesh = mesh.copy().apply_transform(transform)
        verts = mesh.vertices[:, axes]
        boundary = verts[ConvexHull(verts).vertices]
        path = self.c.beginPath()
        path.moveTo(*to_screen(boundary[0]))
        for vertex in boundary[1:]:
            path.lineTo(*to_screen(vertex))
        path.close()
        self.c.setFillColor(PANEL)
        self.c.setStrokeColor(PANEL_EDGE)
        self.c.setLineWidth(.7)
        self.c.drawPath(path, fill=1, stroke=1)

    def scale_bar(self, y, fraction, label):
        x = LEFT + 2
        span = 100 * mm * fraction
        self.line(x, y, x + span, y, INK, 1.2)
        self.line(x, y - 4, x, y + 4, INK)
        self.line(x + span / 2, y - 3, x + span / 2, y + 3, INK)
        self.line(x + span, y - 4, x + span, y + 4, INK)
        self.text(x + span + 10, y - 3, label, 8, True)

    def front_view(self):
        self.start('Front carrier layout', 'Scaled local CAD locator. Transfer to the padded carrier during a helper fit.')
        scale = mm / 4
        z_base = min(side.open_tab[2] for side in self.sides) - 35
        project = lambda point: (306 + point[0] * scale, 267 + (point[1] - z_base) * scale)
        onto = lambda point: project(point[[0, 2]])
        self.text(LEFT, 651, 'WEARER RIGHT', 8.5, True, MUTED)
        self.text(480, 651, 'WEARER LEFT', 8.5, True, MUTED)
        self.line(306, 260, 306, 627, RULE, .5, True)
        self.shape('C-C01', project)
        for side in self.sides:
            for code in ('C04', 'C02', 'C05', 'G40'):
                self.shape(f'C-{code}-{side.letter}', project)
        for side in self.sides:
            self.polyline([onto(p) for p in (side.release, side.shoulder, side.fixed_top)], TEAL)
            self.polyline([onto(p) for p in (side.front, side.side, side.fixed_low)], PURPLE, 2.2, True)
            self.polyline([onto(side.release), onto(side.dock)], TEAL, 1.7, True)
            self.dot(onto(side.release), 'R', RED)
            self.dot(onto(at(self.reg.parts[f'C-G54-{side.letter}'].mesh, .5)), 'P', PURPLE)
            self.dot(onto(side.open_tab), 'O', AMBER)
            self.dot(onto(side.close_tab), 'C', SLATE)
            self.dot(onto(side.dock), 'D', TEAL)
        self.scale_bar(230, .25, '100 mm in model  /  front elevation 1:4')
        self.legend(193, ((TEAL, 'Shoulder load and dock'), (RED, 'Emergency squeeze'), (PURPLE, 'Lower peel'),
                          (AMBER, 'Ribbed OPEN cord'), (SLATE, 'Smooth CLOSE cord')))
        self.paragraph(LEFT, 139, 'Mount the red emergency squeezes on the two front risers, clear of both cord handles '
                       'and above the lower peel tabs. Put the red patch behind the actual buckle. Keep the ears visible '
                       'and reachable with gloves. Set the shoulders before adjusting side restraints. Leave room for breathing '
                       'and for the front shell to move away when the releases are used.', size=9.1)
        self.finish()

    def back_view(self):
        self.start('Rear rail and stop layout', 'The sides are independent. Keep the hinge opening and control routes clear.')
        scale = mm / 4
        z_base = min(side.fixed_low[2] for side in self.sides) - 55
        project = lambda point: (306 - point[0] * scale, 369 + (point[1] - z_base) * scale)
        onto = lambda point: project(point[[0, 2]])
        self.text(LEFT, 650, 'WEARER LEFT', 8.5, True, MUTED)
        self.text(474, 650, 'WEARER RIGHT', 8.5, True, MUTED)
        for side in self.sides:
            for code in ('B01', 'B02', 'G43', 'G44'):
                key = f'C-{code}-{side.letter}'
                if key in self.reg.parts:
                    self.shape(key, project)
            self.polyline([onto(side.fixed_low), onto(side.fixed_top)], TEAL, 3)
            self.polyline([onto(side.moving_low), onto(side.moving_top)], SLATE, 2, True)
            self.dot(onto(side.stop_fixed), 'S', PURPLE)
        self.scale_bar(344, .25, '100 mm in model  /  rear elevation 1:4')

        self.text(LEFT, 306, 'LEFT HINGE, PLAN AT STOP LEVEL', 10, True)
        s = next(side for side in self.sides if side.letter == 'L')
        plan = lambda p: (206 + (p[0] - s.pivot[0]) * mm / 2, 185 + (p[1] - s.pivot[1]) * mm / 2)
        hinge = plan(s.pivot)
        self.line(*hinge, *plan(s.stop_moving), SLATE, 2, True)
        self.line(*hinge, *plan(s.stop_open), SLATE, 3)
        self.line(*plan(s.stop_fixed), *plan(s.stop_open), PURPLE, 3)
        self.line(*plan(s.stop_fixed), *plan(s.stop_moving), PURPLE, 1.6, True)
        self.dot(hinge, 'H', INK)
        self.dot(plan(s.stop_fixed), 'F', PURPLE)
        self.dot(plan(s.stop_moving), 'C', SLATE)
        self.dot(plan(s.stop_open), 'O', TEAL)
        self.paragraph(365, 288, '<b>H</b> fixed hinge axis<br/><b>F</b> stationary sling anchor<br/>'
                       '<b>C</b> moving anchor closed<br/><b>O</b> moving anchor open<br/><br/>'
                       'Set the stop with the leaf supported. Dashed lines show the closed reference. '
                       'The loose stop folds into its own soft keeper.', 198, size=9)
        self.scale_bar(81, .5, '100 mm in model  /  hinge plan 1:2')
        self.finish()

    def instructions(self):
        self.start('Sew and attach the carrier', 'Work on the soft harness and empty armor before fitting it to the wearer.')
        stages = (
            ('1. Lay out the two risers', 'Set each 50 mm low-stretch polyester riser against the padded shoulder path. '
             'Pad the shoulder and underarm with removable spacer mesh. The structural webbing runs from the front '
             'buckle to the fixed rail sling. Keep the separate hip belt adjustable with at least 150 mm of usable '
             'tail on each side until the wearer remeasures. Use the seated waist cell for fit review. Set final belt '
             'length from the actual belt try-on. Keep the throat free.'),
            ('2. Locate the four rail captures per side', 'Fit two removable wraps on the stationary backing and '
             'two on the moving door liner. Use the prepared rail or backing seats and keep both exposed ends, '
             'barrels, axles and control guides free. Put soft isolation under stock clamps. Mount the shell '
             'with load-spreading sewn loops or broad pads at verified locations rather than drilling the survey dots.'),
            ('3. Fit actual front emergency buckles', 'Use two compatible 50 mm side-squeeze buckles. Sew the fixed end '
             'to folded reinforced front webbing. Thread the adjustable side as its maker shows and add a soft folded '
             'end stop after fitting. Pad the hardware against the wearer. Put a visible red textile surround '
             'behind each release without covering either squeeze ear. The red pulls on the lower peel patches '
             'act separately. Keep both gloves able to reach both sides.'),
            ('4. Fit guards and nonelastic stops', 'Sew a lined hinge guard to its stationary textile backing. '
             'Let its rounded soft edge slide over the moving lining. Put a light peel-away keeper only where it '
             'stays out of the joint. Keep the fabric clear of the stop, roller and cord while closing. Fit each '
             'stop independently with the leaf held at the marked opening. Witness-mark the adjustment.'),
            ('5. Attach the dock shoes', 'Use two separate front tethers sewn to the risers and enclosing a smooth '
             'rounded insert. Cover seams and all insert edges with soft cloth. Both feet of the textile interface '
             'should settle onto the dock seats together. Keep the pads and webbing away from the reactor lens. '
             'Confirm the shoes lift clear and then stow flat before walking.'),
            ('6. Sew then proof-test the assemblies', 'Practice on identical scraps. Use durable bonded polyester '
             'thread and match the needle to the actual layers. Use a perimeter and crossing stitch pattern on '
             'reinforced long overlaps. Leave generous turnbacks at hardware and seal cut edges away from the wearer. '
             'Inspect both faces and test the finished seams and attachments on a fixture before putting weight on them.'),
        )
        top = 653
        for heading, body in stages:
            self.text(LEFT, top, heading, 12, True, TEAL)
            top = self.paragraph(LEFT, top - 9, body) - 22
        self.finish()

    def table(self, y, headings, widths, rows, height=31):
        self.box(LEFT, y - 22, INSIDE, 22, fill=INK, edge=INK)
        x = LEFT
        for title, width in zip(headings, widths):
            self.text(x + 7, y - 14, title, 8, True, white)
            x += width
        y -= 22
        for index, row in enumerate(rows):
            if index % 2 == 0:
                self.box(LEFT, y - height, INSIDE, height, fill=TINT, edge=TINT)
            x = LEFT
            for item, width in zip(row, widths):
                if item is None:
                    self.line(x + 7, y - height + 7, x + width - 7, y - height + 7)
                else:
                    bottom = self.paragraph(x + 7, y - 6, str(item), width - 14, size=8.25)
                    if bottom < y - height + 2:
                        raise ValueError('A worksheet row needs more height')
                x += width
            self.line(LEFT, y - height, 570, y - height)
            y -= height
        return y

    def cut_sheet(self):
        self.start('Webbing and textile cut sheet', 'Starter lengths include turnbacks and fitting allowance. String-check before cutting.')
        planned = {side.letter: {cut.key: cut for cut in side.cuts} for side in self.sides}
        rows = []
        for i in range(1, 11):
            tag = f'R{i}'
            a, b = planned['L'][tag], planned['R'][tag]
            rows.append((tag, f'<b>{a.item}</b><br/>{a.stock}', a.qty, f'{a.blank}', f'{b.blank}', None, None))
        y = self.table(651, ('ID', 'STOCK / FUNCTION', 'EA / SIDE', 'L PLAN', 'R PLAN', 'L CUT', 'R CUT'),
                       (39, 211, 57, 55, 55, 56, 55), rows, 32)
        self.text(LEFT, y - 24, 'Guard blanks and replaceable backing', 12, True, TEAL)
        row = next(side for side in self.sides if side.letter == 'L')
        other = next(side for side in self.sides if side.letter == 'R')
        y = self.table(y - 36, ('ITEM', 'LEFT PLAN', 'RIGHT PLAN', 'L / R CUT OR NOTES'), (194, 104, 104, 126),
                       [('Guard face and liner, each', ' x '.join(map(str, row.guard)), ' x '.join(map(str, other.guard)), None),
                        ('Hook-and-loop peel patches', '2 × 50 mm', '2 × 50 mm', None)], 27)
        self.paragraph(LEFT, y - 12, 'Record real lengths in the blank spaces and note the change. Measure the loaded '
                       'path with string and the actual buckle already in place. Keep seam returns and working tail '
                       'out of the fitted span. Transfer seam lines onto the padded textile, not the armor.', size=9)
        self.finish()

    def controls(self):
        opened = self.reg.fit.a['rear_open_degrees']
        self.start('Cord and stop adjustment', 'Use four separate paths. The cord lengths carry motion, and the stops set travel.')
        rows = []
        for side in self.sides:
            for index, code in enumerate(('O', 'C')):
                part = next(cut for cut in side.cuts if cut.key == code + '1')
                sleeve = next(cut for cut in side.cuts if cut.key == code + '2')
                _, minimum, maximum = side.pulls[index]
                rows.append((side.letter, 'OPEN, ribbed' if index == 0 else 'CLOSE, smooth', part.blank,
                             sleeve.blank, f'{maximum - minimum:.1f}', None))
        y = self.table(652, ('SIDE', 'ACTION', 'CORD CUT', 'SLEEVE CUT', 'STROKE MM', 'REAL CUT'),
                       (49, 139, 76, 83, 86, 95), rows, 25)
        t = self.paragraph(LEFT, y - 13, '<b>Lay routes independently.</b> Thread amber ribbed OPEN and smooth dark CLOSE '
            'through their corresponding horn, guide, roller and fabric channel. The open and close sleeves end on fixed '
            'backing and remain free of the moving horn. Start with generous service ends. Avoid knot tails next to axles, '
            'belt clips and rear latch paths. Use soft keepers for loose ends.')
        t = self.paragraph(LEFT, t - 11, '<b>Set the two stops on the stand.</b> Support each bare leaf and open it to '
            f'{opened:g} degrees, using the measured rear-opening fixture mark. Take up the woven stop until it begins '
            'to bear without forcing the hinge. Witness-mark the setting on both tails, then repeat after cycling. '
            'The marks and formula lengths are references for the physical setting.')
        self.text(LEFT, t - 24, 'Stop and guard fit results', 12, True, TEAL)
        y = self.table(t - 34, ('CHECK', 'LEFT', 'RIGHT'), (240, 144, 144),
                       [('Open stop angle / measured span', None, None), ('Guard floats clear of hinge', None, None),
                        ('OPEN / CLOSE line movement', None, None), ('No free loop near rotor or release', None, None)], 25)
        self.paragraph(LEFT, y - 13, 'Before wearing, run the complete sequence with the shell supported and the real '
                       'guard in place. Discontinue fitting if a cord crosses or traps the other action, hides a buckle, '
                       'or drags the hinge guard into the joint.', size=9)
        self.finish()

    def template(self):
        self.start('Actual-size sewing guides', 'Print this page at Actual size / 100%. Verify the 100 mm scale before tracing.')
        for x, title, width in ((68, '50 mm riser overlap', 50), (328, '25 mm tab overlap', 25)):
            self.text(x, 638, title, 11, True, TEAL)
            bottom = 462
            span = 55 * mm
            w = width * mm
            self.box(x, bottom, w, span, edge=INK)
            self.box(x + 4 * mm, bottom + 5 * mm, w - 8 * mm, span - 10 * mm, edge=TEAL)
            self.line(x + 4 * mm, bottom + 5 * mm, x + w - 4 * mm, bottom + span - 5 * mm, TEAL, .7, True)
            self.line(x + 4 * mm, bottom + span - 5 * mm, x + w - 4 * mm, bottom + 5 * mm, TEAL, .7, True)
        self.paragraph(LEFT, 443, 'These are stitch-location guides for reinforced webbing overlaps. Adapt thread, needle '
                      'and return length to the purchased hardware and checked seam construction. Trace through paper with '
                      'the material held flat; no shell drilling is specified.', size=8.9)
        self.text(69, 379, 'Dock landing shoe pocket', 11, True, TEAL)
        x, y = 69, 114
        self.box(x, y, 77 * mm, 82 * mm, edge=INK)
        self.box(x + 8 * mm, y + 8 * mm, 61 * mm, 66 * mm, edge=TEAL)
        self.box(x + 11 * mm, y + 11 * mm, 55 * mm, 60 * mm, edge=RULE)
        self.paragraph(330, 349, '<b>Outer line</b> fabric blank, cut two per side.<br/><br/>'
                      '<b>Teal line</b> stitch line with 8 mm seam allowance.<br/><br/>'
                      '<b>Inner line</b> 55 x 60 mm stock insert. Round its corners and pad the faces. '
                      'Sew the tether through a separate reinforced pocket seam. Close the pocket after the test insertion.',
                      220, size=9)
        self.scale_bar(76, 1, '100 mm  /  actual size 1:1')
        self.finish()

    def release_checks(self):
        self.start('Adjustment and release trial', 'Use a helper and a level anchored stand before trying the transfers solo.')
        lines = (
            ('Bench load and stability', 'Support the actual bare torso away from the wearer. Use matching ballast in the '
             'same positions and test the stop, guards, risers and shoes. Check for sliding adjustment, a seam opening, '
             'strap migration onto the throat, shell pressure or sudden release.'),
            ('Normal dressing sequence', 'With the rear leaves held open, enter the lowered dock. Set straps with the '
             'wearer supported by the floor. Lift clear of both shoes, step clear and stow the soft tethers. '
             'Close the leaves independently while keeping arms and fabric clear. Recheck breathing, reach and balance.'),
            ('Ready the emergency escape', 'Turn off the lighting if fitted. Have the helper support the front and '
             'rear shell weight. Squeeze either red release first, then the other; pull the two lower emergency peel tabs '
             'if needed. Move the separated front shell away and step clear. Practice without relying on a cord, hinge power or voice command.'),
            ('Loaded release and snag check', 'With a helper and representative armor weight, operate both red releases '
             'from standing and seated with gloves. Confirm the released front can move away and that lower seams peel '
             'cleanly without pulling any cord. Revise if a release cannot work within comfortable reach and load.'),
            ('Repeat on the two variants', 'Run the exact sequence with each bare torso, with every guard fitted. Check '
             'front-release reach separately from OPEN/CLOSE reach. Practice keeping feet clear and stepping away '
             'without using the stand for support. Record the last verified strap settings privately.'),
        )
        top = 650
        for heading, text in lines:
            self.box(LEFT, top - 10, 10, 10, edge=TEAL)
            top = self.paragraph(LEFT + 19, top + 1, f'<b>{heading}.</b> {text}', INSIDE - 19) - 17
        for title in ('Bench mass and date', 'Mark 43 fit / helper outcome', 'Mark 46 fit / helper outcome', 'Rework before next trial'):
            self.text(LEFT, top, title, 9, True)
            self.line(222, top - 2, 570, top - 2)
            top -= 21
        self.paragraph(LEFT, top - 8, 'Prototype textile and manual release checks only. Moving 3D geometry does not '
                       'establish seam strength, stop durability, loaded force, control accessibility or a safe automatic release threshold.', size=8.6)
        self.finish()

    def save(self):
        for page in (self.front_view, self.back_view, self.instructions, self.cut_sheet, self.controls, self.template,
                     self.release_checks):
            page()
        self.c.save()


def write_cuts(path, sides):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('ID', 'Side', 'Function', 'Qty', 'Stock', 'CAD or reference mm', 'Allowance mm', 'Candidate mm',
                         'Measured mm', 'Final cut mm', 'Notes'))
        for side in sides:
            for item in side.cuts:
                writer.writerow((item.key, side.letter, item.item, item.qty, item.stock, round(item.routed, 2),
                                 item.extra, item.blank, '', '', item.comment))
            writer.writerow(('G1', side.letter, 'Flexible guard face and lining', 2, 'Nylon fabric with compliant liner',
                             '', '', f'{side.guard[0]} x {side.guard[1]}', '', '', 'Cut a paper trial and trim away from rollers.'))
            writer.writerow(('D1', side.letter, 'Padded dock shoe pocket', 2, 'Fabric with 55 x 60 x 5 rounded insert',
                             '', '', '77 x 82', '', '', 'Two fabric faces per shoe. See the actual-size pattern.'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=WORKSHOP, help='Private Workshop folder for the worksheet and CSV')
    options = parser.parse_args()
    output = options.output.resolve()
    if not output.is_relative_to((ROOT / 'private').resolve()) and not output.is_relative_to((ROOT / 'build').resolve()):
        parser.error('Fitted worksheets may only be written to the ignored private or build folders')
    reg = assembly()
    mounts_path = WORKSHOP / 'mounts.json'
    survey = json.loads(mounts_path.read_text(encoding='utf-8-sig')) if mounts_path.is_file() else {}
    revision = json.loads((WORKSHOP / 'manifest.json').read_text(encoding='utf-8-sig')).get('revision', 'LOCAL')
    dock = stock_bridge(reg)
    sides = [side_plan(reg, survey, 1, 'L', dock), side_plan(reg, survey, -1, 'R', dock)]
    output.mkdir(parents=True, exist_ok=True)
    CarrierPDF(output / 'Carrier.pdf', reg, sides, revision).save()
    write_cuts(output / 'Carrier.csv', sides)
    print('Wrote the seven-page private carrier PDF and its fitted cut sheet.')


if __name__ == '__main__':
    main()
