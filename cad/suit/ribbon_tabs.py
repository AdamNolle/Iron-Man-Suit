"""Woven dorsal tabs, routed through the two cut slots of each finger plate."""
import numpy as np
import trimesh


def unit(x):
    return x / np.linalg.norm(x)


def slot_basis(eye):
    center = (eye.outermost + eye.innermost) * .5
    normal = eye.axis()
    rim = np.concatenate((eye.inner_rim, eye.outer_rim)) - center
    rim -= np.outer(rim @ normal, normal)
    _, _, axes = np.linalg.svd(rim)
    width = unit(axes[0] - (axes[0] @ normal) * normal)
    return np.column_stack((width, np.cross(normal, width), normal))


def u_turn(port, mate, rise):
    """Step from the inner surface through a mouth and turn onto the outer bridge."""
    span = mate.outermost - port.outermost
    width, side, n = slot_basis(port).T
    if span @ side < 0:
        width, side = -width, -side
    radius = .70
    # A quarter-circle protects the edge of the ribbon from a sharp corner.
    trail = [(port.innermost - n*.12, width, -side), (port.outermost, width, -side)]
    for step in range(7):
        a = step * np.pi/12.
        normal = np.sin(a)*n - np.cos(a)*side
        trail.append((port.outermost + n*(rise-radius) + radius*(side+normal), width, normal))
    return trail


# Width 4.0, thickness .60. The curved selvage leaves the gauge envelope intact.
PROFILE = np.array([(-2.,-.16), (-1.86,-.30), (1.86,-.30), (2.,-.16),
                    (2.,.16), (1.86,.30), (-1.86,.30), (-2.,.16)])


def ribbon(a, b, rise):
    entry = u_turn(a,b,rise)
    exit = [(p,-w,n) for p,w,n in reversed(u_turn(b,a,rise))]
    pa, wa, na = entry[-1]
    pb, wb, nb = exit[0]
    middle = []
    for t in (.25,.50,.75):
        n = unit((1-t)*na+t*nb)
        w = unit((1-t)*wa+t*wb)
        middle.append(((1-t)*pa+t*pb+.09*np.sin(np.pi*t)*n, w, n))
    rings = [p + PROFILE @ np.vstack((w,n)) for p,w,n in entry + middle + exit]
    v = np.vstack(rings)
    # Identical topology for the 28 tabs. End faces lie just inside the slots.
    s = len(PROFILE)
    triangles = []
    for i in range(len(v)-s):
        j = i-i%s + (i+1)%s
        triangles.extend(((i,j,j+s), (i,j+s,i+s)))
    for i in range(1,s-1):
        offset = len(v)-s
        triangles.extend(((0,i+1,i), (offset,offset+i,offset+i+1)))
    mesh = trimesh.Trimesh(v,triangles,process=False)
    if mesh.volume < 0:
        mesh.invert()
    if not mesh.is_volume:
        raise ValueError("Woven tab is not a closed volume")
    return mesh


def chart(reg):
    """Only the visible bridge and the through-slots. Fabric tails lie on the glove."""
    from stitches import Geometry
    from check_assembly import solid, overlaps
    geo = Geometry(reg)
    rows = {}
    triangles = None
    for key, part in reg.parts.items():
        if part.mount != "digit":
            continue
        slots = part.mesh.metadata.get("ribbonPass", ())
        if len(slots) != 2:
            raise ValueError(f"Missing ribbon slot on {key}")
        a, b = geo.eyes(key, {"cuts": slots})
        plate = geo.body(key)
        for h in (.84, .96, 1.08, 1.20, 1.32, 1.48):
            strip = ribbon(a, b, h)
            test = solid(strip)
            gap = plate.min_gap(test, 1.25)
            if gap > .14:
                break
        if gap < .04:
            raise ValueError(f"Cannot route a 4 mm tab at {key} ({gap:.3f} mm)")
        nearby = np.all(geo.bounds[:, 0] <= strip.bounds[1], axis=1) & np.all(geo.bounds[:, 1] >= strip.bounds[0], axis=1)
        for index in np.flatnonzero(nearby):
            neighbor = geo.parts[index]
            if neighbor.id == key:
                continue
            other = geo.body(neighbor.id)
            if other.min_gap(test, .25) < .0001 and overlaps(other, test) > .0001:
                raise ValueError(f"Tab at {key} intersects {neighbor.id}")
        if triangles is None:
            triangles = strip.faces.tolist()
        elif triangles != strip.faces.tolist():
            raise ValueError("Tab winding or section count changed at " + key)
        rows[key] = dict(riseMm=h, gapMm=round(gap, 4), verticesMm=strip.vertices.round(4).tolist())
    return dict(widthMm=4., thicknessMm=.6, triangles=triangles, bridges=rows)
