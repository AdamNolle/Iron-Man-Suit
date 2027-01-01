"""Private 1:1 orientation and fit guide from the current live shoe CAD."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon, GeometryCollection
from shapely.ops import unary_union
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad" / "suit"))
from paper import TITLE,BOOK,BOLD
from fitting import PRIVATE
from assembly import assembly
from geometry import MARKS

PAGE = letter
PW, PH = PAGE
PW_MM, PH_MM = PW / mm, PH / mm
MARGIN = 9 * mm
HEADER = 23 * mm
FOOTER = 18 * mm
OVERLAP = 12.0
INK = HexColor("#25303a")
RED = HexColor("#a52f34")
MUTED = HexColor("#66717a")


def projected_shape(mesh, view: str):
    """Union projected as-built triangles into a true orthographic footprint."""
    # Negative world Y points toward the toe in build_boot's local chart.
    # Keep the long shoe axis vertical on portrait Letter so fewer tiles are needed.
    if view == "plan":
        vertices = np.column_stack((mesh.vertices[:, 0], -mesh.vertices[:, 1]))
    else:
        vertices = np.column_stack((mesh.vertices[:, 2], -mesh.vertices[:, 1]))
    faces = mesh.faces
    pieces = []
    for tri in vertices[faces]:
        poly = Polygon(tri)
        if poly.is_valid and poly.area > 0.015:
            pieces.append(poly)
    if not pieces:
        return GeometryCollection()
    return unary_union(pieces).buffer(0)


def iter_polygons(geom):
    if geom.is_empty:
        return
    if geom.geom_type == "Polygon":
        yield geom
    elif hasattr(geom, "geoms"):
        for child in geom.geoms:
            yield from iter_polygons(child)


def draw_poly(c: canvas.Canvas, poly, map_xy, color: str, *, dashed=False):
    c.saveState()
    p = c.beginPath()
    points = list(poly.exterior.coords)
    x, y = map_xy(points[0][0], points[0][1])
    p.moveTo(x, y)
    for pt in points[1:]:
        x, y = map_xy(pt[0], pt[1])
        p.lineTo(x, y)
    p.close()
    c.setStrokeColor(RED if dashed else HexColor("#" + color))
    c.setLineWidth(0.28 * mm)
    if dashed:
        c.setDash(1.5 * mm, 1.1 * mm)
        c.setLineWidth(.55 * mm)
    c.setFillColor(HexColor("#" + color))
    c.setFillAlpha(.035 if not dashed else .20)
    c.drawPath(p, stroke=1, fill=1)
    c.restoreState()


def draw_header(c, title: str, subtitle: str):
    c.setFillColor(INK)
    c.setFont(BOLD, 12.5)
    c.drawString(MARGIN, PH - 10 * mm, title)
    c.setFont(BOOK, 7.1)
    c.setFillColor(MUTED)
    c.drawString(MARGIN, PH - 15 * mm, subtitle)


def scale_bar(c):
    x, y = PW - 111 * mm, 10 * mm
    c.setStrokeColor(INK)
    c.setLineWidth(0.35 * mm)
    c.line(x, y, x + 100 * mm, y)
    c.line(x, y - 1 * mm, x, y + 1 * mm)
    c.line(x + 100 * mm, y - 1 * mm, x + 100 * mm, y + 1 * mm)
    c.setFont(BOOK, 6.6)
    c.setFillColor(INK)
    c.drawCentredString(x + 50 * mm, y + 2 * mm, "100 mm scale check")


def tile_view(c, side, view, pieces, details):
    shapes = []
    for p in pieces:
        shape = projected_shape(p.mesh, view)
        if not shape.is_empty:
            shapes.append((p, shape))
    if not shapes:
        raise RuntimeError(f"No shoe geometry for {side} / {view}")
    bounds = np.array([shape.bounds for _, shape in shapes], dtype=float)
    lo = bounds[:, :2].min(axis=0)
    hi = bounds[:, 2:].max(axis=0)
    span = hi - lo
    avail_w = PW_MM - 2 * MARGIN / mm
    avail_h = PH_MM - (HEADER + FOOTER) / mm
    step_x = max(30.0, avail_w - OVERLAP)
    step_y = max(30.0, avail_h - OVERLAP)
    n_x = max(1, int(np.ceil(max(0.0, span[0] - avail_w) / step_x)) + 1)
    n_y = max(1, int(np.ceil(max(0.0, span[1] - avail_h) / step_y)) + 1)
    total = n_x * n_y
    current = 0
    for iy in range(n_y):
        for ix in range(n_x):
            current += 1
            sx = lo[0] + ix * step_x
            sy = lo[1] + iy * step_y
            shown_w = min(avail_w, max(0.0, hi[0] - sx))
            shown_h = min(avail_h, max(0.0, hi[1] - sy))
            origin_x = MARGIN + max(0.0, (avail_w - shown_w) / 2) * mm
            origin_y = FOOTER + max(0.0, (avail_h - shown_h) / 2) * mm
            title = f"Shoe assembly - {view} view - wearer's {side}"
            subtitle = (f"1:1 orthographic projection | tile {current} of {total} | "
                        "toe toward page top | print at 100% / Actual Size / Fit to Page off")
            draw_header(c, title, subtitle)
            c.saveState()
            clip = c.beginPath()
            clip.rect(MARGIN, FOOTER, PW - 2 * MARGIN, PH - HEADER - FOOTER)
            c.clipPath(clip, stroke=0, fill=0)

            def map_xy(x, y):
                return origin_x + (x - sx) * mm, origin_y + (y - sy) * mm

            # Base layers first, rigid surface skins last. O12 remains visible below O18A.
            order = {"shoe": 0, "textile": 1, "toe-knit": 1, "spat": 2,
                     "lace": 3, "overlay": 4}
            for p, shape in sorted(shapes, key=lambda item: (order.get(item[0].mount, 5),
                                                              float(item[0].mesh.center_mass[2]))):
                is_46 = p.id.startswith("46-") and p.mark == "46"
                for poly in iter_polygons(shape):
                    draw_poly(c, poly, map_xy, (("244e61" if p.mount=="overlay" else "783835") if p.printable else "697d8b"), dashed=is_46)
            # Match this station to the fold of the actual shoe, rather
            # than assuming the trainer turns at the tip of the toes.
            sole=next(p for p in pieces if p.id.startswith("C-O09-"))
            crease=-float(sole.mesh.bounds[1,1]+1.)+float(details["bend_set_"+side])
            y=map_xy(sx,crease)[1]
            if FOOTER+4*mm<y<PH-HEADER-3*mm:
                c.saveState()
                c.setStrokeColor(RED)
                c.setLineWidth(.34*mm)
                c.setDash(5*mm,1.2*mm)
                c.line(MARGIN,y,PW-MARGIN,y)
                c.setFont(BOLD,8)
                c.setFillColor(RED)
                c.drawString(MARGIN,y+1.8*mm,"BEND")
                c.restoreState()
            pins=("O13","O01","O03","O07","O12","O09","O04") if view=="plan" else ("O13","O12","O01","O03","O07","O09","O201")
            taken=[]
            for key in pins:
                shape=next((g for p,g in shapes if p.id.split("-")[1]==key),None)
                if shape is None:continue
                center=shape.representative_point()
                x0,y0=map_xy(center.x,center.y)
                if not (MARGIN+7*mm<x0<PW-MARGIN-7*mm and FOOTER+9*mm<y0<PH-HEADER-9*mm):continue
                if abs(y0-y)<5*mm or any(abs(x0-a)<16*mm and abs(y0-b)<9*mm for a,b in taken):continue
                c.setFillColor(HexColor("#ffffff"))
                c.setStrokeColor(INK)
                c.setLineWidth(.2*mm)
                c.roundRect(x0-6*mm,y0-2.75*mm,12*mm,5.5*mm,2*mm,stroke=1,fill=1)
                c.setFillColor(INK)
                c.setFont(BOLD,7.6)
                c.drawCentredString(x0,y0-.96*mm,key if len(key)==3 else key[:3])
                taken.append((x0,y0))
            if n_x > 1 or n_y > 1:
                c.saveState()
                c.setStrokeColor(MUTED)
                c.setFillColor(MUTED)
                c.setLineWidth(0.3 * mm)
                c.setDash(1.5 * mm, 1.1 * mm)
                if n_x > 1:
                    seam_x = sx + (avail_w - OVERLAP / 2 if ix < n_x - 1 else OVERLAP / 2)
                    px = origin_x + (seam_x - sx) * mm
                    c.line(px, FOOTER, px, PH - HEADER)
                    for py in (FOOTER + 9 * mm, PH - HEADER - 9 * mm):
                        c.line(px - 2 * mm, py, px + 2 * mm, py)
                if n_y > 1:
                    seam_y = sy + (avail_h - OVERLAP / 2 if iy < n_y - 1 else OVERLAP / 2)
                    py = origin_y + (seam_y - sy) * mm
                    c.line(MARGIN, py, PW - MARGIN, py)
                    for px in (MARGIN + 9 * mm, PW - MARGIN - 9 * mm):
                        c.line(px, py - 2 * mm, px, py + 2 * mm)
                c.restoreState()
            c.restoreState()

            c.setFillColor(INK)
            c.setFont(BOLD, 7)
            c.drawString(MARGIN, 10 * mm,
                         "Both marks share the shoe shells. Align dashed seams and registration crosses.")
            scale_bar(c)
            c.showPage()
    return {"tiles": total, "parts": len(shapes), "span": span.tolist()}


def overview(c, per_side):
    from paper import wrap
    c.setFillColor(RED)
    c.setFont(BOLD, 9)
    c.drawString(13*mm, PH-14*mm, "MARK 43    /    MARK 46                      TRAINER FIT     •     01")
    c.setFillColor(INK)
    c.setFont(TITLE, 22)
    c.drawString(13*mm, PH-26*mm, "Fit the armor to the actual shoes")
    c.setFont(BOOK,10)
    c.drawString(13*mm,PH-34*mm,"Use these full-size views to check the outline and bend line on each trainer before printing.")
    def step(y,number,title,copy):
        c.setFillColor(RED)
        c.setFont(BOLD,10.4)
        c.drawString(13*mm,PH-y*mm,number)
        c.setFillColor(INK)
        c.drawString(23*mm,PH-y*mm,title)
        c.setFont(BOOK,9.9)
        lines=wrap(copy,176.,9.9,BOOK)
        for j,line in enumerate(lines):
            c.drawString(23*mm,PH-(y+5.6+j*4.5)*mm,line)
        if len(lines)>4:
            raise ValueError("Trainer instruction needs reflow")
    step(47,"01","Print all four views on US Letter",
         "Choose Actual Size (100%). Measure each 100 mm bar. Lay the toe sheet over the heel sheet, line up the dashed gray marks and check both crosses. Tape the paper together on the back. Do this for the plan and side of each shoe.")
    step(76,"02","Set the trainer on its own plan",
         "Set O09, the outline of the actual sole, flat on the sheet. Align the heel, then the long axis. In the side view the sole is on the left. Compare your heel, collar, instep, toe height and width with the envelopes. Keep every tread surface bare.")
    step(105,"03","Check the bend before making any shells",
         "Flex the trainer by hand. Mark the natural ball-of-foot crease. It should line up with the red station. Keep rigid edges away from that entire fold. O24 is a removable stretch gusset. No plastic, rigid paint or hard tie crosses the bend.")
    step(134,"04","Fit the soft ankle layers first",
         "Set O12 on the collar. Add soft front and rear bridges O15 and O16. Set O18A on O12 using paired ties through the fabric receiver. Tuck the ends away from skin and leave room to move. Check heel lift, folds and pressure at both ankle bones.")
    step(163,"05","Make two independently moving groups",
         "Fit O06/O07 at the heel, O03/O04 over the instep, O18 on the sides and O20 and O22 on the quarters. Ahead of the bend group O01/O02, O13/O14 and both O23 corners with the toe. Tie to the upper only. Leave the trainer laces accessible.")
    step(192,"06","Fit both color sets and repeat with the shin cuffs",
         "On Mark 46, mask the O11 reflector directly on heel cap O07. Flex by hand, then try the paper mock-up with adult support. Check toe lift, ankle motion and fast removal. Stop for any catch, pressure, rubbing, trapped fabric or contact with the ground.")
    c.setFillColor(HexColor("#eef2f4"))
    c.rect(13*mm,PH-248*mm,PW-26*mm,29*mm,stroke=0,fill=1)
    c.setFillColor(INK)
    c.setFont(BOLD,9.2)
    c.drawString(18*mm,PH-226*mm,"Record any mismatch in mm and update the shoe model before printing")
    c.setFont(BOOK,9.0)
    for j,side in enumerate(("Left","Right")):
        c.drawString(18*mm,PH-(233+7*j)*mm,f"{side:<6}        Crease shift __________     Width __________     Instep __________     Notes __________________")
    c.setFillColor(MUTED)
    c.setFont(BOOK,8.2)
    c.drawString(13*mm,PH-255*mm,"The views show assembled projections. Use the separate curved panel patterns for cutting trials.")
    scale_bar(c)
    c.showPage()


def shoe_parts(reg, side):
    selected = []
    for p in reg.parts.values():
        if p.region != "Boots" or p.side.lower() != side:
            continue
        if not (p.id.startswith("C-O") or p.id.startswith("46-O")):
            continue
        selected.append(p)
    ids = {p.id for p in selected}
    if not any(p.id.startswith("C-O12-") for p in selected):
        raise RuntimeError(f"{side}: missing O12 soft spat")
    if not any(p.id.startswith("C-O24-") for p in selected):
        raise RuntimeError(f"{side}: missing O24 toe-flex textile")
    special = [p for p in selected if p.id.startswith("46-")]
    if not any(p.id.startswith("C-O07-") for p in selected):
        raise RuntimeError(f"{side}: missing shared O07 heel cap")
    if special:
        raise RuntimeError(f"{side}: unexpected Mark 46 shoe-specific geometry: {[p.id for p in special]}")
    if any(p.mark not in (*MARKS, "Common") for p in selected):
        raise RuntimeError(f"{side}: shoe registry has an unknown mark tag")
    return selected


def generate(output: Path, reg=None) -> dict:
    reg = reg if reg is not None else assembly()
    c = canvas.Canvas(str(output), pagesize=PAGE, pageCompression=1)
    c.setTitle("Private shoe orientation and fit guide - current CAD")
    c.setAuthor("Private local CAD proof")
    left = shoe_parts(reg, "left")
    right = shoe_parts(reg, "right")
    counts = {"left": len(left), "right": len(right), "mark46Left": sum(p.id.startswith("46-") for p in left),
              "mark46Right": sum(p.id.startswith("46-") for p in right)}
    overview(c, counts)
    result = {}
    for side, parts in (("left", left), ("right", right)):
        for view in ("plan", "side"):
            result[f"{side}_{view}"] = tile_view(c, side, view, parts, reg.fit.mm)
    c.save()
    result["pages"] = 1 + sum(v["tiles"] for k, v in result.items() if isinstance(v, dict))
    result["partsBySide"] = counts
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "private" / "Workshop" / "Shoes.pdf",
                        help="Private destination for trainer projections")
    args = parser.parse_args()
    if not args.output.resolve().is_relative_to(PRIVATE.resolve()):
        parser.error("Choose a location under private for the fitted shoe guide.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    summary = generate(args.output)
    print(f"PDF: {args.output}")
    print(f"Pages: {summary['pages']}; parts per side: {summary['partsBySide']}")
