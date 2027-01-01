"""Place the independent C1 light power modules on the bib and forearm sleeves."""

import math

import numpy as np
from shapely.geometry import box
import trimesh

from fitting import SIDES, transform_matrix
from hardware import rounded_box


BANK_SIZE = (23, 103, 23)  # Width, long axis, thickness. Port toward local +Y.
DOCK_SIZE = (32, 8, 6.4)   # All five ports face local +Y, along the long edge.
FLOOR = 2.4
FIT = 0.65


def cradle(size, *, bank):
    """Shallow socket with floor-through textile slots and no overhangs."""
    wide, long, _ = size
    wing = 7 if bank else 6
    band = 16 if bank else 8
    stations = (-31, 31) if bank else (-1,)
    x = wide / 2 + FIT
    y = long / 2 + FIT
    reach = x + wing
    # The thickened ears are on the floor only. Pass the removable keepers
    # through the print and the padded textile attachment independently.
    outline = box(-x - 2, -y - 2, x + 2, y + 2)
    for along in stations:
        ear = box(-reach, along - band / 2 - 3, reach, along + band / 2 + 3)
        outline = outline.union(ear)
    outline = outline.buffer(-1.0, quad_segs=6).buffer(1.0, quad_segs=6)
    for along in stations:
        for hand in (-1, 1):
            slot_x = hand * (reach - 3.3)
            slit = box(slot_x - 1.1, along - band / 2 + 0.5,
                       slot_x + 1.1, along + band / 2 - 0.5).buffer(0.5, quad_segs=6)
            outline = outline.difference(slit)
    sole = trimesh.creation.extrude_polygon(outline, FLOOR, engine='earcut')

    # Side and rear stops resist in-plane movement. The USB end has only the
    # two short corners; hold the case by its mount and lift the bank out.
    rim = box(-x - 2, -y - 2, x + 2, y + 2).buffer(-1.1, quad_segs=6).buffer(1.1, quad_segs=6)
    port_half_width = x - 0.9 if bank else x + 0.5
    cavity = box(-x, -y, x, y).union(box(-port_half_width, y - .15, port_half_width, y + 3))
    lip = rim.difference(cavity)
    if lip.geom_type != 'Polygon':
        raise ValueError('Cradle rim must be connected')
    height = 4.0 if bank else 2.7
    stops = trimesh.creation.extrude_polygon(lip, height + 0.15, engine='earcut')
    stops.apply_translation((0, 0, FLOOR - 0.15))
    if not bank:
        # Low stops capture the dock's lower corners while leaving the five
        # sockets and the grips along the port face accessible.
        for hand in (-1, 1):
            e0, e1 = sorted((hand * (x - 1.2), hand * (x + 0.8)))
            foot = box(e0, y + 0.05, e1, y + 1.8).buffer(-0.3).buffer(0.3)
            toe = trimesh.creation.extrude_polygon(foot, 1.35, engine='earcut')
            toe.apply_translation((0, 0, FLOOR - 0.15))
            sole = trimesh.boolean.union([sole, toe], engine='manifold')
    tray = trimesh.boolean.union([sole, stops], engine='manifold')
    if bank:
        # Open the upper edge beside the USB grip while retaining the low
        # end stops and both soft keeper slots.
        cheek = box(-x-3, y-3.8, x+3, y+3.5).buffer(-.5).buffer(.5)
        clearance = trimesh.creation.extrude_polygon(cheek, 3., engine="earcut")
        clearance.apply_translation((0, 0, FLOOR+2.45))
        tray = trimesh.boolean.difference([tray,clearance], engine="manifold")
    if not bank:
        # Two open grips begin beyond the dock case face. Retain the
        # full base beneath the module and the strap slots.
        mouth = long / 2 + .04
        cut = box(-5.35, mouth, 5.35, y + 3.5).buffer(-.42).buffer(.42)
        relief = trimesh.creation.extrude_polygon(cut, FLOOR + 5., engine='earcut')
        relief.apply_translation((0, 0, -.10))
        gauges = [relief.copy().apply_translation((u, 0, 0)) for u in (-12., 12.)]
        tray = trimesh.boolean.difference([tray, *gauges], engine='manifold')
    if not tray.is_volume or tray.body_count != 1:
        raise ValueError("Cradle and socket relief must form one closed print")
    return tray


def frame(normal, long, position):
    normal = np.asarray(normal, dtype=float)
    long = np.asarray(long, dtype=float)
    local = np.eye(4)
    local[:3, 0] = np.cross(long, normal)
    local[:3, 1] = long
    local[:3, 2] = normal
    local[:3, 3] = position
    return local


def support_frames(reg, sign):
    f = reg.fit
    if sign == 0:
        # Inside the front assembly, offset from the center of the lamp and
        # below the front textile returns. Both pieces stay on the soft bib.
        bank = frame((0, -1, 0), (0, 0, 1), (78, reg.reactor_y + 72, f.reactor - 115))
        dock = frame((0, -1, 0), (0, 0, 1), (32, reg.reactor_y + 51, f.reactor - 77))
        return bank, dock

    side = SIDES[sign]
    upper = f.arm_info[side]['upper_mockup']
    lower = f.arm_info[side]['lower_mockup']
    elbow = f.arm[sign] @ transform_matrix((0, 0, -upper))
    radius = max(f.mm['forearm_loop_' + side] / (2 * math.pi) + f.a['limb_gap'] + f.a['limb_growth'], 61)

    def outside(angle, fraction, spacer):
        sin, cos = math.sin(math.radians(angle)), math.cos(math.radians(angle))
        normal = (sin, -cos, 0)
        placement = (sin * (radius + spacer), -cos * (radius + spacer), -fraction * lower)
        return elbow @ frame(normal, (0, 0, -1), placement)

    return outside(91, .49, 3.5), outside(128, .74, -1.0)


def port_point(matrix, size):
    return (matrix @ np.array([0, size[1] / 2, FLOOR + size[2] / 2, 1]))[:3]


def bank_port(reg, sign=0):
    """Return the approximate center of the accessible USB-A end face."""
    return port_point(support_frames(reg, sign)[0], BANK_SIZE)


def add_pair(reg, sign, region, matrix, *, bank):
    size = BANK_SIZE if bank else DOCK_SIZE
    body = rounded_box(*size, 4 if bank else 0.8, (0, 0, FLOOR + size[2] / 2))
    reg.group(region, sign=sign, matrix=matrix, mount='cell' if bank else 'lighting')
    holder_id, stock_id = ('Q01', 'Q05') if bank else ('Q02', 'Q09')
    name = 'C1 USB bank' if bank else 'C1 Dock 3'
    tray = reg.add(holder_id, name + ' · strap-in tray', 'Garnet', cradle(size, bank=bank), mount='cell')
    tray.metadata['print_datum'] = np.linalg.inv(matrix)
    stock = reg.add(stock_id, name + ' · stock envelope', 'Matte', body, printable=False)
    stock.metadata['port_center'] = port_point(matrix, size).tolist()
    stock.metadata['port_normal'] = matrix[:3, 1].tolist()
    if not bank:
        # Socket pitch and insertion depth must be checked on the real unit.
        ports = [
            (matrix @ np.array([x, size[1] / 2, FLOOR + size[2] / 2, 1]))[:3].tolist()
            for x in (-12, 12)
        ]
        stock.metadata['belt_port_centers'] = ports
        stock.metadata['lamp_port_center'] = ports[1 if sign else 0]


def build_banks(reg):
    """Install six flat cradles and six stock envelopes, with service metadata."""
    for sign in (0, *SIDES):
        region = 'Power' if sign == 0 else 'Forearms'
        bank, dock = support_frames(reg, sign)
        add_pair(reg, sign, region, bank, bank=True)
        add_pair(reg, sign, region, dock, bank=False)
