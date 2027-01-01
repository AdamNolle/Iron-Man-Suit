"""Cut printable, chamfered recesses into the outer skin of a curved panel.

Each stroke has paired planar boundaries controlling the lip and floor. Both
become constraints of the same triangulation as the base shell. No floating
markings, intersecting printed bodies, or displacement textures are needed.
"""
import math

import numpy as np
import shapely as sh
from shapely import LineString, Polygon


def _paths(poly):
    return [poly.exterior, *poly.interiors]


def _polygons(poly):
    for p in sh.get_parts(poly):
        if p.geom_type == "Polygon" and p.area > .24:
            yield p


def _clean(poly):
    # Reject tiny return legs before triangle creates tolerance-sized facets.
    p = sh.remove_repeated_points(poly.simplify(.072, preserve_topology=True), tolerance=.085)
    if p.is_valid and p.geom_type == "Polygon" and not p.is_empty:
        return p
    return None


def _record(poly):
    return [np.round(np.array(path.coords)[:-1], 6).tolist() for path in _paths(poly)]


def _read(loops):
    return Polygon(loops[0], loops[1:])


def _profile(axis):
    a = math.radians(axis)
    return np.array([math.cos(a), math.sin(a)])


class Pen:
    """Panel chart in mm. Paint mask lands, edge rolls and tie eyes win every time."""
    def __init__(self, piece, shape, feature):
        self.shape = shape
        self.code = feature["code"]
        self.mark = piece.mark
        self.commands = feature.setdefault("reliefCuts", [])
        self.margin = 6.55 if feature["groove"] else 2.05
        self.work = shape.buffer(-self.margin, quad_segs=3)
        self.safe = shape.buffer(-(self.margin-.27), quad_segs=3)
        self.used = []
        self.reverse = False

    def _carve(self, shape, depth, bevel, label, whole=False, *, rise=0.):
        if (not rise and not 0 < depth <= .68) or shape.is_empty:
            return
        if whole and not self.work.contains(shape):
            return
        clipped = self.work.intersection(shape)
        if clipped.is_empty:
            return
        for obj in _polygons(clipped):
            patch = _clean(obj)
            if patch is None or patch.area < 3.1 or not self.safe.contains(patch):
                continue
            bevel = max(.38, min(float(bevel), 3. if rise else .96))
            inset = patch.buffer(-bevel, quad_segs=3, join_style="round")
            floors = []
            for item in _polygons(inset):
                floor = _clean(item)
                if floor is not None and patch.contains(floor) and patch.boundary.distance(floor.boundary) > .19:
                    floors.append(floor)
            if not floors or sum(f.area for f in floors) < .55:
                continue
            if any(q.distance(patch) < .32 for q in self.used):
                continue
            self.commands.append(dict(label=label, reverse=self.reverse, depth=round(float(depth), 3),
                                      bevel=round(bevel, 4), rim=_record(patch),
                                      floor=[_record(f) for f in floors]))
            if rise:
                self.commands[-1]["height"] = round(float(rise), 3)
            self.used.append(patch)
            self.work = self.work.difference(patch.buffer(.92, quad_segs=2))

    def line(self, points, width=1.45, depth=.4, label="Panel line"):
        path = LineString(points)
        if path.length < 1:
            return
        self._carve(path.buffer(width*.5, quad_segs=4, join_style="round"), depth,
                    min(.64, .28*width), label)

    def raised(self, points, width, rise, bevel, label):
        """Form one broad raised ridge. Reserve the same tie and wall margins as for a cut."""
        if self.reverse or not 0 < rise <= 2.4 or not rise <= bevel <= min(3., width*.43):
            raise ValueError("Bad ridge on " + self.code)
        shape = LineString(points).buffer(width*.5, quad_segs=5, join_style="round")
        self._carve(shape, 0., bevel, label, rise=rise)

    def cell(self, points, depth=.38, label="Stepped pocket"):
        shape = Polygon(points)
        if not shape.is_valid:
            raise ValueError(f"Crossed relief outline on {self.code}: {points}")
        self._carve(shape, depth, .68, label)

    def bolt(self, x, y, radius=3.6, angle=0):
        # A stationary ring and central blind hexagonal recess, integral to
        # the part. Never add a through-hole to receive a separate fastener.
        p = np.array([x, y])
        r = max(3.45, radius)
        if not self.work.contains(sh.Point(x, y).buffer(r+.1, quad_segs=5)):
            return
        ring = sh.Point(x, y).buffer(r, quad_segs=6).difference(
            sh.Point(x, y).buffer(r-1.31, quad_segs=6))
        self._carve(ring, .34, .405, "Annular seat", whole=True)
        hexagon = Polygon([p + (r-2.34)*_profile(angle+60*i) for i in range(6)])
        self._carve(hexagon, .48, .485, "Blind hex", whole=True)

    def slots(self, x, y, length, count, pitch=4, angle=0, width=1.8):
        axis = _profile(angle)
        normal = _profile(angle+90)
        delta = axis*max(.4, (length-width)*.5)
        for i in range(count):
            p = np.array([x, y]) + normal*pitch*(i-(count-1)*.5)
            self.line([p-delta, p+delta], width, .49, "Recessed rib")


def plan_panel(piece, shape, feature):
    if shape.area < 94 or not piece.printable:
        return
    if piece.mount in {"display", "crown-pivot", "lift-arm", "hand-pin", "gate-pin", "palm"}:
        return
    if piece.region in ("Shoulders", "Upper arms", "Elbows", "Forearms", "Hands"):
        from motifs_upper import layout
    elif piece.region in ("Thighs", "Knees", "Shins", "Boots"):
        from motifs_lower import layout
    elif piece.region in ("Helmet", "Back", "Chest", "Abdomen", "Pelvis", "Entry"):
        from motifs_core import layout
    else:
        return
    pen = Pen(piece, shape, feature)
    if not pen.work.is_empty:
        layout(piece, pen)


def constrain(feature, paths):
    items = feature.get("reliefCuts", [])
    paint = [_read(q["meshLoops"]) for q in feature.get("paintTrims", ()) if not q.get("sampleOnly")]
    if not items and not paint:
        return paths
    rims = [_read(k["rim"]) for k in items]
    if feature["crown"]:
        # Crown guides affect subdivision only. Retain the outer bevel and
        # all interior contours that cannot cross a recessed motif.
        area = sh.union_all([*rims,*paint]).buffer(.35, quad_segs=2)
        paths = [path for path in paths if path.disjoint(area)]
    for command, rim in zip(items, rims):
        paths.extend(_paths(rim))
        for floor in command["floor"]:
            paths.extend(_paths(_read(floor)))
    for region in paint:
        paths.extend(_paths(region))
        for inner in _polygons(region.buffer(-.78,quad_segs=3)):
            if (smooth:=_clean(inner)) is not None:
                paths.extend(_paths(smooth))
    return paths


def cut_depth(uv, feature, reverse=False, wash=None):
    """Millimeters removed. Optional wash follows only the outside recess floors."""
    out = np.zeros(len(uv))
    for cut in feature.get("reliefCuts", []):
        if cut["reverse"] != reverse:
            continue
        patch = _read(cut["rim"])
        a,b,c,d = patch.bounds
        ids = np.flatnonzero((uv[:,0] >= a) & (uv[:,1] >= b) & (uv[:,0] <= c) & (uv[:,1] <= d))
        ids = ids[sh.contains_xy(patch, uv[ids,0], uv[ids,1])]
        if not len(ids):
            continue
        dist = sh.distance(patch.boundary, sh.points(uv[ids]))
        fraction = np.minimum(1., dist/cut["bevel"])
        if cut.get("height"):
            # A formed shoulder adds stock. Its flat top is located by the
            # constrained inner ring, just as the floor is for a blind cut.
            out[ids] = -cut["height"] * fraction
            continue
        if cut.get("onCrest"):
            # Blind fine work lands only in the added metal-look flange.
            # Keep half of the added wall under every recessed detail.
            out[ids]+=np.minimum(np.maximum(-out[ids]*.5,0.),cut["depth"]*fraction)
        else:
            out[ids] = np.maximum(out[ids], cut["depth"]*fraction)
        if wash is not None and not reverse:
            # Put satin graphite in the blind hex and fin slots. The thin
            # boundary lines and annular lands retain the underlying hue.
            strength = {"Recessed rib": .89, "Blind hex": .93, "Annular seat": .49,
                        "Panel line": .66, "Stepped pocket": .34}.get(cut["label"], .46)
            wash[ids] = np.maximum(wash[ids], strength*fraction**2)
    return out

def summary(feature):
    """Geometry-only provenance for the part inspector, with no wearer coordinates."""
    from collections import Counter
    cuts = [c for c in feature.get("reliefCuts", []) if not c.get("height")]
    if not cuts or not feature.get("engravingNodes"):
        return {}
    count = Counter(c["label"] for c in cuts)
    return {"engravingCount": len(cuts),
            "reverseCount": sum(c["reverse"] for c in cuts),
            "engravingPeakMm": feature["engravingPeak"],
            "tooling": [{"name": key, "count": value} for key, value in count.items()]}
