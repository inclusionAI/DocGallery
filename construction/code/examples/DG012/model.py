"""DG012 geometry: the cutaway 3D model of 滨江中心站 (world.py) for sk3d.py, SketchUp-like: translucent concourse floor
with a round atrium, glass balustrades, columns, detailed escalators, trains with windows, doors and line stripes,
platform screen doors, rooms and machines, exit pavilions and the streets above.

x east, z south, y up (metres; levels at world.LEVEL_Y).  ANCHORS collects 3D points for the callouts."""
import math
import numpy as np
from shapely.geometry import Polygon, Point, box as _sbox
from shapely.ops import unary_union
from . import sk3d as K
from . import world as W

ANCHORS = {}
OBJ = {}            # key: 3D axis-aligned box (x0, x1, y0, y1, z0, z1) of an object, for evidence regions
C = {k: K.hexc(v) for k, v in {
    'floor': '#7a90dc', 'paid': '#6a5fc8', 'floor_edge': '#5d6fb8', 'glass': '#7fd8ef', 'glass_room': '#46c4e6', 'column': '#9ea1a8',
    'truss': '#c3c6cc', 'steps': '#8d929a', 'rail': '#2a2d33', 'comb': '#3a3d42', 'train': '#d4d7dc', 'win': '#2c3440', 'door': '#b9bec5',
    'under': '#3d4046', 'roof': '#c9ccd1', 'track': '#6d7076', 'rail_steel': '#a9adb3', 'slab': '#8d9096', 'plat_side': '#8a8e95',
    'plat2': '#8fd19e', 'platA': '#f0a35e', 'platB': '#4fb7ab', 'psd_head': '#2b2f35', 'gate': '#4a4f57', 'tvm': '#2f63c4', 'room': '#c8c3ee',
    'shop': '#f7c97a', 'police': '#33437f', 'aed': '#d73a2f', 'locker': '#8b96a3', 'xray': '#d9dbe0', 'road': '#5a5e66', 'mark': '#ffffff',
    'walk': '#d8d9dc', 'grass': '#9fd38c', 'tree': '#5ea85a', 'trunk': '#7a5a3a', 'bldg': '#eef0f3', 'roof_w': '#f4f5f7', 'sign': '#ffd400',
    'sign_x': '#a9adb3', 'barrier': '#e0443a', 'lift_cap': '#2b2f35', 'lift_car': '#e9ebee', 'bridge': '#d9dce1', 'stair': '#d0d3d8',
    'water': '#9fd0ee', 'bus': '#3aa865', 'bench': '#8a6a4a'}.items()}
TAN = math.tan(math.radians(30))


def rect(x0, x1, z0, z1):
    return _sbox(min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1))


def Y(lv):
    return W.LEVEL_Y[lv]


def hv(heading):
    a = math.radians(heading)
    return round(math.cos(a)), round(math.sin(a))


# ============================================================================ escalators and stairs
def escalator(x, y, z, heading, dy, level, key=None, bands=2):
    """An escalator from (x, y, z) along `heading` to height y + dy (30 degrees), flat 2 m landings at both ends:
    step bands with individual steps, inclined truss with side cladding, glass balustrades and black handrails."""
    run = abs(dy) / TAN
    ux, uz = hv(heading)
    if dy < 0:                      # build from the top end, descending forward
        tx, ty, tz, sx, sz = x, y, z, ux, uz
    else:
        tx, ty, tz, sx, sz = x + ux * (run + 2.0), y + dy, z + uz * (run + 2.0), -ux, -uz
    drop = abs(dy)
    out = []
    hd = math.degrees(math.atan2(sz, sx))
    lat = (-sz, sx)                 # lateral unit vector
    width = 2.6 if bands == 2 else 1.6
    offs = (-0.7, 0.7) if bands == 2 else (0.0,)
    # top landing plate, incline, bottom landing plate
    land = 2.0
    out.append(K.obox((tx + sx * land / 2, ty - 0.25, tz + sz * land / 2), land, width, 0.5, hd, 0, C['truss'], level=level))
    bx_, bz_ = tx + sx * (land + run), tz + sz * (land + run)
    out.append(K.obox((bx_ + sx * land / 2, ty - drop - 0.25, bz_ + sz * land / 2), land, width, 0.5, hd, 0, C['truss'], level=level))
    for o in offs:
        for e in (0.3, land - 0.3):
            out.append(K.obox((tx + sx * e + lat[0] * o, ty + 0.01, tz + sz * e + lat[1] * o), 0.5, 1.0, 0.04, hd, 0, C['comb'], level=level))
            out.append(K.obox((bx_ + sx * (land - e) + lat[0] * o, ty - drop + 0.01, bz_ + sz * (land - e) + lat[1] * o), 0.5, 1.0, 0.04, hd, 0, C['comb'], level=level))
    L = math.hypot(run, drop)
    cx, cz = tx + sx * (land + run / 2), tz + sz * (land + run / 2)
    cy = ty - drop / 2
    out.append(K.obox((cx, cy - 0.75, cz), L, width, 1.1, hd, 30, C['truss'], level=level))            # truss
    n = max(2, int(run / 0.42))
    for o in offs:
        for i in range(n):
            a = land + (i + 0.5) * run / n
            yt = ty - (i + 0.5) * drop / n
            out.append(K.obox((tx + sx * a + lat[0] * o, yt - 0.11, tz + sz * a + lat[1] * o), run / n, 1.0, 0.22, hd, 0, C['steps'], level=level))
    rails = (-1.25, -0.15, 0.15, 1.25) if bands == 2 else (-0.75, 0.75)
    glass_off = (-1.25, 0.0, 1.25) if bands == 2 else (-0.75, 0.75)
    for o in glass_off:
        out.append(K.obox((cx + lat[0] * o, cy + 0.5, cz + lat[1] * o), L, 0.06, 0.9, hd, 30, C['glass'], 0.32, level=level))
        for e, yy in ((land / 2, ty), (land + run + land / 2, ty - drop)):
            out.append(K.obox((tx + sx * e + lat[0] * o, yy + 0.5, tz + sz * e + lat[1] * o), land, 0.06, 0.9, hd, 0, C['glass'], 0.32, level=level))
    for o in rails:
        out.append(K.obox((cx + lat[0] * o, cy + 1.0, cz + lat[1] * o), L + 0.6, 0.12, 0.12, hd, 30, C['rail'], level=level))
        for e, yy in ((land / 2, ty), (land + run + land / 2, ty - drop)):
            out.append(K.obox((tx + sx * e + lat[0] * o, yy + 1.0, tz + sz * e + lat[1] * o), land, 0.12, 0.12, hd, 0, C['rail'], level=level))
    for o in (-width / 2, width / 2):       # side cladding
        out.append(K.obox((cx + lat[0] * o, cy - 0.2, cz + lat[1] * o), L, 0.08, 1.2, hd, 30, C['truss'], level=level))
    for o_ in out:
        o_.key = key or 'esc'
    if key:
        ANCHORS[key] = (tx + sx * (land * 0.6), ty + 1.2, tz + sz * (land * 0.6))
        ANCHORS[key + '.bot'] = (bx_ + sx * land * 0.4, ty - drop + 1.2, bz_ + sz * land * 0.4)
    return out, (tx, ty, tz), (bx_ + sx * land, ty - drop, bz_ + sz * land)


def stairs(x, y, z, heading, dy, level, width=4.0, key=None):
    run = abs(dy) / math.tan(math.radians(32))
    ux, uz = hv(heading)
    n = max(2, int(abs(dy) / 0.16))
    out = []
    hd = math.degrees(math.atan2(uz, ux))
    lat = (-uz, ux)
    for i in range(n):
        a = (i + 0.5) * run / n
        yt = y + (i + 1) * dy / n if dy > 0 else y - (i + 0.5) * abs(dy) / n
        out.append(K.obox((x + ux * a, yt - 0.08, z + uz * a), run / n + 0.02, width, 0.16, hd, 0, C['stair'], level=level))
    L = math.hypot(run, dy)
    cx, cz = x + ux * run / 2, z + uz * run / 2
    pitch = -math.degrees(math.atan2(dy, run))
    for o in (-width / 2, width / 2):
        out.append(K.obox((cx + lat[0] * o, y + dy / 2 + 0.5, cz + lat[1] * o), L, 0.06, 1.0, hd, pitch, C['glass'], 0.32, level=level))
        out.append(K.obox((cx + lat[0] * o, y + dy / 2 + 1.0, cz + lat[1] * o), L, 0.1, 0.1, hd, pitch, C['rail'], level=level))
    if key:
        ANCHORS[key] = (x + ux * 1.0, y + 1.0, z + uz * 1.0)
    return out


def lift(x, z, y0, y1, level, key=None):
    out = [K.box(x - 1.0, x + 1.0, y0, y1, z - 1.0, z + 1.0, C['glass'], 0.30, level=level),
           K.box(x - 1.1, x + 1.1, y1, y1 + 0.35, z - 1.1, z + 1.1, C['lift_cap'], level=level),
           K.box(x - 0.75, x + 0.75, y0 + 0.05, y0 + 2.4, z - 0.75, z + 0.75, C['lift_car'], level=level)]
    for dx in (-1.0, 1.0):
        for dz in (-1.0, 1.0):
            out.append(K.box(x + dx - 0.07, x + dx + 0.07, y0, y1, z + dz - 0.07, z + dz + 0.07, C['lift_cap'], level=level))
    if key:
        ANCHORS[key] = (x, y1 + 0.4, z)
    return out


# ============================================================================ trains, platforms
def train(axis, c, a0, a1, y_rail, line, cars=6, front=True, back=True, level=None):
    """Cars from a0 to a1 along the axis on the track centred at c; y_rail is the rail top."""
    out = []
    gap = 0.8
    Lc = (a1 - a0 - gap * (cars - 1)) / cars
    col = K.hexc(W.LINES[line][0])

    def B(p0, p1, q0, q1, r0, r1, colr, alpha=1.0):
        # p along the axis, q height, r across
        if axis == 'x':
            return K.box(p0, p1, q0, q1, c + r0, c + r1, colr, alpha, level=level)
        return K.box(c + r0, c + r1, q0, q1, p0, p1, colr, alpha, level=level)
    yb, yt = y_rail + 0.9, y_rail + 4.0
    for k in range(cars):
        p0 = a0 + k * (Lc + gap)
        p1 = p0 + Lc
        out.append(B(p0 + 1.2, p1 - 1.2, y_rail + 0.15, yb, -1.2, 1.2, C['under']))
        out.append(B(p0, p1, yb, yt, -1.45, 1.45, C['train']))
        out.append(B(p0 + 0.6, p1 - 0.6, yt, yt + 0.18, -1.2, 1.2, C['roof']))
        out.append(B(p0 + 3.0, p0 + 6.0, yt + 0.18, yt + 0.55, -0.8, 0.8, C['roof']))
        out.append(B(p1 - 6.0, p1 - 3.0, yt + 0.18, yt + 0.55, -0.8, 0.8, C['roof']))
        for side in (-1, 1):
            r0, r1 = (1.45, 1.5) if side > 0 else (-1.5, -1.45)
            out.append(B(p0 + 0.2, p1 - 0.2, yb + 0.7, yb + 0.95, r0, r1, col))                    # line stripe
            doors = [p0 + Lc * f for f in (0.14, 0.38, 0.62, 0.86)]
            for dp in doors:
                out.append(B(dp - 0.65, dp + 0.65, yb + 0.05, yb + 2.15, r0 + 0.02 * side, r1 + 0.02 * side, C['door']))
                out.append(B(dp - 0.45, dp + 0.45, yb + 1.15, yb + 1.95, r0 + 0.04 * side, r1 + 0.04 * side, C['win']))
            for wa, wb in ((0.14, 0.38), (0.38, 0.62), (0.62, 0.86)):
                m0, m1 = p0 + Lc * wa + 0.9, p0 + Lc * wb - 0.9
                out.append(B(m0, m1, yb + 1.25, yb + 2.15, r0 + 0.02 * side, r1 + 0.02 * side, C['win']))
        ends = []
        if k == 0 and back:
            ends.append((p0, -1))
        if k == cars - 1 and front:
            ends.append((p1, 1))
        for pe, sgn in ends:
            q0, q1 = (pe, pe + 0.06) if sgn > 0 else (pe - 0.06, pe)
            out.append(B(q0, q1, yb + 1.3, yb + 2.6, -1.15, 1.15, C['win']))
            out.append(B(q0, q1, yb + 0.55, yb + 0.85, -1.1, -0.7, (1, 1, 0.92)))
            out.append(B(q0, q1, yb + 0.55, yb + 0.85, 0.7, 1.1, (1, 1, 0.92)))
            out.append(B(q0, q1, yb + 0.95, yb + 1.2, -0.4, 0.4, col))
    return out


def psd(axis, c, a0, a1, y, level, inward):
    """Platform screen doors along the platform edge at c (axis direction), header box and posts every 4.6 m."""
    out = []
    if axis == 'z':
        out.append(K.box(c - 0.05, c + 0.05, y, y + 2.2, a0, a1, C['glass'], 0.30, level=level))
        out.append(K.box(c - 0.15, c + 0.15, y + 2.2, y + 2.55, a0, a1, C['psd_head'], level=level))
        a = a0
        while a <= a1:
            out.append(K.box(c - 0.08, c + 0.08, y, y + 2.2, a - 0.08, a + 0.08, C['psd_head'], level=level))
            a += 4.6
    else:
        out.append(K.box(a0, a1, y, y + 2.2, c - 0.05, c + 0.05, C['glass'], 0.30, level=level))
        out.append(K.box(a0, a1, y + 2.2, y + 2.55, c - 0.15, c + 0.15, C['psd_head'], level=level))
        a = a0
        while a <= a1:
            out.append(K.box(a - 0.08, a + 0.08, y, y + 2.2, c - 0.08, c + 0.08, C['psd_head'], level=level))
            a += 4.6
    return out


def tracks(axis, c0, c1, a0, a1, y, level):
    """Trackbed slab between c0 and c1 (across) at rail level y, with two rails per track centre."""
    out = []
    if axis == 'z':
        out.append(K.box(c0, c1, y - 0.9, y - 0.2, a0, a1, C['track'], level=level))
    else:
        out.append(K.box(a0, a1, y - 0.9, y - 0.2, c0, c1, C['track'], level=level))
    return out


def rails(axis, cc, a0, a1, y, level):
    out = []
    for o in (-0.72, 0.72):
        if axis == 'z':
            out.append(K.box(cc + o - 0.08, cc + o + 0.08, y - 0.2, y, a0, a1, C['rail_steel'], level=level))
        else:
            out.append(K.box(a0, a1, y - 0.2, y, cc + o - 0.08, cc + o + 0.08, C['rail_steel'], level=level))
    return out


def platform(poly, y_top, colr, level, key=None):
    out = [K.extrude(poly, y_top - W.PLAT_H, y_top - 0.06, C['plat_side'], level=level), K.extrude(poly, y_top - 0.06, y_top, colr, level=level)]
    return [o for o in out if o is not None]


def room(x0, x1, z0, z1, y, h, colr, alpha=1.0, level=None, roof=True):
    out = [K.box(x0, x1, y, y + h, z0, z1, colr, alpha, level=level)]
    if roof:
        out.append(K.box(x0 - 0.1, x1 + 0.1, y + h, y + h + 0.15, z0 - 0.1, z1 + 0.1, C['roof_w'], level=level))
    return out


def tree(x, z, r=2.6, h=2.6):
    return [K.box(x - 0.25, x + 0.25, 0, h, z - 0.25, z + 0.25, C['trunk'], level='G'), K.sphere(x, h + r * 0.7, z, r, C['tree'], level='G')]


# ============================================================================ the model
def concourse_poly():
    c = W.CONCOURSE
    x0, x1, z0, z1, k = c['x0'], c['x1'], c['z0'], c['z1'], c['chamfer']
    return Polygon([(x0 + k, z0), (x1 - k, z0), (x1, z0 + k), (x1, z1 - k), (x1 - k, z1), (x0 + k, z1), (x0, z1 - k), (x0, z0 + k)])


def fac_key(w, f):
    lv, x, z, kind = f[:4]
    same = [g for g in w['facilities'] if g[0] == lv and g[3] == kind]
    return f'fac.{lv}.{kind}' if len(same) == 1 else f'fac.{lv}.{kind}.{"W" if x < 0 else "E"}'


def obj(key, x0, x1, y0, y1, z0, z1):
    OBJ[key] = (min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), min(z0, z1), max(z0, z1))


def obj_run(key, a, b, half):
    """Box around a straight run (escalator, stairs) from point a to point b, half-width `half` across it."""
    (ax, ay, az), (bx, by, bz) = a, b
    if abs(bx - ax) >= abs(bz - az):
        obj(key, ax, bx, min(ay, by) - 1.3, max(ay, by) + 1.2, az - half, az + half)
    else:
        obj(key, ax - half, ax + half, min(ay, by) - 1.3, max(ay, by) + 1.2, az, bz)


def build_model(w=None):
    w = w or W.make()
    ANCHORS.clear()
    OBJ.clear()
    S = []
    yb1, yb2, yb3 = Y('B1'), Y('B2'), Y('B3')
    con = {c[0]: c for c in w['connectors']}
    # ------------------------------------------------------------ B1 concourse floor (translucent) with the atrium and wells
    r_at = W.CONCOURSE['atrium_r']
    floor = concourse_poly().difference(Point(0, 0).buffer(r_at, 64))
    wells = []
    for cid in ('E3', 'E4'):
        _, _, (lv, x, z, hd), _, _ = con[cid]
        ux, uz = hv(hd)
        wells.append(rect(min(x, x + ux * 8.5), max(x, x + ux * 8.5), z - 1.5, z + 1.5) if ux else rect(x - 1.5, x + 1.5, min(z, z + uz * 8.5), max(z, z + uz * 8.5)))
    floor = floor.difference(unary_union(wells))
    S.append(K.extrude(floor, yb1 - 0.7, yb1, C['floor'], 0.50, level='B1', key='b1floor'))
    paid = floor.intersection(rect(-40, 40, -26, 26))
    S.append(K.extrude(paid, yb1 + 0.01, yb1 + 0.05, C['paid'], 0.42, level='B1'))
    ANCHORS['zone.paid'] = (-26, yb1, 18)
    ANCHORS['zone.unpaidW'] = (-56, yb1, -2)
    ANCHORS['zone.unpaidE'] = (57, yb1, -5)
    ANCHORS['level.B1'] = (-64, yb1, 16)
    # atrium balustrade with gaps at the escalator heads, and the handrail ring
    ring = Point(0, 0).buffer(r_at + 0.12, 96).difference(Point(0, 0).buffer(r_at, 96))
    gaps = unary_union([rect(-4.2, -0.8, -16, -10), rect(0.8, 4.2, 10, 16)])
    S.append(K.extrude(ring.difference(gaps), yb1, yb1 + 1.05, C['glass'], 0.32, level='B1'))
    S.append(K.extrude(Point(0, 0).buffer(r_at + 0.18, 96).difference(Point(0, 0).buffer(r_at - 0.06, 96)).difference(gaps), yb1 + 1.05, yb1 + 1.17, C['rail'], level='B1'))
    ANCHORS['atrium'] = (9.2, yb1 + 1.1, 9.2)
    obj('atrium', -r_at, r_at, yb2, yb1 + 1.2, -r_at, r_at)
    obj('zone.paid', -40, 40, yb1, yb1 + 0.1, -26, 26)
    for wl in wells:
        g = wl.buffer(0.15, join_style=2).difference(wl)
        S.append(K.extrude(g, yb1, yb1 + 1.05, C['glass'], 0.32, level='B1'))
    # columns: ring around the atrium and a grid
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        S.append(K.cyl(17.5 * math.cos(a), 17.5 * math.sin(a), 0.6, yb1, yb1 + 6.5, C['column'], level='B1'))
    for x in (-30, 30):
        for z in (-17, 17):
            S.append(K.cyl(x, z, 0.6, yb1, yb1 + 6.5, C['column'], level='B1'))
    # gates and glass fences on the paid-area lines
    for side, gx in W.GATES.items():
        obj(f'gate.{side}', gx - 0.8, gx + 0.8, yb1, yb1 + 1.1, -26, 26)
        for k in range(15):
            z = -8.4 + k * 1.2
            S.append(K.box(gx - 0.8, gx + 0.8, yb1, yb1 + 1.0, z - 0.14, z + 0.14, C['gate'], level='B1'))
        S.append(K.box(gx - 0.8, gx + 0.8, yb1, yb1 + 1.0, 9.6, 9.9, C['gate'], level='B1'))
        for z0, z1 in ((-26, -9.0), (10.5, 26)):
            S.append(K.box(gx - 0.05, gx + 0.05, yb1, yb1 + 1.1, z0, z1, C['glass'], 0.32, level='B1'))
            S.append(K.box(gx - 0.08, gx + 0.08, yb1 + 1.1, yb1 + 1.18, z0, z1, C['rail'], level='B1'))
        ANCHORS[f'gate.{side}'] = (gx, yb1 + 1.1, -2)
    # facilities
    for f in w['facilities']:
        lv, x, z, kind, cn, en = f
        y = Y(lv)
        fk = fac_key(w, f)
        if kind == 'tvm':
            for k in range(5):
                S.append(K.box(x - 0.4, x + 0.4, y, y + 1.8, z - 3.4 + k * 1.6, z - 2.6 + k * 1.6, C['tvm'], level=lv))
            ANCHORS[fk] = (x, y + 1.9, z)
        elif kind == 'service':
            S += room(x - 4, x + 4, z - 2.5, z + 2.5, y, 3.0, C['glass_room'], 0.45, level=lv)
            S.append(K.box(x - 3.2, x + 3.2, y, y + 1.05, z - 0.4, z + 0.4, C['roof_w'], level=lv))
            ANCHORS[fk] = (x, y + 3.2, z)
        elif kind == 'security':
            S.append(K.box(x - 1.6, x + 1.6, y, y + 1.3, z - 0.6, z + 0.6, C['xray'], level=lv))
            for dz in (-2.2, -1.2):
                S.append(K.box(x - 0.1, x + 0.1, y, y + 2.2, z + dz - 0.1, z + dz + 0.1, C['xray'], level=lv))
            S.append(K.box(x - 0.15, x + 0.15, y + 2.2, y + 2.45, z - 2.3, z - 1.1, C['xray'], level=lv))
            ANCHORS[fk] = (x, y + 1.4, z)
        elif kind in ('toilet', 'nursing'):
            base = y + (0 if lv == 'B1' else 0.0)
            S += room(x - 3, x + 3, z - 2.5, z + 2.5, base, 3.0, C['room'], level=lv)
            ANCHORS[fk] = (x, base + 3.2, z)
        elif kind == 'shop':
            S += room(x - 6, x + 6, z - 3, z + 3, y, 3.2, C['shop'], level=lv)
            ANCHORS[fk] = (x, y + 3.4, z)
        elif kind == 'police':
            S += room(x - 3, x + 3, z - 2, z + 2, y, 3.0, C['police'], level=lv)
            ANCHORS[fk] = (x, y + 3.2, z)
        else:
            colr = {'atm': C['tvm'], 'locker': C['locker'], 'aed': C['aed']}[kind]
            S.append(K.box(x - 1.0, x + 1.0, y, y + 2.0, z - 0.5, z + 0.5, colr, level=lv))
            ANCHORS[fk] = (x, y + 2.1, z)
        hw, hdp, hh = {'tvm': (0.4, 3.4, 1.8), 'service': (4, 2.5, 3.0), 'security': (1.6, 2.3, 2.45), 'toilet': (3, 2.5, 3.15), 'nursing': (3, 2.5, 3.15),
                       'shop': (6, 3, 3.35), 'police': (3, 2, 3.15)}.get(kind, (1.0, 0.5, 2.0))
        obj(fk, x - hw, x + hw, y, y + hh, z - hdp, z + hdp)
    # exits: escalators / stairs from B1 up to the street, pavilions, the passage to the mall
    for eid, (px, pz, kind, (sx, sz, hd), status, dest, bus) in w['exits'].items():
        if kind == 'esc':
            parts, a_, b_ = escalator(sx, yb1, sz, hd, -Y('B1'), 'B1', key=f'exitconn.{eid}')
            S += parts
            obj_run(f'exitconn.{eid}', a_, b_, 1.4)
        elif kind == 'stairs':
            S += stairs(sx, yb1, sz, hd, -Y('B1'), 'B1', key=f'exitconn.{eid}')
            ux_, uz_ = hv(hd)
            run_ = -Y('B1') / math.tan(math.radians(32))
            obj_run(f'exitconn.{eid}', (sx, yb1, sz), (sx + ux_ * run_, 0.0, sz + uz_ * run_), 2.1)
        else:
            S.append(K.extrude(rect(sx - 3, sx + 3, pz, -25.8), yb1 - 0.7, yb1, C['floor'], 0.50, level='B1'))
            for xs in (sx - 3, sx + 3):
                S.append(K.box(xs - 0.1, xs + 0.1, yb1, yb1 + 2.6, pz, -26, C['bridge'], level='B1'))
            S.append(K.box(sx - 4, sx + 4, yb1, yb1 + 3.0, pz - 1.5, pz, C['shop'], level='B1'))
            ANCHORS[f'exitconn.{eid}'] = (sx, yb1 + 0.5, -40)
            ANCHORS[f'exit.{eid}'] = (sx, yb1 + 3.2, pz - 0.8)
            obj(f'exitconn.{eid}', sx - 3, sx + 3, yb1 - 0.7, yb1 + 2.6, pz, -26)
            obj(f'exit.{eid}', sx - 4, sx + 4, yb1, yb1 + 3.0, pz - 1.5, pz)
            continue
        closed = status != 'open'
        S += room(px - 4.5, px + 4.5, pz - 2.5, pz + 2.5, 0.0, 4.2, C['glass'], 0.38, level='G', roof=False)
        S.append(K.box(px - 5.0, px + 5.0, 4.2, 4.6, pz - 3.0, pz + 3.0, C['roof_w'], level='G'))
        S.append(K.box(px - 1.4, px + 1.4, 4.6, 6.9, pz - 0.2, pz + 0.2, C['sign_x'] if closed else C['sign'], level='G'))
        if closed:
            S.append(K.box(px - 4.8, px + 4.8, 0, 1.0, pz - 2.9, pz - 2.7, C['barrier'], level='G') if pz == 0 and False else K.box(px - 0.15, px + 0.15, 0, 1.0, pz - 3.0, pz + 3.0, C['barrier'], level='G'))
        ANCHORS[f'exit.{eid}'] = (px, 6.9, pz)
        obj(f'exit.{eid}', px - 5, px + 5, 0, 6.9, pz - 3, pz + 3)
    # ------------------------------------------------------------ B2: Line 2 island platform (north-south)
    yr2 = yb2 - W.PLAT_H              # rail top level
    for cc in (-9.5, 9.5):
        S += rails('z', cc, -70, 70, yr2, 'B2')
    holes2 = []
    for cid in ('T1', 'T2'):
        _, _, (lv, x, z, hd), _, _ = con[cid]
        ux, uz = hv(hd)
        holes2.append(rect(min(x, x + ux * 8.0), max(x, x + ux * 8.0), z - 1.5, z + 1.5) if ux else rect(x - 1.5, x + 1.5, min(z, z + uz * 8.0), max(z, z + uz * 8.0)))
    # trackbed slab, opened where the transfer escalators pass under the platform edge
    S.append(K.extrude(rect(-16, 16, -70, 70).difference(unary_union(holes2)), yr2 - 0.9, yr2 - 0.2, C['track'], level='B2'))
    p2 = rect(-6, 6, -66, 66).difference(unary_union(holes2))
    S += platform(p2, yb2, C['plat2'], 'B2')
    for hpoly in holes2:
        S.append(K.extrude(hpoly.buffer(0.15, join_style=2).difference(hpoly), yb2, yb2 + 1.05, C['glass'], 0.32, level='B2'))
    S += psd('z', -6, -64, 64, yb2, 'B2', 1) + psd('z', 6, -64, 64, yb2, 'B2', -1)
    S += train('z', 9.5, -60, 60, yr2, 2, level='B2')
    S += train('z', -9.5, -64, -6, yr2, 2, cars=3, back=False, level='B2')
    for z in (-54, -42, -24, 24, 42, 54):
        for x in (-4.0, 4.0):
            if not any(hp.buffer(0.8).contains(Point(x, z)) for hp in holes2) and not any(f[0] == 'B2' and abs(f[1] - x) < 4.5 and abs(f[2] - z) < 4.5 for f in w['facilities']):
                S.append(K.cyl(x, z, 0.45, yb2, yb2 + 5.0, C['column'], level='B2'))
    ANCHORS['track.T2N'] = (-9.5, yr2 + 4.2, -50)
    obj('plat.B2', -6, 6, yb2 - W.PLAT_H, yb2 + 2.6, -66, 66)
    for tid in ('T2N', 'T2S'):
        c_ = w['tracks'][tid][6]
        obj(f'track.{tid}', c_ - 1.6, c_ + 1.6, yr2 - 0.9, yr2 + 4.6, -70, 70)
    ANCHORS['track.T2S'] = (9.5, yr2 + 4.2, 50)
    ANCHORS['plat.B2'] = (0, yb2, 30)
    ANCHORS['level.B2'] = (-6, yb2, 66)
    # ------------------------------------------------------------ B3: Lines 5 and 9, two islands (east-west)
    yr3 = yb3 - W.PLAT_H
    S += tracks('x', -22, 22, -94, 94, yr3, 'B3')
    for t in ('T5W', 'T9E', 'T9W', 'T5E'):
        S += rails('x', w['tracks'][t][6], -94, 94, yr3, 'B3')
    bx = next(c[2][1] for c in w['connectors'] if c[1] == 'bridge')
    bx0, bx1 = (bx - 11, bx + 4) if bx < 0 else (bx - 4, bx + 11)
    for isl, (z0, z1, _) in w['islands'].items():
        obj(f'island.{isl}', -88, 88, yb3 - W.PLAT_H, yb3 + 2.6, z0, z1)
        S += platform(rect(-88, 88, z0, z1), yb3, C['platA'] if isl == 'A' else C['platB'], 'B3')
        S += psd('x', z0, -86, 86, yb3, 'B3', 1) + psd('x', z1, -86, 86, yb3, 'B3', -1)
        for x in range(-80, 81, 16):
            for z in (z0 + 1.6, z1 - 1.6):
                if not (-24 < x < 24) and not (bx0 < x < bx1) and not (-34 < x < -22) and not (22 < x < 34) and not (54 < x < 70 and isl == 'B') and not (-70 < x < -54 and isl == 'A'):
                    S.append(K.cyl(x, z, 0.45, yb3, yb3 + 5.0, C['column'], level='B3'))
    S += train('x', -17.0, -86, 30, yr3, 5, level='B3')
    S += train('x', -3.0, -36, 86, yr3, 9, level='B3')
    S += train('x', 17.0, -80, 36, yr3, 5, back=True, level='B3')
    at_centre = {-17.0: (-80, yr3 + 4.2, -17), -3.0: (80, yr3 + 4.2, -3), 3.0: (-86, yr3 + 0.4, 3), 17.0: (-74, yr3 + 4.2, 17)}
    for tid in ('T5W', 'T9E', 'T9W', 'T5E'):
        c_ = w['tracks'][tid][6]
        ANCHORS[f'track.{tid}'] = at_centre[c_]
        obj(f'track.{tid}', -94, 94, yr3 - 0.9, yr3 + 4.6, c_ - 1.6, c_ + 1.6)
    ANCHORS['island.A'] = (-40, yb3, -10)
    ANCHORS['island.B'] = (40, yb3, 10)
    ANCHORS['level.B3'] = (-88, yb3, 14)
    # ------------------------------------------------------------ connectors between the levels
    for cid, kind, (l0, x0, z0, hd), (l1, x1, z1), label in w['connectors']:
        if kind == 'esc':
            parts, a_, b_ = escalator(x0, Y(l0), z0, hd, Y(l1) - Y(l0), l0, key=f'conn.{cid}')
            S += parts
            obj_run(f'conn.{cid}', a_, b_, 1.4)
        elif kind == 'lift':
            S += lift(x0, z0, Y(l1), Y(l0) + 3.2, l0, key=f'conn.{cid}')
            obj(f'conn.{cid}', x0 - 1.1, x0 + 1.1, Y(l1), Y(l0) + 3.55, z0 - 1.1, z0 + 1.1)
        elif kind == 'bridge':
            yA = Y(l0)
            sgn = 1 if x0 < 0 else -1                  # the stairs climb from the platform end towards the deck
            xs0 = x0 - 9.0 * sgn
            S += stairs(xs0, yA, -10.0, 0 if sgn > 0 else 180, 5.0, l0)
            S += stairs(xs0, yA, 10.0, 0 if sgn > 0 else 180, 5.0, l0)
            dx0, dx1 = (x0 - 1.0, x0 + 2.0) if sgn > 0 else (x0 - 2.0, x0 + 1.0)
            S.append(K.box(dx0, dx1, yA + 5.0, yA + 5.35, -12.0, 12.0, C['bridge'], level=l0))
            for xs in (dx0, dx1):
                S.append(K.box(xs - 0.04, xs + 0.04, yA + 5.35, yA + 6.4, -12.0, 12.0, C['glass'], 0.32, level=l0))
                S.append(K.box(xs - 0.07, xs + 0.07, yA + 6.4, yA + 6.5, -12.0, 12.0, C['rail'], level=l0))
            ANCHORS[f'conn.{cid}'] = ((dx0 + dx1) / 2, yA + 6.5, 0)
            obj(f'conn.{cid}', min(xs0, dx0), max(xs0, dx1), yA, yA + 6.5, -12.0, 12.0)
    # ------------------------------------------------------------ the streets above (translucent road surfaces)
    for cn, en, axis, c, wdt in W.ROADS:
        if axis == 'x':
            S.append(K.box(-150, 150, -0.15, 0.0, c - wdt / 2, c + wdt / 2, C['road'], 0.45, level='G'))
            for x in range(-146, 150, 10):
                S.append(K.box(x, x + 5, 0.0, 0.03, c - 0.15, c + 0.15, C['mark'], 0.9, level='G'))
            ANCHORS[f'road.{en}'] = (-8 if c < 0 else 18, 0.0, c)
        else:
            S.append(K.box(c - wdt / 2, c + wdt / 2, -0.15, 0.0, -110, 100, C['road'], 0.45, level='G'))
            for z in range(-106, 100, 10):
                S.append(K.box(c - 0.15, c + 0.15, 0.0, 0.03, z, z + 5, C['mark'], 0.9, level='G'))
            ANCHORS[f'road.{en}'] = (c, 0.0, -38 if c > 0 else -34)
    # context: buildings north and east (behind the station from the viewpoint), park south-east, bus hub
    S += room(-96, -52, -112, -74, 0.0, 42.0, C['bldg'], level='G')
    ANCHORS['lm.ifc'] = (-56, 30.0, -76)
    S += room(-8, 88, -112, -74, 0.0, 14.0, C['bldg'], level='G')
    ANCHORS['lm.mall'] = (40, 14.5, -76)
    S += room(118, 140, -70, 50, 0.0, 6.0, C['roof_w'], level='G')
    S += [K.box(120 + k * 6, 124 + k * 6, 0, 3.2, -60, -48, C['bus'], level='G') for k in range(3)]
    ANCHORS['lm.bus'] = (119, 6.2, -44)
    S.append(K.box(10, 92, -0.1, 0.05, 72, 110, C['grass'], 0.55, level='G'))
    S.append(K.box(40, 64, -0.08, 0.08, 84, 100, C['water'], 0.6, level='G'))
    for (tx, tz) in ((16, 78), (30, 106), (86, 80), (80, 106), (52, 78), (70, 92), (20, 94)):
        S += tree(tx, tz)
    ANCHORS['lm.park'] = (24, 1.0, 76)
    return [s for s in S if s is not None]
