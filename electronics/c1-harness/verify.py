"""Verify the editable C1 plug map against the purchased kit and fitted routing."""

from argparse import ArgumentParser
from collections import Counter
import csv
from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
CATALOG = HERE.parent / 'tool-free.json'
PROJECT = 'c1-harness'
LIBRARY = 'C1_Stock'
SCHEMATIC = HERE / f'{PROJECT}.kicad_sch'


@dataclass(frozen=True)
class Port:
    number: str
    caption: str
    left: bool


PORTS = {
    'Bank': (Port('USB-A', 'USB-A', False),),
    'Dock': (Port('FEED', 'Belt', True), Port('LAMP', 'Belt', False)),
    'Meteor': (Port('ENTRY', 'Belt', True), Port('THROUGH', 'Belt', False)),
}


@dataclass(frozen=True)
class Device:
    ref: str
    id: str
    key: str
    style: str
    label: str
    x: float
    y: float

    def point(self, pin):
        p = next(port for port in PORTS[self.style] if port.number == pin)
        return (self.x - 19.05 if p.left else self.x + 19.05, self.y)


DEVICES = (
    Device('A1', 'C-Q05', 'matched-usb-bank', 'Bank', 'USB power bank', 48.26, 55.88),
    Device('A2', 'C-Q09', 'dock-3', 'Dock', 'Dock 3', 116.84, 55.88),
    Device('A3', 'C-R08', 'meteor-micro-white', 'Meteor', 'Lower chest emitter', 185.42, 55.88),
    Device('A4', 'C-R04', 'meteor-micro-white', 'Meteor', 'Upper chest emitter', 254.00, 55.88),
    Device('A5', 'C-Q05-L', 'matched-usb-bank', 'Bank', 'USB power bank', 48.26, 95.25),
    Device('A6', 'C-Q09-L', 'dock-3', 'Dock', 'Dock 3', 116.84, 95.25),
    Device('A7', 'C-D13-L', 'meteor-micro-white', 'Meteor', 'Left palm emitter', 185.42, 95.25),
    Device('A8', 'C-Q05-R', 'matched-usb-bank', 'Bank', 'USB power bank', 48.26, 134.62),
    Device('A9', 'C-Q09-R', 'dock-3', 'Dock', 'Dock 3', 116.84, 134.62),
    Device('A10', 'C-D13-R', 'meteor-micro-white', 'Meteor', 'Right palm emitter', 185.42, 134.62),
)
DEVICE = {item.ref: item for item in DEVICES}


@dataclass(frozen=True)
class Link:
    id: str
    key: str
    branch: str
    source: tuple[str, str]
    sink: tuple[str, str]
    from_port: str
    to_port: str

    def ids(self):
        return DEVICE[self.source[0]].id, DEVICE[self.sink[0]].id


LINKS = (
    Link('C-F', 'flux-belt-300', 'chest', ('A1', 'USB-A'), ('A2', 'FEED'), 'USB-A output', 'outer Belt feed'),
    Link('C-1', 'belt-150', 'chest', ('A2', 'LAMP'), ('A3', 'ENTRY'), 'other outer Belt port', 'wearer-left short end'),
    Link('C-2', 'belt-150', 'chest', ('A3', 'THROUGH'), ('A4', 'ENTRY'), 'wearer-right short end', 'wearer-right short end'),
    Link('L-F', 'flux-belt-300', 'left-palm', ('A5', 'USB-A'), ('A6', 'FEED'), 'USB-A output', 'outer Belt feed'),
    Link('L-P', 'belt-300', 'left-palm', ('A6', 'LAMP'), ('A7', 'ENTRY'), 'other outer Belt port', 'wrist end'),
    Link('R-F', 'flux-belt-300', 'right-palm', ('A8', 'USB-A'), ('A9', 'FEED'), 'USB-A output', 'outer Belt feed'),
    Link('R-P', 'belt-300', 'right-palm', ('A9', 'LAMP'), ('A10', 'ENTRY'), 'other outer Belt port', 'wrist end'),
)
FREE = (('A4', 'THROUGH'), ('A7', 'THROUGH'), ('A10', 'THROUGH'))


def token(name):
    return uuid5(NAMESPACE_URL, f'suit-workshop:c1-stock-harness:{name}')


def xy(x, y):
    return f'{x:.3f} {y:.3f}'


def s(value):
    return json.dumps(value, ensure_ascii=False)


def prop(name, value, x, y, *, hide=False, size=1.5):
    hidden = ' (hide yes)' if hide else ''
    return f'(property {s(name)} {s(value)} (at {xy(x,y)} 0) (effects (font (size {size} {size})){hidden}))'


def library_symbol(style, name):
    pins = []
    for p in PORTS[style]:
        x, angle = (-19.05, 0) if p.left else (19.05, 180)
        pins.append(f'(pin passive line (at {x} 0 {angle}) (length 3.81) '
                    f'(name {s(p.caption)} (effects (font (size 1.2 1.2)))) '
                    f'(number {s(p.number)} (effects (font (size 1 1)))))')
    return f'''(symbol {s(name)}
      (pin_numbers (hide yes)) (pin_names (offset 1.016))
      (exclude_from_sim yes) (in_bom yes) (on_board no)
      {prop('Reference', 'A', 0, 9, hide=True)}
      {prop('Value', style, 0, 2.8)}
      {prop('Footprint', '', 0, 0, hide=True)}
      {prop('Datasheet', '', 0, 0, hide=True)}
      {prop('Description', 'Complete factory module with abstract whole-connector terminals', 0, 0, hide=True)}
      (symbol "{style}_0_1" (rectangle (start -15.24 6.35) (end 15.24 -6.35)
        (stroke (width 0.254) (type default)) (fill (type background))))
      (symbol "{style}_1_1" {' '.join(pins)}))'''


def annotation(name, value, x, y, size=1.55, bold=False):
    weight = ' (bold yes)' if bold else ''
    return f'(text {s(value)} (at {xy(x,y)} 0) (effects (font (size {size} {size}){weight}) (justify left)) (uuid "{token(name)}"))'


def symbol(item, part, root):
    pin_instances = ' '.join(f'(pin {s(p.number)} (uuid "{token(item.ref+p.number)}"))' for p in PORTS[item.style])
    return f'''(symbol (lib_id "{LIBRARY}:{item.style}") (at {xy(item.x,item.y)} 0) (unit 1)
      (exclude_from_sim yes) (in_bom yes) (on_board no) (dnp no)
      (uuid "{token(item.ref)}")
      {prop('Reference', item.ref, item.x, item.y-8, hide=True)}
      {prop('Value', item.label, item.x, item.y-2.85, size=1.5)}
      {prop('Assembly ID', item.id, item.x, item.y+9.5, size=1.55)}
      {prop('Stock SKU', part['retailerSku'], item.x, item.y+11.5, hide=True)}
      {prop('Datasheet', part['url'], item.x, item.y+13, hide=True)}
      {pin_instances}
      (instances (project "{PROJECT}" (path "/{root}" (reference "{item.ref}") (unit 1)))))'''


def draw_link(link, parts):
    a = DEVICE[link.source[0]].point(link.source[1])
    b = DEVICE[link.sink[0]].point(link.sink[1])
    product = parts[link.key]
    label = 'Flux Belt' if link.key.startswith('flux') else 'Belt'
    return f'''
    (wire (pts (xy {xy(*a)}) (xy {xy(*b)})) (stroke (width 0.254) (type default)) (uuid "{token('wire'+link.id)}"))
    (label "{link.id}" (at {xy(*a)} 0) (effects (font (size 1.27 1.27)) (justify left bottom))
       (uuid "{token('label'+link.id)}"))
    {annotation('length'+link.id, f'{label} {product["nominalCableLengthMm"]} mm', a[0]+.8, a[1]+3.8, 1.22)}'''


def write_source(parts):
    root = token(PROJECT)
    library_text = '\n'.join(library_symbol(style, style) for style in PORTS)
    (HERE / f'{LIBRARY}.kicad_sym').write_text(
        f'(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor")\n{library_text}\n)\n', encoding='utf-8')
    (HERE / 'sym-lib-table').write_text(f'''(sym_lib_table (version 7)
  (lib (name "{LIBRARY}")(type "KiCad")(uri "${{KIPRJMOD}}/{LIBRARY}.kicad_sym")
    (options "")(descr "C1 factory lighting modules, whole-connector terminals")))
''', encoding='utf-8')
    (HERE / f'{PROJECT}.kicad_pro').write_text(json.dumps({'meta': {'filename': f'{PROJECT}.kicad_pro', 'version': 1}},
                                                        indent=2) + '\n', encoding='utf-8')
    root_symbols = '\n'.join(library_symbol(style, f'{LIBRARY}:{style}') for style in PORTS)
    graph = '\n'.join(symbol(item, parts[item.key], root) for item in DEVICES)
    links = '\n'.join(draw_link(link, parts) for link in LINKS)
    unused = '\n'.join(f'(no_connect (at {xy(*DEVICE[ref].point(pin))}) (uuid "{token(ref+pin+"unused")}"))'
                       for ref, pin in FREE)
    notes = '\n'.join(annotation(*caption) for caption in (
        ('heading', 'C1 plug-in lighting harness', 21.59, 26.67, 3.5, True),
        ('subtitle', 'Mark 43 and Mark 46 | Light My Bricks 2.0 | 3 independent 5 V branches', 21.59, 32.39, 1.9),
        ('chest', 'CHEST BIB', 33.02, 46.99, 1.85, True),
        ('left', 'WEARER LEFT FOREARM AND GLOVE', 33.02, 86.36, 1.85, True),
        ('right', 'WEARER RIGHT FOREARM AND GLOVE', 33.02, 125.73, 1.85, True),
        ('spares1', 'Dock: use the two outer arrowed Belt sockets.', 217.17, 94.0, 1.37),
        ('spares2', 'The three inner Astro sockets stay empty.', 217.17, 98.2, 1.37),
        ('cutoff1', 'Isolate a branch at its own bank USB-A plug.', 217.17, 133.4, 1.37),
        ('cutoff2', 'Hold the connector body. Unplug before service.', 217.17, 137.6, 1.37),
        ('line-legend', 'Each line is one complete factory cable. X marks the unused far Belt socket.', 21.59, 155.0, 1.52, True),
        ('connector-legend', 'Symbol terminals show the function of each complete connector.', 21.59, 161.0, 1.45),
        ('photo-legend', 'Use the fitted C1 Harness worksheet to locate the selected Belt end and route the slack loop.', 21.59, 166.5, 1.45),
    ))
    SCHEMATIC.write_text(f'''(kicad_sch (version 20250610) (generator "eeschema") (generator_version "10.0")
    (uuid "{root}") (paper "A4")
    (title_block (title "C1 plug-in lighting harness") (rev "C1") (company "Suit Workshop")
      (comment 1 "Editable stock interconnect drawing"))
    (lib_symbols {root_symbols})
    {graph}
    {links}
    {unused}
    {notes}
    (sheet_instances (path "/" (page "1")))
)
''', encoding='utf-8')


def expect(label, actual, expected):
    if actual != expected:
        raise ValueError(f'{label}: expected {expected!r}, found {actual!r}')


def check_catalog(catalog, parts):
    expect('kit revision', catalog['revision'], 'C1')
    expect('catalog branches', {branch['id'] for branch in catalog['branches']}, {link.branch for link in LINKS})
    expect('stock modules and links', Counter([d.key for d in DEVICES] + [p.key for p in LINKS]),
           Counter({k: value['installed'] for k, value in parts.items()}))
    for branch in catalog['branches']:
        chain = [link for link in LINKS if link.branch == branch['id']]
        expect(f"{branch['id']} path continuity", [l.sink[0] for l in chain[:-1]], [l.source[0] for l in chain[1:]])
        sequence = [DEVICE[chain[0].source[0]].key]
        for link in chain:
            sequence.extend((link.key, DEVICE[link.sink[0]].key))
        expect(f"{branch['id']} catalog path", sequence, branch['sequence'])


def check_routing(path, parts):
    route = json.loads(path.read_text(encoding='utf-8-sig'))
    expect('routing revision', route['revision'], 'C1')
    wires = {row['id']: row for row in route['links']}
    expect('routing IDs', set(wires), {l.id for l in LINKS})
    for link in LINKS:
        item = wires[link.id]
        expect(f'{link.id} fitted endpoints', tuple(item[key].split()[0] for key in ('fromPort', 'toPort')), link.ids())
        expect(f'{link.id} fitted stock length', item['stockMm'], parts[link.key]['nominalCableLengthMm'])
        expect(f'{link.id} link family', item['product'], 'Flux Belt' if link.key.startswith('flux') else 'Belt')
    wrist_angles = route['modeledWristAnglesDegrees']
    expect('Fitted wrist angles', wrist_angles, list(range(-30, 31)))
    expected = {(angle, group) for angle in wrist_angles for group in ('Forearms', 'Hands')}
    passing = 0
    for link in LINKS:
        item = wires[link.id]
        clearance = item.get('wristClearance', ())
        if link.id in ('L-P', 'R-P'):
            stations = [(row['wristDeg'], row['group']) for row in clearance]
            expect(f'{link.id} wrist station count', len(stations), len(expected))
            expect(f'{link.id} fitted wrist clearance coverage', set(stations), expected)
            expect(f'{link.id} fitted wrist length coverage',
                   [row['wristDegrees'] for row in item['stationLengthsMm']], wrist_angles)
            if any(not isfinite(row['lowerBoundMm']) for row in clearance):
                raise ValueError(f'{link.id} has a non-finite wrist clearance')
        elif clearance:
            raise ValueError(f'{link.id} does not cross a wrist')
        passing += (bool(item['withinStock']) and not item['nominalMeshCrossings']
                    and all(row['lowerBoundMm'] > 0 for row in clearance))
    return passing


def verify_netlist(path, parts):
    root = ET.parse(path)
    components = {comp.attrib['ref']: comp for comp in root.findall('components/comp')}
    expect('schematic symbols', set(components), set(DEVICE))
    for ref, comp in components.items():
        d = DEVICE[ref]
        attrs = {field.attrib['name']: field.text for field in comp.findall('fields/field')}
        expect(f'{ref} assembly ID', attrs['Assembly ID'], d.id)
        expect(f'{ref} stock SKU', attrs['Stock SKU'], parts[d.key]['retailerSku'])
        expect(f'{ref} purchased module', comp.findtext('value'), d.label)
    names = {}
    disconnected = set()
    for net in root.findall('nets/net'):
        key = net.attrib['name']
        rows = [(node.attrib['ref'], node.attrib['pin'], node.attrib['pintype']) for node in net.findall('node')]
        if key.startswith('unconnected-'):
            expect(f'{key} isolated endpoints', len(rows), 1)
            expect(f'{key} explicit unused marker', 'no_connect' in rows[0][2], True)
            disconnected.add(rows[0][:2])
        else:
            name = key.lstrip('/')
            if name in names:
                raise ValueError(f'Duplicate KiCad link {name}')
            names[name] = {pair[:2] for pair in rows}
    expect('explicitly unused emitter ports', disconnected, set(FREE))
    expect('factory cable paths', names, {link.id: {link.source, link.sink} for link in LINKS})


def command(cli, *args):
    return subprocess.run([str(cli), *map(str, args)], check=True, capture_output=True, text=True).stdout.strip()


def write_links_csv(path, parts):
    with path.open('w', newline='', encoding='utf-8') as file:
        csv_out = csv.writer(file)
        csv_out.writerow(('link_id', 'branch', 'stock_cable_sku', 'nominal_length_mm',
                          'from_assembly_id', 'from_connector', 'to_assembly_id', 'to_connector'))
        for link in LINKS:
            a, b = link.ids()
            item = parts[link.key]
            csv_out.writerow((link.id, link.branch, item['retailerSku'], item['nominalCableLengthMm'],
                              a, link.from_port, b, link.to_port))


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--cli', default='kicad-cli', help='KiCad command-line executable')
    cli.add_argument('--routing', type=Path, help='Optional fitted C1 Harness.json generated by plug_lights.py')
    cli.add_argument('--output-dir', type=Path, default=HERE / 'exports', help='PDF and link verification output folder')
    cli.add_argument('--write-source', action='store_true', help='Regenerate the native sheet and stock symbol library')
    options = cli.parse_args()
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    parts = {p['id']: p for p in catalog['parts']}
    check_catalog(catalog, parts)
    routing_passes = check_routing(options.routing, parts) if options.routing else None
    if options.write_source:
        write_source(parts)
    output = options.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    try:
        with TemporaryDirectory() as directory:
            temp = Path(directory)
            for source in (SCHEMATIC, HERE / f'{PROJECT}.kicad_pro', HERE / 'sym-lib-table', HERE / f'{LIBRARY}.kicad_sym'):
                shutil.copyfile(source, temp / source.name)
            native = temp / SCHEMATIC.name
            erc = temp / 'erc.txt'
            xml = temp / 'c1.xml'
            result = subprocess.run([options.cli, 'sch', 'erc', '--exit-code-violations', '--output', str(erc),
                                     str(native)], capture_output=True, text=True)
            if result.returncode:
                details = erc.read_text(encoding='utf-8') if erc.is_file() else ''
                cli.exit(1, result.stdout + result.stderr + details)
            command(options.cli, 'sch', 'export', 'netlist', '--format', 'kicadxml', '--output', xml, native)
            verify_netlist(xml, parts)
            symbol_report = erc.read_text(encoding='utf-8')
            command(options.cli, 'sch', 'export', 'pdf', '--black-and-white', '--exclude-pdf-property-popups',
                    '--output', output / 'C1-Harness-Schematic.pdf', native)
            write_links_csv(output / 'C1-Harness-Links.csv', parts)
        version = command(options.cli, 'version')
    except subprocess.CalledProcessError as issue:
        cli.exit(1, f'KiCad command failed\n{issue.stdout}{issue.stderr}')
    erc_summary = next(line.strip() for line in symbol_report.splitlines() if line.startswith(' ** ERC messages:'))
    report = [
        'C1 stock harness verification', f'KiCad CLI {version}', erc_summary,
        '10 factory modules, 7 stock links and 3 explicitly unused Belt terminals.',
        'Exported schematic graph matches the three independent catalog branches.',
        'Schematic terminals represent complete factory connectors.',
    ]
    if routing_passes is not None:
        report.append(f'Fitted C1 route cross-check: all 7 endpoint and length records match. '
                      f'{routing_passes}/7 paths fit nominal stock after clearance and slack checks.')
    report.append('Physical checks pending: plug seating and access, low-load runtime, cable flex, and release clearance.')
    (output / 'C1-Harness-Verification.txt').write_text('\n'.join(report) + '\n', encoding='utf-8')
    print('\n'.join(report))
    return int(routing_passes is not None and routing_passes != len(LINKS))


if __name__ == '__main__':
    raise SystemExit(main())
