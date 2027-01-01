"""Build the B4 printable finish crosswalk and shop masking/coupon map."""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageBreak, PageTemplate, Paragraph, Spacer, Table,
    TableStyle, Flowable,
)

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "private" / "Workshop" / "manifest.json"
OUTPUT = ROOT / "private" / "Workshop" / "Finish.pdf"
AUDIT = ROOT / "build" / "finish" / "finish-map-audit.json"

EXPECTED_REVISION = "B4"
EXPECTED_OBJECTS = 639
EXPECTED_PRINTABLES = 502

FINISHES = {
    "Matte": {
        "family": "lamp housing",
        "process": "Retain bare opaque black PETG on the shirt lamp, including both guard and tray. Keep slot and cable surfaces smooth.",
        "sku": "BARE",
        "hex": "33333a",
    },
    "Carbon": {
        "family": "dark neutral",
        "process": "Automotive Acrylic Enamel 2X Gloss Black #271903. Plastic-primer stack is coupon-gated. Clear only after same-stack test.",
        "sku": "271903",
        "hex": "22232b",
    },
    "Champagne": {
        "family": "pale warm metallic",
        "process": "Test #261415 Champagne Mist separately from #245221. Compare cured color in daylight and warm light. Keep clear off the sample.",
        "sku": "261415",
        "hex": "ead39d",
    },
    "Crimson": {
        "family": "main red",
        "process": "Automotive Acrylic Enamel 2X Gloss Red #271920. Shares one red SKU with Scarlet and Garnet; do not mix or tint cans.",
        "sku": "271920",
        "hex": "a90d1a",
    },
    "Garnet": {
        "family": "deep red",
        "process": "Use the same Gloss Red #271920 for a consistent single-SKU palette. It will not reproduce the darker CAD shade. A distinct burgundy needs a separately selected, coupon-tested 1K product.",
        "sku": "271920",
        "hex": "650916",
    },
    "Gold": {
        "family": "metallic gold",
        "process": "Universal Metallic Pure Gold #245221. Isolate the metallic finish; UNI-02 does not recommend clear coating it. Test primer and gold together on PETG first.",
        "sku": "245221",
        "hex": "dcaa5b",
    },
    "Ice": {
        "family": "light / translucent accent",
        "process": "Use white reflective film on the outer face of each small reflector. Cut from the separate full-size sheet. Keep windows and eye openings clear.",
        "sku": "FILM",
        "hex": "c6f8ff",
    },
    "Pewter": {
        "family": "gray metallic",
        "process": "Automotive Acrylic Enamel 2X Aluminum #314030 as the shared silver family. Coupon-gate the primer and any clear; this does not preserve a separate darker pewter shade.",
        "sku": "314030",
        "hex": "8c939d",
    },
    "Scarlet": {
        "family": "bright red accent",
        "process": "Use Gloss Red #271920 with Crimson and Garnet. The CAD shade distinction is a placement cue, not a supported aerosol mix or guaranteed color match.",
        "sku": "271920",
        "hex": "cc1528",
    },
    "Steel": {
        "family": "medium gray metallic",
        "process": "Use Aluminum #314030 as the shared silver family on printable decorative parts only. Do not coat steel hardware, shafts, screws, or other stock parts.",
        "sku": "314030",
        "hex": "535967",
    },
}

PRICES = [
    ("Plastic primer", "#209460", 4, 7.99),
    ("Red", "#271920", 4, 10.41),
    ("Champagne Mist", "#261415", 1, 11.29),
    ("Pure Gold", "#245221", 3, 10.48),
    ("Aluminum", "#314030", 2, 9.99),
    ("Gloss Black", "#271903", 2, 8.27),
    ("Clear", "#271913", 4, 8.27),
]


def load_manifest(path: Path = MANIFEST) -> tuple[dict, list[dict]]:
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    parts = manifest.get("parts", [])
    printable = [p for p in parts if p.get("printable") is True]
    if manifest.get("revision") != EXPECTED_REVISION:
        raise ValueError(f"Expected manifest {EXPECTED_REVISION}; found {manifest.get('revision')!r}.")
    if len(parts) != EXPECTED_OBJECTS or len(printable) != EXPECTED_PRINTABLES:
        raise ValueError(f"Expected {EXPECTED_OBJECTS} catalog objects / {EXPECTED_PRINTABLES} printable objects; "
                         f"found {len(parts)} / {len(printable)}.")
    missing = sorted({p.get("finish", "") for p in printable} - set(FINISHES))
    if missing:
        raise ValueError(f"No practical finish mapping for printable CAD finish(es): {missing}")
    for part in printable:
        area = (part.get("paint") or {}).get("outsideArea")
        if area is not None and float(area) < 0:
            raise ValueError(f"Invalid paint.outsideArea for printable {part.get('id')}.")
    return manifest, printable


def summarize(manifest: dict, printable: list[dict]) -> dict:
    data = defaultdict(lambda: {"count": 0, "areaMm2": 0.0, "areaMeasured": 0, "areaMissing": 0,
                                "marks": defaultdict(lambda: {"count": 0, "areaMm2": 0.0, "areaMeasured": 0}), "regions": Counter()})
    mark_totals = defaultdict(lambda: {"count": 0, "areaMm2": 0.0, "areaMeasured": 0})
    for part in printable:
        finish, mark = part["finish"], part["mark"]
        area_value = (part.get("paint") or {}).get("outsideArea")
        area = float(area_value) if area_value is not None else None
        item = data[finish]
        item["count"] += 1
        if area is None:
            item["areaMissing"] += 1
        else:
            item["areaMm2"] += area
            item["areaMeasured"] += 1
        item["marks"][mark]["count"] += 1
        if area is not None:
            item["marks"][mark]["areaMm2"] += area
            item["marks"][mark]["areaMeasured"] += 1
        item["regions"][part.get("region", "Other")] += 1
        mark_totals[mark]["count"] += 1
        if area is not None:
            mark_totals[mark]["areaMm2"] += area
            mark_totals[mark]["areaMeasured"] += 1
    prices_total = sum(count * price for _, _, count, price in PRICES)
    return {
        "revision": manifest["revision"],
        "catalogObjects": len(manifest["parts"]),
        "printableObjects": len(printable),
        "nonPrintableObjectsExcluded": len(manifest["parts"]) - len(printable),
        "areaMeasuredParts": sum(v["areaMeasured"] for v in mark_totals.values()),
        "areaUnknownPrintableParts": sum(v["areaMissing"] for v in data.values()),
        "markTotals": {k: {**v, "areaM2": round(v["areaMm2"] / 1_000_000, 4)} for k, v in mark_totals.items()},
        "finishes": {
            f: {
                "count": v["count"],
                "areaMeasuredParts": v["areaMeasured"],
                "areaUnknownParts": v["areaMissing"],
                "outsideAreaM2": round(v["areaMm2"] / 1_000_000, 4),
                "marks": {m: {"count": e["count"], "areaMeasuredParts": e["areaMeasured"],
                              "outsideAreaM2": round(e["areaMm2"] / 1_000_000, 4)}
                          for m, e in v["marks"].items()},
                "regions": dict(sorted(v["regions"].items())),
                "materialPlan": FINISHES[f]["sku"],
            }
            for f, v in sorted(data.items())
        },
        "pricedCanCount": sum(count for _, _, count, _ in PRICES),
        "pricedSprayAllowanceUsd": round(prices_total, 2),
        "coverageForecast": False,
    }


def styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=21,
                                leading=24, textColor=colors.HexColor("#142536"), alignment=TA_LEFT, spaceAfter=4),
        "subtitle": ParagraphStyle("subtitle", parent=base["Normal"], fontSize=9, leading=12,
                                   textColor=colors.HexColor("#3f5668"), spaceAfter=5),
        "h": ParagraphStyle("h", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=12,
                            leading=15, textColor=colors.HexColor("#142536"), spaceBefore=4, spaceAfter=5),
        "body": ParagraphStyle("body", parent=base["BodyText"], fontSize=8.5, leading=11,
                               textColor=colors.HexColor("#1d2b36"), spaceAfter=4),
        "small": ParagraphStyle("small", parent=base["BodyText"], fontSize=7.3, leading=9.2,
                                textColor=colors.HexColor("#253542"), spaceAfter=1),
        "tiny": ParagraphStyle("tiny", parent=base["BodyText"], fontSize=6.7, leading=8,
                               textColor=colors.HexColor("#314452"), spaceAfter=0),
        "headcell": ParagraphStyle("headcell", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=7.6,
                                    leading=9, textColor=colors.white, alignment=TA_LEFT),
        "cell": ParagraphStyle("cell", parent=base["BodyText"], fontSize=7.1, leading=8.5,
                               textColor=colors.HexColor("#1d2b36")),
        "cellbold": ParagraphStyle("cellbold", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=7.2,
                                    leading=8.5, textColor=colors.HexColor("#162b3b")),
        "center": ParagraphStyle("center", parent=base["BodyText"], fontSize=7.2, leading=8.5,
                                 textColor=colors.HexColor("#162b3b"), alignment=TA_CENTER),
    }


S = styles()


def P(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text, S[style])


def color_cell(name: str) -> Paragraph:
    value = FINISHES[name]
    hex_color = value["hex"]
    return P(f'<font color="#{hex_color}">■</font> <b>{escape(name)}</b>', "cellbold")


def footer(canvas, doc):
    canvas.saveState()
    w, _ = letter
    canvas.setStrokeColor(colors.HexColor("#b7c4ce"))
    canvas.setLineWidth(0.45)
    canvas.line(28, 28, w - 28, 28)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#536878"))
    canvas.drawString(30, 16, "B4 finish map · geometry-derived printable surface summary · see docs/FINISH.md for full process and safety")
    canvas.drawRightString(w - 30, 16, f"{doc.page}")
    canvas.restoreState()


def crosswalk_page(summary: dict) -> list:
    story = [P("B4 finish map", "title"),
             P("Mark 43 + Mark 46 · shop crosswalk for the actual printable manifest", "subtitle")]
    total_area = sum(v["outsideAreaM2"] for v in summary["finishes"].values())
    story.append(P(f"<b>Scope:</b> {summary['catalogObjects']} catalog objects; {summary['printableObjects']} printables; "
                   f"{summary['nonPrintableObjectsExcluded']} non-printable stock/soft/electronic objects excluded. "
                   f"Shape area is available for {summary['areaMeasuredParts']} prints: <b>{total_area:.3f} m²</b>. "
                   f"The other {summary['areaUnknownPrintableParts']} printable mechanical/electrical pieces have no B4 outside-area value "
                   "and are counted by part only. Common parts are counted once. Non-printable Liner, Amber and Matte assignments, "
                   "stock metal, optics, wiring and soft goods stay outside the paint map. Areas are not a can-coverage or coat-count forecast.", "body"))
    headers = [P("CAD finish", "headcell"), P("Parts<br/>area m²", "headcell"), P("Finish plan / limits", "headcell")]
    rows = [headers]
    for finish in ("Crimson", "Garnet", "Scarlet", "Gold", "Champagne", "Steel", "Pewter", "Carbon", "Ice", "Matte"):
        item = summary["finishes"][finish]
        area_label = f"{item['outsideAreaM2']:.3f}" + (f"<br/>{item['areaUnknownParts']} area N/A" if item["areaUnknownParts"] else "")
        rows.append([color_cell(finish), P(f"{item['count']}<br/>{area_label}", "center"), P(escape(FINISHES[finish]["process"]), "cell")])
    table = Table(rows, colWidths=[80, 55, 435], repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#254458")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#c8d2d9")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f8")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.extend([table, Spacer(1, 7), P("Budget snapshot and color coverage", "h")])
    family_line = ("<b>Single-extruder plan</b>   Run opaque black PETG for all plates. Sort pieces into color lots "
                   "after printing. Check each spray system and film on the same material. Leave the two shirt light prints bare.")
    story.append(P(family_line, "small"))
    price_rows = [[P("Product", "headcell"), P("SKU", "headcell"), P("Qty", "headcell"), P("Each", "headcell"), P("Line", "headcell")]]
    for name, sku, qty, price in PRICES:
        price_rows.append([P(name, "cell"), P(sku, "cell"), P(str(qty), "center"), P(f"${price:.2f}", "center"), P(f"${qty*price:.2f}", "center")])
    price_rows.append([P("Spray allowance subtotal", "cellbold"), "", "", "", P(f"${summary['pricedSprayAllowanceUsd']:.2f}", "cellbold")])
    pt = Table(price_rows, colWidths=[190, 75, 40, 70, 80], hAlign="LEFT")
    pt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#254458")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e8eff3")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#c8d2d9")),
        ("SPAN", (0, -1), (3, -1)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(pt)
    story.append(P("Budget before shipping, tax and optional defect filling. Choose coverage after the first cured panel. "
                   "Count the film and spot putty separately. Check each can’s label and safety sheet. Keep clear off "
                   "both metallic gold trials. Test on the actual PETG before coating parts.", "small"))
    return story


def allocation_page(summary: dict) -> list:
    story = [P("B4 print allocation", "title"),
             P("Per-mark counts and shape-derived exterior area · printable pieces only · area counts show how many parts have an outsideArea value", "subtitle")]
    rows = [[P("CAD finish", "headcell"), P("Common", "headcell"), P("Mark 43", "headcell"), P("Mark 46", "headcell"), P("Total", "headcell")]]
    for finish in ("Crimson", "Garnet", "Scarlet", "Gold", "Champagne", "Steel", "Pewter", "Carbon", "Ice", "Matte"):
        item = summary["finishes"][finish]
        cells = [color_cell(finish)]
        for mark in ("Common", "43", "46"):
            v = item["marks"].get(mark, {"count": 0, "areaMeasuredParts": 0, "outsideAreaM2": 0.0})
            cells.append(P(f"{v['count']} parts / {v['areaMeasuredParts']} area<br/>{v['outsideAreaM2']:.3f} m²", "center"))
        cells.append(P(f"{item['count']} parts / {item['areaMeasuredParts']} area<br/>{item['outsideAreaM2']:.3f} m²", "center"))
        rows.append(cells)
    rows.append([P("TOTAL", "cellbold")] + [P(f"{summary['markTotals'][mark]['count']} parts / {summary['markTotals'][mark]['areaMeasured']} area<br/>"
                        f"{summary['markTotals'][mark]['areaM2']:.3f} m²", "center") for mark in ("Common", "43", "46")] +
                [P(f"{summary['printableObjects']} parts / {summary['areaMeasuredParts']} area<br/>"
                   f"{sum(v['outsideAreaM2'] for v in summary['finishes'].values()):.3f} m²", "center")])
    table = Table(rows, colWidths=[80, 112, 112, 112, 154], repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#254458")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e8eff3")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#c8d2d9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([table, Spacer(1, 12), P("How to use the split", "h")])
    common = summary["markTotals"]["Common"]
    m43 = summary["markTotals"]["43"]
    m46 = summary["markTotals"]["46"]
    story.append(P(f"Common is a single shared set ({common['count']} printables, {common['areaMeasured']} with area; {common['areaM2']:.3f} m²). "
                   f"Mark-specific printables are {m43['count']} / {m43['areaM2']:.3f} m² for 43 and "
                   f"{m46['count']} / {m46['areaM2']:.3f} m² for 46. For shop batching, group parts by the exact "
                   "manifest finish, then by mark, side and ID. Preserve every seam, fastener, hinge and orientation mark. "
                   "The face color is a visual assignment; it does not authorize coating the opposite face or fit land.", "body"))
    story.append(P("Surface-area note", "h"))
    story.append(P(f"The outside-area total sums the {summary['areaMeasuredParts']} printable manifest records with a B4 "
                   f"outside-area value, after excluding all {summary['nonPrintableObjectsExcluded']} non-printable stock and soft/electronic objects. "
                   f"{summary['areaUnknownPrintableParts']} printable parts lack that value and are counted by ID but not area. "
                   "It describes modeled external area only. It does not "
                   "include can transfer efficiency, overlap, overspray, masking waste, hidden faces, or required coat "
                   "count. Keep the existing 20-can allowances as budget placeholders until physical coupon and "
                   "first-panel use are recorded.", "body"))
    region_note = "; ".join(f"{f}: {', '.join(sorted(v['regions']))}" for f, v in summary["finishes"].items())
    story.append(P("<b>Manifest regions per finish:</b> " + escape(region_note), "tiny"))
    return story


class MaskDiagram(Flowable):
    def __init__(self, width=540, height=172):
        super().__init__()
        self.width, self.height = width, height

    def draw(self):
        c = self.canv
        c.setFillColor(colors.HexColor("#f5f8fa")); c.setStrokeColor(colors.HexColor("#c5d0d8"))
        c.roundRect(0, 0, self.width, self.height, 8, fill=1, stroke=1)
        c.setFont("Helvetica-Bold", 8.5); c.setFillColor(colors.HexColor("#1d3445"))
        c.drawString(12, self.height-17, "GENERIC PANEL EDGE · SCHEMATIC, NOT TO SCALE")
        # Front face and intentional seam.
        c.setFillColor(colors.HexColor("#a90d1a")); c.setStrokeColor(colors.HexColor("#4f1520")); c.setLineWidth(1)
        c.roundRect(24, 43, 206, 94, 15, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#dcaa5b")); c.roundRect(106, 78, 50, 24, 5, fill=1, stroke=1)
        c.setStrokeColor(colors.white); c.setDash(3, 2); c.line(31, 54, 223, 54); c.setDash()
        c.setFont("Helvetica", 7); c.setFillColor(colors.HexColor("#ffffff")); c.drawCentredString(127, 114, "PAINT FACE")
        c.setFillColor(colors.HexColor("#402b14")); c.drawCentredString(131, 86, "gold detail · no clear")
        c.setFillColor(colors.HexColor("#243b4a")); c.drawString(18, 28, "Tape follows design seam")
        c.setStrokeColor(colors.HexColor("#243b4a")); c.line(91, 37, 91, 53)
        # Back/edge contact land.
        bx = 282
        c.setFillColor(colors.HexColor("#dce6eb")); c.setStrokeColor(colors.HexColor("#546b7a"))
        c.roundRect(bx+12, 43, 206, 94, 12, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#25a6a1")); c.rect(bx+22, 52, 186, 15, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#344d60")); c.drawCentredString(bx+115, 91, "BACK / FIT LAND")
        # Slots and bolt holes.
        c.setFillColor(colors.white); c.setStrokeColor(colors.HexColor("#354d5e"))
        for x in (bx+53, bx+177):
            c.circle(x, 111, 6, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#163849")); c.drawCentredString(bx+115, 58, "MASK: mating land, slots, holes")
        # tape arrow and caution
        c.setStrokeColor(colors.HexColor("#d07b18")); c.setFillColor(colors.HexColor("#d07b18")); c.setLineWidth(2)
        c.line(244, 87, 272, 87); c.line(272, 87, 265, 92); c.line(272, 87, 265, 82)
        c.setFont("Helvetica-Bold", 7); c.drawCentredString(self.width/2, 19, "Keep coatings off hinge/slider paths, bearing faces, screw seats and electrical contacts.")


class CouponDiagram(Flowable):
    def __init__(self, width=540, height=80):
        super().__init__(); self.width, self.height = width, height

    def draw(self):
        c = self.canv
        specs = [
            ("01 CRIMSON", [("A", "bare"), ("B", "primer"), ("C", "primer + red"), ("D", "+ clear")]),
            ("02 GOLD", [("A", "primer + gold"), ("B", "gold only")]),
            ("03 CONTROL", [("A", "primer + black"), ("B", "+ clear")]),
            ("04 GAUGE", [("P", "before"), ("F", "full stack")]),
            ("05 BLADE", [("M", "mask edge"), ("L", "lift check")]),
        ]
        box_w = self.width / len(specs)
        for i, (title, areas) in enumerate(specs):
            x = i * box_w
            c.setFillColor(colors.HexColor("#f3f6f8") if i % 2 == 0 else colors.white)
            c.setStrokeColor(colors.HexColor("#c6d2d9")); c.roundRect(x+2, 3, box_w-4, self.height-6, 5, fill=1, stroke=1)
            c.setFont("Helvetica-Bold", 7.2); c.setFillColor(colors.HexColor("#233b4c")); c.drawCentredString(x+box_w/2, self.height-16, title)
            y = self.height-30
            for label, descr in areas:
                c.setFillColor(colors.HexColor("#2d6f83")); c.circle(x+12, y+1, 5, fill=1, stroke=0)
                c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 5.3); c.drawCentredString(x+12, y-1, label[:1])
                c.setFillColor(colors.HexColor("#263946")); c.setFont("Helvetica", 6.3); c.drawString(x+22, y-1, descr)
                y -= 12


def coupon_page() -> list:
    story = [P("Mask + coupon map", "title"),
             P("Use these numbered areas with the existing five-part finish-test kit. Reprint the same geometry in the same PETG when a fresh test surface is needed.", "subtitle"),
             MaskDiagram(), Spacer(1, 6),
             P("Primer and stack trial · same PETG, same prep", "h"), CouponDiagram(), Spacer(1, 5)]
    recipe = [
        "<b>01 Crimson tile:</b> mark the curved face A–D with removable tape before coating. A is bare PETG; B receives #209460 only; C receives #209460 + red #271920; D receives the same stack plus clear #271913. Remove tape at the exact product-directed point. Do not let coating bridge the witness grooves.",
        "<b>02 Gold tile:</b> test #209460 + #245221 on one half and #245221 directly on the other. Leave both without clear: UNI-02 does not recommend a clear coat on this metallic. If either half lifts or reacts, stop and choose another metallic system.",
        "<b>03 Control tile:</b> compare a bare PETG control with #209460 + black #271903; reserve a short end for #271913 clear only after the exact red/black clear window and adhesion check pass.",
        "<b>04 Clearance gauge:</b> record which slot accepts the chosen mating sample before paint. Repeat after the full label-directed handling interval; never force a coated fit.",
        "<b>05 Blade:</b> use as a separate tape-edge witness. Put the mask boundary on its raised design break, not across a broad reflection face. Inspect both the film edge and any lift when tape is removed.",
    ]
    for row in recipe:
        story.append(P("• " + row, "small"))
    story.extend([Spacer(1, 4), P("Stop / reprint when", "h"),
                  P("Primer beads, wrinkles, softens PETG, lifts, or hides the 0.5/0.8/1.2 mm lines; colors remain tacky beyond their label conditions; the clear fogs or lifts a metallic; or the fit gauge binds. Do not bury a failed layer. Let the sample reach the product-directed condition, note the failed interface, and use a fresh same-filament coupon for a new test. These areas are comparison zones, not an approved coating stack.", "body"),
                  P("Tape map: paint the visible field only. Put the tape edge on a deliberate seam/break; mask the backside mating land, fastener seats, slots, hinge/slider paths, reflector faces and electrical contacts. Keep the work reversible by hand. For full sanding, spraying, health controls, product links and exact recoat instructions, follow <b>docs/FINISH.md</b> and the label/SDS for the exact can.", "small")])
    return story


def write_pdf(summary: dict, out_path: Path = OUTPUT) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(str(out_path), pagesize=letter, leftMargin=21, rightMargin=21,
                          topMargin=25, bottomMargin=37, title="B4 PETG suit finish map",
                          author="Iron Man Suit workshop")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main", leftPadding=0,
                  rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="shop", frames=frame, onPage=footer)])
    story = crosswalk_page(summary) + [PageBreak()] + allocation_page(summary) + [PageBreak()] + coupon_page()
    doc.build(story)


def main() -> int:
    try:
        manifest, printable = load_manifest()
        summary = summarize(manifest, printable)
        write_pdf(summary)
        AUDIT.parent.mkdir(parents=True, exist_ok=True)
        AUDIT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {OUTPUT.relative_to(ROOT)} from manifest {summary['revision']}: "
              f"{summary['printableObjects']}/{summary['catalogObjects']} parts, "
              f"${summary['pricedSprayAllowanceUsd']:.2f} spray allowance.")
        return 0
    except Exception as exc:
        print(f"finish map failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
