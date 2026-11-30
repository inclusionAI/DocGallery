"""DG014 terrain: a seeded height field for the 24 x 18 km map area (30 m cells).

Landforms, west to east: the Wren Basin (a north-draining valley with the Tamsin River, low hills on its western
edge); the straight range front along the Tamsin Creek fault; the Corrie Range (crest 2,800-3,100 m, Cairn Peak the
highest); Ember Mesa, a lava-capped table in the north-east; lower hills in the south-east.  Valleys are cut by a few
passes of carving in proportion to the upstream area (D8 over a depression-filled copy), so creeks leave the range
in canyons and spread fans on the basin floor.

Arrays are indexed [row, column] with row 0 at the NORTH edge: y = H - (i + 0.5) * CELL, x = (j + 0.5) * CELL.
"""
import math, heapq, hashlib
from pathlib import Path
import numpy as np
import cv2
from . import world as W

CELL = 30.0
NX, NY = int(W.W_M / CELL), int(W.H_M / CELL)        # 800 x 600
SEED = 7291
D8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]

# peaks: name, x, y, height above the general crest surface (m) - they become the summits of the field
PEAKS = [('Cairn Peak', 16250, 12750, 430), ('Tamsin Peak', 12900, 5900, 330), ('Mallow Mountain', 17500, 7700, 300),
         ('Corrie Dome', 14200, 15400, 280), ('Ladder Peak', 19500, 13900, 120), ('Brann Hill', 15100, 2600, 200),
         ('Sallow Knob', 13800, 9800, 240), ('The Anvil', 18300, 10500, 200)]


def xy():
    j = np.arange(NX); i = np.arange(NY)
    X = (j + 0.5) * CELL
    Y = W.H_M - (i + 0.5) * CELL
    return np.meshgrid(X, Y)


def value_noise(rng, X, Y, wl):
    u, v = X / wl, Y / wl
    gx, gy = int(u.max()) + 3, int(v.max()) + 3
    g = rng.random((gy, gx))
    i0, j0 = np.floor(v).astype(int), np.floor(u).astype(int)
    tv, tu = v - i0, u - j0
    tv, tu = tv * tv * (3 - 2 * tv), tu * tu * (3 - 2 * tu)
    a = g[i0, j0] * (1 - tu) + g[i0, j0 + 1] * tu
    b = g[i0 + 1, j0] * (1 - tu) + g[i0 + 1, j0 + 1] * tu
    return a * (1 - tv) + b * tv


def fbm(rng, X, Y, wl, octaves, gain=0.5, ridged=False):
    out, amp, tot = np.zeros_like(X), 1.0, 0.0
    for k in range(octaves):
        n = value_noise(rng, X, Y, wl / 2 ** k)
        if ridged:
            n = (1 - np.abs(2 * n - 1)) ** 2
        out += amp * n
        tot += amp
        amp *= gain
    return out / tot


def sig(t):
    return 1 / (1 + np.exp(-t))


def priority_flood(h, eps=1e-3):
    ny, nx = h.shape
    seen = np.zeros_like(h, bool)
    pq = []
    for i in range(ny):
        for j in (0, nx - 1):
            heapq.heappush(pq, (h[i, j], i, j)); seen[i, j] = True
    for j in range(1, nx - 1):
        for i in (0, ny - 1):
            heapq.heappush(pq, (h[i, j], i, j)); seen[i, j] = True
    fl, hl, sl = h.tolist(), h.tolist(), seen.tolist()
    while pq:
        z, i, j = heapq.heappop(pq)
        for di, dj in D8:
            a, b = i + di, j + dj
            if 0 <= a < ny and 0 <= b < nx and not sl[a][b]:
                sl[a][b] = True
                nz = hl[a][b]
                if nz <= z:
                    nz = z + eps
                fl[a][b] = nz
                heapq.heappush(pq, (nz, a, b))
    return np.array(fl)


def breach(h, eps=0.02):
    """Priority flood that carves instead of filling: when the flood front reaches a cell lower than the cell it came
    from, the path back toward the outlet is lowered so that water can leave the pit.  No flats are left."""
    ny, nx = h.shape
    hh = h.astype(np.float64).copy()
    seen = np.zeros_like(h, bool)
    parent = np.full(h.size, -1, np.int64)
    pq = []
    for i in range(ny):
        for j in (0, nx - 1):
            heapq.heappush(pq, (hh[i, j], i * nx + j)); seen[i, j] = True
    for j in range(1, nx - 1):
        for i in (0, ny - 1):
            heapq.heappush(pq, (hh[i, j], i * nx + j)); seen[i, j] = True
    hl = hh.ravel().tolist()
    sl = seen.ravel().tolist()
    pl = parent.tolist()
    while pq:
        z, c = heapq.heappop(pq)
        if z > hl[c] + 1e-9:
            continue
        i, j = divmod(c, nx)
        for di, dj in D8:
            a_, b_ = i + di, j + dj
            if 0 <= a_ < ny and 0 <= b_ < nx:
                n = a_ * nx + b_
                if sl[n]:
                    continue
                sl[n] = True
                pl[n] = c
                if hl[n] <= hl[c]:
                    zc = hl[n]
                    p = c
                    while p != -1 and hl[p] >= zc:
                        zc -= eps
                        hl[p] = zc
                        p = pl[p]
                heapq.heappush(pq, (hl[n], n))
    return np.array(hl).reshape(ny, nx)


TARNS = [('Corrie Tarn', 15650.0, 13600.0, 7.0), ('Ladder Lake', 14300.0, 16000.0, 6.0)]


def receivers(f):
    ny, nx = f.shape
    P = np.pad(f, 1, mode='edge')
    best = np.zeros_like(f)
    rec = np.full(f.shape, -1, np.int64)
    I, J = np.mgrid[0:ny, 0:nx]
    for di, dj in D8:
        nb = P[1 + di:1 + di + ny, 1 + dj:1 + dj + nx]
        drop = (f - nb) / math.hypot(di, dj)
        ok = (drop > best) & (I + di >= 0) & (I + di < ny) & (J + dj >= 0) & (J + dj < nx)
        best = np.where(ok, drop, best)
        rec = np.where(ok, (I + di) * nx + (J + dj), rec)
    return rec.ravel()


def accumulate(f, rec):
    order = np.argsort(-f.ravel(), kind='stable')
    acc = np.ones(f.size)
    recl, accl = rec.tolist(), acc.tolist()
    for c in order.tolist():
        r = recl[c]
        if r >= 0:
            accl[r] += accl[c]
    return np.array(accl).reshape(f.shape)


def front_n(X, Y):
    """n-coordinate (metres along azimuth 80) - the coordinate across the structural grain."""
    t = math.radians(W.NORMAL['dip_az'] - 180.0)          # 80 degrees: a little north of east
    return X * math.sin(t) + Y * math.cos(t)


def river_x(Y):
    return 3900 + 650 * np.sin(Y / 2600.0) + 0.05 * (Y - 9000)


def height_field():
    rng = np.random.default_rng(SEED)
    X, Y = xy()
    wx = (fbm(rng, X, Y, 7000, 4) - 0.5) * 1400
    wy = (fbm(rng, X, Y, 7000, 4) - 0.5) * 1400
    Xw, Yw = X + wx, Y + wy
    n = front_n(X, Y)
    nf = W.NORMAL['f0'] + 60.0                       # range front a little in front of the fault at the surface
    # basin: river floor descending north, gentle slopes toward the river, low western hills
    zr = 1520 - 0.006 * Y
    dx = np.minimum(np.abs(X - river_x(Y)), 9000.0)
    undul = 50 * (fbm(rng, Xw, Yw, 3200, 5, 0.55) - 0.5) + 14 * (fbm(rng, Xw, Yw, 900, 3) - 0.5)
    basin = zr + 0.011 * dx + 0.0000035 * dx ** 2 + 240 * sig((1300 - Xw) / 500) + undul * np.clip(dx / 700, 0.2, 1)
    # range: a steep fault scarp in the first 1.1 km, then a slower rise to the crest zone
    n0 = n - nf + 0.25 * wx
    s1 = np.clip(n0 / 1100.0, 0, 1); s1 = s1 * s1 * (3 - 2 * s1)
    s2 = np.clip((n0 - 700) / 3600.0, 0, 1); s2 = s2 * s2 * (3 - 2 * s2)
    up = 0.5 * s1 + 0.5 * s2
    crest = 2790 + 170 * np.sin(Yw / 2900.0 + 1.0) - 280 * sig((2400 - Y) / 1400)
    east_fall = np.clip((n0 - 7600 - 500 * np.sin(Yw / 3700.0)) / 4200.0, 0, 1)
    ex = 3800 * (fbm(rng, X, Y, 1700, 4, 0.6) - 0.5)
    ey = 3800 * (fbm(rng, X, Y, 1700, 4, 0.6) - 0.5)
    mesa_mask = sig((X + ex - W.TV['region'][0] - 300) / 300) * sig((Y + ey - W.TV['region'][1] - 300) / 300)
    se_mask = sig((Xw - 17400) / 700) * sig((7600 - Yw) / 800)
    rng_surf = crest - 330 * east_fall - 0.02 * np.clip(X - 19000, 0, None)
    rng_surf = rng_surf * (1 - mesa_mask) + (2668 + 0.010 * (X - 18000) + 0.008 * (Y - 12000) + 34 * (fbm(rng, X, Y, 900, 4) - 0.5)) * mesa_mask
    rng_surf = rng_surf * (1 - se_mask) + (2480 + 120 * fbm(rng, Xw, Yw, 2000, 3) - 0.075 * np.clip(X - 17400, 0, None)) * se_mask
    ridges = fbm(rng, Xw, Yw, 6500, 6, 0.55, ridged=True)
    detail = fbm(rng, Xw, Yw, 3000, 5, 0.55) - 0.5
    spurs = fbm(rng, Xw * 0.8 + 0.6 * Yw, Yw * 1.1 - 0.3 * Xw, 1400, 4, 0.5, ridged=True)
    rough = (1 - 0.85 * mesa_mask) * (300 * (ridges - 0.42) + 150 * detail + 280 * (spurs - 0.40))
    for name, px, py, hgt in PEAKS:
        rng_surf = rng_surf + 0.55 * hgt * np.exp(-(((Xw - px) ** 2 + (Yw - py) ** 2) / (2 * 1700.0 ** 2)))
    wr = np.clip(n0 / 700.0, 0, 1)                    # full mountain texture 700 m inside the range front
    h = basin * (1 - up) + rng_surf * up + wr * (0.55 + 0.45 * up) * rough
    h = np.where(n0 < 2500, np.maximum(h, basin + 25 * wr), h)
    mtn = np.clip(up * (1 - 0.6 * mesa_mask), 0, 1)
    h = h + (22 + 110 * up * (1 - 0.6 * mesa_mask)) * (fbm(rng, Xw, Yw, 1100, 4, 0.55) - 0.5)
    for k in range(3):
        f = priority_flood(h, 0.01)
        acc = accumulate(f, receivers(f))
        carve = cv2.GaussianBlur(np.log1p(acc) / np.log1p(acc.max()), (0, 0), 1.2)
        h = h - (30 + 360 * mtn) * carve ** 1.7
        h = 0.72 * h + 0.28 * cv2.GaussianBlur(h, (0, 0), 1.0)
    # alluvial fans: where a large creek leaves the range, a cone spreads on the basin floor
    f = priority_flood(h, 0.01)
    rec = receivers(f)
    acc = accumulate(f, rec)
    nn = front_n(X, Y) - nf
    mouth = (acc > 900) & (np.abs(nn) < 45)
    num, lab, st, cen = cv2.connectedComponentsWithStats(mouth.astype(np.uint8), connectivity=8)
    fans = []
    for k in range(1, num):
        ii, jj = np.nonzero(lab == k)
        a = acc[ii, jj].max()
        cx, cy = X[ii, jj].mean(), Y[ii, jj].mean()
        fans.append((cx, cy, a))
    cone = np.zeros_like(h)
    for cx, cy, a in fans:
        R = 700 + 260 * math.log10(a / 900 + 1) * 3
        hgt = 28 + 18 * math.log10(a / 900 + 1) * 3
        d = np.hypot(X - cx, Y - cy)
        west = sig(-(front_n(X, Y) - nf) / 120.0)
        cone = np.maximum(cone, hgt * np.clip(1 - d / R, 0, 1) ** 1.6 * west)
    h = h + cone
    h = breach(h, 0.02)
    # cirque tarns: the lowest ground near each named point is dammed to a flat water surface
    lakes = np.zeros_like(h, bool)
    for name, tx, ty, depth in TARNS:
        near = np.hypot(X - tx, Y - ty) < 700
        i, j = np.unravel_index(np.argmin(np.where(near, h, 1e9)), h.shape)
        bowl = np.hypot(X - X[i, j], Y - Y[i, j])
        dig = depth * 1.6 * np.clip(1 - (bowl / 330.0) ** 2, 0, 1)
        h = h - dig
        level = h[i, j] + depth
        m = (h < level) & (bowl < 360)
        num, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
        lk = lab == lab[i, j]
        h = np.where(lk, level, h)
        lakes |= lk
    return h, cone, fans, mesa_mask, lakes


from functools import lru_cache

@lru_cache(maxsize=1)
def load_all():
    h, cone, fans, mesa_mask, lakes = height_field()
    flooded = priority_flood(h, 0.001)
    rec = receivers(flooded)
    acc = accumulate(flooded, rec)
    return {'h': h, 'acc': acc, 'rec': rec, 'cone': cone, 'fans': np.array(fans),
            'mesa': mesa_mask, 'lakes': lakes}

def load():
    arrays = load_all()
    return arrays['h'], arrays['acc']


_MESA = None


def mesa(x, y):
    """The Ember Mesa mask (0..1) of the height field, sampled at map coordinates."""
    global _MESA
    if _MESA is None:
        _MESA = load_all()['mesa']
    return sample(_MESA, x, y)


def sample(h, x, y):
    """Bilinear elevation at map coordinates (arrays allowed)."""
    j = np.clip(np.asarray(x) / CELL - 0.5, 0, NX - 1.001)
    i = np.clip((W.H_M - np.asarray(y)) / CELL - 0.5, 0, NY - 1.001)
    j0, i0 = np.floor(j).astype(int), np.floor(i).astype(int)
    tj, ti = j - j0, i - i0
    a = h[i0, j0] * (1 - tj) + h[i0, j0 + 1] * tj
    b = h[i0 + 1, j0] * (1 - tj) + h[i0 + 1, j0 + 1] * tj
    return a * (1 - ti) + b * ti
