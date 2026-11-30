"""DG014 geological model: unit_at(x, y, z) for arrays of points, and the geometry used to draw the sheet.

History, oldest first (the order in which the rocks were made and moved):
  1. basement gneiss and amphibolite (Xgn, Xam); the Harrow Supergroup (Yl, Yq, Yc); Paleozoic and Mesozoic strata
     (Cf ... Kb) laid down as the layered sequence world.STACK;
  2. Late Cretaceous folding (fold axes N. 10 W., hinges plunging gently SSE) and the Mallow thrust, which carried a
     hanging wall 5 km west-south-westward up a plane dipping 25 degrees east-north-east;
  3. the Ember Hills Volcanics (Kev) on an erosion surface across the folded and thrust rocks in the south-east;
  4. the Tamsin Creek pluton (Kgd, with its border phase Kgdb), then the Cairn Peak pluton (Kqm), which cuts the
     Mallow thrust; the aplite-alaskite dike swarm (TKa) cuts the Cairn Peak pluton;
  5. erosion to a land surface E; the Ember Mesa tuff and basalt (Tvt, Tvb) erupted onto it in the north-east and in
     the west (now the basin);
  6. the Tamsin Creek normal fault (dips 60 degrees WSW) dropped its hanging wall by 760-1,500 m, more near the
     fault; the Sixmile beds (Tbl, Tbu) and the Wrenfield Gravel (Tg) filled the basin;
  7. Quaternary deposits on the present surface (represented by the surface-unit layer).
unit_at undoes these events in reverse: restore the normal fault, test the basin fill, the Tertiary volcanics, the
dikes, the plutons and Kev, restore the thrust, and read the folded stack.  All structures are translations, so the
bedding attitude at any point is the attitude of the folded datum where the point restores to.
"""
import math
import numpy as np
from . import world as W

IDX = W.IDX
STACK_TOPS = []
_t = 0.0
for code, th in W.STACK:
    STACK_TOPS.append((code, _t, _t + th))
    _t += th
STACK_BASE = _t                    # base of the Lessing Argillite below the Kb datum


def az_vec(az):
    a = math.radians(az)
    return math.sin(a), math.cos(a)


def coord(x, y, az):
    s, c = az_vec(az)
    return x * s + y * c


# ------------------------------------------------------------------ folded stack
def _datum_noise(x, y):
    return (34 * np.sin(x / 1900.0 + 0.7) * np.cos(y / 2300.0 - 0.4) + 22 * np.sin((x + 0.6 * y) / 1300.0 + 2.1)
            + 14 * np.cos((0.8 * x - y) / 900.0 + 0.3))


def datum(x, y, w):
    """Elevation of the top of the Blackwater Formation (the folded datum) at fold-frame coordinates."""
    F = w['fold']
    a = coord(x, y, F['trend'])
    n = coord(x, y, F['trend'] + 90.0) + F['bend'] * np.sin(a / F['bend_wl'])       # gently curving axes
    ph = 2 * math.pi * (n - F['phase']) / F['wavelength']
    # slightly asymmetric folds: steeper west-facing limbs (west-vergent, like the thrust); parasitic folds
    shape = np.cos(ph + 0.28 * np.sin(ph))
    ph2 = 2 * math.pi * (n - F['phase']) / F['wavelength2']
    return (F['Z0'] + F['A'] * shape + F['A2'] * np.cos(ph2) * (0.6 + 0.4 * np.sin(a / 3100.0))
            + math.tan(math.radians(F['plunge'])) * (a - F['a0']) + _datum_noise(x, y))


def datum_gradient(x, y, w, h=5.0):
    gx = (datum(x + h, y, w) - datum(x - h, y, w)) / (2 * h)
    gy = (datum(x, y + h, w) - datum(x, y - h, w)) / (2 * h)
    return gx, gy


def attitude(x, y, w):
    """Strike (right-hand rule, degrees), dip (degrees) and dip direction of bedding at fold-frame coordinates."""
    gx, gy = datum_gradient(x, y, w)
    dip = math.degrees(math.atan(math.hypot(gx, gy)))
    dipdir = (math.degrees(math.atan2(-gx, -gy)) + 360) % 360       # downhill direction of the datum
    strike = (dipdir - 90) % 360
    return strike, dip, dipdir


def stack_unit(d, x, y):
    """Unit index for depth d below the datum (d < 0 counts as Blackwater Formation)."""
    out = np.full(np.shape(d), IDX['Xgn'], np.int16)
    for code, top, base in reversed(STACK_TOPS):
        out = np.where(d < base, IDX[code], out)
    out = np.where(d < 0, IDX['Kb'], out)
    # amphibolite lenses in the gneiss
    am = (np.sin((d - STACK_BASE) / 150.0 + 0.9 * np.sin(x / 1600.0) + 0.7 * np.cos(y / 2100.0))
          * np.sin(x / W.XAM['scale'] + 1.3 * np.sin(y / 1700.0) + 0.4)) > W.XAM['cut']
    out = np.where((d >= STACK_BASE) & am, IDX['Xam'], out)
    return out


# ------------------------------------------------------------------ Mallow thrust
def thrust_z(x, y, w):
    T = w['thrust']
    t = coord(x, y, T['dip_az'])
    a = coord(x, y, T['dip_az'] - 90.0)
    return (T['z0'] - math.tan(math.radians(T['dip'])) * (t - T['t0']) + 70 * np.sin(a / 1700.0 + 0.4)
            + 45 * np.sin(t / 1100.0 + a / 2600.0))


def thrust_restore(x, y, z, w):
    T = w['thrust']
    sx, sy = az_vec(T['dip_az'])
    d = math.radians(T['dip'])
    s = T['slip']
    return x + s * math.cos(d) * sx, y + s * math.cos(d) * sy, z - s * math.sin(d)


# ------------------------------------------------------------------ Tamsin Creek normal fault
def normal_trace_f(x, y, w):
    N = w['normal']
    a = coord(x, y, N['dip_az'] + 90.0)        # along strike (N. 10 W.)
    return N['f0'] + 260 * np.sin(a / 3300.0 + 0.6) + 140 * np.sin(a / 1250.0)


def normal_plane_n(x, y, z, w):
    N = w['normal']
    return normal_trace_f(x, y, w) + (z - N['z0']) / math.tan(math.radians(N['dip']))


def normal_hw(x, y, z, w):
    N = w['normal']
    n = coord(x, y, N['dip_az'] - 180.0)
    return n < normal_plane_n(x, y, z, w)


def normal_throw(x, y, z, w):
    N = w['normal']
    n = coord(x, y, N['dip_az'] - 180.0)
    d = np.maximum(normal_plane_n(x, y, z, w) - n, 0)
    return np.maximum(N['throw_min'], N['throw_near'] - N['throw_grad'] * d)


def normal_restore(x, y, z, w):
    N = w['normal']
    th = normal_throw(x, y, z, w)
    heave = th / math.tan(math.radians(N['dip']))
    sx, sy = az_vec(N['dip_az'] - 180.0)
    return x + heave * sx, y + heave * sy, z + th


# ------------------------------------------------------------------ erosion surface E and the Tertiary volcanics
def _sig(t):
    return 1 / (1 + np.exp(-np.clip(t, -60, 60)))


def tv_region(x, y, w):
    """Soft mask (0..1) of the low ground the Ember Mesa lavas filled: the north-east, and the west (now the basin)."""
    N = w['normal']
    n = coord(x, y, N['dip_az'] - 180.0)
    west = _sig(-(n - (N['f0'] + 1400 + 120 * np.sin(y / 1300.0))) / 300.0)
    from . import terrain as TR
    ne = np.clip(TR.mesa(x, y) * 1.25, 0, 1)          # the mesa of the height field is the lava table
    return np.maximum(west, ne)


def tv_base(x, y, w):
    """Erosion surface under the Ember Mesa lavas; it rises onto the old highland the lavas lapped against."""
    T = W.TV
    return (T['base'] + T['gx'] * (x - T['x0']) + T['gy'] * (y - T['y0']) + 12 * np.sin(x / 1500.0) * np.cos(y / 1900.0)
            + T['paleo'] * (1 - tv_region(x, y, w)))


def tv_top(x, y, w):
    return tv_base(x, y, w) + W.TV['tuff'] + W.TV['basalt']


def kev_region(x, y):
    K = W.KEV
    return _sig((x - K['region'][0] - 300 * np.sin(y / 1200.0)) / 350.0) * _sig((K['region'][1] + 300 * np.sin(x / 1500.0 + 1.0) - y) / 350.0)


def kev_base(x, y):
    K = W.KEV
    return (K['base'] + K['gx'] * (x - K['x0']) + K['gy'] * (y - K['y0']) + 30 * np.sin(x / 1100.0 + 0.5) * np.sin(y / 1300.0)
            + K['paleo'] * (1 - kev_region(x, y)))


# ------------------------------------------------------------------ tear faults
def tear_restore(x, y, w):
    """Undo the strike-slip offsets of the tear faults: the block to the south-east of each fault moved by `offset`
    along the strike direction.  Offsets taper to zero at the fault tips."""
    for name, fx, fy, strike, off, L in w['tears']:
        s, c = az_vec(strike)
        dx, dy = x - fx, y - fy
        along = dx * s + dy * c
        across = dx * c - dy * s + 60 * np.sin(along / 900.0)
        taper = np.clip(1 - (np.abs(along) / (L / 2)) ** 2, 0, 1)
        shift = np.where(across > 0, off * taper, 0.0)
        x, y = x + shift * s, y + shift * c
    return x, y


# ------------------------------------------------------------------ plutons and dikes
def pluton_rho(key, x, y, z, w):
    """Normalised radius: < 1 inside the pluton.  Margins wander with azimuth and depth."""
    P = w['plutons'][key]
    s, c = az_vec(P['az'])
    dx, dy = x - P['cx'], y - P['cy']
    u = dx * s + dy * c                      # along the long axis
    v = dx * c - dy * s
    th = np.arctan2(v, u)
    r = 1 + P['flare'] * (P['zref'] - z) / 1000.0
    rough = P['rough'] / P['a'] * (0.55 * np.sin(3 * th + 0.8) + 0.35 * np.sin(5 * th - 1.1 + z / 700.0) + 0.25 * np.sin(9 * th + 2.0))
    rho = np.sqrt((u / P['a']) ** 2 + (v / P['b']) ** 2) / np.maximum(r, 0.05) - rough
    return np.where(z < P['roof'], rho, 9.0), th


def in_dike(x, y, w):
    s, c = az_vec(W.DIKE_TREND)
    hit = np.zeros(np.shape(x), bool)
    for cx, cy, L, th in w['dikes']:
        dx, dy = x - cx, y - cy
        along = dx * s + dy * c
        across = dx * c - dy * s + 25 * np.sin(along / 300.0)
        hit |= (np.abs(across) < th / 2) & (np.abs(along) < L)
    return hit


# ------------------------------------------------------------------ the model
def unit_at(x, y, z, w, layers=False):
    """Map unit index at points (x, y, z).  With layers=True also return a dict of masks used for drawing."""
    x, y, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(z, float))
    out = np.full(x.shape, -1, np.int16)
    # 6. the Tamsin Creek fault and the basin fill
    hw = normal_hw(x, y, z, w)
    xr, yr, zr = normal_restore(x, y, z, w)
    X0, Y0, Z0 = np.where(hw, xr, x), np.where(hw, yr, y), np.where(hw, zr, z)
    reg = tv_region(X0, Y0, w)
    top = tv_top(X0, Y0, w)
    basin = hw & (Z0 >= top)
    tb_base = top - normal_throw(x, y, z, w)               # base of the basin fill at the present position
    tb = np.where(z < tb_base + W.TB['lower'], IDX['Tbl'], IDX['Tbu'])
    N = w['normal']
    far = (normal_plane_n(x, y, z, w) - coord(x, y, N['dip_az'] - 180.0)) > W.TB['gravel_min_dist']
    tb = np.where((z >= W.TB['gravel_base']) & far, IDX['Tg'], tb)
    out = np.where(basin, tb, out)
    # 5. Ember Mesa volcanics (lapping onto the old highland)
    eb = tv_base(X0, Y0, w)
    tv = (Z0 >= eb) & (out < 0) & ((Z0 < eb + W.TV['tuff'] + W.TV['basalt']) | (reg > 0.5))
    out = np.where(tv, np.where(Z0 < eb + W.TV['tuff'], IDX['Tvt'], IDX['Tvb']), out)
    # 4. dikes, Cairn Peak pluton, Tamsin Creek pluton
    free = out < 0
    out = np.where(free & in_dike(X0, Y0, w), IDX['TKa'], out)
    rq, _ = pluton_rho('Kqm', X0, Y0, Z0, w)
    out = np.where((out < 0) & (rq < 1), IDX['Kqm'], out)
    rg, thg = pluton_rho('Kgd', X0, Y0, Z0, w)
    P = w['plutons']['Kgd']
    border = (rg > 1 - P['border_w'] / P['a']) & (np.sin(thg + 2.2) > -0.15)
    out = np.where((out < 0) & (rg < 1), np.where(border, IDX['Kgdb'], IDX['Kgd']), out)
    # 3. Ember Hills Volcanics (lapping onto the old highland)
    kb = kev_base(X0, Y0)
    out = np.where((out < 0) & (Z0 >= kb) & ((Z0 < kb + W.KEV['thick']) | (kev_region(X0, Y0) > 0.5)), IDX['Kev'], out)
    # tear faults: younger than the thrust, older than Kev and the plutons
    Xt, Yt = tear_restore(X0, Y0, w)
    # 2. Mallow thrust
    up = Z0 > thrust_z(Xt, Yt, w)
    xt, yt, zt = thrust_restore(Xt, Yt, Z0, w)
    X1, Y1, Z1 = np.where(up, xt, Xt), np.where(up, yt, Yt), np.where(up, zt, Z0)
    # 1. the folded stack
    st = stack_unit(datum(X1, Y1, w) - Z1, X1, Y1)
    out = np.where(out < 0, st, out)
    if layers:
        return out, {'hw': hw, 'upper_plate': up & ~basin, 'rho_kqm': rq, 'rho_kgd': rg, 'X1': X1, 'Y1': Y1}
    return out


def restore_to_fold_frame(x, y, z, w):
    """Where a point of the folded rocks restores to (for bedding attitudes)."""
    x, y, z = float(x), float(y), float(z)
    if bool(normal_hw(x, y, z, w)):
        x, y, z = (float(v) for v in normal_restore(x, y, z, w))
    xa, ya = tear_restore(np.array(x), np.array(y), w)
    x, y = float(xa), float(ya)
    if z > float(thrust_z(x, y, w)):
        x, y, z = thrust_restore(x, y, z, w)
    return x, y, z
