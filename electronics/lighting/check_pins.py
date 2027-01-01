# /// script
# requires-python = ">=3.11"
# dependencies = ["reportlab==5.2.0"]
# ///
"""Verify the carrier's physical pin contract and print a bench record."""

import argparse
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle


HERE = Path(__file__).resolve().parent
FIRMWARE = HERE.parents[1] / 'firmware' / 'lighting'
sys.path.insert(0, str(FIRMWARE))
from control import PIXEL_LAYOUT
from main import MODE_PIN, SENSE_PIN


# Reference numbers identify physical pin positions on the original Pico and
# the selected DIP. Keep this contract independent of KiCad.
BRANCHES = (
    ('J2', 'Chest', 2, '4', '2', '3', 16, False),
    ('J3', 'Wearer left palm', 3, '5', '5', '6', 8, True),
    ('J4', 'Wearer right palm', 4, '6', '9', '8', 8, True),
)
FIXED_PINS = {
    '/GND': 'J1.1 J2.1 J3.1 J4.1 J5.2 TP2.1 U2.1 U2.4 U2.7 U2.10 U2.12 R6.2 C1.2',
    '/+5V': 'J1.2 J2.2 J3.2 J4.2 TP1.1 U2.13 U2.14 D1.2 R5.1 C1.1',
    '/PICO_VSYS': 'A1.39 D1.1',
    '/3V3': 'A1.36 R4.1',
    '/MODE_N': 'A1.9 J5.1 R4.2',
    '/5V_SENSE': 'A1.34 R5.2 R6.1',
}
HEADER_FOOTPRINTS = {
    'J1': 'JST_VH_B2P-VH_1x02_P3.96mm_Vertical',
    'J2': 'JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical',
    'J3': 'JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical',
    'J4': 'JST_XH_B3B-XH-A_1x03_P2.50mm_Vertical',
    'J5': 'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical',
}
INK = HexColor('#182535')
ACCENT = HexColor('#125d60')
RULE = HexColor('#c5d1d7')
PALE = HexColor('#eef4f5')


def expect(label, actual, expected):
    if actual != expected:
        raise ValueError(f'{label}: expected {expected!r}, found {actual!r}')


def check_pins(path):
    xml = ET.parse(path)
    nets = {}
    nodes = {}
    for net in xml.findall('nets/net'):
        name = net.attrib['name']
        members = {f'{node.attrib["ref"]}.{node.attrib["pin"]}': node.attrib for node in net}
        nets[name] = members.keys()
        for pin, node in members.items():
            if pin in nodes:
                raise ValueError(f'Duplicate net entry for {pin}')
            nodes[pin] = (name, node)

    for net, pins in FIXED_PINS.items():
        for pin in pins.split():
            expect(pin, nodes[pin][0], net)
    for j, zone, gpio, pico, buffer_in, buffer_out, _, _ in BRANCHES:
        title = ('CHEST', 'LEFT', 'RIGHT')[gpio - 2]
        expect(f'{zone} signal', nets[f'/GP{gpio}_{title}'], {f'A1.{pico}', f'U2.{buffer_in}', f'R{gpio - 1}.2'})
        expect(f'{zone} output', nets[f'/DATA_{title}'], {f'{j}.3', f'U2.{buffer_out}'})
        expect(f'{zone} pulldown', nodes[f'R{gpio - 1}.1'][0], '/GND')
        expect(f'{zone} Pico GPIO', nodes[f'A1.{pico}'][1]['pinfunction'], f'GPIO{gpio}_{pico}')
    for pin, function in {'A1.9': 'GPIO6_9', 'A1.34': 'GPIO28_ADC2_34', 'A1.39': 'VSYS_39',
                          'D1.1': 'K_1', 'D1.2': 'A_2'}.items():
        expect(pin, nodes[pin][1]['pinfunction'], function)
    for pin in ('A1.40', 'U2.11'):
        net, node = nodes[pin]
        expect(pin, nets[net], {pin})
        expect(f'{pin} explicit no-connect', 'no_connect' in node['pintype'], True)
    # A short or accidental branch on these two sensitive nets must fail even if
    # every expected connection is still present.
    expect('Pico supply', nets['/PICO_VSYS'], {'A1.39', 'D1.1'})
    expect('ADC divider', nets['/5V_SENSE'], {'A1.34', 'C4.1', 'R5.2', 'R6.1'})
    for connector, expected in HEADER_FOOTPRINTS.items():
        fp = xml.findtext(f'components/comp[@ref="{connector}"]/footprint').split(':', 1)[1]
        expect(connector, fp, expected)
    expect('firmware layout', PIXEL_LAYOUT, tuple((row[2], row[6], row[7]) for row in BRANCHES))
    expect('firmware MODE_PIN', MODE_PIN, 6)
    expect('firmware SENSE_PIN', SENSE_PIN, 28)


def command(cli, *args):
    return subprocess.run([str(cli), *map(str, args)], check=True, capture_output=True, text=True).stdout


def check_board_pin_order(path):
    # IPC-D-356A reports top-side pad centers in 0.0001-inch increments.
    positions = {}
    for line in path.read_text(encoding='ascii').splitlines():
        match = re.match(r'317.{17}(\S+)\s*-(\d+)\s+D\d{4}PA\d{2}X([+-]\d{6})Y([+-]\d{6})', line)
        if match:
            ref, pin, x, y = match.groups()
            positions[ref, int(pin)] = int(x), int(y)
    for ref in HEADER_FOOTPRINTS:
        count = 2 if ref in ('J1', 'J5') else 3
        pitch_mm = 3.96 if ref == 'J1' else 2.50
        x1, y1 = positions[ref, 1]
        for pin in range(2, count + 1):
            x, y = positions[ref, pin]
            expect(f'{ref}.{pin} PCB row', y, y1)
            expect(f'{ref}.{pin} PCB distance right of pin 1 (mm)', round((x - x1) * 0.00254, 2),
                   round(pitch_mm * (pin - 1), 2))
    expect('D1 PCB cathode at left', positions['D1', 1][0] < positions['D1', 2][0], True)
    expect('Pico PCB pin 1 same end as pin 40', positions['A1', 1][0], positions['A1', 40][0])
    expect('Pico PCB USB end at left', positions['A1', 1][0] < positions['A1', 20][0], True)
    expect('U2 PCB notch end at left', positions['U2', 1][0] < positions['U2', 7][0], True)


def verify(cli):
    with tempfile.TemporaryDirectory() as directory:
        directory = Path(directory)
        netlist = directory / 'lighting.xml'
        command(cli, 'sch', 'export', 'netlist', '--format', 'kicadxml', '--output', netlist,
                HERE / 'lighting.kicad_sch')
        check_pins(netlist)
        board_pins = directory / 'lighting.d356'
        command(cli, 'pcb', 'export', 'ipcd356', '--output', board_pins, HERE / 'lighting.kicad_pcb')
        check_board_pin_order(board_pins)
        command(cli, 'sch', 'erc', '--exit-code-violations', '--output', directory / 'erc.txt',
                HERE / 'lighting.kicad_sch')
        command(cli, 'pcb', 'drc', '--schematic-parity', '--exit-code-violations', '--output', directory / 'drc.txt',
                HERE / 'lighting.kicad_pcb')
    return command(cli, 'version').strip()


def print_record(output, version):
    paper = Canvas(str(output), pagesize=letter, invariant=1, pageCompression=1)
    paper.setTitle('Shared lighting carrier A0 - pin map and first-article record')
    paper.setAuthor('Iron Man Suit Workshop')
    body = ParagraphStyle('body', fontName='Helvetica', fontSize=10, leading=14, textColor=INK)

    def text(x, y, message, size=10, weight='Helvetica', color=INK):
        paper.setFillColor(color)
        paper.setFont(weight, size)
        paper.drawString(x, y, message)

    def paragraph(y, message):
        block = Paragraph(message, body)
        _, height = block.wrap(528, 792)
        block.drawOn(paper, 42, y - height)
        return y - height

    def section(y, label):
        text(42, y, label, 13, 'Helvetica-Bold', ACCENT)
        return y - 14

    def line(y, *cells):
        for x, value in zip((50, 119, 257, 355, 450), cells):
            text(x, y, value, 9.5)
        paper.setStrokeColor(RULE)
        paper.line(42, y - 7, 570, y - 7)

    text(42, 741, 'Lighting carrier A0', 27, 'Helvetica-Bold')
    text(43, 719, 'MARK 43 / MARK 46   /   PIN MAP AND FIRST-ARTICLE RECORD', 10, 'Helvetica-Bold', ACCENT)
    text(42, 692, 'Suit / board ID ________________________   Date _____________   Initials _________')
    y = section(664, 'Connector assignment')
    y = paragraph(y, 'Board viewed from the component side with Pico USB facing left. Find the square pad or pin-1 '
                  'triangle before numbering. Meter the corresponding crimp cavities. Opposite mating views mirror each other.') - 24
    paper.setFillColor(PALE)
    paper.rect(42, y - 7, 528, 19, fill=1, stroke=0)
    line(y, 'Port', 'Connection', 'Pin 1', 'Pin 2', 'Pin 3')
    connector_rows = [('J1  VH', 'Battery harness', 'GND (black)', 'Switched +5 V', '')]
    connector_rows += [(f'{j}  XH', zone, 'GND (black)', '+5 V (red)', f'Data (GP{gpio})')
                       for j, zone, gpio, *_ in BRANCHES]
    connector_rows.append(('J5  XH', 'Momentary MODE', 'GP6', 'GND', ''))
    for cells in connector_rows:
        y -= 20
        line(y, *cells)

    y = section(y - 31, 'Cold checks and service access')
    y = paragraph(y, '[ ] J1.1 to TP2 and J1.2 to TP1. J2-J4 pin 1 to TP2, pin 2 to TP1. Verify '
                  'data tails to their own DIN resistors, and verify shoulder and cuff polarity across the mated plugs. '
                  'With Pico and U2 removed, expect about 44 kΩ from TP1 to TP2 after C1 settles.') - 6
    y = paragraph(y, '[ ] Confirm D1 band faces K and C1 positive goes +. On first power, measure U2 socket pin 14 '
                  'at +5 V and pin 7 at GND. Power off and seat Pico USB left and U2 notch toward Pico. Test TP1 '
                  'below 0.20 V with programming USB alone and a temporary 1 kΩ load from TP1 to TP2.') - 6
    y = paragraph(y, '[ ] Check plug seating, wire slack and jacket retention. Turn power off for all plug changes. '
                  'Fit the lid with all leads bent gently and no insulation trapped. Check cutoff and battery removal '
                  'with gloves while keeping wiring clear of the apron, rear release and joints.')

    y = section(y - 22, 'Powered acceptance')
    y = paragraph(y, 'Use capped white on the current-limited supply and the brightest installed mode on the bank '
                  'with programming USB removed. Record link lengths and the voltage at each local capacitor in '
                  'the Harness worksheet for both sources.') - 19
    for source in ('Bench supply / capped white', 'Battery bank / brightest mode'):
        text(42, y, f'{source}     ______ A  (<0.60 A)    TP1 ______ V  (4.75 to 5.25 V)')
        y -= 19
    y = paragraph(y + 6, 'Chest _____ V   Left repeater _____ V   Left palm _____ V   Right repeater _____ V   Right palm _____ V'
                  '<br/>Each at least 4.50 V. [ ] Verify dark boot and dark repeaters. [ ] Flex branches and watch for flicker.'
                  '<br/>[ ] Verify cutoff darkens all lamps. [ ] Record pack runtime and check for heating with case closed.')
    text(42, y - 20, 'Disposition     [ ] Accept for supervised fit trial     [ ] Hold', 10, 'Helvetica-Bold')
    text(42, y - 38, 'Notes _________________________________________________________________________')
    if y - 38 < 59:
        raise RuntimeError('Bench record no longer fits one page')
    paper.setStrokeColor(RULE)
    paper.line(42, 49, 570, 49)
    text(42, 34, f'Netlist, firmware map, ERC and PCB schematic parity verified with KiCad {version}.', 8)
    text(42, 23, 'Physical checks and blanks above are for the assembled prototype.', 8)
    paper.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli', default='kicad-cli', help='KiCad CLI executable')
    parser.add_argument('--pdf', type=Path, help='Optional printable bench record output')
    options = parser.parse_args()
    try:
        version = verify(options.cli)
        if options.pdf:
            print_record(options.pdf, version)
    except subprocess.CalledProcessError as error:
        parser.exit(1, f'KiCad command failed ({error.returncode})\n{error.stdout}{error.stderr}')
    print(f'KiCad {version}: checked J1-J5 pin order, Pico/U2 mapping, firmware layout, ERC and PCB parity.')


if __name__ == '__main__':
    main()
