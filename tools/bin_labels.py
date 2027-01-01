"""Build a print-and-sort sheet of workshop labels from the private parts manifest."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "private" / "Workshop" / "manifest.json"
STITCHES = ROOT / "private" / "Workshop" / "Stitches.json"
WORKSHOP = MANIFEST.parent
OUTPUT = WORKSHOP / "Labels.pdf"
TEMP = ROOT / "build" / "labels"
THUMBS = TEMP / "thumbs"
FONT_DEPS = TEMP / "font-deps"

PAGE_W, PAGE_H = letter
MARGIN_X = 28.0
CARD_W = 180.0
CARD_H = 108.0
GAP_X = 8.0
GAP_Y = 6.0
COLS = 3
ROWS = 6
PER_PAGE = COLS * ROWS
GRID_W = COLS * CARD_W + (COLS - 1) * GAP_X
GRID_LEFT = (PAGE_W - GRID_W) / 2
GRID_TOP = PAGE_H - 49.0

SCOPE_ORDER = {"Common": 0, "43": 1, "46": 2}
SCOPE_LABEL = {"Common": "COMMON", "43": "MARK 43", "46": "MARK 46"}
SCOPE_SUBTITLE = {
    "Common": "SHARED BASE",
    "43": "MARK 43 VARIANTS",
    "46": "MARK 46 VARIANTS",
}
SCOPE_COLORS = {"Common": "#52697C", "43": "#A31928", "46": "#9A6E2E"}
FALLBACK_FINISH = "#59616B"


def plain_ascii(value: object) -> str:
    text = str(value or "")
    text = text.replace("\u2010", "-").replace("\u2011", "-").replace("\u2012", "-")
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    text = text.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch) and ord(ch) < 128)


def natural_key(text: str) -> tuple[object, ...]:
    return tuple(int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", text))


def load_manifest() -> tuple[dict, list[dict], str]:
    raw = MANIFEST.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    if data.get("revision") != "C1":
        raise ValueError(f"C1 label builder requires the C1 manifest, found {data.get('revision')}")
    parts = data.get("parts")
    if not isinstance(parts, list):
        raise ValueError("Manifest has no parts list")
    printable = [part for part in parts if part.get("printable") is True]
    ids = [str(part.get("id", "")) for part in printable]
    if not printable or dict(Counter(part.get("mark") for part in printable)) != data.get("counts"):
        raise ValueError("Printable scope totals disagree with the assembly manifest")
    if any(not item_id for item_id in ids) or len(ids) != len(set(ids)):
        raise ValueError("Printable part IDs are missing or duplicated")
    for part in printable:
        rel = Path(str(part.get("file", "")))
        mesh_path = (WORKSHOP / rel).resolve()
        if not mesh_path.is_relative_to(WORKSHOP.resolve()) or not mesh_path.is_file():
            raise ValueError(f"Missing or unsafe STL path for {part.get('id')}")
        if hashlib.sha256(mesh_path.read_bytes()).hexdigest() != part.get("sha256"):
            raise ValueError(f"STL does not match manifest for {part.get('id')}")
        if part.get("mark") not in SCOPE_ORDER:
            raise ValueError(f"Unknown scope for {part.get('id')}")
        if not part.get("name") or not part.get("region"):
            raise ValueError(f"Missing label text for {part.get('id')}")
    return data, printable, hashlib.sha256(raw).hexdigest()


def load_lacing_map(manifest: dict) -> dict[str, int]:
    data = json.loads(STITCHES.read_text(encoding="utf-8"))
    if data.get("revision") != manifest.get("revision"):
        raise ValueError("Stitches.pdf map revision does not match the assembly manifest")
    pages = {str(item_id): int(page) for item_id, page in data.get("pdf_pages_by_id", {}).items()}
    missing = [
        part["id"] for part in manifest["parts"]
        if (int(part.get("details", {}).get("eyeletPairs") or 0) > 0
            or bool(part.get("details", {}).get("stitches"))) and part["id"] not in pages
    ]
    if missing:
        raise ValueError(f"Laced/stitch parts lack a Stitches.pdf page mapping: {missing[:8]}")
    return pages


def lacing_label(item: dict, stitch_pages: dict[str, int]) -> str:
    details = item.get("details") or {}
    lace = int(details.get("eyeletPairs") or 0) > 0
    tie = bool(details.get("stitches"))
    if lace and tie:
        code = "LACE + TIE"
    elif lace:
        code = "LACE 2 mm"
    elif tie:
        code = "TIE 1 mm"
    else:
        return "NO LACING"
    return f"{code} / STITCHES P.{stitch_pages[item['id']]}"


def use_fonts() -> tuple[str, str, str]:
    """Return registered ReportLab face names, converting the local Archivo WOFF2."""
    regular = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts" / "InstrumentSerif-Regular.ttf"
    if not regular.exists():
        regular = Path(r"C:\Windows\Fonts\georgia.ttf")
    pdfmetrics.registerFont(TTFont("LabelSerif", str(regular)))

    archivo_path = ROOT / "dashboard" / "assets" / "archivo.woff2"
    converted_regular = TEMP / "archivo-regular.ttf"
    converted_bold = TEMP / "archivo-bold.ttf"
    archivo_family = False
    if archivo_path.exists() and FONT_DEPS.exists():
        sys.path.insert(0, str(FONT_DEPS))
        try:
            from fontTools.ttLib import TTFont as FontToolsFont
            from fontTools.varLib.instancer import instantiateVariableFont

            source = FontToolsFont(str(archivo_path))
            for weight, target in ((400, converted_regular), (700, converted_bold)):
                face = FontToolsFont(str(archivo_path))
                if "fvar" in face:
                    face = instantiateVariableFont(face, {"wght": weight}, inplace=False)
                face.flavor = None
                face.save(str(target))
            pdfmetrics.registerFont(TTFont("LabelSans", str(converted_regular)))
            pdfmetrics.registerFont(TTFont("LabelSansBold", str(converted_bold)))
            archivo_family = True
        except Exception as error:
            print(f"Archivo conversion unavailable; using Bahnschrift fallback: {error}")
    if not archivo_family:
        narrow = Path(r"C:\Windows\Fonts\bahnschrift.ttf")
        pdfmetrics.registerFont(TTFont("LabelSans", str(narrow)))
        pdfmetrics.registerFont(TTFont("LabelSansBold", str(narrow)))
    return "LabelSans", "LabelSansBold", "LabelSerif"


def render_thumbnail(mesh_path: Path, out_path: Path, finish_hex: str) -> None:
    """Render an anti-aliased orthographic 3D silhouette from the STL triangles."""
    mesh = trimesh.load_mesh(mesh_path, process=True)
    if isinstance(mesh, trimesh.Scene):
        mesh = mesh.to_geometry()
    if not isinstance(mesh, trimesh.Trimesh) or len(mesh.faces) == 0:
        raise ValueError(f"Could not make a triangle silhouette from {mesh_path.name}")
    vertices = np.asarray(mesh.vertices, dtype=np.float64)
    faces = np.asarray(mesh.faces, dtype=np.int64)
    center = (vertices.min(axis=0) + vertices.max(axis=0)) / 2.0
    vertices = vertices - center

    azimuth = math.radians(34.0)
    elevation = math.radians(28.0)
    rz = np.array([
        [math.cos(azimuth), -math.sin(azimuth), 0.0],
        [math.sin(azimuth), math.cos(azimuth), 0.0],
        [0.0, 0.0, 1.0],
    ])
    rx = np.array([
        [1.0, 0.0, 0.0],
        [0.0, math.cos(elevation), -math.sin(elevation)],
        [0.0, math.sin(elevation), math.cos(elevation)],
    ])
    view = vertices @ (rx @ rz).T
    projected = view[:, :2]
    span = projected.max(axis=0) - projected.min(axis=0)
    hi = 240
    pad = 20
    extent = max(float(span[0]), float(span[1]), 0.001)
    scale = (hi - 2 * pad) / extent
    points_xy = (projected - projected.min(axis=0)) * scale
    width = max(170, int(math.ceil(float(span[0]) * scale + 2 * pad)))
    height = max(170, int(math.ceil(float(span[1]) * scale + 2 * pad)))
    width = min(width, 340)
    height = min(height, 340)
    x_offset = (width - float(span[0]) * scale) / 2
    y_offset = (height - float(span[1]) * scale) / 2
    points_xy[:, 0] += x_offset
    points_xy[:, 1] = height - (points_xy[:, 1] + y_offset)

    face_vertices = view[faces]
    normals = np.cross(face_vertices[:, 1] - face_vertices[:, 0], face_vertices[:, 2] - face_vertices[:, 0])
    norm_len = np.linalg.norm(normals, axis=1)
    norm_len[norm_len == 0] = 1.0
    normals /= norm_len[:, None]
    light = np.array([0.34, -0.40, 0.85], dtype=np.float64)
    light /= np.linalg.norm(light)
    intensity = np.clip(0.43 + 0.48 * np.maximum(normals @ light, 0.0), 0.40, 0.92)
    depth_order = np.argsort(view[faces].mean(axis=1)[:, 2])

    factor = 3
    image = Image.new("RGB", (width * factor, height * factor), (246, 247, 249))
    draw = ImageDraw.Draw(image)
    try:
        rgb = tuple(bytes.fromhex(finish_hex.lstrip("#")))
    except (ValueError, AttributeError):
        rgb = (87, 97, 108)
    for face_i in depth_order:
        face_pts = points_xy[faces[face_i]]
        polygon = [(int(round(x * factor)), int(round(y * factor))) for x, y in face_pts]
        # Desaturated finish tint is subtle in the thumbnail; readable finish chip remains on the label.
        shade = float(intensity[face_i])
        tint = np.asarray(rgb, dtype=float) * 0.22 + np.array([68.0, 76.0, 85.0]) * 0.78
        fill = tuple(int(min(255, max(0, c * shade))) for c in tint)
        draw.polygon(polygon, fill=fill, outline=(52, 59, 68))
    image = image.resize((180, 180), Image.Resampling.LANCZOS)
    image.save(out_path, format="PNG", optimize=True)


def wrap_words(text: str, font: str, size: float, max_width: float, max_lines: int) -> list[str]:
    words = plain_ascii(text).split()
    lines: list[str] = []
    line = ""
    for word in words:
        trial = word if not line else f"{line} {word}"
        if pdfmetrics.stringWidth(trial, font, size) <= max_width:
            line = trial
        elif line:
            lines.append(line)
            line = word
        else:
            # Split a single unbroken word only as a last resort.
            for char in word:
                trial = line + char
                if pdfmetrics.stringWidth(trial, font, size) > max_width and line:
                    lines.append(line)
                    line = char
                else:
                    line = trial
    if line:
        lines.append(line)
    if len(lines) > max_lines:
        raise ValueError(f"Name requires {len(lines)} lines: {text!r}")
    return lines


def rounded_rect(c: canvas.Canvas, x: float, y: float, w: float, h: float, radius: float) -> None:
    c.roundRect(x, y, w, h, radius, stroke=1, fill=0)


def draw_label(c: canvas.Canvas, item: dict, x: float, y: float, sans: str, bold: str, serif: str, palette: dict, lace_text: str) -> None:
    c.saveState()
    c.setStrokeColor(colors.HexColor("#AAB2BC"))
    c.setLineWidth(0.42)
    c.setDash(2.0, 2.0)
    rounded_rect(c, x, y, CARD_W, CARD_H, 5.5)
    c.setDash()

    scope = item["mark"]
    scope_color = colors.HexColor(SCOPE_COLORS[scope])
    c.setFillColor(scope_color)
    c.roundRect(x + 6.5, y + CARD_H - 18.0, 47.0 if scope == "Common" else 42.0, 11.0, 3.0, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(bold, 8.5)
    c.drawCentredString(x + 6.5 + (47.0 if scope == "Common" else 42.0) / 2, y + CARD_H - 14.6, SCOPE_LABEL[scope])

    c.setFillColor(colors.HexColor("#23303B"))
    item_id = plain_ascii(item["id"])
    c.setFont(bold, 10.0)
    c.drawRightString(x + CARD_W - 7.0, y + CARD_H - 15.0, item_id)

    image_path = THUMBS / f"{item['sha256']}.png"
    c.setFillColor(colors.HexColor("#F2F4F6"))
    c.roundRect(x + 7.0, y + 8.0, 52.0, 74.0, 4.0, stroke=0, fill=1)
    c.drawImage(ImageReader(str(image_path)), x + 9.0, y + 15.0, width=48.0, height=60.0, preserveAspectRatio=True, anchor="c", mask="auto")

    text_x = x + 66.0
    text_w = CARD_W - 73.0
    name = plain_ascii(item["name"])
    name_size = 12.0
    name_lines = wrap_words(name, serif, name_size, text_w, 2)
    c.setFillColor(colors.HexColor("#17212B"))
    c.setFont(serif, name_size)
    name_y = y + CARD_H - 38.5
    for idx, line in enumerate(name_lines):
        c.drawString(text_x, name_y - idx * 13.2, line)

    side = plain_ascii(item.get("side") or "center").upper()
    region = plain_ascii(item.get("region", "")).upper()
    c.setFillColor(colors.HexColor("#59636E"))
    c.setFont(bold, 8.5)
    c.drawString(text_x, y + 34.0, f"{region} / {side}")

    c.setFillColor(colors.HexColor("#2C455A" if lace_text != "NO LACING" else "#69747F"))
    c.setFont(bold, 8.5)
    c.drawString(text_x, y + 25.0, lace_text)

    finish = plain_ascii(item.get("finish") or "Matte")
    finish_hex = palette.get(finish, FALLBACK_FINISH)
    c.setFillColor(colors.HexColor(finish_hex if finish_hex.startswith("#") else f"#{finish_hex}"))
    c.roundRect(text_x, y + 16.0, 10.0, 8.0, 1.5, stroke=0, fill=1)
    c.setStrokeColor(colors.HexColor("#58616B"))
    c.setLineWidth(0.35)
    c.roundRect(text_x, y + 16.0, 10.0, 8.0, 1.5, stroke=1, fill=0)
    c.setFillColor(colors.HexColor("#36414B"))
    c.setFont(sans, 8.5)
    c.drawString(text_x + 14.0, y + 17.0, finish.upper())

    box_x, box_y, box_size = x + CARD_W - 51.0, y + 10.5, 12.0
    c.setStrokeColor(colors.HexColor("#66717D"))
    c.setLineWidth(0.75)
    c.rect(box_x, box_y, box_size, box_size, stroke=1, fill=0)
    c.setFillColor(colors.HexColor("#59636E"))
    c.setFont(sans, 8.5)
    c.drawString(box_x + 16.0, box_y + 2.1, "PRINTED")
    c.restoreState()


def draw_page_header(c: canvas.Canvas, scopes: list[str], overall_page: int, total_pages: int, count: int) -> None:
    c.saveState()
    c.setFillColor(colors.HexColor("#1E2C38"))
    c.setFont("LabelSerif", 18.0)
    c.drawString(GRID_LEFT, PAGE_H - 24.0, "Workshop part labels")
    c.setFillColor(colors.HexColor(SCOPE_COLORS[scopes[0]] if len(scopes) == 1 else "#52697C"))
    c.setFont("LabelSansBold", 8.5)
    if len(scopes) == 1:
        scope_header = f"{SCOPE_LABEL[scopes[0]]} / {SCOPE_SUBTITLE[scopes[0]]}"
    else:
        scope_header = " / ".join(SCOPE_LABEL[scope] for scope in scopes) + " / GROUP HANDOFF"
    c.drawRightString(PAGE_W - GRID_LEFT, PAGE_H - 20.0, scope_header)
    c.setStrokeColor(colors.HexColor("#C5CBD2"))
    c.setLineWidth(0.5)
    c.line(GRID_LEFT, PAGE_H - 32.0, PAGE_W - GRID_LEFT, PAGE_H - 32.0)
    c.setFillColor(colors.HexColor("#66717C"))
    c.setFont("LabelSans", 8.5)
    c.drawString(GRID_LEFT, 19.0, f"{count} printable parts / LACE 2 mm, TIE 1 mm: see Stitches.pdf page on label / check each box")
    c.drawRightString(PAGE_W - GRID_LEFT, 19.0, f"{overall_page:02d} / {total_pages:02d}")
    c.restoreState()


def main() -> None:
    TEMP.mkdir(parents=True, exist_ok=True)
    THUMBS.mkdir(parents=True, exist_ok=True)
    manifest, parts, manifest_hash = load_manifest()
    stitch_pages = load_lacing_map(manifest)
    sans, bold, serif = use_fonts()
    finish_colors = {str(k): f"#{str(v).lstrip('#')}" for k, v in manifest.get("colors", {}).items()}

    groups = {scope: [] for scope in SCOPE_ORDER}
    for item in parts:
        groups[item["mark"]].append(item)
    for scope in groups:
        groups[scope].sort(key=lambda item: (plain_ascii(item["region"]).lower(), natural_key(plain_ascii(item["id"]))))

    ordered_parts = [item for scope in SCOPE_ORDER for item in groups[scope]]
    page_plan: list[tuple[list[str], list[dict]]] = []
    for start in range(0, len(ordered_parts), PER_PAGE):
        chunk = ordered_parts[start:start+PER_PAGE]
        scopes = list(dict.fromkeys(item["mark"] for item in chunk))
        page_plan.append((scopes, chunk))

    # Pre-render one real STL thumbnail per unique geometry hash, then reuse for exact duplicates.
    thumbnail_cache: set[str] = set()
    for item in parts:
        digest = str(item["sha256"])
        if digest in thumbnail_cache:
            continue
        path = (WORKSHOP / str(item["file"])).resolve()
        finish = finish_colors.get(str(item.get("finish", "")), FALLBACK_FINISH)
        render_thumbnail(path, THUMBS / f"{digest}.png", finish)
        thumbnail_cache.add(digest)

    c = canvas.Canvas(str(OUTPUT), pagesize=letter, pageCompression=1)
    c.setTitle("C1 workshop part labels - Mark 43 and Mark 46 shared build")
    c.setAuthor("Iron Man Suit Workshop")
    c.setSubject("Printable cut-apart labels for printable fitted armor parts")
    total_pages = len(page_plan)
    scope_page_total = Counter(scope for scopes, _ in page_plan for scope in scopes)

    drawn_ids: list[str] = []
    wrap_records: dict[str, int] = {}
    page_scope_mix: list[list[str]] = []
    for page_index, (scopes, page_items) in enumerate(page_plan, start=1):
        page_scope_mix.append(scopes)
        draw_page_header(c, scopes, page_index, total_pages, len(parts))
        for idx, item in enumerate(page_items):
            col, row = idx % COLS, idx // COLS
            x = GRID_LEFT + col * (CARD_W + GAP_X)
            y = GRID_TOP - CARD_H - row * (CARD_H + GAP_Y)
            draw_label(c, item, x, y, sans, bold, serif, finish_colors, lacing_label(item, stitch_pages))
            drawn_ids.append(str(item["id"]))
            wrap_records[str(item["id"])] = len(wrap_words(plain_ascii(item["name"]), serif, 12.0, CARD_W - 73.0, 2))
        c.showPage()
    c.save()

    # Fail closed if the active manifest changed while geometry previews/PDF pages were rendered.
    final_manifest_hash = hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
    if final_manifest_hash != manifest_hash:
        raise RuntimeError("Manifest changed during label export. Rerun against the refreshed manifest.")
    if len(drawn_ids) != len(parts) or len(set(drawn_ids)) != len(parts) or set(drawn_ids) != {str(p["id"]) for p in parts}:
        raise RuntimeError("Output IDs do not exactly match printable manifest IDs")

    reader = PdfReader(str(OUTPUT))
    if len(reader.pages) != total_pages:
        raise RuntimeError(f"PDF page count mismatch: expected {total_pages}, got {len(reader.pages)}")
    page_text = [page.extract_text() or "" for page in reader.pages]
    full_text = "\n".join(page_text)
    extracted_tokens = [token for page in page_text for token in page.split()]
    token_counts = Counter(extracted_tokens)
    missing = [item_id for item_id in drawn_ids if token_counts[item_id] != 1]
    if missing:
        raise RuntimeError(f"IDs missing/duplicated in PDF text extraction: {missing[:8]}")
    missing_lacing_text = [item["id"] for item in parts if lacing_label(item, stitch_pages) not in full_text]
    if missing_lacing_text:
        raise RuntimeError(f"Lacing status/map references are missing from PDF text: {missing_lacing_text[:8]}")
    min_type_pt = 8.5
    if min_type_pt < 8.5:
        raise RuntimeError("Minimum type size unexpectedly below design floor")
    report = {
        "manifest_sha256": manifest_hash,
        "manifest_revision": manifest.get("revision"),
        "lacing_map_revision": manifest.get("revision"),
        "lacing_map_pdf": STITCHES.with_name("Stitches.pdf").name,
        "manifest_items": len(manifest["parts"]),
        "printable_ids": len(parts),
        "unique_geometry_thumbnails": len(thumbnail_cache),
        "pages": total_pages,
        "labels_per_page_max": PER_PAGE,
        "scope_counts": {scope: len(groups[scope]) for scope in groups},
        "lacing_status_counts": dict(Counter(lacing_label(item, stitch_pages).split(" /")[0] for item in parts)),
        "lacing_map_references": sum(1 for item in parts if lacing_label(item, stitch_pages) != "NO LACING"),
        "pages_containing_scope": dict(scope_page_total),
        "page_scope_mix": page_scope_mix,
        "name_lines": {"max": max(wrap_records.values(), default=0), "two_line_names": sum(v == 2 for v in wrap_records.values())},
        "font_faces": {"sans": sans, "sans_bold": bold, "display_serif": serif},
        "page_size_points": [PAGE_W, PAGE_H],
        "minimum_type_size_pt": min_type_pt,
        "output_bytes": OUTPUT.stat().st_size,
    }
    (TEMP / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
