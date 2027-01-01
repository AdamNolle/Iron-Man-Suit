"""Build and audit a pair of flat C1 engraving calibration coupons."""

from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import math
import shutil
import sys

import numpy as np
import shapely as sh
from shapely import MultiLineString, Polygon
from shapely.affinity import translate

HERE = Path(__file__).resolve().parent
SUIT = HERE.parent / "suit"
OUTLINE = [(-37,-22),(-34,-25),(34,-25),(37,-22),(37,18),(30,25),(-34,25),(-37,22)]
WALL = 2.4
LINES = ((18,1.15,.40),(12,1.45,.40),(6,1.80,.40),(0,2.20,.50))
RIBS = (-19.,-13.,21.,3,4.5,10.,1.8)
CELLS = ((12.,-11.,.32),(21.,-11.,.38),(16.5,-18.8,.46))
SEATS = ((24.,16.,3.7),(25.,2.,4.6))


def modules(engine):
    sys.path.insert(0, str(SUIT))
    if engine:
        sys.path.insert(0, str(engine.resolve()))
    import geometry
    import machined
    import plates
    import recess

    if "constrain" not in machined.cut_detail.__code__.co_names:
        raise RuntimeError("The machined engine has no recess integration. Pass --engine build/engineering/study.")
    return geometry, plates, recess


def hexagon(x, y, radius):
    return [(x + radius * math.cos(math.radians(a)), y + radius * math.sin(math.radians(a)))
            for a in range(0, 360, 60)]


def fixture(geometry, recess):
    outline = Polygon(OUTLINE)
    feature = dict(code="CAL", accent=False, groove=False, ports=[], vents=[],
                   stitches=[], landings=[], crown=0.)
    pen = recess.Pen(SimpleNamespace(mark="Common"), outline, feature)
    for i, (y, width, depth) in enumerate(LINES, 1):
        pen.line([(-30,y),(-7,y),(0,y-1.5),(7,y-1.5)], width, depth, f"{i} Line")
    pen.slots(*RIBS)
    for i, (x, y, depth) in enumerate(CELLS, 1):
        pen.cell(hexagon(x,y,3.6), depth, f"6 Cell {i}")
    for x, y, radius in SEATS:
        pen.bolt(x, y, radius=radius, angle=30)

    def flat(u, v, height):
        return np.column_stack((u,v,height))

    blank = geometry.skin(flat, outline, wall=WALL, area=9, feature=feature)
    if len(feature["reliefCuts"]) != 14 or not blank.is_volume or abs(blank.bounds[0, 2]) > .001:
        raise ValueError("Coupon lost a recess or its flat base during meshing")
    return blank, feature["reliefCuts"]


def layout_plate(plates, stl, mesh):
    lower = mesh.bounds[0, :2]
    outline = np.array(OUTLINE) - lower
    pose = plates.Pose(0, float(mesh.extents[0]), float(mesh.extents[1]), *lower, outline)
    digest = sha256(stl.read_bytes()).hexdigest()
    plate = plates.Plate("engraving-coupon-mk3s", "Generic", "Engraving calibration", 1, filament="Black")
    for name, center in (("01-bare", 82.), ("02-primer", 168.)):
        part = plates.Part(name, "Generic", plate.region, stl, digest, WALL, (pose,))
        plate.items.append(plates.Position(part, pose, center + lower[0], 105. + lower[1]))
    plate.validate()
    return plate


def projection(coords):
    return " ".join(f"{x:.2f},{y:.2f}" for x,y in ((215 + 6*x, 190 - 6*y) for x,y in coords))


def make_diagram(path, cuts):
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="-25 0 700 365" role="img" aria-labelledby="label">',
           '<title id="label">Top view of the engraving coupon with numbered features</title>',
           '<rect x="-25" width="700" height="365" rx="8" fill="#f4f3ee"/>',
           f'<polygon points="{projection(OUTLINE)}" fill="#353434"/>']
    for command in cuts:
        p = command["rim"][0]
        subpath = " ".join(f"M{projection(loop)}Z" for loop in (p, *command["rim"][1:]))
        svg.append(f'<path d="{subpath}" fill="#e1b966" fill-rule="evenodd"/>')
    labels = ((1,12,79),(2,12,115),(3,12,151),(4,12,187),(5,23,292),(6,251,303),(7,463,134))
    for i, x, y in labels:
        svg.append(f'<circle cx="{x}" cy="{y}" r="13" fill="#fff8ed" stroke="#735626" stroke-width="1"/>')
        svg.append(f'<text x="{x}" y="{y+5}" text-anchor="middle" font-family="sans-serif" font-size="15" fill="#252321">{i}</text>')
    svg.extend(['<g font-family="sans-serif" fill="#292625">',
                '<text x="485" y="75" font-size="18" font-weight="bold">Engraving coupon</text>',
                '<text x="485" y="104" font-size="15">74 × 50 × 2.4 mm</text>',
                '<text x="485" y="134" font-size="15">7 · two blind seats</text>',
                '<text x="485" y="169" font-size="15">Clipped corner up</text>',
                '<text x="485" y="192" font-size="15">and to the right.</text></g></svg>'])
    path.write_text("\n".join(svg) + "\n", encoding="utf-8")


def extrusion_by_height(path, plates):
    moves = defaultdict(list)
    supports = 0
    now = [0.] * 4
    absolute_xyz = absolute_e = True
    kind = b""
    with path.open("rb") as stream:
        for raw in stream:
            if raw.startswith(b";LAYER_CHANGE"):
                kind = b""
            if raw.startswith(b";TYPE:"):
                kind = raw[6:].strip()
            line = raw.split(b";", 1)[0].strip()
            if not line:
                continue
            command = line.split(None, 1)[0]
            if command in (b"G90", b"G91"):
                absolute_xyz = command == b"G90"
            if command in (b"M82", b"M83"):
                absolute_e = command == b"M82"
            if command not in (b"G0", b"G1", b"G2", b"G3", b"G92"):
                continue
            old = now.copy()
            for key, value in plates.GCODE_TOKEN.findall(line):
                j = plates.AXES[key]
                absolute = absolute_e if j == 3 else absolute_xyz
                now[j] = float(value) + (0. if absolute or command == b"G92" else old[j])
            if (kind in (b"", b"Custom", b"Skirt/Brim", b"Wipe tower") or command == b"G92" or
                    now[3] <= old[3] + 1e-7 or now[:2] == old[:2] or abs(now[2] - old[2]) >= .001):
                continue
            if command in (b"G2", b"G3"):
                raise ValueError("Arc fitting changes the extrusion footprint test")
            if kind.startswith(b"Support material"):
                supports += 1
                continue
            moves[round(now[2],3)].append((old[:2], now[:2]))
    return moves, supports


def prove_recesses(path, plates, plate, cuts):
    moves, supports = extrusion_by_height(path, plates)
    if supports:
        raise ValueError("The flat calibration plate unexpectedly sliced with support paths")
    top_z = max(moves)
    if abs(top_z - WALL) > .001:
        raise ValueError(f"Top extrusion layer is {top_z:g} mm, expected {WALL:g}")
    top = MultiLineString(moves[top_z]).buffer(.225, quad_segs=4)
    lower = {z: MultiLineString(moves[z]).buffer(.225, quad_segs=4)
             for z in sorted(moves, reverse=True) if WALL - .601 <= z < top_z}
    results = {}
    for item in plate.items:
        x = item.x - item.pose.x_min
        y = item.y - item.pose.y_min
        results[item.part.id] = test_coupon(cuts, top, lower, x, y)
    return dict(topLayerMm=top_z, nominalTraceWidthMm=.45, supportExtrusionMoves=supports, coupons=results)


def test_coupon(cuts, top, lower, x, y):
    witness = translate(Polygon([(-3,20),(8,20),(8,22),(-3,22)]), x, y)
    control = top.intersection(witness).area / witness.area
    if control < .75:
        raise ValueError("Inadequate top-layer witness coverage beside test features")
    rows = []
    for i, command in enumerate(cuts, start=1):
        floors = sh.union_all([Polygon(rings[0],rings[1:]) for rings in command["floor"]])
        floor = translate(floors, x, y)
        open_fraction = 1 - top.intersection(floor).area / floor.area
        filled = {z: paths.intersection(floor).area / floor.area for z,paths in lower.items()}
        witness_layer = next((z for z, coverage in filled.items() if coverage >= .75), None)
        if open_fraction < .80 or witness_layer is None:
            raise ValueError(f"Recess '{command['label']}' path coverage failed: open {open_fraction:.3f}, floor {filled}")
        rows.append(dict(cut=i, name=command["label"], designDepthMm=command["depth"],
                         openOnTop=round(open_fraction,3), floorWitnessLayerMm=witness_layer,
                         occupiedBelow=round(filled[witness_layer],3)))
    return dict(topWitnessCoverage=round(control,3), recesses=rows)


def generate(engine, output, explicit_slicer):
    geometry, plates, recess = modules(engine)
    mesh, cuts = fixture(geometry, recess)
    exe = plates.discover_slicer(explicit_slicer)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="engraving-coupon-") as directory:
        temp = Path(directory)
        plates.SCRATCH = temp
        stl = temp / "engraving-coupon.stl"
        mesh.export(stl)
        plate = layout_plate(plates, stl, mesh)
        project = temp / f"{plate.id}.3mf"
        profile = plates.slicer_profile(exe)
        plates.make_project(project, plate, profile)
        check, used = temp / "check.gcode", temp / "effective.ini"
        process = plates.process((exe, "--threads", 2, "--dont-arrange", "--save", used,
                                  "--export-gcode", "--output", check, project), timeout=120)
        if process.returncode or not check.is_file() or not used.is_file():
            raise RuntimeError(f"Could not slice the coupon project. Slicer exit status {process.returncode}.")
        plates.check_profile(used.read_text(encoding="utf-8-sig"))
        metrics = plates.inspect_gcode(check, plate)
        evidence = prove_recesses(check, plates, plate, cuts)
        report = dict(schema=1, slicer=plates.slicer_version(exe), sizeMm=[74,50,WALL], partCount=2,
                      stlSha256=sha256(stl.read_bytes()).hexdigest(), projectSha256=sha256(project.read_bytes()).hexdigest(),
                      **metrics, **evidence)
        for source in (stl, project):
            shutil.copyfile(source, output/source.name)
        make_diagram(output/"engraving-diagram.svg", cuts)
        (output/"slice-proof.json").write_text(json.dumps(report,indent=2) + "\n", encoding="utf-8")
    print(f"{len(cuts)} recesses verified on both coupons, {metrics['filamentGrams']:.2f} g, {metrics['estimatedSeconds']} s")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, help="Use an experimental machined.py directory")
    parser.add_argument("--output-dir", type=Path, default=HERE)
    parser.add_argument("--slicer", help="Optional PrusaSlicer console executable path")
    args = parser.parse_args()
    generate(args.engine, args.output_dir, args.slicer)
