# /// script
# requires-python = ">=3.11"
# dependencies = ["reportlab==5.2.0"]
# ///
"""Print a blank or locally fitted harness cut sheet and bench worksheet."""

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIVATE = ROOT / 'private'
WORKSHOP = PRIVATE / 'Workshop'
LOCAL_BUILD = ROOT / 'build' / 'electronics'
TRACE_MM = {'C': 50.2, 'L': 45.0, 'R': 26.5}
DATA_LIMIT_MM = 1200
REPEATER_MIN_MM = 30
REPEATER_MAX_MM = 60
AWG22_OHM_PER_M = 0.065
# One added mated pair in each lamp branch. Budget both power contacts together.
BRANCH_CONTACTS_OHM = {'C': 0.10, 'L': 0.20, 'R': 0.20}


@dataclass(frozen=True)
class Run:
    key: str
    route: str
    conductors: str
    allowances: tuple[tuple[str, int], ...]

    @property
    def extra_mm(self):
        return sum(amount for _, amount in self.allowances)


POWER_RUNS = (
    Run('P1', 'USB +5 V to fuse input', '1 red', (('pack removal', 30), ('ends', 20))),
    Run('P2', 'Fuse output to master input', '1 red', (('fuse access', 20), ('ends', 20))),
    Run('P3', 'Master output to J1 pin 2', '1 red', (('case loop', 35), ('belt movement', 25), ('ends', 20))),
    Run('PG', 'USB ground to J1 pin 1', '1 black', (('case loop', 35), ('belt movement', 25), ('pack removal', 30), ('ends', 20))),
    Run('CH0', 'J2 to CHEST waist plug', '3 cores', (('case loop', 35), ('waist plug', 20), ('ends', 20))),
    Run('CH1', 'CHEST waist plug to chest pod', '3 cores', (('chest service', 35), ('ends', 20))),
    Run('M', 'J5 to mode button', '2 cores', (('case loop', 35), ('belt movement', 25), ('ends', 20))),
)


def arm_runs(side):
    jack = 'J3' if side == 'L' else 'J4'
    return (
        Run(side + '0', f'{jack} to {side}-BELT waist plug', '3 cores',
            (('case loop', 35), ('waist plug', 20), ('ends', 20))),
        Run(side + '1', f'{side}-BELT to {side}-S shoulder plug', '3 cores',
            (('shoulder movement', 45), ('ends', 20))),
        Run(side + '2', f'{side}-S via repeater to {side}-C', '2 through + data',
            (('elbow movement', 50), ('latch access', 15), ('ends', 20))),
        Run(side + '3', f'{side}-C to {side} palm Jewel', '3 cores',
            (('wrist movement', 25), ('palm service', 10), ('ends', 20))),
    )


ARM_RUNS = arm_runs('L') + arm_runs('R')
ALL_RUNS = POWER_RUNS + ARM_RUNS


def center(bounds):
    lower, upper = bounds
    if len(lower) != 3 or len(upper) != 3:
        raise ValueError('A required CAD anchor has invalid bounds')
    if any(type(value) not in (int, float) or not math.isfinite(value) for value in (*lower, *upper)):
        raise ValueError('A required CAD anchor has invalid bounds')
    if any(a > b for a, b in zip(lower, upper)):
        raise ValueError('A required CAD anchor has invalid bounds')
    return tuple((a + b) / 2 for a, b in zip(lower, upper))


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def length(*points):
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def local_point(origin, point, yaw):
    # CAD hardware.py rotates the flat mount upright, then yaws it around body Z.
    x, y, z = point
    cosine = math.cos(math.radians(yaw))
    sine = math.sin(math.radians(yaw))
    return (origin[0] + x * cosine + z * sine,
            origin[1] + x * sine - z * cosine,
            origin[2] + y)


def read_bounds(path):
    manifest = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(manifest, dict) or manifest.get('units') != 'mm':
        raise ValueError('The Workshop manifest must use millimeters')
    parts = manifest.get('parts')
    if not isinstance(parts, list):
        raise ValueError('The Workshop manifest must contain an array of parts')
    return {part['id']: part['bounds'] for part in parts
            if isinstance(part, dict) and part.get('mark') == 'Common' and 'id' in part and 'bounds' in part}


def cad_paths(bounds):
    if not {'C-R04', 'C-R05', 'C-R06'}.issubset(bounds):
        raise ValueError('This harness requires the independent B4 shirt light pod (C-R04 through C-R06)')

    def where(part):
        return center(bounds[part])

    board = where('C-Q04')
    board_origin = local_point(board, (0, 0, -9.8), 49)
    pack = where('C-Q05')
    master = where('C-Q07')
    button = where('C-Q08')
    chest = where('C-R04')

    # Position the midpoint of each KiCad connector in the enclosure frame.
    headers = {
        'J1': (13.18, 8.0, (-29, 35.5, 34)),
        'J2': (31.5, 9.5, (-11, 35.5, 34)),
        'J3': (48.5, 9.5, (6, 35.5, 34)),
        'J4': (65.5, 9.5, (23, 35.5, 34)),
        'J5': (76.25, 10.7, (50.5, 16.8, 34)),
    }
    inner = {}
    exit_point = {}
    for jack, (x, y, slot) in headers.items():
        plug_x, plug_y = x - 42.5, 27.5 - y
        plug = (plug_x, plug_y, 17.5)
        bend = (plug_x, plug_y, 34)
        inner[jack] = length(plug, bend, slot)
        exit_point[jack] = local_point(board_origin, slot, 49)

    # Power, mode and PCB-side lamp feeds are on the removable electronics belt.
    # Shoulder runs leave the belt on independent undersuit channels.
    apron_top = max(bounds[id][1][2] for id in ('C-P01', 'C-P02', 'C-P09', 'C-P10'))
    apron_front = min(bounds[id][0][1] for id in ('C-P01', 'C-P02', 'C-P09', 'C-P10'))
    belt_z = apron_top + 40
    belt_y = apron_front + 26
    belt_waypoints = ((pack[0] * 0.72, belt_y + 18, belt_z), (0, belt_y, belt_z),
                      (board[0] * 0.72, belt_y + 18, belt_z))

    # The USB lead is a placeholder at the pouch exit. Confirm its face with the real bank.
    usb = local_point(pack, (0, 31.5, 10), -49)
    fuse = local_point(usb, (-15, 27, 14), -49)
    # A single front-left service row makes all three plugs accessible seated.
    chest_tab = (64, belt_y + 12, belt_z + 18)
    left_tab = (102, belt_y + 12, belt_z + 18)
    right_tab = (21, belt_y + 12, belt_z + 18)

    routes = {
        'P1': length(usb, fuse),
        'P2': length(fuse, master),
        'P3': length(master, *belt_waypoints, exit_point['J1']) + inner['J1'],
        'PG': length(usb, *belt_waypoints, exit_point['J1']) + inner['J1'],
        'CH0': length(exit_point['J2'], belt_waypoints[2], chest_tab) + inner['J2'],
        'CH1': length(chest_tab, (chest_tab[0], chest[1] + 12, chest[2] - 55), chest),
        'M': length(button, *belt_waypoints, exit_point['J5']) + inner['J5'],
    }

    for side, jack, tab in (('L', 'J3', left_tab), ('R', 'J4', right_tab)):
        shoulder = where('C-S01-' + side)
        elbow = where('C-E01-' + side)
        palm = where('C-D13-' + side)
        # Coupler anchors stand forward of the shell center, on soft supports.
        upper = lerp(shoulder, elbow, 0.17)
        cuff = lerp(elbow, palm, 0.76)
        shoulder_link = (upper[0], upper[1] - 30, upper[2])
        cuff_link = (cuff[0], cuff[1] - 27, cuff[2])
        front_elbow = (elbow[0], elbow[1] - 34, elbow[2])
        # Start inboard of the shoulder release. Follow the undersuit toward the
        # arm with the breakout at the outer front shoulder, clear of the shell.
        release = where('C-G53-' + side)
        sign = 1 if shoulder[0] > 0 else -1
        upper_guide = (sign * (abs(release[0]) - 82), release[1] + 3, release[2] + 87)
        shoulder_strap = (shoulder[0] * 0.88, shoulder[1] - 22, shoulder[2] + 12)
        repeater_id = next((part for part in (f'C-X03-{side}', f'C-X01-{side}') if part in bounds), None)
        if repeater_id is not None:
            repeater = where(repeater_id)
            front_shoulder = (shoulder[0], shoulder[1] - 30, shoulder[2] + 4)
            offset = math.dist(repeater, front_shoulder)
            shoulder_link = lerp(repeater, front_shoulder, min(55 / max(offset, 1), 1))
            extension = (shoulder_link, repeater, front_elbow, cuff_link)
        else:
            extension = (shoulder_link, front_elbow, cuff_link)
        belt_run = (exit_point[jack], belt_waypoints[2])
        routes[side + '0'] = length(*belt_run, tab) + inner[jack]
        routes[side + '1'] = length(tab, upper_guide, shoulder_strap, shoulder_link)
        routes[side + '2'] = length(*extension)
        routes[side + '3'] = length(cuff_link, palm)

    return routes


def candidates(routes):
    return {run.key: 25 * math.ceil((routes[run.key] + run.extra_mm) / 25) for run in ALL_RUNS}


def planned_drop(length_mm, current, contacts_ohm):
    return current * (2 * AWG22_OHM_PER_M * length_mm / 1000 + contacts_ohm)


def data_links(cuts):
    return {
        'Chest': cuts['CH0'] + cuts['CH1'] + TRACE_MM['C'],
        'Left feed': cuts['L0'] + cuts['L1'] + TRACE_MM['L'] + REPEATER_MAX_MM,
        'Left onward': cuts['L2'] + cuts['L3'] - REPEATER_MIN_MM,
        'Right feed': cuts['R0'] + cuts['R1'] + TRACE_MM['R'] + REPEATER_MAX_MM,
        'Right onward': cuts['R2'] + cuts['R3'] - REPEATER_MIN_MM,
    }


WIDTH, HEIGHT = letter
MARGIN, INSIDE = 42, 528
INK = HexColor('#142338')
MUTED = HexColor('#3d5065')
RULE = HexColor('#a8b6c5')
PALE = HexColor('#f0f4f8')
TEAL = HexColor('#176863')
WARN = HexColor('#8b3d1d')


class Worksheet:
    def __init__(self, path, cuts):
        self.c = Canvas(str(path), pagesize=letter, invariant=1)
        self.c.setTitle('Shared lighting harness cut and bench worksheet')
        self.c.setAuthor('Lighting carrier A0')
        self.cuts = cuts
        self.page = 0

    def text(self, x, y, value, size=10, bold=False, color=INK):
        self.c.setFillColor(color)
        self.c.setFont('Helvetica-Bold' if bold else 'Helvetica', size)
        self.c.drawString(x, y, value)

    def paragraph(self, x, top, value, width=INSIDE, *, size=9.5, color=INK):
        style = ParagraphStyle('body', fontName='Helvetica', fontSize=size, leading=size * 1.34,
                               textColor=color, spaceBefore=0, spaceAfter=0)
        block = Paragraph(value, style)
        _, height = block.wrap(width, HEIGHT)
        block.drawOn(self.c, x, top - height)
        return top - height

    def rule(self, x, y, length, color=RULE):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(0.55)
        self.c.line(x, y, x + length, y)

    def start(self, title, subtitle):
        self.page += 1
        c = self.c
        c.setFillColor(INK)
        c.rect(0, HEIGHT - 8, WIDTH, 8, stroke=0, fill=1)
        self.text(MARGIN, 752, 'SHARED LIGHTING / CARRIER A0', 10, True, TEAL)
        copy = 'PRIVATE CAD PLANNING COPY' if self.cuts is not None else 'BLANK PRINTABLE TEMPLATE'
        c.setFont('Helvetica-Bold', 8)
        c.setFillColor(MUTED)
        c.drawRightString(WIDTH - MARGIN, 752, copy)
        self.text(MARGIN, 716, title, 27, True)
        self.text(MARGIN, 694, subtitle, 10, color=MUTED)
        self.rule(MARGIN, 680, INSIDE)

    def finish(self):
        self.rule(MARGIN, 40, INSIDE)
        self.text(MARGIN, 25, 'MARK 43 + MARK 46   /   MILLIMETERS   /   BENCH PROTOTYPE', 8, True, MUTED)
        self.c.setFont('Helvetica-Bold', 8)
        self.c.setFillColor(MUTED)
        self.c.drawRightString(WIDTH - MARGIN, 25, f'{self.page} / 6')
        self.c.showPage()

    def table(self, top, widths, headings, rows, height=31):
        color = INK
        self.c.setFillColor(color)
        self.c.rect(MARGIN, top - 24, sum(widths), 24, stroke=0, fill=1)
        x = MARGIN
        for width, label in zip(widths, headings):
            self.text(x + 7, top - 15, label, 8, True, white)
            x += width
        y = top - 24
        for index, row in enumerate(rows):
            if index % 2 == 0:
                self.c.setFillColor(PALE)
                self.c.rect(MARGIN, y - height, sum(widths), height, stroke=0, fill=1)
            self.rule(MARGIN, y - height, sum(widths))
            x = MARGIN
            for width, item in zip(widths, row):
                if item is None:
                    self.rule(x + 8, y - height + 7, width - 16)
                else:
                    bottom = self.paragraph(x + 7, y - 6, str(item), width - 14, size=8.6)
                    if bottom < y - height + 2:
                        raise ValueError('Worksheet table cell exceeds layout height')
                x += width
            y -= height
        return y

    def cut_table(self, top, runs):
        rows = []
        for run in runs:
            route = f'{run.route}<br/><font color="#3d5065">{run.conductors}</font>'
            rows.append((f'<b>{run.key}</b>', route, run.extra_mm,
                         self.cuts[run.key] if self.cuts is not None else '-', None, None))
        return self.table(top, (42, 187, 57, 60, 82, 100),
                          ('RUN', 'FROM / TO', 'EXTRA', 'PLAN', 'STRING', 'FINAL CUT'), rows, 32)

    def checkpoint(self, top, title, description):
        self.c.setLineWidth(0.55)
        self.c.setStrokeColor(TEAL)
        self.c.rect(MARGIN, top - 10, 10, 10, stroke=1, fill=0)
        return self.paragraph(MARGIN + 18, top + 1, f'<b>{title}</b> {description}', INSIDE - 18)

    def link(self, y, label, url):
        self.text(MARGIN, y, label, 8.4, False, TEAL)
        width = self.c.stringWidth(label, 'Helvetica', 8.4)
        self.c.linkURL(url, (MARGIN, y - 2, MARGIN + width, y + 8), relative=0, thickness=0)

    def power_page(self):
        self.start('Power, chest and mode cuts', 'Use one sheet per fitted suit or test the shared harness with each shell installed.')
        self.text(MARGIN, 654, 'SUIT  43 / 46', 9, True)
        self.rule(126, 652, 68)
        self.text(210, 654, 'HARNESS REVISION', 9, True)
        self.rule(315, 652, 74)
        self.text(408, 654, 'DATE', 9, True)
        self.rule(441, 652, 129)

        t = self.paragraph(MARGIN, 630,
            '<b>String the real route.</b> Unplug the battery. Put the empty case, belt, shoulder supports and '
            'lamp mounts in place. Use soft cord and dummy or unplugged mating housings. Measure from wire '
            'exit to wire exit through every clip and feed-through. Check standing, sitting, arm reach and '
            'full elbow and wrist travel. Record the longest relaxed route with a helper.')
        t = self.paragraph(MARGIN, t - 8,
            '<b>Start long and trim at dry fit.</b> PLAN rounds a CAD waypoint route plus the listed allowance '
            'up to 25 mm. Use real cord length plus only slack and end work absent from the cord model. '
            'Subtract the usable length of any factory tail already covering that route. Mark the seated '
            'contact or splice before trimming each lead. Write the finished cut per conductor in FINAL CUT.')
        t = self.paragraph(MARGIN, t - 8,
            '<b>Keep the torso free.</b> Put the pack, switches and controller on one removable power belt. '
            'Keep belt wiring and its front-left service row clear of the apron, buckle and rear leaves. '
            'Route CH1 up the undersuit to the B4 chest light pod. The rigid chest lens and trim carry no wiring.')
        y = self.cut_table(t - 12, POWER_RUNS)
        self.paragraph(MARGIN, y - 13,
            '<b>Allowance details in mm.</b> Case 35, belt 25, pack removal 30, fuse access 20, waist plug '
            '20, chest service 35 and ends 20 total per run. The table applies only allowances relevant to each '
            'run. Mount the enclosed fused pigtail by the bank on +5 V and confirm the real USB bend before shortening '
            'P1. PG is a continuous return. Keep it bundled with the loop route even where +5 V passes '
            'through the fuse and switch. Keep USB service access on the left edge of the enclosure.')
        self.finish()

    def arm_page(self):
        self.start('Detachable arm cuts', 'Left and right are always the wearer\'s. Fit and label each extension independently.')
        self.text(MARGIN, 654, 'LEFT ARM', 10, True, TEAL)
        self.text(MARGIN + 97, 654, 'J3  >  L-BELT  >  L-S  >  L-X  >  L-C  >  Left Jewel', 11, True)
        self.text(MARGIN, 630, 'RIGHT ARM', 10, True, TEAL)
        self.text(MARGIN + 97, 630, 'J4  >  R-BELT  >  R-S  >  R-X  >  R-C  >  Right Jewel', 11, True)
        t = self.paragraph(MARGIN, 603,
            '<b>BELT</b> is the front-waist service plug. <b>S</b> is the high-arm plug. <b>X</b> is the dark '
            'repeater 30 to 60 mm down the arm lead. <b>C</b> is the cuff plug. Support both risers on the '
            'undersuit and the extensions on the sleeves. Keep all cable out of the rigid torso, release slots, '
            'buckle fingers and hinge sweeps.')
        t = self.paragraph(MARGIN, t - 7,
            'Run +5 V and GND straight through the shell and tap both for the repeater. Break only the data '
            'wire at X. Pass DIN through 330 ohms and send DOUT toward the Jewel. With power off, release '
            'the cuff for the glove and the shoulder for the arm. Match three cavities by continuity.')
        y = self.cut_table(t - 13, ARM_RUNS)
        y -= 15
        for x, side in ((MARGIN, 'L'), (MARGIN + 273, 'R')):
            self.text(x, y, f'{side}2 data cuts   {side}-S to {side}-X', 8.3, True)
            self.rule(x + 103, y - 2, 38)
            self.text(x + 150, y, f'{side}-X to {side}-C', 8.3, True)
            self.rule(x + 199, y - 2, 55)
        self.paragraph(MARGIN, y - 13,
            'Keep +5 V and GND in one continuous extension, with a tee at X. Reserve a 45 mm shoulder, '
            '50 mm elbow or 25 mm wrist motion loop only on the applicable section.', size=8.8)
        self.finish()

    def bench_page(self):
        self.start('Current and voltage checks', 'Test the full harness on a bench supply and on one 5 V / 2 A bank port.')
        t = self.paragraph(MARGIN, 655,
            '<b>Design estimate.</b> 30 visible pixels at 60 mA each would draw 1.80 A at unrestricted white. '
            'The carrier caps each channel at 48/255 and holds two repeaters dark. Estimated white draw '
            'is 0.34 A plus about 0.03 A pixel idle and up to 0.075 A for logic, or about 0.45 A total. '
            'Keep the 1.5 A inline fuse for upstream fault protection and measure actual current.')
        t = self.paragraph(MARGIN, t - 8,
            '<b>Drop estimate.</b> Planned 22 AWG copper resistance is 0.065 ohm per meter per conductor '
            'including margin. Multiply current by the positive and return lengths times that resistance, '
            'then add the contact allowance times current. Accessory allowances below are design budgets '
            'for both rails together. Each belt plug adds a 0.05 ohm budget, or at most 10 mV '
            'for the chest and 4.5 mV for either palm at the listed planning currents.')
        drop_rows = []
        for label, key, current, contacts in (('Bank to TP1', 'P', 0.60, 0.20),
                                               ('Chest', 'C', 0.20, BRANCH_CONTACTS_OHM['C']),
                                               ('Left palm', 'L', 0.09, BRANCH_CONTACTS_OHM['L']),
                                               ('Right palm', 'R', 0.09, BRANCH_CONTACTS_OHM['R'])):
            if self.cuts is None:
                voltage = '-'
            elif key == 'P':
                sum_mm = sum(self.cuts[s] for s in ('P1', 'P2', 'P3', 'PG'))
                voltage = f'{current * (AWG22_OHM_PER_M * sum_mm / 1000 + contacts):.2f} V'
            else:
                runs = ('CH0', 'CH1') if key == 'C' else tuple(f'{key}{n}' for n in range(4))
                voltage = f'{planned_drop(sum(self.cuts[run] for run in runs), current, contacts):.2f} V'
            drop_rows.append((label, f'{current:.2f} A', f'{contacts:.2f} ohm', voltage, None))
        y = self.table(t - 12, (129, 90, 99, 84, 126),
                       ('PATH', 'MODEL DRAW', 'CONTACT ALLOW.', 'PLAN DROP', 'MEASURED DROP'), drop_rows, 24)

        self.text(MARGIN, y - 25, 'Record stable readings for both sources', 13, True)
        rows = (
            ('J1 input current', 'Below 0.60 A steady', None, None),
            ('Bank loaded output', 'Record for drop calculation', None, None),
            ('TP1 to TP2 at carrier', '4.75 to 5.25 V', None, None),
            ('Chest at local capacitor', 'At least 4.50 V', None, None),
            ('Left repeater at capacitor', 'At least 4.50 V', None, None),
            ('Left palm at local capacitor', 'At least 4.50 V', None, None),
            ('Right repeater at capacitor', 'At least 4.50 V', None, None),
            ('Right palm at local capacitor', 'At least 4.50 V', None, None),
        )
        y = self.table(y - 36, (175, 146, 106, 101),
                       ('POINT', 'ACCEPTANCE', 'BENCH / WHITE', 'BANK / BRIGHTEST'), rows, 24)
        self.paragraph(MARGIN, y - 12,
            'Start from the main build guide. Initial tests use regulated 5 V. Allow 0.30 A for one lamp '
            'and 0.65 A for the combined capped-white bench test. With programming USB disconnected, '
            'use the brightest installed mode for the bank. For measured drop subtract TP1 from the loaded bank '
            'voltage, or subtract the lamp reading from TP1. Use a scope to see brief dips. Keep the '
            'bank removable for charging.', size=9)
        self.finish()

    def signal_page(self):
        self.start('Signal integrity and release', 'Each link targets 1,200 mm or less. Test both signal stages on each arm.')
        plans = data_links(self.cuts) if self.cuts is not None else {}
        rows = []
        for label, link in (('Chest', 'J2 to ring DIN'), ('Left feed', 'J3 to dark L-X DIN'),
                            ('Left onward', 'L-X DOUT to left Jewel DIN'), ('Right feed', 'J4 to dark R-X DIN'),
                            ('Right onward', 'R-X DOUT to right Jewel DIN')):
            value = plans.get(label)
            plan = (f'{value:g}' + ('*' if value > DATA_LIMIT_MM else '')) if value is not None else '-'
            rows.append((f'<b>{label}</b><br/>{link}', plan, None, None))
        y = self.table(655, (199, 85, 106, 138), ('DATA LINK', 'PLAN MM', 'MEASURED MM', 'DIN SCOPE / RESULT'), rows, 32)
        t = self.paragraph(MARGIN, y - 12,
            'PCB traces included in feeds: chest 50.2, left 45.0 and right 26.5 mm. Measure all plugs, '
            'tails and resistor leads as part of the link. The feed assumes the longest '
            '60 mm shoulder stub. The onward estimate uses 30 mm as the shortest stub. A star marks '
            'a planning stretch above target. Re-route a link still over 1,200 mm before cutting.', size=9)
        t = self.checkpoint(t - 13, 'Test each DIN against local GND.',
            'Scope with a short ground lead and both links fully assembled, while flexing the harness. '
            'Look for repeatable pulse timing, stable high and low levels, limited ringing and no color '
            'errors during bench red, green, blue and white. Re-route or shorten a failing link.')
        t = self.checkpoint(t - 12, 'Verify both dark repeaters.',
            'Leave the covers open on the bench. Confirm slot 0 stays dark throughout the supplied test '
            'and all seven downstream pixels light. Hold mode to clear, cycle the bank, and then test with '
            'the covers fitted. Extra white current or light inside a capsule requires rework.')
        t = self.checkpoint(t - 12, 'Motion and thermal test.',
            'Exercise both shoulders, both elbows, wrists, rear leaves, visor and apron. Use the next pages '
            'for connector and doffing tests with the bank physically removed. Then run the closed harness '
            'and case on the actual pack on the bench for the intended wear duration.')
        self.text(MARGIN, t - 23, 'Bench duration / result', 9, True)
        self.rule(MARGIN + 131, t - 25, 395)
        self.text(MARGIN, t - 45, 'Changes before wear', 9, True)
        self.rule(MARGIN + 131, t - 47, 395)
        self.finish()

    def release_page(self):
        self.start('Contacts and strain relief', 'Complete hardware checks before closing either repeater shell or the carrier case.')
        lines = (
            ('Contact and wire match.', 'Use 22 AWG stranded copper for +5 V and ground and 22-24 AWG for data or mode. '
             'JST XH is rated 3 A with 22 AWG. SXH-001T-P0.6 accepts 22-28 AWG and 0.9-1.9 mm insulation OD. '
             'JST VH is rated 10 A with 16 AWG. The specified SVH-21T-P1.1 contact accepts 18-22 AWG and '
             '1.7-3.0 mm insulation OD. Use 22 AWG here. The #1663 inline set has 22 AWG tails.'),
            ('Retention and polarity.', 'Inspect conductor and insulation crimps. Gently pull each wire at the contact, '
             'then latch it into the housing and check retention. Use the maker\'s terminal tooling and pull '
             'specification if qualifying sample crimps. Check all three cavities end-to-end and check for shorts '
             'between them with power disconnected. Match cavity numbers ahead of wire colors. For the '
             'waist row, put recessed contacts on the belt side, label both halves and release by their housings.'),
            ('Lamp joints.', 'Place a 330 ohm resistor within 25 mm of DIN and one polarized 100 uF, 10 V or higher '
             'capacitor across +5 V and GND at each lamp. Use primary and secondary strain relief at the pocket '
             'and grommet. The chest joints and strain relief stay on its soft bib. Route DIN alongside its '
             'own ground. Insulate solder joints, resistor leads and DOUT.'),
            ('Repeater joints.', 'Use a #1260 Flora RGB v3 at each X. Put a 330 ohm resistor close to its DIN and '
             'a polarized 47 uF, 10 V or higher capacitor across its supply taps. The downstream lamp still has '
             'its own 330 ohm and 100 uF parts. Keep power and return on the insulated pass-through splices. The '
             'pixel pads carry only the repeater current.'),
            ('Capture the capsule.', 'Fix both ends of the opaque insulated capsule to the upper-arm support. '
             'The common shell is 28 x 56 x 16.6 mm with an internal cavity of 17.6 x 34.6 x 13.0 mm. '
             'Use smooth exits and clamp jackets independently of solder joints. Verify the removable cover '
             'hides the LED and that screws, leads and pads sit clear of the wearer.'),
        )
        top = 654
        for label, note in lines:
            top = self.checkpoint(top, label, note) - 12

        self.text(MARGIN, top - 3, 'Crimp and shell notes', 9, True)
        self.rule(MARGIN + 131, top - 5, 395)
        self.text(MARGIN, top - 25, 'Rework and retest', 9, True)
        self.rule(MARGIN + 131, top - 27, 395)
        self.text(MARGIN, top - 56, 'References', 9, True, TEAL)
        self.link(top - 71, 'Adafruit NeoPixel best practices and first-pixel distance',
                  'https://learn.adafruit.com/adafruit-neopixel-uberguide/best-practices')
        self.link(top - 84, 'Adafruit pixel current planning and local power decoupling',
                  'https://learn.adafruit.com/adafruit-neopixel-uberguide/powering-neopixels')
        self.link(top - 97, 'JST XH terminal and connector datasheet', 'https://www.jst.com/wp-content/uploads/2025/06/eXH.pdf')
        self.link(top - 110, 'JST VH terminal and connector datasheet', 'https://www.jst.com/wp-content/uploads/2025/06/eVH.pdf')
        self.link(top - 123, 'Adafruit 22 AWG inline connector set #1663', 'https://www.adafruit.com/product/1663')
        self.link(top - 136, 'Adafruit Flora RGB NeoPixel v3 #1260', 'https://www.adafruit.com/product/1260')
        self.link(top - 149, 'JST SM family datasheet for three-position inline contacts',
                  'https://cdn-shop.adafruit.com/datasheets/JSTSM.pdf')
        if top - 149 < 53:
            raise ValueError('Release worksheet needs more space above the footer')
        self.finish()

    def doff_page(self):
        self.start('Torso release and belt removal', 'Run this dry test with the bank removed and the real harness or dummy leads.')
        y = self.paragraph(MARGIN, 654,
            '<b>Split by what moves.</b> The electronics belt carries both switches, the bank and the controller. '
            'The undersuit carries the chest light pod and shoulder trunks. Each sleeve and glove carries its '
            'own extension. The rigid torso leaves, chest trim, red releases and apron carry zero wiring.')
        y = self.table(y - 14, (146, 228, 154), ('WAIST LABEL', 'BELT HALF', 'UNDERSUIT HALF'), (
            ('CHEST', 'J2 / recessed contacts', 'Independent chest light pod'),
            ('L-BELT', 'J3 / recessed contacts', 'Left sleeve via L-S'),
            ('R-BELT', 'J4 / recessed contacts', 'Right sleeve via R-S'),
        ), 24)
        y = self.checkpoint(y - 18, 'Support and witness.',
            'Set up the actual suit and harness on a padded dummy or dress form with its weight supported. '
            'Use soft scrap cord with dummy housings and full as-worn loops. Put removable paper witness '
            'flags at both G53 and G54 releases, pod rim and sleeve exits. Include the belt and apron.')
        y = self.checkpoint(y - 11, 'Egress with waist plugs mated.',
            'Unlatch each G53 and peel each G54, trying both sides first and a pause with one side still closed. '
            'Open and remove the rigid torso over the dummy using its prescribed exit path. Every wire and '
            'the full chest pod must stay with the dummy. Reject any pinched flag, tightened lead, blocked '
            'buckle, pod contact or pull on a release. Repeat on both suit shells and with arms moved.')
        y = self.checkpoint(y - 11, 'Seated power belt removal.',
            'Use the accessible left-front waist row, switch OFF, isolate battery and unlatch CHEST, L-BELT '
            'and R-BELT by their housings. Park the three undersuit tails flat. Undo the power belt and lift it '
            'away as a unit. Open the apron and separate pelvic hardware as required without moving a wire.')
        y = self.checkpoint(y - 11, 'Repeat with a helper before any wear.',
            'Trial the unpowered empty-shell sequence first. Use no live cable across any armored joint '
            'during solo fitting. A snag or failed release is a hold for powered wear. Move the guide or '
            'reduce excess loop, then retest before trimming or energizing.')
        self.text(MARGIN, y - 17, 'Mark 43   Pass / hold ____________________    Mark 46   Pass / hold ____________________', 9, True)
        self.text(MARGIN, y - 39, 'Witness marks / change ___________________________________    Initials _____________', 9)
        if y - 39 < 58:
            raise ValueError('Doff worksheet needs more space above the footer')
        self.finish()

    def save(self):
        self.power_page()
        self.arm_page()
        self.bench_page()
        self.signal_page()
        self.release_page()
        self.doff_page()
        self.c.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, help='Local Workshop CAD manifest for a fitted planning copy')
    parser.add_argument('--anchors', type=Path, help='Optional local manifest-format routing anchors for a pending CAD revision')
    parser.add_argument('--output', type=Path, help='PDF output path')
    arguments = parser.parse_args()
    cuts = None
    if arguments.manifest is None:
        if arguments.anchors is not None:
            parser.error('--anchors requires --manifest')
        output = (arguments.output or HERE / 'Harness-template.pdf').resolve()
    else:
        output = (arguments.output or WORKSHOP / 'Harness.pdf').resolve()
        if not any(output.is_relative_to(folder.resolve()) for folder in (PRIVATE, LOCAL_BUILD)):
            parser.error('Fitted harness copies belong in the ignored private/ or build/electronics/ folders')
        bounds = read_bounds(arguments.manifest)
        if arguments.anchors is not None:
            bounds.update(read_bounds(arguments.anchors))
        cuts = candidates(cad_paths(bounds))
    output.parent.mkdir(parents=True, exist_ok=True)
    Worksheet(output, cuts).save()
    print(f'Wrote {output.name}')


if __name__ == '__main__':
    main()
