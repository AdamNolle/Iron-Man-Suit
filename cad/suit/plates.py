"""Pack pre-oriented suit STLs into local PrusaSlicer 3MF projects and verify toolpaths."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import ConvexHull
import trimesh

try:
    from .slice_batch import MATERIAL_PROFILE, PRINT_PROFILE, PRINTER_PROFILE, discover_slicer, slicer_version
    from . import support_blockers
except ImportError:
    from slice_batch import MATERIAL_PROFILE, PRINT_PROFILE, PRINTER_PROFILE, discover_slicer, slicer_version
    import support_blockers


ROOT = Path(__file__).resolve().parents[2]
WORKSHOP = ROOT / 'private' / 'Workshop'
SCRATCH = ROOT / 'build' / 'plates'
FINISH = ROOT / 'cad' / 'finish'
BED = (250, 210, 210)
MARGIN = 7
MULTI_MARGIN = 13
# Extrusion paths include the skirt and support fringes beyond the model.
# Keep a full millimeter even at a single object's widest toolpath.
PATH_EDGE = 1.0
GAP = 12
BRIM = 3
MAX_SMALL_COUNT = 8
REVISION = 'mk3s-colors-c1-v4-eye-blockers'
VARIANT_ORDER = {'Common': 0, '43': 1, '46': 2}
PROFILE_EXPECTED = {
    'bed_shape': '0x0,250x0,250x210,0x210', 'max_print_height': '210', 'nozzle_diameter': '0.4',
    'printer_settings_id': PRINTER_PROFILE, 'print_settings_id': PRINT_PROFILE,
    'filament_settings_id': MATERIAL_PROFILE, 'filament_type': 'PETG', 'layer_height': '0.2',
    'support_material': '1', 'support_material_style': 'snug', 'brim_width': str(BRIM),
    'gcode_flavor': 'marlin', 'binary_gcode': '0', 'arc_fitting': 'disabled',
}
COLORS = ('#a9464e', '#346c7c', '#95672d', '#4b794e', '#71579e', '#4b6970', '#ae5c36', '#9e4c77')


@dataclass(frozen=True)
class Pose:
    angle: int
    width: float
    depth: float
    x_min: float
    y_min: float
    hull: np.ndarray


@dataclass(frozen=True)
class Part:
    id: str
    mark: str
    region: str
    source: Path
    digest: str
    height: float
    z_min_mm: float
    poses: tuple[Pose, ...]
    filament: str = "Black"

    @property
    def preferred(self):
        return min(self.poses, key=lambda p: (p.width * p.depth, p.angle != 0, p.angle))

    @property
    def single(self):
        p = self.preferred
        return max(p.width, p.depth) >= 145 or self.height >= 85 or (self.height >= 48 and p.width * p.depth >= 6700)


@dataclass(frozen=True)
class Position:
    part: Part
    pose: Pose
    x: float
    y: float

    def export(self):
        return {'id': self.part.id, 'xMm': round(self.x, 4), 'yMm': round(self.y, 4),
                'yawDeg': self.pose.angle, 'sizeMm': [round(n, 4) for n in (self.pose.width, self.pose.depth, self.part.height)],
                'sha256': self.part.digest}


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self):
        return self.x + self.w

    @property
    def top(self):
        return self.y + self.h

    def contains(self, other):
        return self.x <= other.x and self.y <= other.y and self.right >= other.right and self.top >= other.top

    def split(self, used):
        if used.right <= self.x or used.top <= self.y or used.x >= self.right or used.y >= self.top:
            return [self]
        free = []
        if used.x > self.x:
            free.append(Rect(self.x, self.y, used.x - self.x, self.h))
        if used.right < self.right:
            free.append(Rect(used.right, self.y, self.right - used.right, self.h))
        if used.y > self.y:
            free.append(Rect(self.x, self.y, self.w, used.y - self.y))
        if used.top < self.top:
            free.append(Rect(self.x, used.top, self.w, self.top - used.top))
        return free


@dataclass
class Plate:
    id: str
    mark: str
    region: str
    sequence: int
    dedicated: bool = False
    filament: str = "Black"
    items: list[Position] = field(default_factory=list)
    free: list[Rect] = field(default_factory=lambda: [Rect(MARGIN, MARGIN, BED[0] - 2 * MARGIN + GAP,
                                                       BED[1] - 2 * MARGIN + GAP)])

    def __post_init__(self):
        if not self.dedicated:
            self.free = [Rect(MULTI_MARGIN, MULTI_MARGIN, BED[0]-2*MULTI_MARGIN+GAP, BED[1]-2*MULTI_MARGIN+GAP)]

    def offer(self, part):
        if self.dedicated and self.items or len(self.items) >= MAX_SMALL_COUNT:
            return None
        choices = []
        for area in self.free:
            for p in part.poses:
                w, h = p.width + GAP, p.depth + GAP
                dw, dh = area.w - w, area.h - h
                if min(dw, dh) >= -1e-5:
                    # Keep small projects compact. Prefer an adjacent short row to a long strip.
                    width = max([area.x+p.width]+[i.x+i.pose.width for i in self.items])
                    depth = max([area.y+p.depth]+[i.y+i.pose.depth for i in self.items])
                    span = max(width/BED[0], depth/BED[1])
                    key = (round(span, 3), width*depth, min(dw, dh), w*h, area.y, area.x, p.angle != 0, p.angle)
                    choices.append((key, p, Rect(area.x, area.y, w, h)))
        return min(choices, key=lambda c: c[0], default=None)

    def insert(self, part, offer):
        _, pose, area = offer
        spaces = list(dict.fromkeys(rect for free in self.free for rect in free.split(area)))
        self.free = [rect for rect in spaces if not any(other != rect and other.contains(rect) for other in spaces)]
        self.items.append(Position(part, pose, area.x, area.y))

    def center(self):
        left = min(item.x for item in self.items)
        right = max(item.x + item.pose.width for item in self.items)
        bottom = min(item.y for item in self.items)
        top = max(item.y + item.pose.depth for item in self.items)
        tx = (BED[0] - left - right) / 2
        ty = (BED[1] - bottom - top) / 2
        self.items = [Position(item.part, item.pose, item.x + tx, item.y + ty) for item in self.items]

    def validate(self):
        for i, a in enumerate(self.items):
            if (a.x < MARGIN - .001 or a.y < MARGIN - .001 or a.x + a.pose.width > BED[0] - MARGIN + .001
                    or a.y + a.pose.depth > BED[1] - MARGIN + .001 or a.part.height > BED[2] - MARGIN + .001):
                raise ValueError(f'Packed geometry is outside the model margin on {self.id}: {a.part.id}')
            for b in self.items[i + 1:]:
                clearance = max(b.x - a.x - a.pose.width, a.x - b.x - b.pose.width,
                                b.y - a.y - a.pose.depth, a.y - b.y - b.pose.depth)
                if clearance < GAP - .001:
                    raise ValueError(f'Model clearance is too small on {self.id}: {a.part.id}, {b.part.id}')


def rotation(angle):
    radians = math.radians(angle)
    c, s = math.cos(radians), math.sin(radians)
    return np.array(((c, s), (-s, c)))


def load_mesh(path, data=None):
    mesh = trimesh.load_mesh(BytesIO(data), file_type='stl', process=True) if data is not None else trimesh.load_mesh(path, process=True)
    if not isinstance(mesh, trimesh.Trimesh) or not len(mesh.faces) or not np.isfinite(mesh.vertices).all():
        raise ValueError(f'No valid triangles in {path.name}')
    return mesh


def read_part(identifier, mark, region, path, *, expected=None, filament="Black"):
    if filament not in ("Red","Black","Gold","Silver","Translucent"):
        raise ValueError(f"Unexpected filament color for {identifier}")
    data = path.read_bytes()
    digest = sha256(data).hexdigest()
    if expected is not None and digest != expected:
        raise ValueError(f'{identifier} differs from the Workshop manifest. Refresh its export before packing.')
    mesh = load_mesh(path, data)
    points = mesh.vertices[:, :2]
    hull = points[ConvexHull(points).vertices]
    candidates = []
    for angle in range(0, 180, 15):
        rotated = hull @ rotation(angle)
        low, high = rotated.min(axis=0), rotated.max(axis=0)
        width, depth = high - low
        if width <= BED[0] - 2 * MARGIN + 1e-5 and depth <= BED[1] - 2 * MARGIN + 1e-5:
            candidates.append(Pose(angle, float(width), float(depth), float(low[0]), float(low[1]), rotated - low))
    height = float(mesh.extents[2])
    z_min = float(mesh.bounds[0, 2])
    if not candidates or height > BED[2] - MARGIN + 1e-5:
        raise ValueError(f'{identifier} cannot fit the MK3S+ with its supplied orientation and required margin')
    return Part(identifier, mark, region, path, digest, height, z_min, tuple(candidates),filament)


def toolpath_margin(bounds):
    low, high = bounds
    return min(*low[:2], BED[0]-high[0], BED[1]-high[1])


def saved_placement(row, parts):
    if 'gcodeBoundsMm' in row and toolpath_margin(row['gcodeBoundsMm']) < PATH_EDGE:
        raise ValueError('Repack for more skirt clearance')
    plate = Plate(row['id'], row['mark'], row['region'], row['sequence'], row.get('dedicated', False),row["filament"])
    for source in row['parts']:
        part = parts[source['id']]
        pose = next(pose for pose in part.poses if pose.angle == source['yawDeg'])
        if part.digest != source['sha256'] or part.mark != plate.mark or part.region != plate.region or part.filament != plate.filament:
            raise ValueError('Published source changed')
        plate.items.append(Position(part, pose, float(source['xMm']), float(source['yMm'])))
    if not plate.items:
        raise ValueError('Empty published plate')
    plate.validate()
    return plate


def plan(parts, prior=()):
    areas = {}
    for part in parts:
        areas.setdefault((part.mark, part.region, part.filament), []).append(part)
    plates = []
    for (mark, region, filament), batch in sorted(areas.items(), key=lambda p: (VARIANT_ORDER[p[0][0]], p[0][1], p[0][2])):
        new = []
        retained = []
        prefix = 'common' if mark == 'Common' else f'mark{mark}'
        slug = re.sub(r'[^a-z0-9]+', '-', region.lower()).strip('-') + '-' + filament.lower()
        current_parts = {part.id: part for part in batch}
        published_rows = [row for row in prior if row.get('mark') == mark and row.get('region') == region and row.get('filament') == filament]
        for row in published_rows:
            if row.get('status') != 'verified' or not re.fullmatch(rf'{prefix}-{slug}-\d+', row.get('id', '')):
                continue
            try:
                plate = saved_placement(row, current_parts)
            except (KeyError, StopIteration, TypeError, ValueError):
                continue
            retained.append(plate)
            for item in plate.items:
                current_parts.pop(item.part.id)
        last = max((row['sequence'] for row in published_rows if isinstance(row.get('sequence'), int)), default=0)
        ordered = sorted(current_parts.values(), key=lambda p: (not p.single, -p.preferred.width * p.preferred.depth, -p.height, p.id))
        for part in ordered:
            offers = [(plate, offer) for plate in new if not plate.dedicated and not part.single
                      if (offer := plate.offer(part)) is not None]
            if offers:
                plate, offer = min(offers, key=lambda pair: pair[1][0])
            else:
                number = last + len(new) + 1
                plate = Plate(f'{prefix}-{slug}-{number:02}', mark, region, number, part.single, filament)
                new.append(plate)
                offer = plate.offer(part)
            if offer is None:
                raise ValueError(f'No valid placement for {part.id}')
            plate.insert(part, offer)
        for plate in new:
            plate.center()
            plate.validate()
        plates.extend(sorted(retained, key=lambda p: p.sequence) + new)
    return plates


CONTENT_TYPES = b'''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>
 <Default Extension="png" ContentType="image/png"/>
</Types>'''
RELATIONSHIPS = b'''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>
 <Relationship Target="/Metadata/thumbnail.png" Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>
</Relationships>'''
IDENTITY_TRANSFORM = '1 0 0 0 1 0 0 0 1 0 0 0'
EXCLUDE_CONFIG = {'print_host', 'printhost_apikey', 'printhost_cafile', 'printhost_port',
                  'printhost_user', 'printhost_password', 'print_host_webui', 'bed_custom_model', 'bed_custom_texture'}


def process(command, *, timeout=540):
    return subprocess.run([str(value) for value in command], cwd=SCRATCH, capture_output=True,
                          text=True, encoding='utf-8', errors='replace', timeout=timeout, check=False)


def ini_rows(ini):
    parsed = {}
    for line in ini.splitlines():
        line = line.strip()
        if not line or line.startswith(('#', ';')):
            continue
        key, sep, value = line.partition('=')
        if sep:
            parsed[key.strip()] = value.strip()
    return parsed


def check_profile(ini):
    values = ini_rows(ini)
    mismatches = {key: values.get(key) for key, expected in PROFILE_EXPECTED.items()
                  if (values.get(key) or '').strip('"') != expected}
    if mismatches:
        raise ValueError('Embedded PrusaSlicer profile mismatch for ' + ', '.join(sorted(mismatches)))


def slicer_profile(exe):
    ini = SCRATCH / 'profile.ini'
    args = (exe, '--printer-profile', PRINTER_PROFILE, '--print-profile', PRINT_PROFILE,
            '--material-profile', MATERIAL_PROFILE, '--support-material=1', f'--brim-width={BRIM}',
            '--support-material-style=snug', '--threads', '2', '--save', ini)
    result = process(args, timeout=50)
    if result.returncode:
        raise RuntimeError('PrusaSlicer could not resolve the MK3S+ PETG profiles')
    source = ini.read_text(encoding='utf-8-sig')
    check_profile(source)
    rows = ini_rows(source)
    return ('\n'.join(f'; {key} = {value}' for key, value in rows.items() if key not in EXCLUDE_CONFIG) + '\n').encode()


def thumbnail(plate):
    image = Image.new('RGB', (660, 580), '#f6f8fa')
    draw = ImageDraw.Draw(image)
    base_x, base_y, scale = 55, 509, 2.2
    font = ImageFont.load_default(size=15)
    title = ImageFont.load_default(size=24)
    small = ImageFont.load_default(size=13)

    def screen(x, y):
        return (base_x + x * scale, base_y - y * scale)

    draw.text((55, 15), plate.id, fill='#192a39', font=title)
    draw.rectangle((*screen(0, BED[1]), *screen(BED[0], 0)), fill='#fff', outline='#7f91a0', width=2)
    for x in range(25, BED[0], 25):
        draw.line((*screen(x, 0), *screen(x, BED[1])), fill='#e8edf1')
    for y in range(25, BED[1], 25):
        draw.line((*screen(0, y), *screen(BED[0], y)), fill='#e8edf1')
    draw.rectangle((*screen(MARGIN, BED[1] - MARGIN), *screen(BED[0] - MARGIN, MARGIN)), outline='#bdc9d2', width=2)
    for i, item in enumerate(plate.items):
        polygon = [screen(item.x + px, item.y + py) for px, py in item.pose.hull]
        draw.polygon(polygon, fill=COLORS[i % len(COLORS)], outline='#243b4b', width=2)
        center = screen(item.x + item.pose.width / 2, item.y + item.pose.depth / 2)
        label = str(i + 1)
        draw.ellipse((center[0] - 10, center[1] - 10, center[0] + 10, center[1] + 10), fill='#f6f8fa')
        draw.text(center, label, fill='#192a39', anchor='mm', font=font)
    for i, item in enumerate(plate.items):
        draw.text((55 + (i % 4) * 140, 521 + i // 4 * 17), f'{i + 1}  {item.part.id}', fill='#283d50', font=small)
    draw.text((55, 557), f'MK3S+  |  250 x 210 mm  |  {plate.filament} PETG  |  Top view', fill='#526777', font=small)
    stream = BytesIO()
    image.save(stream, format='PNG', optimize=True)
    return stream.getvalue()


def zip_record(archive, name, data):
    entry = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
    entry.compress_type = ZIP_DEFLATED
    archive.writestr(entry, data)


def model_rows(stream, values, template):
    for start in range(0, len(values), 8192):
        batch = values[start:start + 8192]
        stream.write(''.join(template % tuple(entry) for entry in batch).encode())


def make_project(path, plate, profile):
    png = thumbnail(plate)
    model_config = ['<?xml version="1.0" encoding="UTF-8"?><config>']
    with ZipFile(path, 'w', compression=ZIP_DEFLATED, compresslevel=3) as archive:
        zip_record(archive, '[Content_Types].xml', CONTENT_TYPES)
        zip_record(archive, '_rels/.rels', RELATIONSHIPS)
        zip_record(archive, 'Metadata/thumbnail.png', png)
        zip_record(archive, 'Metadata/Slic3r_PE.config', profile)
        model_entry = ZipInfo('3D/3dmodel.model', date_time=(2026, 1, 1, 0, 0, 0))
        model_entry.compress_type = ZIP_DEFLATED
        with archive.open(model_entry, 'w') as stream:
            stream.write(('<?xml version="1.0" encoding="UTF-8"?>\n'
                          '<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
                          'xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">\n'
                          '<metadata name="slic3rpe:Version3mf">1</metadata>\n'
                          f'<metadata name="Title">{escape(plate.id)}</metadata>\n<resources>\n').encode())
            for i, item in enumerate(plate.items, start=1):
                data = item.part.source.read_bytes()
                if sha256(data).hexdigest() != item.part.digest:
                    raise ValueError(f'{item.part.id} changed while packing. Rerun after its Workshop export is complete.')
                mesh = load_mesh(item.part.source, data)
                verts = np.array(mesh.vertices)
                verts[:, :2] = verts[:, :2] @ rotation(item.pose.angle)
                verts[:, :2] += (item.x - item.pose.x_min, item.y - item.pose.y_min)
                verts[:, 2] -= verts[:, 2].min()
                name = quoteattr(item.part.id)
                stream.write(f'<object id="{i}" type="model" name={name}><mesh><vertices>\n'.encode())
                model_rows(stream, verts, '<vertex x="%.6f" y="%.6f" z="%.6f"/>\n')
                stream.write(b'</vertices><triangles>\n')
                model_rows(stream, mesh.faces, '<triangle v1="%d" v2="%d" v3="%d"/>\n')
                stream.write(b'</triangles></mesh></object>\n')
                model_config.append(f'<object id="{i}" instances_count="1"><metadata type="object" key="name" value={name}/>'
                                    f'<volume firstid="0" lastid="{len(mesh.faces) - 1}">'
                                    f'<metadata type="volume" key="name" value={name}/>'
                                    '<metadata type="volume" key="volume_type" value="ModelPart"/>'
                                    '</volume></object>')
            stream.write(b'</resources><build>\n')
            for i, _ in enumerate(plate.items, start=1):
                stream.write(f'<item objectid="{i}" transform="{IDENTITY_TRANSFORM}" printable="1"/>\n'.encode())
            stream.write(b'</build></model>\n')
        zip_record(archive, 'Metadata/Slic3r_PE_model.config', (''.join(model_config) + '</config>').encode())
    return png


def aux_plates():
    gauges=ROOT/"cad"/"hand"/"gauges"
    jobs = (('finish-test-kit','Finish kit','Red',sorted((FINISH/'parts').glob('*.stl'))),
            ('fit-calibration-kit','Hand assembly trials','Black',sorted(gauges.glob('*.stl'))))
    for key,region,color,paths in jobs:
        if len(paths)!=(5 if key=='finish-test-kit' else 7):
            raise ValueError(f'Unexpected input count for {region}')
        fixture=Plate(key,'Generic',region,1,filament=color)
        for path in paths:
            part=read_part(path.stem,'Generic',region,path,filament=color)
            choice = fixture.offer(part)
            if choice is None:
                raise ValueError(f'All required {region} pieces do not fit one plate')
            fixture.insert(part, choice)
        fixture.center()
        fixture.validate()
        yield fixture


GCODE_TOKEN = re.compile(rb'([XYZE])([-+]?\d+(?:\.\d*)?|[-+]?\.\d+)')
TIME = re.compile(rb'^;\s*estimated printing time \(normal mode\)\s*=\s*([^\r\n]+)', re.M)
GRAMS = re.compile(rb'^;\s*(?:total\s+)?filament used \[g\]\s*=\s*([\d.]+)', re.M)
PRINT_OBJECT = re.compile(rb'^; printing object (.+?) id:\d+ copy \d+')
AXES = {b'X': 0, b'Y': 1, b'Z': 2, b'E': 3}


def seconds(raw):
    units = {b'd': 86400, b'h': 3600, b'm': 60, b's': 1}
    return sum(int(number) * units[unit] for number, unit in re.findall(rb'(\d+)\s*([dhms])', raw))


def inspect_gcode(path, plate):
    position = [0.0] * 4
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    active = False
    perimeter = False
    absolute_position = True
    absolute_e = True
    current = None
    printed_objects = set()
    expected_objects = {item.part.id for item in plate.items}

    with path.open('rb') as stream:
        for line in stream:
            if line.startswith(b';TYPE:'):
                kind = line[6:].strip()
                active = kind not in (b'', b'Custom', b'Wipe tower')
                perimeter = kind in (b'Perimeter', b'External perimeter', b'Overhang perimeter', b'Thin wall')
                continue
            if line.startswith(b'; printing object '):
                match = PRINT_OBJECT.match(line)
                current = match.group(1).decode('utf-8') if match else None
                continue
            if line.startswith(b'; stop printing object '):
                current = None
                continue
            if line.startswith(b'M82'):
                absolute_e = True
                continue
            if line.startswith(b'M83'):
                absolute_e = False
                continue
            if not line.startswith(b'G'):
                continue
            command = line.split(None, 1)[0]
            if command in (b'G90', b'G91'):
                absolute_position = command == b'G90'
                continue
            if command not in (b'G0', b'G1', b'G2', b'G3', b'G92'):
                continue
            old = position.copy()
            fields = GCODE_TOKEN.findall(line.split(b';', 1)[0])
            for axis, value in fields:
                index = AXES[axis]
                absolute = absolute_e if index == 3 else absolute_position
                position[index] = float(value) + (0 if absolute or command == b'G92' else position[index])
            if command == b'G92' or not active or position[3] <= old[3] + 1e-8 or (position[:2] == old[:2]):
                continue
            if command in (b'G2', b'G3'):
                raise ValueError('Extruding arcs require a separate extrema calculation')
            for i in range(3):
                lo[i] = min(lo[i], position[i], old[i])
                hi[i] = max(hi[i], position[i], old[i])
            if perimeter and current in expected_objects:
                printed_objects.add(current)
        length = stream.seek(0, os.SEEK_END)
        stream.seek(max(0, length - 256 * 1024))
        tail = stream.read()

    if not all(math.isfinite(n) for n in (*lo, *hi)):
        raise ValueError('No classified printed extrusion was found')
    if lo[0] < -.01 or lo[1] < -.01 or lo[2] < -.01 or any(high > bed + .01 for high, bed in zip(hi, BED)):
        raise ValueError(f'Printed extrusion crossed the build limits: {lo} to {hi}')
    if toolpath_margin((lo,hi)) < PATH_EDGE-1e-5:
        raise ValueError(f'Repack for at least {PATH_EDGE} mm of skirt clearance: {lo} to {hi}')
    lost = expected_objects - printed_objects
    if lost:
        raise ValueError('Sliced object labels missing from perimeter paths: ' + ', '.join(sorted(lost)))
    time, grams = TIME.search(tail), GRAMS.findall(tail)
    if not time or not grams:
        raise ValueError('PrusaSlicer did not report time and filament mass')
    return {'gcodeBoundsMm': [[round(n, 3) for n in lo], [round(n, 3) for n in hi]],
            'estimatedSeconds': seconds(time.group(1)), 'filamentGrams': float(grams[-1]),
            'verifiedPartCount': len(printed_objects)}


def write_json(path, data):
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, prefix='pending-', encoding='utf-8', delete=False) as handle:
        staging = Path(handle.name)
        json.dump(data, handle, indent=2)
        handle.write('\n')
    try:
        staging.replace(path)
    finally:
        staging.unlink(missing_ok=True)


def plate_key(plate, profile, version, support_hash=''):
    payload = {'generator': REVISION, 'script': sha256(Path(__file__).read_bytes()).hexdigest(),
               'id': plate.id, 'profile': sha256(profile).hexdigest(), 'version': version,
               'supportBlockerInput': support_hash,
               'parts': [item.export() for item in plate.items]}
    return sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def validate_plate(exe, profile, version, plate, output, *, force=False, published=None,
                   support_context=None):
    support_hash = support_context.support_sha256 if support_context else ''
    key = plate_key(plate, profile, version, support_hash)
    cache = SCRATCH / 'cache' / key
    log = SCRATCH / 'logs' / f'{plate.id}.log'
    project = output / f'{plate.id}.3mf'
    preview = output / f'{plate.id}.png'
    report = {'id': plate.id, 'mark': plate.mark, 'region': plate.region, 'sequence': plate.sequence, 'filament': plate.filament,
              'dedicated': plate.dedicated, 'parts': [item.export() for item in plate.items]}
    blocker_record = None
    try:
        if (not force and published and published.get('status') == 'verified' and
                report['parts'] == published.get('parts') and
                published.get('supportBlockerInputSha256', '') == support_hash):
            saved = WORKSHOP / 'Plates' / project.name
            saved_preview = WORKSHOP / 'Plates' / preview.name
            if (saved.is_file() and saved_preview.is_file() and sha256(saved.read_bytes()).hexdigest() == published.get('projectSha256')
                    and sha256(saved_preview.read_bytes()).hexdigest() == published.get('previewSha256')):
                shutil.copyfile(saved, project)
                shutil.copyfile(saved_preview, preview)
                return published, True
        stored = [cache.with_suffix(ext) for ext in ('.3mf', '.png', '.json')]
        if not force and all(path.is_file() for path in stored):
            record = json.loads(stored[-1].read_text(encoding='utf-8'))
            if (record.get('status') == 'verified' and record.get('projectSha256') == sha256(stored[0].read_bytes()).hexdigest()
                    and record.get('previewSha256') == sha256(stored[1].read_bytes()).hexdigest()):
                shutil.copyfile(stored[0], project)
                shutil.copyfile(stored[1], preview)
                return dict(report, **record), True
        with tempfile.TemporaryDirectory(prefix='slicer-', dir=SCRATCH) as folder:
            temp = Path(folder)
            source = temp / ('unblocked-' + project.name)
            png = make_project(source, plate, profile)
            slice_project = source
            blocker_record = None
            placed = []
            if support_context:
                placed = support_blockers.placed_eyes(plate, support_context)
                if placed:
                    slice_project = temp / project.name
                    blocker_record = support_blockers.add_blockers(source, slice_project, plate, support_context)
            out = temp / 'check.gcode'
            used = temp / 'effective.ini'
            for count in ('2','1'):
                # Never accept a crashed export even if a file was written.
                out = temp / f'check-{count}.gcode'
                used = temp / f'effective-{count}.ini'
                result = process((exe, '--threads', count, '--dont-arrange', '--save', used,
                                  '--export-gcode', '--output', out, slice_project))
                if not result.returncode and out.is_file() and used.is_file():
                    break
            log_text = f'{result.stdout}\n{result.stderr}'
            log.write_text(log_text, encoding='utf-8', newline='\n')
            if result.returncode or not out.is_file() or not used.is_file():
                raise RuntimeError('PrusaSlicer could not open or slice the saved project; see the local log')
            check_profile(used.read_text(encoding='utf-8-sig'))
            metrics = inspect_gcode(out, plate)
            if placed:
                clearance = support_blockers.verify_support_clearance(out, placed)
                blocker_record.update(clearance)
                if not clearance['passed']:
                    raise ValueError('Support paths cross registered lace clearance probes: ' +
                                     ', '.join(str(i) for i, count in enumerate(
                                         clearance['segmentsCrossingEachEyelet'], start=1) if count))
            warnings = [line.strip() for line in log_text.splitlines() if re.search(r'\bwarning\b', line, re.I)]
            record = dict(metrics, status='verified',
                          projectSha256=sha256(slice_project.read_bytes()).hexdigest(),
                          supportBlockerInputSha256=support_hash,
                          supportBlockers=blocker_record,
                          previewSha256=sha256(png).hexdigest(), warnings=warnings)
            shutil.copyfile(slice_project, stored[0])
            stored[1].write_bytes(png)
            write_json(stored[2], record)
            shutil.copyfile(slice_project, project)
            preview.write_bytes(png)
        return dict(report, **record), False
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        with log.open('a', encoding='utf-8') as handle:
            handle.write(f'\nVERIFICATION: {error}\n')
        failed = dict(report, status='failed', warnings=[str(error)])
        failed['supportBlockerInputSha256'] = support_hash
        failed['supportBlockers'] = blocker_record
        return failed, False


def load_workshop(workshop):
    manifest = json.loads((workshop / 'manifest.json').read_text(encoding='utf-8-sig'))
    if manifest.get('units') != 'mm':
        raise ValueError('Expected the Workshop manifest in millimeters')
    parts = []
    for row in manifest['parts']:
        if not row.get('printable'):
            continue
        identifier, mark = row['id'], row['mark']
        if not re.fullmatch(r'(?:C|43|46)-[A-Z0-9]+(?:-[LR])?', identifier) or mark not in VARIANT_ORDER:
            raise ValueError('Invalid part ID or variant in the Workshop manifest')
        source = workshop / 'Print' / mark / f'{identifier}.stl'
        if not source.resolve().is_relative_to((workshop / 'Print').resolve()) or source.is_symlink():
            raise ValueError(f'Unsafe STL path for {identifier}')
        wanted = Path('Print') / mark / f'{identifier}.stl'
        if Path(row['file']) != wanted:
            raise ValueError(f'Manifest and Print folder disagree for {identifier}')
        parts.append(read_part(identifier, mark, row['region'], source, expected=row['sha256'],filament=row['filament']))
    if not parts or len({part.id for part in parts}) != len(parts):
        raise ValueError('Workshop manifest has duplicate IDs or no printable parts')
    return manifest['revision'], parts


def add_downloads(record):
    record['file'] = f'Plates/{record["id"]}.3mf' if record['status'] == 'verified' else None
    record['preview'] = f'Plates/{record["id"]}.png' if record['status'] == 'verified' else None
    return record


def retire_previous(prior, current):
    """Keep earlier generated pairs out of the active plate folder. Leave user edits alone."""
    enabled = {row['id'] for row in current}
    folder = WORKSHOP / 'Plates'
    archive = SCRATCH / 'superseded'
    if folder.is_symlink() or not folder.resolve().is_relative_to(WORKSHOP.resolve()):
        raise RuntimeError('Unexpected plate folder')
    for row in prior:
        key = row['id']
        if key in enabled or not re.fullmatch(r'[a-zA-Z0-9_-]+', key):
            continue
        for suffix, field_name in (('.3mf', 'projectSha256'), ('.png', 'previewSha256')):
            original = folder / (key + suffix)
            if original.is_symlink() or not original.is_file():
                continue
            digest = sha256(original.read_bytes()).hexdigest()
            if digest != row.get(field_name):
                continue
            archive.mkdir(exist_ok=True)
            target = archive / (key + '-' + digest[:16] + suffix)
            if target.is_symlink() or not target.resolve().is_relative_to(SCRATCH.resolve()):
                raise RuntimeError('Unexpected archive path')
            if target.exists() and sha256(target.read_bytes()).hexdigest() != digest:
                continue
            original.replace(target)


def main():
    global WORKSHOP
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workshop',type=Path,default=WORKSHOP)
    parser.add_argument('--slicer', help='PrusaSlicer console executable')
    parser.add_argument('--jobs', type=int, choices=(1, 2), default=2)
    parser.add_argument('--force', action='store_true', help='Revalidate instead of using the verified cache')
    parser.add_argument('--repack', action='store_true', help='Replace earlier placements with a fresh geometry-only plan')
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--plan-only', action='store_true', help='Write the private plan without building or slicing')
    actions.add_argument('--extras-only', action='store_true', help='Build and validate only the two generic projects')
    options = parser.parse_args()
    WORKSHOP=options.workshop.resolve()
    if not WORKSHOP.is_relative_to((ROOT/"private").resolve()):
        parser.error("Fitted plates belong in the private workspace.")
    for directory in (SCRATCH, SCRATCH / 'logs', SCRATCH / 'cache'):
        directory.mkdir(parents=True, exist_ok=True)
    exe = discover_slicer(options.slicer)
    version = slicer_version(exe)
    profile = slicer_profile(exe)
    profile_hash = sha256(profile).hexdigest()
    variants = []
    published = {}
    if not options.extras_only:
        manifest_path = WORKSHOP / 'manifest.json'
        stitches_path = WORKSHOP / 'Stitches.json'
        snapshot = sha256(manifest_path.read_bytes()).digest()
        stitches_snapshot = sha256(stitches_path.read_bytes()).digest()
        support_context = support_blockers.load_context(manifest_path, stitches_path)
        revision, parts = load_workshop(WORKSHOP)
        try:
            index = json.loads((WORKSHOP / 'plates.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            index = {}
        prior = index.get('plates', [])
        if index.get('profile', {}).get('sha256') == profile_hash and index.get('profile', {}).get('slicerVersion') == version:
            published = {row['id']: row for row in prior}
        variants = plan(parts, [] if options.repack else prior)
        print(f'{revision}: {len(parts)} wearable parts in {len(variants)} planned plates', flush=True)
        if options.plan_only:
            plans = [{'id': plate.id, 'mark': plate.mark, 'region': plate.region, 'sequence': plate.sequence, 'filament': plate.filament,
                      'parts': [item.export() for item in plate.items], 'dedicated': plate.dedicated} for plate in variants]
            write_json(SCRATCH / 'plan.json', plans)
            return

    extras = list(aux_plates())
    results = {}
    failures = []
    with tempfile.TemporaryDirectory(prefix='publication-', dir=SCRATCH) as stage_name:
        stage = Path(stage_name)
        worklist = extras + variants
        with ThreadPoolExecutor(max_workers=options.jobs) as pool:
            queued = {pool.submit(validate_plate, exe, profile, version, plate, stage, force=options.force,
                                  published=published.get(plate.id),
                                  support_context=None if plate.mark == 'Generic' else support_context): plate
                      for plate in worklist}
            for number, task in enumerate(as_completed(queued), start=1):
                record, cache_hit = task.result()
                results[record['id']] = record
                if record['status'] != 'verified':
                    failures.append(record['id'])
                    print(f'Failed: {record["id"]}: {record["warnings"][0]}', flush=True)
                elif queued[task] in extras or number % 10 == 0 or number == len(worklist):
                    print(f'[{number}/{len(worklist)}] {record["id"]} verified' + (' (cached)' if cache_hit else ''), flush=True)

        if failures:
            raise SystemExit(f'{len(failures)} plates failed verification. Previous set retained. Review build/plates/logs and rerun.')
        extra_records = []
        for plate in extras:
            row = results[plate.id]
            if row['status'] == 'verified':
                shutil.copyfile(stage / f'{plate.id}.3mf', FINISH / f'{plate.id}.3mf')
                row['file'] = f'cad/finish/{plate.id}.3mf'
            extra_records.append(row)
        if not options.extras_only:
            if (sha256(manifest_path.read_bytes()).digest() != snapshot or
                    sha256(stitches_path.read_bytes()).digest() != stitches_snapshot):
                raise SystemExit('The Workshop manifest or Stitches.json changed during verification. Run against the completed export.')
            rows = [add_downloads(results[plate.id]) for plate in variants]
            payload = {'version': 1, 'manifestRevision': revision,
                       'printer': {'name': PRINTER_PROFILE, 'bedMm': list(BED), 'nozzleMm': 0.4,
                                   'marginMm': MARGIN, 'gapMm': GAP, 'brimMm': BRIM},
                       'profile': {'print': PRINT_PROFILE, 'material': MATERIAL_PROFILE, 'supportStyle': 'snug',
                        'sha256': profile_hash, 'slicerVersion': version,
                        'supportBlockers': {'revision': support_blockers.REVISION,
                                            'inputSha256': support_context.support_sha256}},
                       'archive': 'Plates.zip', 'wearableParts': len(parts),
                       'plates': rows, 'extras': extra_records}
            final = WORKSHOP / 'Plates'
            final.mkdir(parents=True, exist_ok=True)
            for row in rows:
                if row['status'] == 'verified':
                    for extension in ('.3mf', '.png'):
                        name = row['id'] + extension
                        shutil.copyfile(stage / name, final / name)
            write_json(WORKSHOP / 'plates.json', payload)
            archive = stage / 'Plates.zip'
            with ZipFile(archive, 'w', compression=ZIP_DEFLATED, compresslevel=2) as zipped:
                zipped.write(WORKSHOP / 'plates.json', 'plates.json')
                for row in rows:
                    for key in ('file', 'preview'):
                        zipped.write(WORKSHOP / row[key], row[key], compress_type=0)
            archive.replace(WORKSHOP / 'Plates.zip')
            retire_previous(prior, rows)


if __name__ == '__main__':
    main()
