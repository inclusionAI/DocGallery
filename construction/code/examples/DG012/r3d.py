"""A small deterministic software renderer for DG012 (numpy + OpenCV only): triangle meshes, a perspective camera,
z-buffer rasterisation into a G-buffer, a shadow map from the key light, depth-based ambient occlusion, studio
lighting with metal reflections of soft boxes, and CAD-style feature lines (silhouettes, part boundaries, creases).

Everything is computed on the CPU from the geometry, so a render is reproducible to the bit.
"""
import math
import numpy as np
import cv2


# ============================================================================ meshes
class Mesh:
    """Triangles with per-corner normals.  V: (n,3) positions; F: (m,3) indices; N: (m,3,3) corner normals."""

    def __init__(self, V, F, N, mat='steel', part=0):
        self.V, self.F, self.N, self.mat, self.part = np.asarray(V, float), np.asarray(F, int), np.asarray(N, float), mat, part

    def transformed(self, M):
        R = M[:3, :3]
        V = self.V @ R.T + M[:3, 3]
        Rn = np.linalg.inv(R).T
        N = self.N @ Rn.T
        N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-12
        return Mesh(V, self.F, N, self.mat, self.part)


def merge(meshes, mat=None, part=None):
    V, F, N, off = [], [], [], 0
    for m in meshes:
        V.append(m.V)
        F.append(m.F + off)
        N.append(m.N)
        off += len(m.V)
    return Mesh(np.vstack(V), np.vstack(F), np.vstack(N), mat or meshes[0].mat, meshes[0].part if part is None else part)


def _flat(V, F):
    V = np.asarray(V, float)
    F = np.asarray(F, int)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    return np.repeat(n[:, None, :], 3, axis=1)


def from_quads(V, quads, normals=None):
    """Quads (a, b, c, d) counter-clockwise seen from outside -> two triangles each."""
    F = []
    for a, b, c, d in quads:
        F += [(a, b, c), (a, c, d)]
    F = np.array(F, int)
    if normals is None:
        return np.asarray(V, float), F, _flat(V, F)
    Nv = np.asarray(normals, float)
    return np.asarray(V, float), F, Nv[F]


# profiles are radius functions sampled at angles; solids are made by sweeping them along the local z axis
def prism(profile_xy, z0, z1, hole_xy=None, smooth_side=False, mat='steel', part=0):
    """Extrude a closed outline (k,2), counter-clockwise, from z0 to z1.  With hole_xy (same k, same angles) the
    caps are strips between outline and hole (outline star-shaped about the origin)."""
    P = np.asarray(profile_xy, float)
    k = len(P)
    V, F, N = [], [], []

    def add(tris_v, tris_n):
        base = len(V)
        for t in tris_v:
            V.extend(t)
        for i in range(len(tris_v)):
            F.append((base + 3 * i, base + 3 * i + 1, base + 3 * i + 2))
        N.extend(tris_n)
    # side of the outline
    tv, tn = [], []
    for i in range(k):
        a, b = P[i], P[(i + 1) % k]
        A0, B0, A1, B1 = [a[0], a[1], z0], [b[0], b[1], z0], [a[0], a[1], z1], [b[0], b[1], z1]
        e = b - a
        nf = np.array([e[1], -e[0], 0.0])
        nf /= np.linalg.norm(nf) + 1e-12
        if smooth_side:
            na = np.array([a[0], a[1], 0.0]) / (np.hypot(*a) + 1e-12)
            nb = np.array([b[0], b[1], 0.0]) / (np.hypot(*b) + 1e-12)
        else:
            na = nb = nf
        tv += [[A0, B0, B1], [A0, B1, A1]]
        tn += [[na, nb, nb], [na, nb, na]]
    add(tv, tn)
    up, dn = np.array([0, 0, 1.0]), np.array([0, 0, -1.0])
    if hole_xy is None:
        c = P.mean(axis=0)
        tv, tn = [], []
        for i in range(k):
            a, b = P[i], P[(i + 1) % k]
            tv += [[[c[0], c[1], z1], [a[0], a[1], z1], [b[0], b[1], z1]], [[c[0], c[1], z0], [b[0], b[1], z0], [a[0], a[1], z0]]]
            tn += [[up] * 3, [dn] * 3]
        add(tv, tn)
    else:
        Hh = np.asarray(hole_xy, float)
        tv, tn = [], []
        for i in range(k):
            a, b, ha, hb = P[i], P[(i + 1) % k], Hh[i], Hh[(i + 1) % k]
            tv += [[[ha[0], ha[1], z1], [a[0], a[1], z1], [b[0], b[1], z1]], [[ha[0], ha[1], z1], [b[0], b[1], z1], [hb[0], hb[1], z1]]]
            tv += [[[ha[0], ha[1], z0], [b[0], b[1], z0], [a[0], a[1], z0]], [[ha[0], ha[1], z0], [hb[0], hb[1], z0], [b[0], b[1], z0]]]
            tn += [[up] * 3, [up] * 3, [dn] * 3, [dn] * 3]
        add(tv, tn)
        # hole wall (normals point inwards, to the axis)
        tv, tn = [], []
        for i in range(k):
            a, b = Hh[i], Hh[(i + 1) % k]
            na = -np.array([a[0], a[1], 0.0]) / (np.hypot(*a) + 1e-12)
            nb = -np.array([b[0], b[1], 0.0]) / (np.hypot(*b) + 1e-12)
            tv += [[[a[0], a[1], z0], [a[0], a[1], z1], [b[0], b[1], z1]], [[a[0], a[1], z0], [b[0], b[1], z1], [b[0], b[1], z0]]]
            tn += [[na, na, nb], [na, nb, nb]]
        add(tv, tn)
    return Mesh(np.array(V), np.array(F), np.array(N), mat, part)


def circle(r, n=64, phase=0.0):
    a = phase + np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([r * np.cos(a), r * np.sin(a)], 1)


def cylinder(r, z0, z1, n=64, mat='steel', part=0, hole=None):
    return prism(circle(r, n), z0, z1, hole_xy=None if hole is None else circle(hole, n), smooth_side=True, mat=mat, part=part)


def gear_profile(z, m, n_per_tooth=14, internal=False, addendum=1.0, dedendum=1.25):
    """Outline of a spur gear with z teeth of module m (straight-flank approximation of the involute, rounded tip),
    sampled at n_per_tooth points per tooth; external teeth point outwards, internal ones inwards."""
    rp = z * m / 2
    ra, rf = (rp - addendum * m, rp + dedendum * m) if internal else (rp + addendum * m, rp - dedendum * m)
    pts = []
    for t in range(z):
        base = 2 * math.pi * t / z
        for j in range(n_per_tooth):
            u = j / n_per_tooth                       # 0..1 across one pitch
            # tooth occupies u in [0.1, 0.5]: flanks 0.1-0.2 and 0.4-0.5, tip 0.2-0.4; space elsewhere
            if u < 0.05 or u >= 0.55:
                r = rf
            elif u < 0.19:
                r = rf + (ra - rf) * math.sin((u - 0.05) / 0.14 * math.pi / 2) ** 0.8
            elif u < 0.41:
                r = ra
            else:
                r = ra + (rf - ra) * (1 - math.cos((u - 0.41) / 0.14 * math.pi / 2)) ** 0.8
            a = base + u * 2 * math.pi / z
            pts.append((r * math.cos(a), r * math.sin(a)))
    return np.array(pts)


def gear(z, m, width, bore, mat='steel', part=0, n_per_tooth=14, z0=None):
    P = gear_profile(z, m, n_per_tooth)
    ang = np.arctan2(P[:, 1], P[:, 0])
    H = np.stack([bore * np.cos(ang), bore * np.sin(ang)], 1)
    a = -width / 2 if z0 is None else z0
    return prism(P, a, a + width, hole_xy=H, mat=mat, part=part)


def ring_gear(z, m, width, r_out, mat='steel', part=0, n_per_tooth=8, z0=0.0):
    """Annulus whose inner edge carries internal teeth: built as a prism of the outer circle with the toothed
    outline as its hole."""
    Hp = gear_profile(z, m, n_per_tooth, internal=True)
    ang = np.arctan2(Hp[:, 1], Hp[:, 0])
    P = np.stack([r_out * np.cos(ang), r_out * np.sin(ang)], 1)
    msh = prism(P, z0, z0 + width, hole_xy=Hp, smooth_side=True, mat=mat, part=part)
    # the toothed hole wall: flat normals (prism gave radial ones); recompute per face
    return msh


def box(sx, sy, sz, center=(0, 0, 0), mat='steel', part=0):
    cx, cy, cz = center
    x0, x1, y0, y1, z0, z1 = cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz - sz / 2, cz + sz / 2
    V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    Q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 4, 7, 3)]
    V2, F, N = [], [], []
    for q in Q:
        b = len(V2)
        V2 += [V[i] for i in q]
        F += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    V2 = np.array(V2, float)
    F = np.array(F)
    return Mesh(V2, F, _flat(V2, F), mat, part)


def ground_plane(y, half=3000.0, part=0):
    V = np.array([(-half, y, -half), (half, y, -half), (half, y, half), (-half, y, half)], float)
    F = np.array([(0, 2, 1), (0, 3, 2), (0, 1, 2), (0, 2, 3)])
    N = np.tile(np.array([0, 1.0, 0]), (4, 3, 1))
    m = Mesh(V, F, N, 'ground', part)
    m.two_sided = True
    return m


def rounded_rect_polar(w, h, r, n=120):
    """Points of a rounded rectangle on n rays at uniform angles from its centre."""
    def sd(x, y):
        qx, qy = abs(x) - (w / 2 - r), abs(y) - (h / 2 - r)
        return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        lo, hi = 0.0, math.hypot(w, h)
        for _ in range(40):
            mid = (lo + hi) / 2
            if sd(mid * math.cos(a), mid * math.sin(a)) < 0:
                lo = mid
            else:
                hi = mid
        pts.append((lo * math.cos(a), lo * math.sin(a)))
    return np.array(pts)


def rounded_rect(w, h, r, n=8):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return np.array(pts)


def sphere(r, center, n=12, m=8, mat='steel', part=0):
    cx, cy, cz = center
    V, N = [], []
    for i in range(m + 1):
        th = math.pi * i / m
        for j in range(n):
            ph = 2 * math.pi * j / n
            d = (math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th))
            V.append((cx + r * d[0], cy + r * d[1], cz + r * d[2]))
            N.append(d)
    F = []
    for i in range(m):
        for j in range(n):
            a, b, c, d = i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j
            F += [(a, d, c), (a, c, b)]
    F = np.array(F)
    return Mesh(np.array(V), F, np.array(N)[F], mat, part)


def torus(R, r, n=48, m=12, mat='rubber', part=0, z=0.0):
    V, N = [], []
    for i in range(n):
        u = 2 * math.pi * i / n
        for j in range(m):
            v = 2 * math.pi * j / m
            nx, ny, nz = math.cos(v) * math.cos(u), math.cos(v) * math.sin(u), math.sin(v)
            V.append(((R + r * math.cos(v)) * math.cos(u), (R + r * math.cos(v)) * math.sin(u), z + r * math.sin(v)))
            N.append((nx, ny, nz))
    F = []
    for i in range(n):
        for j in range(m):
            a, b, c, d = i * m + j, ((i + 1) % n) * m + j, ((i + 1) % n) * m + (j + 1) % m, i * m + (j + 1) % m
            F += [(a, b, c), (a, c, d)]
    F = np.array(F)
    return Mesh(np.array(V), F, np.array(N)[F], mat, part)


# ============================================================================ transforms
def T(x=0, y=0, z=0):
    M = np.eye(4)
    M[:3, 3] = (x, y, z)
    return M


def Rx(deg):
    a = math.radians(deg)
    M = np.eye(4)
    M[1, 1], M[1, 2], M[2, 1], M[2, 2] = math.cos(a), -math.sin(a), math.sin(a), math.cos(a)
    return M


def Ry(deg):
    a = math.radians(deg)
    M = np.eye(4)
    M[0, 0], M[0, 2], M[2, 0], M[2, 2] = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    return M


def Rz(deg):
    a = math.radians(deg)
    M = np.eye(4)
    M[0, 0], M[0, 1], M[1, 0], M[1, 1] = math.cos(a), -math.sin(a), math.sin(a), math.cos(a)
    return M


# ============================================================================ camera and rasteriser
class Camera:
    def __init__(self, eye, target, fov_deg, W, H, up=(0, 1, 0), ortho_h=None):
        eye, target, up = np.asarray(eye, float), np.asarray(target, float), np.asarray(up, float)
        f = target - eye
        f /= np.linalg.norm(f)
        r = np.cross(f, up)
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        self.R = np.stack([r, u, -f])
        self.eye, self.W, self.H = eye, W, H
        self.fpx = (H / 2) / math.tan(math.radians(fov_deg) / 2)
        self.ortho_h = ortho_h
        self.forward = f

    def to_cam(self, P):
        return (np.asarray(P, float) - self.eye) @ self.R.T

    def project(self, P):
        """World points -> (x, y) pixels and view depth (distance along the view direction)."""
        C = self.to_cam(P)
        z = -C[..., 2]
        if self.ortho_h:
            s = self.H / self.ortho_h
            return np.stack([self.W / 2 + C[..., 0] * s, self.H / 2 - C[..., 1] * s], -1), z
        return np.stack([self.W / 2 + self.fpx * C[..., 0] / z, self.H / 2 - self.fpx * C[..., 1] / z], -1), z


def rasterize(meshes, cam, depth_only=False, cull=True, clip_plane=None):
    """Z-buffer rasterisation.  clip_plane = (normal, d): on meshes with .clip set, fragments with p . normal > d are
    discarded and those meshes are drawn two-sided; a visible back face then means the eye looks into the solid
    through the cut, and the pixel is flagged as a cut face ('back')."""
    W, H = cam.W, cam.H
    zb = np.full((H, W), np.inf, np.float32)
    if not depth_only:
        nb = np.zeros((H, W, 3), np.float32)
        pb = np.zeros((H, W, 3), np.float32)
        mb = np.full((H, W), -1, np.int32)
        idb = np.full((H, W), -1, np.int32)
        back = np.zeros((H, W), bool)
    mats = {}
    cn = None if clip_plane is None else (np.asarray(clip_plane[0], float), float(clip_plane[1]))
    for mi, m in enumerate(meshes):
        mats[mi] = m.mat
        clipped = cn is not None and getattr(m, 'clip', False)
        if clipped and np.all(m.V @ cn[0] > cn[1]):
            continue
        XY, Z = cam.project(m.V)
        for t in range(len(m.F)):
            i0, i1, i2 = m.F[t]
            z0, z1, z2 = Z[i0], Z[i1], Z[i2]
            if min(z0, z1, z2) <= 1e-3:
                continue
            if clipped:
                d0, d1, d2 = m.V[i0] @ cn[0], m.V[i1] @ cn[0], m.V[i2] @ cn[0]
                if min(d0, d1, d2) > cn[1]:
                    continue
            x0, y0 = XY[i0]
            x1, y1 = XY[i1]
            x2, y2 = XY[i2]
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-9:
                continue
            is_back = area > 0              # screen y points down: front faces (ccw in world) have negative area
            if cull and is_back and not clipped and not getattr(m, 'two_sided', False):
                continue
            xmin, xmax = max(int(math.floor(min(x0, x1, x2))), 0), min(int(math.ceil(max(x0, x1, x2))), W - 1)
            ymin, ymax = max(int(math.floor(min(y0, y1, y2))), 0), min(int(math.ceil(max(y0, y1, y2))), H - 1)
            if xmin > xmax or ymin > ymax:
                continue
            xs = np.arange(xmin, xmax + 1) + 0.5
            ys = np.arange(ymin, ymax + 1) + 0.5
            X, Y = np.meshgrid(xs, ys)
            w0 = ((x1 - X) * (y2 - Y) - (x2 - X) * (y1 - Y)) / area
            w1 = ((x2 - X) * (y0 - Y) - (x0 - X) * (y2 - Y)) / area
            w2 = 1 - w0 - w1
            inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not inside.any():
                continue
            if cam.ortho_h:
                z = w0 * z0 + w1 * z1 + w2 * z2
                b0, b1, b2 = w0, w1, w2
            else:
                iz = w0 / z0 + w1 / z1 + w2 / z2
                z = 1 / iz
                b0, b1, b2 = w0 / z0 * z, w1 / z1 * z, w2 / z2 * z
            if clipped or not depth_only:
                pw = (b0[..., None] * m.V[i0] + b1[..., None] * m.V[i1] + b2[..., None] * m.V[i2])
            if clipped:
                inside &= (pw @ cn[0]) <= cn[1]
            sub = zb[ymin:ymax + 1, xmin:xmax + 1]
            upd = inside & (z < sub)
            if not upd.any():
                continue
            sub[upd] = z[upd]
            if depth_only:
                continue
            n = (b0[..., None] * m.N[t, 0] + b1[..., None] * m.N[t, 1] + b2[..., None] * m.N[t, 2])
            nb[ymin:ymax + 1, xmin:xmax + 1][upd] = n[upd]
            pb[ymin:ymax + 1, xmin:xmax + 1][upd] = pw[upd]
            mb[ymin:ymax + 1, xmin:xmax + 1][upd] = mi
            idb[ymin:ymax + 1, xmin:xmax + 1][upd] = m.part
            back[ymin:ymax + 1, xmin:xmax + 1][upd] = is_back and clipped
    if depth_only:
        return zb
    nb /= np.linalg.norm(nb, axis=-1, keepdims=True) + 1e-12
    if cn is not None:
        nb[back] = cn[0]
    return {'z': zb, 'n': nb, 'p': pb, 'mesh': mb, 'part': idb, 'mats': mats, 'back': back}


# ============================================================================ materials and shading
MATERIALS = {   # base colour (linear 0..1), metallic, roughness, specular strength
    'steel': ((0.62, 0.63, 0.65), 0.9, 0.28, 0.9),
    'steel_dark': ((0.30, 0.31, 0.33), 0.85, 0.35, 0.8),
    'blacked': ((0.07, 0.07, 0.08), 0.6, 0.35, 0.6),
    'black_oxide': ((0.12, 0.12, 0.13), 0.2, 0.55, 0.45),
    'anodized': ((0.10, 0.20, 0.36), 0.5, 0.32, 0.7),
    'alu': ((0.78, 0.79, 0.80), 0.85, 0.35, 0.8),
    'brass': ((0.78, 0.60, 0.30), 0.9, 0.3, 0.9),
    'rubber': ((0.04, 0.04, 0.045), 0.0, 0.7, 0.25),
    'nbr_seal': ((0.06, 0.05, 0.05), 0.0, 0.6, 0.3),
    'bronze': ((0.66, 0.45, 0.25), 0.85, 0.35, 0.8),
    'grease': ((0.85, 0.72, 0.30), 0.1, 0.4, 0.4),
    'orange': ((0.86, 0.36, 0.08), 0.2, 0.4, 0.5),
    'cut': ((0.80, 0.30, 0.25), 0.1, 0.6, 0.2),
    'ground': ((1.0, 1.0, 1.0), 0.0, 1.0, 0.0),
    # map materials (DG012 station model)
    'slab_top': ((0.90, 0.90, 0.89), 0.0, 0.8, 0.12), 'slab_side': ((0.50, 0.53, 0.57), 0.0, 0.7, 0.15),
    'sidewalk': ((0.86, 0.85, 0.82), 0.0, 0.9, 0.08), 'road': ((0.36, 0.37, 0.40), 0.0, 0.9, 0.06), 'marking': ((0.97, 0.97, 0.95), 0.0, 0.9, 0.05),
    'unpaid': ((0.93, 0.91, 0.86), 0.0, 0.8, 0.12), 'paid': ((0.74, 0.84, 0.95), 0.0, 0.8, 0.12), 'well': ((0.22, 0.23, 0.26), 0.0, 0.9, 0.05),
    'plat2': ((0.66, 0.86, 0.68), 0.0, 0.8, 0.12), 'plat_mix': ((0.92, 0.86, 0.72), 0.0, 0.8, 0.12),
    'track': ((0.30, 0.30, 0.32), 0.0, 0.9, 0.05), 'rail': ((0.62, 0.62, 0.64), 0.5, 0.4, 0.5), 'psd': ((0.62, 0.80, 0.90), 0.15, 0.2, 0.7),
    'train_body': ((0.93, 0.94, 0.95), 0.1, 0.35, 0.5), 'train2': ((0.16, 0.62, 0.30), 0.0, 0.5, 0.3), 'train5': ((0.94, 0.52, 0.10), 0.0, 0.5, 0.3),
    'train9': ((0.13, 0.40, 0.82), 0.0, 0.5, 0.3), 'roof_grey': ((0.70, 0.71, 0.72), 0.1, 0.6, 0.2),
    'escal': ((0.48, 0.50, 0.54), 0.3, 0.45, 0.4), 'steps': ((0.72, 0.73, 0.75), 0.4, 0.4, 0.4), 'rail_black': ((0.12, 0.12, 0.13), 0.2, 0.5, 0.3),
    'stairs': ((0.80, 0.78, 0.74), 0.0, 0.8, 0.1), 'glass': ((0.64, 0.82, 0.92), 0.2, 0.15, 0.8), 'glass_grey': ((0.62, 0.64, 0.66), 0.1, 0.3, 0.4),
    'bldg': ((0.86, 0.85, 0.83), 0.0, 0.7, 0.15), 'bldg_glass': ((0.58, 0.70, 0.82), 0.3, 0.25, 0.6), 'bldg_warm': ((0.88, 0.80, 0.68), 0.0, 0.7, 0.15),
    'grass': ((0.56, 0.76, 0.46), 0.0, 0.9, 0.05), 'water': ((0.52, 0.74, 0.92), 0.1, 0.2, 0.6), 'tree': ((0.33, 0.60, 0.30), 0.0, 0.8, 0.08),
    'trunk': ((0.45, 0.33, 0.22), 0.0, 0.8, 0.05), 'wall': ((0.82, 0.82, 0.81), 0.0, 0.8, 0.1),
    'gate': ((0.26, 0.28, 0.32), 0.2, 0.5, 0.3), 'gate_top': ((0.20, 0.78, 0.40), 0.0, 0.5, 0.3), 'tvm': ((0.20, 0.42, 0.75), 0.1, 0.5, 0.3),
    'service': ((0.18, 0.50, 0.86), 0.0, 0.6, 0.2), 'police': ((0.15, 0.25, 0.55), 0.0, 0.6, 0.2), 'toilet': ((0.70, 0.66, 0.86), 0.0, 0.7, 0.15),
    'shop': ((0.98, 0.78, 0.42), 0.0, 0.7, 0.15), 'aed': ((0.85, 0.20, 0.20), 0.0, 0.6, 0.2),
    'exit_sign': ((0.98, 0.82, 0.10), 0.0, 0.6, 0.2), 'closed_sign': ((0.55, 0.55, 0.55), 0.0, 0.6, 0.2),
    'plat_side': ((0.62, 0.63, 0.66), 0.0, 0.7, 0.15), 'plat_a': ((0.97, 0.84, 0.62), 0.0, 0.8, 0.12), 'plat_b': ((0.78, 0.86, 0.97), 0.0, 0.8, 0.12),
    'psd_head': ((0.30, 0.32, 0.36), 0.2, 0.5, 0.3), 'lift_cap': ((0.15, 0.40, 0.75), 0.0, 0.5, 0.3), 'bench': ((0.55, 0.40, 0.26), 0.0, 0.7, 0.1),
    'column': ((0.86, 0.86, 0.87), 0.0, 0.7, 0.12), 'stripe2': ((0.18, 0.62, 0.31), 0.0, 0.7, 0.1), 'stripe5': ((0.94, 0.55, 0.12), 0.0, 0.7, 0.1),
    'stripe9': ((0.16, 0.44, 0.82), 0.0, 0.7, 0.1), 'gate_wide': ((0.95, 0.75, 0.15), 0.0, 0.5, 0.3), 'nursing': ((0.96, 0.66, 0.76), 0.0, 0.7, 0.15),
    'locker': ((0.55, 0.60, 0.68), 0.2, 0.5, 0.3), 'mall_door': ((0.98, 0.78, 0.42), 0.0, 0.7, 0.15),
    'marking_w': ((0.95, 0.95, 0.93), 0.0, 0.9, 0.05), 'path': ((0.90, 0.84, 0.70), 0.0, 0.9, 0.05), 'barrier': ((0.90, 0.25, 0.20), 0.0, 0.6, 0.2),
    'car_white': ((0.92, 0.92, 0.93), 0.3, 0.3, 0.6), 'car_red': ((0.78, 0.16, 0.14), 0.3, 0.3, 0.6), 'car_dark': ((0.22, 0.24, 0.27), 0.3, 0.3, 0.6),
    'car_blue': ((0.20, 0.36, 0.66), 0.3, 0.3, 0.6), 'car_glass': ((0.25, 0.32, 0.40), 0.3, 0.2, 0.7), 'bus': ((0.20, 0.60, 0.42), 0.2, 0.4, 0.5),
    'boh': ((0.80, 0.80, 0.80), 0.0, 0.9, 0.05), 'boh_room': ((0.66, 0.67, 0.69), 0.0, 0.8, 0.1), 'wall_staff': ((0.55, 0.56, 0.58), 0.0, 0.8, 0.1),
    'glass_rail': ((0.70, 0.86, 0.93), 0.1, 0.2, 0.6), 'bridge': ((0.80, 0.80, 0.82), 0.1, 0.6, 0.2),
}


def _env(r):
    """Studio environment: bright top, dim floor, two soft boxes (left key and right strip); r: reflection dirs."""
    y = r[..., 1]
    base = 0.25 + 0.55 * np.clip(y, 0, 1) ** 0.6 + 0.08 * np.clip(-y, 0, 1)
    k1 = np.exp(-((np.arccos(np.clip(r @ np.array([-0.55, 0.65, 0.52]) / 1.0, -1, 1))) / 0.32) ** 2)
    k2 = np.exp(-((r[..., 0] - 0.85) / 0.12) ** 2) * np.exp(-((r[..., 1] - 0.15) / 0.6) ** 2)
    v = base + 1.4 * k1 + 0.9 * k2
    return v[..., None] * np.array([1.0, 0.99, 0.97])


def shade(G, cam, meshes, light_dir=(-0.5, 0.75, 0.45), shadow=None, bg_top=(0.96, 0.965, 0.97), bg_bottom=(0.86, 0.87, 0.88),
          ao_strength=0.9, edges=True, edge_rgb=(0.08, 0.08, 0.09)):
    H, W = G['z'].shape
    L = np.asarray(light_dir, float)
    L /= np.linalg.norm(L)
    n, p, mesh_id = G['n'], G['p'], G['mesh']
    fg = mesh_id >= 0
    yy = np.linspace(0, 1, H)[:, None, None]
    bg = np.asarray(bg_top) * (1 - yy) + np.asarray(bg_bottom) * yy
    out = np.broadcast_to(bg, (H, W, 3)).copy()
    V = cam.eye[None, None, :] - p
    V /= np.linalg.norm(V, axis=-1, keepdims=True) + 1e-12
    # make normals face the camera (thin parts, double-sided caps)
    flip = (n * V).sum(-1) < 0
    n = np.where(flip[..., None], -n, n)
    ndl = np.clip((n * L).sum(-1), 0, 1)
    Hh = (L[None, None, :] + V)
    Hh /= np.linalg.norm(Hh, axis=-1, keepdims=True) + 1e-12
    ndh = np.clip((n * Hh).sum(-1), 0, 1)
    ndv = np.clip((n * V).sum(-1), 0, 1)
    R = 2 * (n * V).sum(-1, keepdims=True) * n - V
    env = _env(R)
    sh = np.ones((H, W)) if shadow is None else shadow
    # ambient occlusion from depth: crevices are farther than their blurred neighbourhood
    z = G['z'].copy()
    far = np.nanmax(np.where(np.isfinite(z), z, np.nan)) * 1.05
    z[~np.isfinite(z)] = far
    zs = cv2.GaussianBlur(z.astype(np.float32), (0, 0), max(2.0, W / 160)).astype(float)
    ao = 1 - ao_strength * np.clip((z - zs) / (0.06 * far / 10), 0, 1) ** 0.8
    ao = np.clip(ao, 0.25, 1)
    for mi, mname in G['mats'].items():
        sel = mesh_id == mi
        if not sel.any():
            continue
        base, metal, rough, spec = MATERIALS[mname]
        base = np.asarray(base)
        if mname == 'ground':
            out[sel] = out[sel] * (0.55 + 0.45 * sh[sel])[:, None] * (0.75 + 0.25 * ao[sel])[:, None]
            continue
        diff = (0.30 + 0.85 * ndl[sel] * sh[sel])[:, None] * base * (1 - 0.65 * metal)
        expo = 2 / max(rough, 0.05) ** 2
        spec_t = spec * (ndh[sel] ** expo)[:, None] * sh[sel][:, None] * (0.6 + 0.4 * metal)
        fres = 0.04 + 0.96 * (1 - ndv[sel]) ** 5
        refl = env[sel] * (metal * base + (1 - metal) * fres[:, None] * 0.6) * (1 - 0.5 * rough)
        col = (diff + spec_t + refl * 0.75) * ao[sel][:, None]
        out[sel] = col
    cut = G.get('back')
    if cut is not None and cut.any():
        yy_, xx_ = np.mgrid[0:H, 0:W]
        hatch = ((xx_ + yy_) % max(6, W // 220)) < max(1.5, W / 1400)
        capc = np.asarray(MATERIALS['cut'][0]) * (0.92 + 0.08 * ndl)[..., None]
        capc = np.where(hatch[..., None], capc * 0.55, capc)
        out[cut] = capc[cut]
    if edges:
        part = G['part'].astype(np.float32)
        e = np.zeros((H, W), bool)
        for dy, dx in ((0, 1), (1, 0)):
            a, b = part[:H - dy, :W - dx], part[dy:, dx:]
            e[:H - dy, :W - dx] |= a != b
            if cut is not None:
                e[:H - dy, :W - dx] |= cut[:H - dy, :W - dx] != cut[dy:, dx:]
            na, nb2 = n[:H - dy, :W - dx], n[dy:, dx:]
            crease = ((na * nb2).sum(-1) < 0.82) & (mesh_id[:H - dy, :W - dx] >= 0) & (mesh_id[dy:, dx:] >= 0)
            za, zb2 = z[:H - dy, :W - dx], z[dy:, dx:]
            jump = np.abs(za - zb2) > 0.012 * np.minimum(za, zb2)
            e[:H - dy, :W - dx] |= crease | jump
        gnd = np.array([G['mats'].get(int(i)) == 'ground' if i >= 0 else True for i in range(-1, len(G['mats']))])
        is_g = gnd[mesh_id + 1]
        e &= ~is_g | np.roll(~is_g, 1, 0) | np.roll(~is_g, 1, 1)
        e = cv2.dilate(e.astype(np.uint8), np.ones((2, 2), np.uint8)).astype(bool) & (fg | np.roll(fg, 1, 0) | np.roll(fg, 1, 1))
        out[e] = out[e] * 0.25 + np.asarray(edge_rgb) * 0.75
    return out


def shadow_map(meshes, G, light_dir, res=2048, bias=0.004, pcf=2, clip_plane=None, extra=None):
    """Shadow factor (1 lit .. 0 shadowed) for every G-buffer pixel, from an orthographic camera along light_dir;
    extra: further world points (the floor seen behind the object), returned as a second array."""
    L = np.asarray(light_dir, float)
    L /= np.linalg.norm(L)
    allV = np.vstack([m.V for m in meshes if m.mat != 'ground'])
    c = allV.mean(0)
    ext = np.linalg.norm(allV - c, axis=1).max() * 1.15
    up = np.array([0, 0, 1.0]) if abs(L[1]) > 0.9 else np.array([0, 1.0, 0])
    lc = Camera(c + L * ext * 3, c, 30, res, res, up=up, ortho_h=2 * ext)
    zl = rasterize([m for m in meshes if m.mat != 'ground'], lc, depth_only=True, cull=False, clip_plane=clip_plane)

    def lookup(P):
        XY, Z = lc.project(P)
        lit = np.zeros(len(P))
        cnt = 0
        for dy in range(-pcf, pcf + 1):
            for dx in range(-pcf, pcf + 1):
                xi = np.clip((XY[:, 0] + dx).astype(int), 0, res - 1)
                yi = np.clip((XY[:, 1] + dy).astype(int), 0, res - 1)
                lit += (Z <= zl[yi, xi] + bias * ext * 2)
                cnt += 1
        out = lit / cnt
        off = (XY[:, 0] < 0) | (XY[:, 0] >= res) | (XY[:, 1] < 0) | (XY[:, 1] >= res)
        out[off] = 1.0
        return out
    fg = G['mesh'] >= 0
    s = np.ones(G['z'].shape)
    s[fg] = lookup(G['p'][fg].astype(float))
    if extra is None:
        return s
    return s, (lookup(extra) if len(extra) else np.zeros(0))


def shadow_by_level(meshes, G, light_dir, res=2048, bias=0.002, pcf=2):
    """Shadows cast only within each level (meshes carry .level): an exploded floor stack must not darken the
    floors below with the slabs above."""
    L = np.asarray(light_dir, float)
    L /= np.linalg.norm(L)
    lv_of = [getattr(m, 'level', None) for m in meshes]
    s = np.ones(G['z'].shape)
    pm = G['mesh']
    for lv in sorted({v for v in lv_of if v is not None}):
        sub = [m for m, v in zip(meshes, lv_of) if v == lv]
        idx = np.array([i for i, v in enumerate(lv_of) if v == lv])
        sel = np.isin(pm, idx)
        if not sel.any():
            continue
        allV = np.vstack([m.V for m in sub])
        c = (allV.min(0) + allV.max(0)) / 2
        ext = np.linalg.norm(allV.max(0) - allV.min(0)) / 2 * 1.05
        up = np.array([0, 0, 1.0]) if abs(L[1]) > 0.9 else np.array([0, 1.0, 0])
        lc = Camera(c + L * ext * 3, c, 30, res, res, up=up, ortho_h=2 * ext)
        zl = rasterize(sub, lc, depth_only=True, cull=False)
        P = G['p'][sel].astype(float)
        XY, Z = lc.project(P)
        lit = np.zeros(len(P))
        cnt = 0
        for dy in range(-pcf, pcf + 1):
            for dx in range(-pcf, pcf + 1):
                xi = np.clip((XY[:, 0] + dx).astype(int), 0, res - 1)
                yi = np.clip((XY[:, 1] + dy).astype(int), 0, res - 1)
                lit += (Z <= zl[yi, xi] + bias * ext * 2)
                cnt += 1
        s[sel] = lit / cnt
    return s


def floor_points(cam, G, y0):
    """World points where the rays through the background pixels meet the floor y = y0 (None where they miss)."""
    H, W = G['z'].shape
    bgm = G['mesh'] < 0
    ys, xs = np.nonzero(bgm)
    d = np.stack([(xs + 0.5 - W / 2) / cam.fpx, -(ys + 0.5 - H / 2) / cam.fpx, -np.ones(len(xs))], 1) @ cam.R
    ok = d[:, 1] < -1e-6
    t = np.where(ok, (y0 - cam.eye[1]) / np.where(ok, d[:, 1], -1), 0)
    P = cam.eye + t[:, None] * d
    return ys[ok], xs[ok], P[ok]


def render(meshes, cam, light_dir=(-0.5, 0.75, 0.45), ssaa=2, shadows=True, clip_plane=None, floor_y=None, **kw):
    """Render at ssaa x the camera size and downsample; returns (rgb uint8, G-buffer at full size)."""
    big = Camera.__new__(Camera)
    big.__dict__.update(cam.__dict__)
    big.W, big.H, big.fpx = int(round(cam.W * ssaa)), int(round(cam.H * ssaa)), cam.fpx * ssaa
    G = rasterize(meshes, big, clip_plane=clip_plane)
    fy = fx = fp = None
    if floor_y is not None:
        fy, fx, fp = floor_points(big, G, floor_y)
    if shadows == 'level':
        sh, fsh = shadow_by_level(meshes, G, light_dir), None
    elif shadows:
        if fp is not None:
            sh, fsh = shadow_map(meshes, G, light_dir, clip_plane=clip_plane, extra=fp)
        else:
            sh, fsh = shadow_map(meshes, G, light_dir, clip_plane=clip_plane), None
    else:
        sh, fsh = None, None
    img = shade(G, big, meshes, light_dir=light_dir, shadow=sh, **kw)
    if fsh is not None and len(fsh):
        # soft floor shadow (blurred), and a little contact darkening right under the object
        mask = np.zeros(G['z'].shape, np.float32)
        mask[fy, fx] = 1 - fsh
        mask = cv2.GaussianBlur(mask, (0, 0), big.W / 260)
        bgm = G['mesh'] < 0
        img[bgm] *= (1 - 0.32 * mask[bgm])[:, None]
    img = np.clip(img, 0, 1) ** (1 / 1.8)
    img = cv2.resize((img * 255).astype(np.float32), (cam.W, cam.H), interpolation=cv2.INTER_AREA)
    return np.clip(img, 0, 255).astype(np.uint8), G, big
