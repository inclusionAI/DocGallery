"""A SketchUp-like software renderer for DG012 (numpy + OpenCV + shapely): flat-coloured faces lit by one light, true
transparency for glass and translucent floors (blended back to front over the opaque z-buffer), and crisp outline
edges (creases, boundaries and silhouettes) drawn as depth-tested lines - lighter where they are seen through glass.

Geometry helpers build boxes, oriented boxes, cylinders and extruded shapely polygons (with holes).  Everything is
deterministic, so a render is reproducible to the bit.
"""
import math
import numpy as np
import cv2
import shapely
from shapely.geometry import Polygon, MultiPolygon
from . import r3d as R


class Solid:
    """Triangle mesh with one colour (linear 0..1) and opacity; edges are found once from the geometry."""
    __slots__ = ('V', 'F', 'N', 'color', 'alpha', 'part', 'level', 'smooth', 'key')

    def __init__(self, V, F, N, color, alpha=1.0, part=0, level=None, smooth=False, key=None):
        self.V, self.F, self.N = np.asarray(V, float), np.asarray(F, int), np.asarray(N, float)
        self.color, self.alpha, self.part, self.level, self.smooth, self.key = np.asarray(color, float), alpha, part, level, smooth, key


def _from_mesh(m, color, alpha, part, level, smooth=False, key=None):
    return Solid(m.V, m.F, m.N, color, alpha, part, level, smooth, key)


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


_pid = [1000]


def pid():
    _pid[0] += 1
    return _pid[0]


def box(x0, x1, y0, y1, z0, z1, color, alpha=1.0, level=None, part=None, key=None):
    m = R.box(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), center=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return _from_mesh(m, color, alpha, part or pid(), level, key=key)


def obox(center, length, width, height, heading, pitch, color, alpha=1.0, level=None, part=None):
    """Box with its length along `heading` (deg from +x towards +z), its forward end lowered by `pitch` degrees."""
    m = R.box(length, height, width, center=(0, 0, 0)).transformed(R.T(*center) @ R.Ry(-heading) @ R.Rz(-pitch))
    return _from_mesh(m, color, alpha, part or pid(), level)


def cyl(x, z, r, y0, y1, color, alpha=1.0, n=24, level=None, part=None):
    m = R.cylinder(r, 0, y1 - y0, n=n).transformed(R.T(x, y0, z) @ R.Rx(-90))
    return _from_mesh(m, color, alpha, part or pid(), level, smooth=True)


def sphere(x, y, z, r, color, alpha=1.0, level=None):
    m = R.sphere(r, (x, y, z), n=14, m=9)
    return _from_mesh(m, color, alpha, pid(), level, smooth=True)


def extrude(poly, y0, y1, color, alpha=1.0, level=None, part=None, key=None):
    """Extrude a shapely (Multi)Polygon (in x, z) from y0 to y1: CDT caps and side walls on every ring."""
    polys = list(poly.geoms) if isinstance(poly, MultiPolygon) else [poly]
    V, F, N = [], [], []

    def tri(a, b, c, n):
        k = len(V)
        V.extend([a, b, c])
        F.append((k, k + 1, k + 2))
        N.append([n, n, n])
    up, dn = np.array([0, 1.0, 0]), np.array([0, -1.0, 0])
    for p in polys:
        if p.is_empty or p.area < 1e-6:
            continue
        tris = shapely.constrained_delaunay_triangles(p)
        for t in tris.geoms:
            c = np.array(t.exterior.coords)[:3]
            (ax, az), (bx, bz), (cx, cz) = c
            # screen-independent winding: top face normal +y needs (b-a) x (c-a) pointing up, i.e. clockwise in (x, z)
            cr = (bx - ax) * (cz - az) - (bz - az) * (cx - ax)
            if cr > 0:
                (bx, bz), (cx, cz) = (cx, cz), (bx, bz)
            tri((ax, y1, az), (bx, y1, bz), (cx, y1, cz), up)
            tri((ax, y0, az), (cx, y0, cz), (bx, y0, bz), dn)
        for ring in [p.exterior] + list(p.interiors):
            pts = np.array(ring.coords)[:-1]
            ccw = ring.is_ccw
            outer = ring is p.exterior
            k = len(pts)
            for i in range(k):
                a, b = pts[i], pts[(i + 1) % k]
                ex, ez = b[0] - a[0], b[1] - a[1]
                L = math.hypot(ex, ez)
                if L < 1e-9:
                    continue
                # outward normal of the solid: for a ccw (x, z) ring the outside is on the right in (x, z) ... decide by ring role
                nx, nz = ez / L, -ex / L
                if (ccw and outer) or ((not ccw) and (not outer)):
                    nx, nz = -nx, -nz
                n = np.array([nx, 0.0, nz])
                A0, B0, A1, B1 = (a[0], y0, a[1]), (b[0], y0, b[1]), (a[0], y1, a[1]), (b[0], y1, b[1])
                # winding so that the geometric normal matches n
                g = np.cross(np.subtract(B0, A0), np.subtract(B1, A0))
                if np.dot(g, n) >= 0:
                    tri(A0, B0, B1, n)
                    tri(A0, B1, A1, n)
                else:
                    tri(A0, B1, B0, n)
                    tri(A0, A1, B1, n)
    if not V:
        return None
    return Solid(np.array(V), np.array(F), np.array(N), color, alpha, part or pid(), level, key=key)


# ============================================================================ edges
def edges_of(s, crease_deg=28.0):
    """Feature edges of a solid: boundaries and creases (always drawn) and smooth edges with both face normals
    (drawn when they are silhouettes)."""
    V, F = s.V, s.F
    P0, P1, P2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    fn = np.cross(P1 - P0, P2 - P0)
    nl = np.linalg.norm(fn, axis=1, keepdims=True)
    ok = nl[:, 0] > 1e-12
    fn = fn / np.maximum(nl, 1e-12)
    q = np.round(V / 1e-4).astype(np.int64)
    d = {}
    for t in np.nonzero(ok)[0]:
        f = F[t]
        for i, j in ((0, 1), (1, 2), (2, 0)):
            a, b = tuple(q[f[i]]), tuple(q[f[j]])
            k = (a, b) if a < b else (b, a)
            e = d.get(k)
            if e is None:
                d[k] = [V[f[i]], V[f[j]], [fn[t]]]
            else:
                e[2].append(fn[t])
    hard, soft = [], []
    cosc = math.cos(math.radians(crease_deg))
    for a, b, ns in d.values():
        if len(ns) == 1:
            hard.append((a, b))
        elif len(ns) == 2:
            c = float(np.dot(ns[0], ns[1]))
            if c < cosc:
                hard.append((a, b))
            elif c < 0.9999:
                soft.append((a, b, ns[0], ns[1]))
        else:
            hard.append((a, b))
    return hard, soft


# ============================================================================ rasterising
def _tri_cover(x0, y0, x1, y1, x2, y2, z0, z1, z2, W, H, ortho):
    area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(area) < 1e-9:
        return None
    xmin, xmax = max(int(math.floor(min(x0, x1, x2))), 0), min(int(math.ceil(max(x0, x1, x2))), W - 1)
    ymin, ymax = max(int(math.floor(min(y0, y1, y2))), 0), min(int(math.ceil(max(y0, y1, y2))), H - 1)
    if xmin > xmax or ymin > ymax:
        return None
    X, Y = np.meshgrid(np.arange(xmin, xmax + 1) + 0.5, np.arange(ymin, ymax + 1) + 0.5)
    w0 = ((x1 - X) * (y2 - Y) - (x2 - X) * (y1 - Y)) / area
    w1 = ((x2 - X) * (y0 - Y) - (x0 - X) * (y2 - Y)) / area
    w2 = 1 - w0 - w1
    inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
    if not inside.any():
        return None
    if ortho:
        z = w0 * z0 + w1 * z1 + w2 * z2
    else:
        z = 1 / (w0 / z0 + w1 / z1 + w2 / z2)
    return xmin, ymin, xmax, ymax, inside, z, area


def shade_color(col, n, L, amb=0.58):
    d = max(0.0, float(np.dot(n, L)))
    sky = 0.06 * max(0.0, n[1])
    return np.clip(col * (amb + (1 - amb) * d) + sky, 0, 1)


def render(solids, cam, light=(-0.45, 0.8, 0.4), bg_top=(1.0, 1.0, 1.0), bg_bottom=(0.93, 0.94, 0.95), line_rgb=(0.09, 0.10, 0.12),
           line_px=1.6, line_alpha=0.85, glass_line_alpha=0.38, ssaa=1.0):
    W, H = int(round(cam.W * ssaa)), int(round(cam.H * ssaa))
    big = R.Camera.__new__(R.Camera)
    big.__dict__.update(cam.__dict__)
    big.W, big.H, big.fpx = W, H, cam.fpx * ssaa
    ortho = bool(big.ortho_h)
    L = np.asarray(light, float)
    L /= np.linalg.norm(L)
    yy = np.linspace(0, 1, H)[:, None, None]
    img = (np.asarray(bg_top) * (1 - yy) + np.asarray(bg_bottom) * yy) * np.ones((1, W, 1))
    zb = np.full((H, W), np.inf)
    # ---------------------------------------------------------------- opaque pass (flat shading per triangle)
    opaque = [s for s in solids if s.alpha >= 0.999]
    trans = [s for s in solids if s.alpha < 0.999]
    for s in opaque:
        XY, Z = big.project(s.V)
        fn = np.cross(s.V[s.F[:, 1]] - s.V[s.F[:, 0]], s.V[s.F[:, 2]] - s.V[s.F[:, 0]])
        fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
        if s.smooth:
            fn = s.N.mean(1)
            fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
        for t in range(len(s.F)):
            i0, i1, i2 = s.F[t]
            if min(Z[i0], Z[i1], Z[i2]) <= 1e-3:
                continue
            c = _tri_cover(XY[i0, 0], XY[i0, 1], XY[i1, 0], XY[i1, 1], XY[i2, 0], XY[i2, 1], Z[i0], Z[i1], Z[i2], W, H, ortho)
            if c is None:
                continue
            xmin, ymin, xmax, ymax, inside, z, area = c
            if area > 0:            # back face (screen y down)
                continue
            sub = zb[ymin:ymax + 1, xmin:xmax + 1]
            upd = inside & (z < sub)
            if not upd.any():
                continue
            sub[upd] = z[upd]
            img[ymin:ymax + 1, xmin:xmax + 1][upd] = shade_color(s.color, fn[t], L)
    # ---------------------------------------------------------------- transparent pass, back to front
    zt = np.full((H, W), np.inf)
    items = []
    for si, s in enumerate(trans):
        XY, Z = big.project(s.V)
        fn = np.cross(s.V[s.F[:, 1]] - s.V[s.F[:, 0]], s.V[s.F[:, 2]] - s.V[s.F[:, 0]])
        fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
        for t in range(len(s.F)):
            i0, i1, i2 = s.F[t]
            items.append((-(Z[i0] + Z[i1] + Z[i2]) / 3, si, t, XY[[i0, i1, i2]], Z[[i0, i1, i2]], fn[t]))
    items.sort(key=lambda it: it[0])
    for _, si, t, xy, z3, n in items:
        s = trans[si]
        if z3.min() <= 1e-3:
            continue
        c = _tri_cover(xy[0, 0], xy[0, 1], xy[1, 0], xy[1, 1], xy[2, 0], xy[2, 1], z3[0], z3[1], z3[2], W, H, ortho)
        if c is None:
            continue
        xmin, ymin, xmax, ymax, inside, z, area = c
        if area > 0:
            continue
        m = inside & (z < zb[ymin:ymax + 1, xmin:xmax + 1])
        if not m.any():
            continue
        col = shade_color(s.color, n, L, amb=0.75)
        sub = img[ymin:ymax + 1, xmin:xmax + 1]
        sub[m] = sub[m] * (1 - s.alpha) + col * s.alpha
        tsub = zt[ymin:ymax + 1, xmin:xmax + 1]
        tsub[m] = np.minimum(tsub[m], z[m])
    # ---------------------------------------------------------------- edges
    A, B, glass = [], [], []
    SA, SB, N1, N2, SG = [], [], [], [], []
    for s in solids:
        hard, soft = edges_of(s)
        g = s.alpha < 0.999
        for a, b in hard:
            A.append(a); B.append(b); glass.append(g)
        for a, b, n1, n2 in soft:
            SA.append(a); SB.append(b); N1.append(n1); N2.append(n2); SG.append(g)
    if SA:
        SA, SB, N1, N2 = map(np.array, (SA, SB, N1, N2))
        mid = (SA + SB) / 2
        vdir = big.eye[None, :] - mid
        f1 = (N1 * vdir).sum(1) > 0
        f2 = (N2 * vdir).sum(1) > 0
        sil = f1 != f2
        A += list(SA[sil]); B += list(SB[sil]); glass += list(np.array(SG)[sil])
    A, B, glass = np.array(A), np.array(B), np.array(glass, bool)
    lay_front = np.zeros((H, W), np.float32)
    lay_back = np.zeros((H, W), np.float32)
    if len(A):
        xa, za = big.project(A)
        xb, zbb = big.project(B)
        ln = np.hypot(*(xb - xa).T)
        ns = np.clip(np.ceil(ln / 0.5).astype(int) + 1, 2, 20000)
        good = (za > 1e-3) & (zbb > 1e-3)
        ns[~good] = 0
        off = np.concatenate([[0], np.cumsum(ns)[:-1]])
        idx = np.repeat(np.arange(len(A)), ns)
        tt = (np.arange(ns.sum()) - off[idx]) / np.maximum(ns[idx] - 1, 1)
        P = A[idx] + (B - A)[idx] * tt[:, None]
        xy, zz = big.project(P)
        xi, yi = np.floor(xy[:, 0]).astype(int), np.floor(xy[:, 1]).astype(int)
        inb = (xi >= 0) & (xi < W - 1) & (yi >= 0) & (yi < H - 1)
        xy, zz, idx, xi, yi = xy[inb], zz[inb], idx[inb], xi[inb], yi[inb]
        eps = 0.0016 * zz + 0.12
        zo = np.maximum(np.maximum(zb[yi, xi], zb[yi + 1, xi]), np.maximum(zb[yi, xi + 1], zb[yi + 1, xi + 1]))
        vis = zz <= zo + eps
        behind = zz > zt[yi, xi] + eps
        for layer, sel in ((lay_front, vis & ~behind), (lay_back, vis & behind)):
            fx, fy = xy[sel, 0] - 0.5, xy[sel, 1] - 0.5
            x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
            ax, ay = fx - x0, fy - y0
            wts = 0.5
            for dx, dy, w in ((0, 0, (1 - ax) * (1 - ay)), (1, 0, ax * (1 - ay)), (0, 1, (1 - ax) * ay), (1, 1, ax * ay)):
                X, Y = np.clip(x0 + dx, 0, W - 1), np.clip(y0 + dy, 0, H - 1)
                np.add.at(layer, (Y, X), (w * wts).astype(np.float32))
    k = max(1, int(round(line_px * ssaa)))
    for layer, a in ((lay_back, glass_line_alpha), (lay_front, line_alpha)):
        if k > 1:
            layer = cv2.dilate(layer, np.ones((k - 1, k - 1), np.uint8))
        cov = np.clip(layer * 1.25, 0, 1)[..., None] * a
        img = img * (1 - cov) + np.asarray(line_rgb) * cov
    img = np.clip(img, 0, 1)
    out = cv2.resize((img * 255).astype(np.float32), (cam.W, cam.H), interpolation=cv2.INTER_AREA) if ssaa != 1 else img * 255
    G = {'z': zb, 'zt': zt}
    return np.clip(out, 0, 255).astype(np.uint8), G, big
