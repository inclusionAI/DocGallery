"""Pinhole camera, planar texture warping and compositing for DG083.

World coordinates in millimetres: X to the right along the bench, Y away from the viewer (bench front edge Y=0,
wall at Y=WALL_Y), Z up (bench top Z=0).  A planar object is a texture (PIL RGBA, px) plus a 3D frame:
origin O (texture pixel (0,0)), unit vectors U (texture +x) and V (texture +y), and the texture scale s (px/mm).
The image position of texture pixel (u,v) is project(O + U*u/s + V*v/s).  Because the map is a planar
homography, PIL's PERSPECTIVE transform warps it exactly; registry boxes are mapped with the same matrix.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 12000, 8000
WALL_Y = 800.0


class Camera:
    def __init__(self, pos, target, f_px, w=W, h=H, pp=(0.0, 0.0)):
        self.pos = np.array(pos, float)
        t = np.array(target, float)
        fwd = t - self.pos
        fwd /= np.linalg.norm(fwd)
        up = np.array([0, 0, 1.0])
        right = np.cross(fwd, up)
        right /= np.linalg.norm(right)
        down = np.cross(fwd, right)
        self.R = np.stack([right, down, fwd])          # camera axes: x right, y down, z forward
        self.f = f_px
        self.cx, self.cy = w / 2 + pp[0], h / 2 + pp[1]

    def project(self, p):
        q = self.R @ (np.asarray(p, float) - self.pos)
        return np.array([self.cx + self.f * q[0] / q[2], self.cy + self.f * q[1] / q[2]])

    def depth(self, p):
        return float((self.R @ (np.asarray(p, float) - self.pos))[2])


def homography(src, dst):
    """3x3 H with dst ~ H @ src for 4 point pairs."""
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    _, _, vt = np.linalg.svd(np.array(A, float))
    Hm = vt[-1].reshape(3, 3)
    return Hm / Hm[2, 2]


def apply_h(Hm, x, y):
    p = Hm @ np.array([x, y, 1.0])
    return p[0] / p[2], p[1] / p[2]


class Plane:
    """A textured planar patch in 3D."""

    def __init__(self, name, O, U, V, s, tex_w, tex_h):
        self.name = name
        self.O = np.array(O, float)
        self.U = np.array(U, float) / np.linalg.norm(U)
        self.V = np.array(V, float) / np.linalg.norm(V)
        self.s = s
        self.tw, self.th = tex_w, tex_h

    def world(self, u, v):
        return self.O + self.U * (u / self.s) + self.V * (v / self.s)

    def corners_img(self, cam):
        return [cam.project(self.world(u, v)) for u, v in ((0, 0), (self.tw, 0), (self.tw, self.th), (0, self.th))]

    def H(self, cam):
        src = [(0, 0), (self.tw, 0), (self.tw, self.th), (0, self.th)]
        return homography(src, self.corners_img(cam))

    def center_depth(self, cam):
        return cam.depth(self.world(self.tw / 2, self.th / 2))


def warp_onto(canvas, tex, plane, cam, ss=1, mask_poly=None, opacity=1.0):
    """Paste texture (RGBA) onto canvas (RGB) through the plane's homography.  Returns H (tex->img)."""
    Hm = plane.H(cam)
    pts = plane.corners_img(cam)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, y0 = max(0, int(math.floor(min(xs))) - 2), max(0, int(math.floor(min(ys))) - 2)
    x1, y1 = min(canvas.width, int(math.ceil(max(xs))) + 2), min(canvas.height, int(math.ceil(max(ys))) + 2)
    if x1 <= x0 or y1 <= y0:
        return Hm
    # inverse map (img -> tex) restricted to the bbox
    T = np.array([[1, 0, x0], [0, 1, y0], [0, 0, 1.0]])
    Hi = np.linalg.inv(Hm @ np.eye(3)) @ T
    Hi = Hi / Hi[2, 2]
    coeffs = tuple(Hi.flatten()[:8])
    if tex.mode != "RGBA":
        tex = tex.convert("RGBA")
    if ss > 1:
        # PIL's PERSPECTIVE transform does not prefilter when minifying: sample on an ss-times finer grid, then
        # area-reduce, so thin strokes of small text stay continuous instead of aliasing.
        Hs = Hi @ np.diag([1.0 / ss, 1.0 / ss, 1.0])
        out = tex.transform(((x1 - x0) * ss, (y1 - y0) * ss), Image.PERSPECTIVE, tuple((Hs / Hs[2, 2]).flatten()[:8]),
                            Image.BICUBIC).resize((x1 - x0, y1 - y0), Image.LANCZOS)
    else:
        out = tex.transform((x1 - x0, y1 - y0), Image.PERSPECTIVE, coeffs, Image.BICUBIC)
    alpha = out.getchannel("A")
    # anti-aliased quad mask (supersampled) multiplies texture alpha
    S = 4
    m = Image.new("L", ((x1 - x0) * S, (y1 - y0) * S), 0)
    poly = [((px - x0) * S, (py - y0) * S) for px, py in (mask_poly or pts)]
    ImageDraw.Draw(m).polygon(poly, fill=255)
    m = m.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    a = np.minimum(np.asarray(alpha, np.float32), np.asarray(m, np.float32)) * opacity
    region = canvas.crop((x0, y0, x1, y1))
    region.paste(out.convert("RGB"), (0, 0), Image.fromarray(a.astype(np.uint8)))
    canvas.paste(region, (x0, y0))
    return Hm


def map_bbox(Hm, bbox):
    x0, y0, x1, y1 = bbox
    pts = [apply_h(Hm, x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [int(math.floor(min(xs))), int(math.floor(min(ys))), int(math.ceil(max(xs))), int(math.ceil(max(ys)))], \
        [(round(p[0], 1), round(p[1], 1)) for p in pts]


def fill_poly(canvas, pts, rgb, alpha=255, blur=0):
    """Flat or soft polygon (used for box sides, shadows)."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    pad = int(blur * 3) + 2
    x0, y0 = max(0, int(min(xs)) - pad), max(0, int(min(ys)) - pad)
    x1, y1 = min(canvas.width, int(max(xs)) + pad), min(canvas.height, int(max(ys)) + pad)
    if x1 <= x0 or y1 <= y0:
        return
    m = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(m).polygon([(p[0] - x0, p[1] - y0) for p in pts], fill=alpha)
    if blur:
        m = m.filter(ImageFilter.GaussianBlur(blur))
    col = Image.new("RGB", (x1 - x0, y1 - y0), rgb)
    region = canvas.crop((x0, y0, x1, y1))
    region.paste(col, (0, 0), m)
    canvas.paste(region, (x0, y0))


def shade_poly(canvas, pts, rgb_a, rgb_b, axis_pts, alpha=255):
    """Polygon filled with a linear gradient from rgb_a at axis_pts[0] to rgb_b at axis_pts[1]."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, y0 = max(0, int(min(xs)) - 1), max(0, int(min(ys)) - 1)
    x1, y1 = min(canvas.width, int(max(xs)) + 2), min(canvas.height, int(max(ys)) + 2)
    if x1 <= x0 or y1 <= y0:
        return
    S = 2
    m = Image.new("L", ((x1 - x0) * S, (y1 - y0) * S), 0)
    ImageDraw.Draw(m).polygon([((p[0] - x0) * S, (p[1] - y0) * S) for p in pts], fill=alpha)
    m = m.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    (ax, ay), (bx, by) = axis_pts
    gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy or 1
    t = np.clip(((gx - ax) * dx + (gy - ay) * dy) / L2, 0, 1)[..., None]
    a = np.array(rgb_a, np.float32)
    b = np.array(rgb_b, np.float32)
    img = (a * (1 - t) + b * t).astype(np.uint8)
    region = canvas.crop((x0, y0, x1, y1))
    region.paste(Image.fromarray(img), (0, 0), m)
    canvas.paste(region, (x0, y0))
