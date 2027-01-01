"""Create a C1 printed-color and finishing map from the private suit manifest."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate, Flowable, Frame, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST = ROOT / "private" / "Workshop" / "manifest.json"
DEFAULT_OUTPUT = ROOT / "build" / "engineering" / "finish-map-C1-preview.pdf"
DEFAULT_AUDIT = ROOT / "build" / "engineering" / "finish-map-C1-audit.json"

# User-facing color families and their current C1 manifest filament labels.
# Clear is the readable label for the manifest's Translucent PETG category.
FILAMENTS = {
    "Red": {"manifest": "Red", "hex": "b12232", "note": "Use the red PETG as the base color. Optional red aerosol is a coupon-only test."},
    "Gold": {"manifest": "Gold", "hex": "c5943e", "note": "Use the gold PETG as the base color. Optional metallic topcoat stays a separate coupon trial."},
    "Black": {"manifest": "Black", "hex": "24252b", "note": "Use black PETG on control and dark panels; keep design interfaces bare."},
    "Silver": {"manifest": "Silver", "hex": "87919d", "note": "Use silver PETG. Optional aluminum spray is a coupon-only appearance trial."},
    "Clear": {"manifest": "Translucent", "hex": "bdeaf0", "note": "Manifest label Translucent. Keep clear PETG unpainted to preserve light transmission."},
}
COLOR_ORDER = ("Red", "Gold", "Black", "Silver", "Clear")
FINISH_TO_FILAMENT = {
    "Crimson": "Red", "Garnet": "Red", "Scarlet": "Red",
    "Gold": "Gold", "Champagne": "Gold", "Amber": "Gold",
    "Carbon": "Black", "Matte": "Black",
    "Pewter": "Silver", "Steel": "Silver",
    "Ice": "Clear",
}
SPRAY_TRIALS = (
    ("Plastic primer", "Rust-Oleum Specialty Plastic Primer #209460", "Prime a same-filament coupon only; PETG is not named in the TDS."),
    ("Red", "Rust-Oleum Automotive Acrylic Enamel 2X Gloss Red #271920", "Candidate red topcoat; PETG adhesion and the full stack remain unproven."),
    ("Gold", "Rust-Oleum Universal Metallic Pure Gold #245221", "Separate test only; its TDS does not recommend a clear over this metallic."),
    ("Black", "Rust-Oleum Automotive Acrylic Enamel 2X Gloss Black #271903", "Candidate dark topcoat; PETG adhesion and the full stack remain unproven."),
    ("Silver", "Rust-Oleum Automotive Acrylic Enamel 2X Aluminum #314030", "Candidate silver topcoat; PETG adhesion and the full stack remain unproven."),
    ("Clear", "Rust-Oleum Automotive Acrylic Enamel 2X Gloss Clear #271913", "Optional test over red/black only; keep off translucent PETG and metallic gold."),
)


def load_manifest(path: Path) -> tuple[dict, list[dict]]:
    manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    if manifest.get("units") != "mm":
        raise ValueError("Manifest must declare millimeters")
    parts = manifest.get("parts")
    if not isinstance(parts, list):
        raise ValueError("Manifest must contain a parts list")
    printable = [part for part in parts if part.get("printable") is True]
    if not printable:
        raise ValueError("Manifest has no printable pieces")
    for part in printable:
        if part.get("filament") not in {value["manifest"] for value in FILAMENTS.values()}:
            raise ValueError(f"Unexpected printed color on {part.get('id')}: {part.get('filament')!r}")
        finish = part.get("finish")
        expected = FINISH_TO_FILAMENT.get(finish)
        visible = next((name for name, spec in FILAMENTS.items() if spec["manifest"] == part["filament"]), None)
        if expected != visible:
            raise ValueError(f"CAD finish {finish!r} on {part.get('id')} maps to {expected!r}, but filament is {visible!r}")
    return manifest, printable


def summarize(manifest: dict, printable: list[dict]) -> dict:
    by_color = {name: {"count": 0, "marks": Counter(), "finishes": Counter(),
                       "areaMm2": 0.0, "areaParts": 0} for name in COLOR_ORDER}
    finish_counts = Counter()
    finish_colors = {}
    area_total = 0.0
    area_parts = 0
    optional_tooling = []
    for part in printable:
        manifest_color = part["filament"]
        color = next(name for name in COLOR_ORDER if FILAMENTS[name]["manifest"] == manifest_color)
        row = by_color[color]
        row["count"] += 1
        row["marks"][part.get("mark", "Unspecified")] += 1
        finish = str(part.get("finish", "Unassigned"))
        row["finishes"][finish] += 1
        finish_counts[finish] += 1
        finish_colors[finish] = color
        area = (part.get("paint") or {}).get("outsideArea")
        if area is not None:
            row["areaMm2"] += float(area)
            row["areaParts"] += 1
            area_total += float(area)
            area_parts += 1
        if (part.get("optional") is True or part.get("tooling") is True
                or any(token in (str(part.get("region", "")) + " " + str(part.get("name", ""))).lower()
                       for token in ("tooling", "fixture", "jig", "gauge"))):
            optional_tooling.append(part["id"])
    return {
        "revision": manifest.get("revision"),
        "units": manifest["units"],
        "catalogObjects": len(manifest["parts"]),
        "printableObjects": len(printable),
        "nonPrintableObjectsExcluded": len(manifest["parts"]) - len(printable),
        "optionalToolingCount": len(optional_tooling),
        "optionalToolingIds": optional_tooling,
        "colors": {name: {
            "count": by_color[name]["count"],
            "marks": {mark: by_color[name]["marks"].get(mark, 0) for mark in ("Common", "43", "46")},
            "cadFinishes": dict(sorted(by_color[name]["finishes"].items())),
            "outsideAreaM2": round(by_color[name]["areaMm2"] / 1_000_000, 4),
            "areaParts": by_color[name]["areaParts"],
            "manifestFilament": FILAMENTS[name]["manifest"],
        } for name in COLOR_ORDER},
        "cadFinishToFilament": {name: {"color": color, "count": finish_counts[name]}
                                 for name, color in sorted(finish_colors.items())},
        "outsideAreaM2": round(area_total / 1_000_000, 4),
        "outsideAreaParts": area_parts,
        "coverageForecast": False,
        "plateDataUsed": False,
    }


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("finish-title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=22,
                                leading=25, textColor=colors.HexColor("#142536"), alignment=TA_LEFT, spaceAfter=4),
        "subtitle": ParagraphStyle("finish-subtitle", parent=base["Normal"], fontSize=9, leading=12,
                                   textColor=colors.HexColor("#3f5668"), spaceAfter=7),
        "h": ParagraphStyle("finish-heading", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=12,
                            leading=15, textColor=colors.HexColor("#142536"), spaceBefore=5, spaceAfter=5),
        "body": ParagraphStyle("finish-body", parent=base["BodyText"], fontSize=8.5, leading=11,
                               textColor=colors.HexColor("#1d2b36"), spaceAfter=4),
        "small": ParagraphStyle("finish-small", parent=base["BodyText"], fontSize=7.3, leading=9.2,
                                textColor=colors.HexColor("#253542"), spaceAfter=2),
        "tiny": ParagraphStyle("finish-tiny", parent=base["BodyText"], fontSize=6.8, leading=8.2,
                               textColor=colors.HexColor("#253542"), spaceAfter=1),
        "header": ParagraphStyle("finish-header", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=7.5,
                                 leading=9, textColor=colors.white),
        "cell": ParagraphStyle("finish-cell", parent=base["BodyText"], fontSize=7.2, leading=8.7,
                               textColor=colors.HexColor("#1d2b36")),
        "center": ParagraphStyle("finish-center", parent=base["BodyText"], fontSize=7.1, leading=8.5,
                                 textColor=colors.HexColor("#162b3b"), alignment=1),
    }


S = styles()


def P(value: str, style="body"):
    return Paragraph(value, S[style])


def footer(canvas, doc):
    canvas.saveState()
    width, _ = letter
    canvas.setStrokeColor(colors.HexColor("#b7c4ce"))
    canvas.setLineWidth(0.45)
    canvas.line(28, 28, width - 28, 28)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#536878"))
    canvas.drawString(30, 16, "C1 · color and finish reference · no-tool assembly intent")
    canvas.drawRightString(width - 30, 16, str(doc.page))
    canvas.restoreState()


def color_swatch(name: str):
    hex_color = FILAMENTS[name]["hex"]
    return P(f'<font color="#{hex_color}">●</font> <b>{escape(name)}</b>', "cell")


def overview_page(summary: dict):
    story = [P("C1 printed color + finishing map", "title"),
             P(f"Manifest {escape(str(summary['revision']))} · {summary['printableObjects']} currently printable pieces · local review copy", "subtitle")]
    story.append(P(
        "<b>Use:</b> C1 is planned for tool-free assembly. Finishing is optional and comes after a dry, no-tool fit check. "
        "This map accounts for every currently printable manifest row; it does not rely on plates or slicer output. "
        "Printable tooling is listed separately as optional if a later C1 manifest adds it.", "body"))
    rows = [[P("Printed color", "header"), P("Manifest filament", "header"), P("Count", "header"),
             P("Common", "header"), P("Mark 43", "header"), P("Mark 46", "header"), P("CAD finish assignments", "header")]]
    for name in COLOR_ORDER:
        item = summary["colors"][name]
        finishes = ", ".join(f"{finish} ({count})" for finish, count in item["cadFinishes"].items()) or "None"
        rows.append([color_swatch(name), P(escape(item["manifestFilament"]), "cell"), P(str(item["count"]), "center"),
                     P(str(item["marks"]["Common"]), "center"), P(str(item["marks"]["43"]), "center"),
                     P(str(item["marks"]["46"]), "center"), P(escape(finishes), "cell")])
    rows.append([P("TOTAL", "cell"), "", P(str(summary["printableObjects"]), "center"),
                 *[P(str(sum(item["marks"][mark] for item in summary["colors"].values())), "center")
                   for mark in ("Common", "43", "46")], P("All current printed rows", "cell")])
    table = Table(rows, colWidths=[72, 67, 43, 48, 48, 48, 169], repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#254458")),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e8eff3")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f3f6f8")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#c8d2d9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([table, Spacer(1, 7)])
    story.append(P(
        f"<b>Area check:</b> {summary['outsideAreaParts']} printable parts have a manifest outside-area estimate, "
        f"summing {summary['outsideAreaM2']:.3f} m². {summary['printableObjects'] - summary['outsideAreaParts']} "
        "lack area and still count by ID. This is modeled exterior area, not paint coverage, coat count, or a can estimate.", "small"))
    if summary["optionalToolingCount"]:
        story.append(P(f"<b>Optional printed tooling:</b> {summary['optionalToolingCount']} rows are classified as tooling; "
                       "none are required for assembly. IDs: " + escape(", ".join(summary["optionalToolingIds"])), "small"))
    else:
        story.append(P("<b>Optional printed tooling:</b> none is identified in this manifest. Any future printed jig or tool stays optional and is not an assembly requirement.", "small"))
    story.append(P("The user-facing Clear row corresponds to the manifest's <b>Translucent</b> filament label. The guide keeps the source label visible so plate planning can use the manifest value without renaming it.", "small"))
    return story


def crosswalk_page(summary: dict):
    story = [P("CAD finish to printed color", "title"),
             P("Use the manifest assignment as the default finish. Paint is an optional appearance experiment, never required for assembly.", "subtitle")]
    rows = [[P("CAD finish", "header"), P("Printed color", "header"), P("Parts", "header"), P("Practical finish", "header")]]
    guidance = {
        "Red": "Let red PETG provide the color. Red aerosol only after a full same-filament primer/color/clear coupon passes.",
        "Gold": "Let gold PETG provide the color. Metallic aerosol can alter the look; isolate it on a coupon and leave it without clear unless product instructions establish a compatible stack.",
        "Black": "Leave black PETG as the base. Optional black aerosol is coupon-only; keep all contact surfaces bare.",
        "Silver": "Leave silver PETG as the base. Optional aluminum aerosol is coupon-only; it will not guarantee separate Steel and Pewter tones.",
        "Clear": "Keep translucent PETG unpainted for light transmission. Avoid clear coats and opaque primer on optical areas.",
    }
    for finish, assignment in summary["cadFinishToFilament"].items():
        color = assignment["color"]
        rows.append([P(escape(finish), "cell"), color_swatch(color), P(str(assignment["count"]), "center"),
                     P(escape(guidance[color]), "cell")])
    table = Table(rows, colWidths=[82, 82, 43, 288], repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#254458")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f8")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#c8d2d9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([table, Spacer(1, 9), P("Candidate 1K products · same-material coupon gate", "h")])
    products = [[P("Color role", "header"), P("Example SKU", "header"), P("Evidence limit", "header")]]
    evidence = {
        "Plastic primer": "Plastic substrates named; PETG is not. Test primer alone first.",
        "Red": "Maker says most plastic; PETG and the complete stack are not validated.",
        "Gold": "Plastic is named, PETG is not; maker does not recommend clear over this metallic.",
        "Black": "Same acrylic-enamel family; PETG and full stack remain unproven.",
        "Silver": "Same acrylic-enamel family; PETG and full stack remain unproven.",
        "Clear": "Test only over red/black if exact label windows permit; never assume gold or translucent compatibility.",
    }
    for role, product, note in SPRAY_TRIALS:
        products.append([P(escape(role), "cell"), P(escape(product), "cell"), P(escape(evidence[role]), "cell")])
    pt = Table(products, colWidths=[72, 192, 231], repeatRows=1, hAlign="LEFT")
    pt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#39576a")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f8")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#c8d2d9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.extend([pt, Spacer(1, 6), P(
        "These are candidate examples, not a PETG-approved coating system. A product called 1K is not automatically solvent-safe or isocyanate-free. Check the exact can label and SDS before use. Skip any product whose hazards or application conditions cannot be met.", "small")])
    return story


class InterfaceDiagram(Flowable):
    def __init__(self, width=540, height=175):
        super().__init__()
        self.width, self.height = width, height

    def draw(self):
        c = self.canv
        c.setFillColor(colors.HexColor("#f4f7f9")); c.setStrokeColor(colors.HexColor("#c7d2da"))
        c.roundRect(0, 0, self.width, self.height, 7, fill=1, stroke=1)
        c.setFont("Helvetica-Bold", 8); c.setFillColor(colors.HexColor("#243c4d"))
        c.drawString(12, self.height - 17, "GENERIC PANEL FINISH MAP · SCHEMATIC, NOT PART GEOMETRY")
        # Visible face.
        c.setFillColor(colors.HexColor("#b12232")); c.setStrokeColor(colors.HexColor("#52232a"))
        c.roundRect(18, 48, 205, 91, 12, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#c5943e")); c.roundRect(87, 79, 66, 27, 5, fill=1, stroke=1)
        c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 7); c.drawCentredString(120, 119, "OPTIONAL COLOR FIELD")
        c.setFillColor(colors.HexColor("#473212")); c.setFont("Helvetica", 6.5); c.drawCentredString(120, 88, "accent · coupon first")
        c.setStrokeColor(colors.white); c.setDash(3, 2); c.line(24, 58, 217, 58); c.setDash()
        c.setFillColor(colors.HexColor("#354b5a")); c.drawString(20, 35, "Mask design seams; finish can stop here.")
        # Rear contact lands.
        bx = 292
        c.setFillColor(colors.HexColor("#e3e9ed")); c.setStrokeColor(colors.HexColor("#617482"))
        c.roundRect(bx, 48, 211, 91, 12, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#26a6a1")); c.rect(bx + 9, 57, 193, 17, fill=1, stroke=0)
        c.setFont("Helvetica-Bold", 7); c.setFillColor(colors.HexColor("#263b4a"))
        c.drawCentredString(bx + 105, 100, "KEEP CONTACT / MATING AREAS BARE")
        c.setFont("Helvetica", 6.2); c.drawCentredString(bx + 105, 83, "slots · overlap · attachment · motion interface")
        c.drawCentredString(bx + 105, 34, "Do not bridge gaps with coating.")


class CouponDiagram(Flowable):
    def __init__(self, width=540, height=110):
        super().__init__()
        self.width, self.height = width, height

    def draw(self):
        c = self.canv
        cells = [
            ("01 RED", "bare / primer / red / optional clear"),
            ("02 GOLD", "bare / primer+gold / gold only"),
            ("03 BLACK", "bare / primer+black / optional clear"),
            ("04 SILVER", "bare / primer+aluminum"),
            ("05 CLEAR", "translucent control / no coating"),
        ]
        w = self.width / len(cells)
        for index, (title, line) in enumerate(cells):
            x = index * w
            c.setFillColor(colors.HexColor("#f1f5f7") if index % 2 == 0 else colors.white)
            c.setStrokeColor(colors.HexColor("#c5d0d8")); c.roundRect(x + 2, 4, w - 4, self.height - 8, 6, fill=1, stroke=1)
            c.setFont("Helvetica-Bold", 7); c.setFillColor(colors.HexColor("#263e50")); c.drawCentredString(x + w / 2, self.height - 19, title)
            c.setFont("Helvetica", 6.2); c.setFillColor(colors.HexColor("#324654"))
            words = line.split(" / ")
            for i, item in enumerate(words[:4]):
                c.drawCentredString(x + w / 2, self.height - 36 - i * 12, item)
            c.setFillColor(colors.HexColor("#d0831f")); c.circle(x + 12, 14, 3, fill=1, stroke=0)
            c.setFillColor(colors.HexColor("#334857")); c.drawString(x + 19, 12, "test only")


def coupon_page(summary: dict):
    story = [P("Coupon, masking + bare-interface map", "title"),
             P("Do small same-filament trials before any optional sanding or paint. The guide is not a plate or print instruction.", "subtitle"),
             CouponDiagram(), Spacer(1, 8), P("Trial sequence", "h")]
    steps = [
        "Label each coupon by filament, exact product SKU, batch/lot and date. Keep one same-filament area bare as the control.",
        "Wash with mild detergent and water, rinse, then dry completely. Keep hands, silicone, wax and oily cleaners away from the surface.",
        "Optional hand smoothing: only on a coupon first. Use light hand abrasion on a local ridge with fine paper and stop before the shape, edge, seam, groove or thickness changes. Do not use solvent smoothing on PETG.",
        "If testing spray, follow only the exact product label and SDS. Use a permitted spray location with the required ventilation and hazard controls; keep ignition sources away. Apply a small trial area and observe only at the label-directed times.",
        "Compare color, translucency, adhesion and flex against the bare control. Do not extend a failed primer, color, metallic or clear layer to panels. Reprint a fresh same-filament coupon when an interface or coating trial needs a new comparison.",
    ]
    for i, step in enumerate(steps, 1):
        story.append(P(f"<b>{i}.</b> {escape(step)}", "body"))
    story.extend([Spacer(1, 4), P("Bare-interface rule", "h"), InterfaceDiagram(), Spacer(1, 5),
                  P("Keep finish off all mating faces, overlap lands, slots, openings, flex/hinge/slider interfaces, textile attachment areas, electrical contact areas and optical windows. Mask on intentional seam lines. Do not fill a gap or join parts with paint. C1 remains a no-tool assembly plan; this map adds no assembly tools or operations.", "small"),
                  P("Stop the trial if PETG softens, crazes, swells, curls, or changes fit; if a layer wrinkles, lifts, stays tacky outside its label condition, or hides molded detail; or if clear changes the metallic or translucent surface. Keep the failed coupon separate and change one product/interface at a time.", "small")])
    return story


def write_pdf(summary: dict, output: Path):
    output.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(str(output), pagesize=letter, leftMargin=25, rightMargin=25,
                          topMargin=25, bottomMargin=37, title=f"C1 finish map {summary['revision']}",
                          author="Iron Man Suit workshop")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main",
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="shop", frames=frame, onPage=footer)])
    doc.build(overview_page(summary) + [PageBreak()] + crosswalk_page(summary) + [PageBreak()] + coupon_page(summary))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--audit", type=Path, default=DEFAULT_AUDIT)
    args = parser.parse_args(argv)
    try:
        manifest, printable = load_manifest(args.manifest)
        summary = summarize(manifest, printable)
        write_pdf(summary, args.output)
        args.audit.parent.mkdir(parents=True, exist_ok=True)
        args.audit.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {args.output} from C1 manifest {summary['revision']}: "
              f"{summary['printableObjects']}/{summary['catalogObjects']} catalog parts, "
              f"{summary['optionalToolingCount']} optional tooling rows. No plate or slicer data used.")
        return 0
    except Exception as error:
        print(f"finish map failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
