"""Build the private C1 stand-free assembly atlas from workshop sources."""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from matplotlib import colors as mpl_colors
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader, simpleSplit

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'private' / 'Workshop' / 'manifest.json'
STITCHES = ROOT / 'private' / 'Workshop' / 'Stitches.json'
GLB = ROOT / 'private' / 'Workshop' / 'armor.glb'
OUT = ROOT / 'private' / 'Workshop' / 'Atlas.pdf'
OUT_JSON = ROOT / 'private' / 'Workshop' / 'Atlas.json'
BUILD = ROOT / 'build' / 'atlas'
PAGE_W, PAGE_H = landscape(letter)

PALETTE = {
    'Garnet': '#6c1020', 'Crimson': '#b51c2a', 'Scarlet': '#d43a3d',
    'Gold': '#d8a84d', 'Champagne': '#dec488', 'Amber': '#db8b35',
    'Steel': '#8793a1', 'Pewter': '#b5bcc4', 'Carbon': '#333942',
    'Ice': '#c9e1e9', 'Liner': '#4c756e', 'Matte': '#757a7d',
}
INK = colors.HexColor('#172536')
MUTED = colors.HexColor('#566677')
ACCENT = colors.HexColor('#b42b36')
RULE = colors.HexColor('#d7dde3')


def register_fonts() -> tuple[str, str]:
    regular, display = 'Helvetica', 'Helvetica-Bold'
    try:
        pdfmetrics.registerFont(TTFont('AtlasSans', r'C:\Windows\Fonts\arial.ttf'))
        pdfmetrics.registerFont(TTFont('AtlasSerif', r'C:\Windows\Fonts\georgia.ttf'))
        regular, display = 'AtlasSans', 'AtlasSerif'
    except Exception:
        pass
    return regular, display


def short_text(value: str, limit: int = 34) -> str:
    value = re.sub(r'\s+', ' ', str(value or '')).strip()
    return value if len(value) <= limit else value[:limit - 1].rstrip() + '…'


def lacing_reference(part: dict, stitch_pages: dict[str, int]) -> tuple[str, int | None]:
    details = part.get('details') or {}
    lace = int(details.get('eyeletPairs') or 0) > 0
    tie = bool(details.get('stitches'))
    page = stitch_pages.get(part['id']) if lace or tie else None
    if lace and tie: return 'LACE + TIE', page
    if lace: return '2 mm LACE', page
    if tie: return '1 mm TIE', page
    return 'NON-LACED', None


def assembly_summary(parts: list[dict], stitch_pages: dict[str, int]) -> dict[str, object]:
    def selected(predicate):
        return [p for p in parts if predicate(p)]
    joints = selected(lambda p: p.get('mount') in {'gate-pin', 'hand-pin', 'crown-pivot', 'lift-arm', 'hip-release'})
    shirt_lights = selected(lambda p: p.get('mount') == 'lighting' and p.get('region') == 'Reactor')
    shoulder_peels = selected(lambda p: p.get('mount') == 'upper-peel')
    lower_peels = selected(lambda p: p.get('mount') == 'tear')
    flex_wrap = selected(lambda p: p.get('region') == 'Abdomen' and p.get('mount') == 'flex')
    stitched = [p for p in parts if p.get('details', {}).get('stitches')]
    laced = [p for p in parts if int(p.get('details', {}).get('eyeletPairs') or 0) > 0]
    if any(p['id'] not in stitch_pages for p in stitched + laced):
        raise RuntimeError('An active C1 lacing/stitch part has no Stitches.pdf page mapping')
    return {
        'printedJointParts': [p['id'] for p in joints if p.get('printable')],
        'shirtLightParts': [p['id'] for p in shirt_lights],
        'shoulderPeelParts': [p['id'] for p in shoulder_peels],
        'lowerPeelParts': [p['id'] for p in lower_peels],
        'postPickupAbdominalWrapParts': [p['id'] for p in flex_wrap],
        'lacedPartCount': len(laced),
        'stitchedPartCount': len(stitched),
        'lacingMapPartCount': len(stitch_pages),
    }


def world_vertices(scene: trimesh.Scene, pid: str) -> tuple[np.ndarray, np.ndarray]:
    transform, geom_name = scene.graph[pid]
    mesh = scene.geometry[geom_name]
    verts = trimesh.transform_points(mesh.vertices, transform)
    # GLB axes are X, height, depth; manifest and atlas use X, lateral, height in mm.
    canonical = np.column_stack((verts[:, 0], -verts[:, 2], verts[:, 1])) * 1000.0
    return canonical, mesh.faces


def projection(meshes: list[tuple[np.ndarray, np.ndarray, str]], path: Path,
               view: tuple[float, float], inner: bool, size: tuple[int, int],
               number_ids: list[str] | None = None) -> dict[str, tuple[float, float, float]]:
    fig = plt.figure(figsize=(size[0] / 180, size[1] / 180), dpi=180, facecolor='#f7f9fb')
    ax = fig.add_subplot(111, projection='3d')
    ax.set_facecolor('#f7f9fb')
    all_points: list[np.ndarray] = []
    centroids: dict[str, tuple[float, float, float]] = {}
    grouped: dict[tuple[str, float], list[np.ndarray]] = defaultdict(list)
    for verts, faces, tag in meshes:
        if not len(faces):
            continue
        pid, finish, is_shell = tag.split('|')
        alpha = 0.14 if inner and is_shell == '1' else 1.0
        col = PALETTE.get(finish, '#88929a')
        tris = verts[faces]
        grouped[(col, alpha)].append(tris)
        all_points.append(verts)
        centroids[pid] = tuple(np.mean(verts, axis=0).tolist())
    for (col, alpha), groups in grouped.items():
        poly = Poly3DCollection(np.concatenate(groups, axis=0), facecolors=mpl_colors.to_rgba(col, alpha),
                                edgecolors=mpl_colors.to_rgba('#273747', 0.27 if alpha > 0.5 else 0.08),
                                linewidths=0.11, antialiased=True)
        ax.add_collection3d(poly)
    pts = np.vstack(all_points) if all_points else np.zeros((1, 3))
    low, high = np.min(pts, axis=0), np.max(pts, axis=0)
    center = (low + high) / 2
    spans = np.maximum(high - low, 1)
    pad = max(spans) * 0.08
    ax.set_xlim(center[0] - max(spans) / 2 - pad, center[0] + max(spans) / 2 + pad)
    ax.set_ylim(center[1] - max(spans) / 2 - pad, center[1] + max(spans) / 2 + pad)
    ax.set_zlim(center[2] - max(spans) / 2 - pad, center[2] + max(spans) / 2 + pad)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=view[0], azim=view[1])
    for number, pid in enumerate(number_ids or [], 1):
        if pid not in centroids:
            continue
        x, y, z = centroids[pid]
        ax.text(x, y, z, str(number), color='#132233', fontsize=9, ha='center', va='center',
                bbox={'boxstyle': 'circle,pad=.20', 'fc': '#ffffff', 'ec': '#b42b36', 'lw': 1.1, 'alpha': .98})
    ax.set_axis_off()
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
    fig.savefig(path, dpi=180, facecolor='#f7f9fb', bbox_inches='tight', pad_inches=0.02)
    plt.close(fig)
    return centroids


def render_scope(parts: list[dict], scene: trimesh.Scene, out: Path, inner: bool) -> dict[str, tuple[float, float, float]]:
    meshes = []
    for p in parts:
        try:
            v, f = world_vertices(scene, p['id'])
        except Exception:
            continue
        shell = '1' if p.get('mount') in ('overlay', 'cap', 'float') else '0'
        meshes.append((v, f, f"{p['id']}|{p.get('finish', 'Steel')}|{shell}"))
    return projection(meshes, out, (19, -58 if not inner else 122), inner, (1600, 1150))


def render_numbered(parts: list[dict], scene: trimesh.Scene, out: Path, key_ids: list[str]) -> None:
    meshes = []
    for p in parts:
        try: v, f = world_vertices(scene, p['id'])
        except Exception: continue
        shell = '1' if p.get('mount') in ('overlay', 'cap', 'float') else '0'
        meshes.append((v, f, f"{p['id']}|{p.get('finish', 'Steel')}|{shell}"))
    projection(meshes, out, (19, -58), False, (1600, 1150), key_ids)


def pick_callouts(parts: list[dict]) -> list[dict]:
    priority = {'controller': 100, 'bib': 99, 'crown-pivot': 95, 'lift-arm': 94, 'reactor': 90,
                'upper-peel': 98, 'tear': 97, 'hip-release': 96, 'carry': 94,
                'gate-pin': 93, 'hand-pin': 92, 'lighting': 91, 'flex': 90,
                'cord': 88, 'carrier': 78, 'belt': 75, 'cuff': 73, 'palm': 72, 'diffuser': 70}
    ranked = sorted(parts, key=lambda p: (priority.get(p.get('mount', ''), 0), p.get('volume') or 0), reverse=True)
    result = []
    seen = set()
    for p in ranked:
        name = p.get('name', '')
        if p['id'] in seen: continue
        result.append(p); seen.add(p['id'])
        if len(result) == 6: break
    return result


def safe_region(region: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', region.lower()).strip('-')


def draw_header(c: canvas.Canvas, title: str, subtitle: str, regular: str, display: str) -> None:
    c.setFillColor(INK); c.setFont(display, 25); c.drawString(30, PAGE_H - 37, title)
    c.setFillColor(MUTED); c.setFont(regular, 9); c.drawString(31, PAGE_H - 54, subtitle)
    c.setStrokeColor(RULE); c.setLineWidth(.7); c.line(30, PAGE_H - 64, PAGE_W - 30, PAGE_H - 64)


def put_image(c: canvas.Canvas, path: Path, x: float, y: float, w: float, h: float) -> None:
    c.drawImage(ImageReader(str(path)), x, y, width=w, height=h, preserveAspectRatio=True, anchor='c', mask='auto')


def draw_sequence_page(c: canvas.Canvas, regular: str, display: str, summary: dict[str, object]) -> None:
    c.setFillColor(INK); c.setFont(display, 23); c.drawString(30, PAGE_H - 37, 'C1 setup and pickup sequence')
    c.setFillColor(MUTED); c.setFont(regular, 9)
    c.drawString(31, PAGE_H - 54, 'Stand-free order · printed finger joints · separate garment lighting · no external assembly tools')
    c.setStrokeColor(RULE); c.setLineWidth(.7); c.line(30, PAGE_H - 64, PAGE_W - 30, PAGE_H - 64)
    columns = [
        (36, '01  Before pickup', [
            'Keep the torso entry open and both rear leaves free. The paired printed carry shoes support the bare torso during a stand-free pickup.',
            'Leave both arm assemblies off while entering. Keep the printed shoulder joints and pull paths clear; the arms are fitted independently after the torso is seated.',
            'Keep the shoulder peel release and lower peel release distinct and visible. The wide upper grip is the shoulder release; the lower grip is the lower-entry peel.',
            'Use the molded printed pins, gates, pivots and joints by hand. No wrench, driver or external assembly tool is part of the C1 dressing sequence.',
        ]),
        (405, '02  After pickup', [
            'Fit the removable abdominal wrap after pickup. Remove it before reversing the entry sequence.',
            'Mount the shirt lights on the soft bib / garment, separate from the rigid armor shell. Keep their leads on the garment; do not bridge the light to the chest shell.',
            'Attach each arm as its own assembly after torso pickup. Confirm its printed joints and textile release paths move freely before closing the torso entry.',
            'Use the lacing marks printed on labels to find the matching Stitches.pdf page. LACE means 2 mm cord; TIE means 1 mm soft stitch; NON-LACED means no cord/tie path.',
        ]),
    ]
    for x, heading, items in columns:
        width = 350
        c.setFillColor(INK); c.setFont(display, 14); c.drawString(x, PAGE_H - 96, heading)
        yy = PAGE_H - 123
        for idx, text in enumerate(items, 1):
            c.setFillColor(ACCENT); c.setFont(display, 10); c.drawString(x, yy, f'{idx:02d}')
            lines = simpleSplit(text, regular, 9, width - 34)
            c.setFillColor(MUTED); c.setFont(regular, 9)
            for line in lines:
                c.drawString(x + 32, yy, line); yy -= 12
            yy -= 16
    c.setFillColor(colors.HexColor('#EEF3F7')); c.roundRect(36, 50, PAGE_W - 72, 63, 7, fill=1, stroke=0)
    c.setFillColor(INK); c.setFont(display, 9)
    c.drawString(49, 94, 'C1 assembly cross-check')
    c.setFillColor(MUTED); c.setFont(regular, 8.2)
    rows = [
        f"{len(summary['printedJointParts'])} hand-operated printed pin/pivot parts · {len(summary['shirtLightParts'])} separate shirt-light items · {len(summary['shoulderPeelParts'])} shoulder peels · {len(summary['lowerPeelParts'])} lower peels",
        f"{len(summary['postPickupAbdominalWrapParts'])} flexible abdominal-wrap parts fit after pickup · lacing/tie instructions cross-reference Stitches.pdf",
    ]
    for i, line in enumerate(rows): c.drawString(49, 77 - i * 13, line)
    c.setFillColor(MUTED); c.setFont(regular, 7); c.drawRightString(PAGE_W - 30, 26, 'Assembly atlas page 2')
    c.showPage()


def build() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    stitches = json.loads(STITCHES.read_text(encoding='utf-8'))
    if manifest.get('revision') != 'C1':
        raise RuntimeError(f"Atlas expects the C1 manifest, found {manifest.get('revision')}")
    if stitches.get('revision') != manifest.get('revision'):
        raise RuntimeError(f"Stitches map revision {stitches.get('revision')} does not match manifest {manifest.get('revision')}")
    stitch_pages = {str(pid): int(pageno) for pid, pageno in stitches.get('pdf_pages_by_id', {}).items()}
    scene = trimesh.load(str(GLB), force='scene')
    parts = manifest['parts']
    ids = {p['id'] for p in parts}
    if len(ids) != len(parts): raise RuntimeError('Manifest contains duplicate part IDs')
    nodes = set(scene.graph.nodes_geometry)
    missing = sorted(ids - nodes)
    if missing:
        raise RuntimeError(f'{len(missing)} manifest IDs are missing from armor.glb: {missing[:8]}')
    printable = [p for p in parts if p.get('printable')]
    summary = assembly_summary(parts, stitch_pages)

    regular, display = register_fonts()
    c = canvas.Canvas(str(OUT), pagesize=landscape(letter), pageCompression=1)
    c.setTitle('C1 Mark 43 and Mark 46 Assembly Atlas')
    c.setAuthor('Workshop assembly reference')
    page = 0
    page_by_id: dict[str, set[int]] = defaultdict(set)
    index_pages: dict[str, list[int]] = defaultdict(list)

    # Cover with paired full-suit projections.
    page += 1
    draw_header(c, 'Assembly atlas', 'C1 shared base and Mark 43 / Mark 46 variants · millimeters · workshop reference', regular, display)
    for mark, x in [('43', 35), ('46', 407)]:
        scope = [p for p in parts if p.get('mark') in ('Common', mark)]
        img = BUILD / f'overview-{mark}.png'
        render_scope(scope, scene, img, False)
        put_image(c, img, x, 112, 350, 410)
        c.setFillColor(INK); c.setFont(display, 14); c.drawCentredString(x + 175, 91, f'Mark {mark}')
        c.setFillColor(MUTED); c.setFont(regular, 8); c.drawCentredString(x + 175, 77, f"{sum(p.get('mark') == 'Common' for p in scope)} shared + {sum(p.get('mark') == mark for p in scope)} variant entries")
    c.setFillColor(MUTED); c.setFont(regular, 8)
    c.drawString(34, 36, 'C1 fitted parts on the assembled GLB; numbered leaders identify representative items.')
    c.setFillColor(INK); c.setFont(display, 7); c.drawString(34, 55, 'Shared finish palette')
    legend = [('red', '#b51c2a'), ('gold', '#d8a84d'), ('silver', '#8793a1'), ('carbon', '#333942'), ('ice', '#c9e1e9'), ('liner', '#4c756e')]
    xx = 119
    for label, color in legend:
        c.setFillColor(colors.HexColor(color)); c.roundRect(xx, 52, 11, 9, 2, fill=1, stroke=0)
        c.setFillColor(MUTED); c.setFont(regular, 7); c.drawString(xx + 15, 54, label)
        xx += 83
    c.showPage()

    # Stand-free C1 pickup and clothing/electronics sequence.
    page += 1
    draw_sequence_page(c, regular, display, summary)

    regions = sorted({p.get('region', 'Unassigned') for p in parts})
    # Region pages: assembled surface and a reverse-facing internal/interface view.
    for region in regions:
        marks = [None] if region == 'Entry' else ['43', '46']
        for mark in marks:
            page += 1
            scope = [p for p in parts if p.get('region') == region and (mark is None or p.get('mark') in ('Common', mark))]
            mark_label = 'both variants' if mark is None else f'Mark {mark}'
            title = f'{region} · {mark_label}'
            count_print = sum(bool(p.get('printable')) for p in scope)
            count_stock = len(scope) - count_print
            draw_header(c, title, f'C1 region assembly · {count_print} printed parts · {count_stock} bought/cut stock items · shared base plus variant', regular, display)
            outer_path = BUILD / f'{safe_region(region)}-{mark}-outer.png'
            inner_path = BUILD / f'{safe_region(region)}-{mark}-inner.png'
            keys = pick_callouts(scope)
            render_numbered(scope, scene, outer_path, [p['id'] for p in keys])
            render_scope(scope, scene, inner_path, True)
            put_image(c, outer_path, 24, 105, 474, 402)
            c.setFillColor(INK); c.setFont(regular, 8); c.drawString(40, 91, 'OUTSIDE / ASSEMBLED')
            put_image(c, inner_path, 500, 275, 265, 232)
            c.setFillColor(INK); c.setFont(regular, 8); c.drawString(513, 262, 'INSIDE / INTERFACES')

            c.setFillColor(INK); c.setFont(display, 11); c.drawString(510, 237, 'Part key')
            yy = 220
            for i, p in enumerate(keys, 1):
                c.setFillColor(ACCENT); c.circle(517, yy + 2, 7, fill=1, stroke=0)
                c.setFillColor(colors.white); c.setFont(regular, 7); c.drawCentredString(517, yy - .5, str(i))
                c.setFillColor(INK); c.setFont(regular, 7.7); c.drawString(529, yy, p['id'])
                stock = '' if p.get('printable') else ' · stock'
                lacing, map_page = lacing_reference(p, stitch_pages)
                code = {'2 mm LACE': 'L2', '1 mm TIE': 'T1', 'LACE + TIE': 'L2+T1', 'NON-LACED': 'NO LACE'}[lacing]
                map_text = f'{code} / S{map_page}' if map_page is not None else code
                c.setFillColor(MUTED); c.drawString(575, yy, short_text(p.get('name', ''), 26) + stock)
                c.setFillColor(ACCENT if map_page is not None else MUTED); c.drawRightString(765, yy, map_text)
                yy -= 15
            c.setStrokeColor(RULE); c.line(510, yy - 2, 765, yy - 2)
            c.setFillColor(INK); c.setFont(display, 9); c.drawString(510, yy - 18, 'Layer notes')
            c.setFillColor(MUTED); c.setFont(regular, 7.5)
            notes = [
                'Outside views show the shell and finish layers.',
                'Inside views show interfaces; printed pivots and pins are hand-assembled.',
                'Identify left and right from the wearer’s perspective.',
                'L2 is 2 mm cord; T1 is 1 mm tie; NO LACE has no tie path.',
                'The S## suffix is the page number in Stitches.pdf.',
            ]
            for j, note in enumerate(notes): c.drawString(510, yy - 33 - 12*j, note)
            c.setFillColor(MUTED); c.setFont(regular, 7)
            c.drawString(28, 47, f"Full region ID register is on the index pages. Current page covers {len(scope)} IDs; assembly view includes manifest-marked stock geometry where present.")
            c.drawRightString(PAGE_W - 30, 26, f'Atlas page {page}')
            c.showPage()
            for p in scope: page_by_id[p['id']].add(page)

    # Entry/packaging and other non-wearable stock are still indexed and mapped to stock pages.
    stock_regions = sorted({p.get('region', 'Unassigned') for p in parts if not p.get('printable') and p.get('region') != 'Entry'})
    for region in stock_regions:
        stock = [p for p in parts if p.get('region') == region and not p.get('printable')]
        if not stock: continue
        page += 1
        draw_header(c, f'{region} · Bought and cut stock', f'C1 nonprinted pieces · {len(stock)} entries · grouped stock maps to wearable subassemblies', regular, display)
        c.setFillColor(INK); c.setFont(display, 13); c.drawString(35, PAGE_H - 95, 'Items and intended region')
        yy = PAGE_H - 119
        for i, p in enumerate(stock):
            if yy < 54:
                c.drawRightString(PAGE_W - 30, 26, f'Atlas page {page}'); c.showPage(); page += 1
                draw_header(c, f'{region} · Bought and cut stock (continued)', 'C1 stock register · continuation', regular, display); yy = PAGE_H - 95
            c.setFillColor(ACCENT if i % 2 == 0 else INK); c.setFont(display, 8); c.drawString(38, yy, p['id'])
            c.setFillColor(INK); c.setFont(regular, 8); c.drawString(112, yy, short_text(p.get('name', ''), 70))
            c.setFillColor(MUTED); c.drawRightString(PAGE_W - 39, yy, f"{p.get('side') or 'center'} · {p.get('mount','')}")
            yy -= 12
            page_by_id[p['id']].add(page)
        c.drawRightString(PAGE_W - 30, 26, f'Atlas page {page}')
        c.showPage()

    # Alphabetic-by-ID index. Include every manifest entry, including stock.
    sorted_parts = sorted(parts, key=lambda p: p['id'])
    per_page = 80
    for offset in range(0, len(sorted_parts), per_page):
        page += 1
        chunk = sorted_parts[offset:offset + per_page]
        draw_header(c, 'Part ID index', f"C1 manifest · entries {offset + 1}–{offset + len(chunk)} of {len(parts)} · P = printed · S = bought/cut stock", regular, display)
        cols = 4; col_w = (PAGE_W - 60) / cols; rows = math.ceil(len(chunk) / cols)
        for idx, p in enumerate(chunk):
            col = idx // rows; row = idx % rows
            x = 30 + col * col_w; y = PAGE_H - 88 - row * 25
            c.setFillColor(ACCENT if p.get('printable') else colors.HexColor('#637b70'))
            c.roundRect(x, y - 3, 14, 12, 2, fill=1, stroke=0)
            c.setFillColor(colors.white); c.setFont(regular, 6.4); c.drawCentredString(x + 7, y, 'P' if p.get('printable') else 'S')
            c.setFillColor(INK); c.setFont(display, 7.4); c.drawString(x + 20, y, p['id'])
            c.setFillColor(MUTED); c.setFont(regular, 7.2); c.drawString(x + 79, y, short_text(p.get('name', ''), 26))
            c.setFillColor(MUTED); c.setFont(regular, 6.9); c.drawString(x + 20, y - 9, f"{p.get('region','')} · {p.get('mark','')} · {p.get('side') or 'center'}")
            page_by_id[p['id']].add(page)
        c.setFillColor(MUTED); c.setFont(regular, 7); c.drawString(30, 30, 'Part pages are the region views; use the matching region and Mark 43 / Mark 46 sheet for context.')
        c.drawRightString(PAGE_W - 30, 26, f'Atlas page {page}')
        c.showPage()

    c.save()
    all_missing = sorted(ids - set(page_by_id))
    if all_missing:
        raise RuntimeError(f'{len(all_missing)} manifest entries have no PDF page mapping: {all_missing[:12]}')
    mapping = {pid: sorted(pages) for pid, pages in sorted(page_by_id.items())}
    lacing_status = {p['id']: lacing_reference(p, stitch_pages)[0] for p in parts}
    lacing_pages = {p['id']: stitch_pages[p['id']] for p in parts if lacing_status[p['id']] != 'NON-LACED' and p['id'] in stitch_pages}
    data = {'revision': manifest['revision'], 'units': 'mm', 'pdf': 'Atlas.pdf', 'page_count': page,
            'manifest_entries': len(parts), 'printable_entries': len(printable),
            'nonprinted_entries': len(parts) - len(printable), 'pdf_pages_by_id': mapping,
            'lacing_map_pdf': 'Stitches.pdf', 'lacing_pages_by_id': lacing_pages,
            'lacing_status_by_id': lacing_status, 'assembly': summary}
    OUT_JSON.write_text(json.dumps(data, indent=2), encoding='utf-8')

    # Reopen, count pages, render thumbnail sheets, and confirm all IDs appear in the mapping.
    import pymupdf as fitz
    doc = fitz.open(str(OUT))
    if len(doc) != page: raise RuntimeError(f'PDF count mismatch: expected {page}, got {len(doc)}')
    text = '\n'.join(pg.get_text() for pg in doc)
    missing_text = [pid for pid in ids if pid not in text]
    if missing_text: raise RuntimeError(f'{len(missing_text)} part IDs lack searchable PDF text: {missing_text[:10]}')
    for idx, pg in enumerate(doc, 1):
        bad_blocks = [block for block in pg.get_text('blocks') if block[4].strip() and
                      (block[0] < -0.5 or block[1] < -0.5 or block[2] > PAGE_W + 0.5 or block[3] > PAGE_H + 0.5)]
        if bad_blocks: raise RuntimeError(f'Page {idx} has text outside the PDF page bounds')
    active_lacing = [p['id'] for p in parts if p.get('details', {}).get('eyeletPairs', 0) or p.get('details', {}).get('stitches')]
    if active_lacing and ('Stitches.pdf' not in text or 'L2' not in text or 'T1' not in text):
        raise RuntimeError('Atlas lacing legend or Stitches.pdf cross-reference is missing')
    for i, pg in enumerate(doc):
        pix = pg.get_pixmap(matrix=fitz.Matrix(.55, .55), alpha=False)
        pix.save(str(BUILD / f'page-{i + 1:02d}.png'))
    doc.close()
    print(json.dumps({'pdf': str(OUT), 'pages': page, 'manifest': len(parts), 'printable': len(printable),
                      'nonprinted': len(parts) - len(printable), 'mapped_ids': len(mapping), 'all_ids_mapped': not all_missing}, indent=2))


if __name__ == '__main__':
    build()
