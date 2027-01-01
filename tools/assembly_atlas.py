"""Build the private B4 assembly atlas from the workshop manifest and GLB."""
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
from reportlab.lib.utils import ImageReader

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'private' / 'Workshop' / 'manifest.json'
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
                'lighting': 88, 'repeater': 86, 'cord': 84, 'bolts': 80,
                'carrier': 78, 'belt': 75, 'cuff': 73, 'palm': 72, 'diffuser': 70}
    ranked = sorted(parts, key=lambda p: (priority.get(p.get('mount', ''), 0), p.get('volume') or 0), reverse=True)
    result = []
    seen = set()
    for p in ranked:
        name = p.get('name', '')
        if p['id'] in seen: continue
        result.append(p); seen.add(p['id'])
        if len(result) == 10: break
    return result


def safe_region(region: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', region.lower()).strip('-')


def draw_header(c: canvas.Canvas, title: str, subtitle: str, regular: str, display: str) -> None:
    c.setFillColor(INK); c.setFont(display, 25); c.drawString(30, PAGE_H - 37, title)
    c.setFillColor(MUTED); c.setFont(regular, 9); c.drawString(31, PAGE_H - 54, subtitle)
    c.setStrokeColor(RULE); c.setLineWidth(.7); c.line(30, PAGE_H - 64, PAGE_W - 30, PAGE_H - 64)


def put_image(c: canvas.Canvas, path: Path, x: float, y: float, w: float, h: float) -> None:
    c.drawImage(ImageReader(str(path)), x, y, width=w, height=h, preserveAspectRatio=True, anchor='c', mask='auto')


def build() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    scene = trimesh.load(str(GLB), force='scene')
    parts = manifest['parts']
    ids = {p['id'] for p in parts}
    nodes = set(scene.graph.nodes_geometry)
    missing = sorted(ids - nodes)
    if missing:
        raise RuntimeError(f'{len(missing)} manifest IDs are missing from armor.glb: {missing[:8]}')
    printable = [p for p in parts if p.get('printable')]
    if manifest.get('revision') != 'B4':
        raise RuntimeError(f"Atlas expects the B4 manifest, found {manifest.get('revision')}")

    regular, display = register_fonts()
    c = canvas.Canvas(str(OUT), pagesize=landscape(letter), pageCompression=1)
    c.setTitle('B4 Mark 43 and Mark 46 Assembly Atlas')
    c.setAuthor('Workshop assembly reference')
    page = 0
    page_by_id: dict[str, set[int]] = defaultdict(set)
    index_pages: dict[str, list[int]] = defaultdict(list)

    # Cover with paired full-suit projections.
    page += 1
    draw_header(c, 'Assembly atlas', 'B4 shared base and Mark 43 / Mark 46 variants · millimeters · workshop reference', regular, display)
    for mark, x in [('43', 35), ('46', 407)]:
        scope = [p for p in parts if p.get('mark') in ('Common', mark)]
        img = BUILD / f'overview-{mark}.png'
        render_scope(scope, scene, img, False)
        put_image(c, img, x, 112, 350, 410)
        c.setFillColor(INK); c.setFont(display, 14); c.drawCentredString(x + 175, 91, f'Mark {mark}')
        c.setFillColor(MUTED); c.setFont(regular, 8); c.drawCentredString(x + 175, 77, f"{sum(p.get('mark') == 'Common' for p in scope)} shared + {sum(p.get('mark') == mark for p in scope)} variant entries")
    c.setFillColor(MUTED); c.setFont(regular, 8)
    c.drawString(34, 36, 'Assembly pages show named B4 parts on the assembled GLB; numbered leaders identify representative items.')
    c.setFillColor(INK); c.setFont(display, 7); c.drawString(34, 55, 'Shared finish palette')
    legend = [('red', '#b51c2a'), ('gold', '#d8a84d'), ('silver', '#8793a1'), ('carbon', '#333942'), ('ice', '#c9e1e9'), ('liner', '#4c756e')]
    xx = 119
    for label, color in legend:
        c.setFillColor(colors.HexColor(color)); c.roundRect(xx, 52, 11, 9, 2, fill=1, stroke=0)
        c.setFillColor(MUTED); c.setFont(regular, 7); c.drawString(xx + 15, 54, label)
        xx += 83
    c.showPage()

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
            draw_header(c, title, f'B4 region assembly · {count_print} printed parts · {count_stock} bought/cut stock items · shared base plus variant', regular, display)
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
                c.setFillColor(MUTED); c.drawString(575, yy, short_text(p.get('name', ''), 28) + stock)
                yy -= 15
            c.setStrokeColor(RULE); c.line(510, yy - 2, 765, yy - 2)
            c.setFillColor(INK); c.setFont(display, 9); c.drawString(510, yy - 18, 'Layer notes')
            c.setFillColor(MUTED); c.setFont(regular, 7.5)
            notes = [
                'Outside views show the shell and finish layers.',
                'Inside views highlight mounting surfaces behind the overlays.',
                'Identify both left and right from the wearer’s perspective.',
                'Match each ID to the B4 manifest before cutting hardware.',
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
        draw_header(c, f'{region} · Bought and cut stock', f'B4 nonprinted pieces · {len(stock)} entries · grouped hardware can map to multiple wearable subassemblies', regular, display)
        c.setFillColor(INK); c.setFont(display, 13); c.drawString(35, PAGE_H - 95, 'Items and intended region')
        yy = PAGE_H - 119
        for i, p in enumerate(stock):
            if yy < 54:
                c.drawRightString(PAGE_W - 30, 26, f'Atlas page {page}'); c.showPage(); page += 1
                draw_header(c, f'{region} · Bought and cut stock (continued)', f'B4 stock register · continuation', regular, display); yy = PAGE_H - 95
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
        draw_header(c, 'Part ID index', f"B4 manifest · entries {offset + 1}–{offset + len(chunk)} of {len(parts)} · P = printed · S = bought/cut stock", regular, display)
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
    data = {'revision': manifest['revision'], 'units': 'mm', 'pdf': 'Atlas.pdf', 'page_count': page,
            'manifest_entries': len(parts), 'printable_entries': len(printable),
            'nonprinted_entries': len(parts) - len(printable), 'pdf_pages_by_id': mapping}
    OUT_JSON.write_text(json.dumps(data, indent=2), encoding='utf-8')

    # Reopen, count pages, render thumbnail sheets, and confirm all IDs appear in the mapping.
    import pymupdf as fitz
    doc = fitz.open(str(OUT))
    if len(doc) != page: raise RuntimeError(f'PDF count mismatch: expected {page}, got {len(doc)}')
    text = '\n'.join(pg.get_text() for pg in doc)
    missing_text = [pid for pid in ids if pid not in text]
    if missing_text: raise RuntimeError(f'{len(missing_text)} part IDs lack searchable PDF text: {missing_text[:10]}')
    for i, pg in enumerate(doc):
        pix = pg.get_pixmap(matrix=fitz.Matrix(.55, .55), alpha=False)
        pix.save(str(BUILD / f'page-{i + 1:02d}.png'))
    doc.close()
    print(json.dumps({'pdf': str(OUT), 'pages': page, 'manifest': len(parts), 'printable': len(printable),
                      'nonprinted': len(parts) - len(printable), 'mapped_ids': len(mapping), 'all_ids_mapped': not all_missing}, indent=2))


if __name__ == '__main__':
    build()
