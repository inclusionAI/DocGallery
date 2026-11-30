"""手写制作中的单字变化：字形采样之后，进行弹性形变、仿射变换和笔压变化。"""
import math
import random
import cv2
import numpy as np


def transform_glyph(alpha, scale, *, seed=0, jitter=1.0, slant=0.0, pressure=1.0):
    """输入单字墨迹数组，输出变换后的墨迹和本次变换参数。"""
    rng = random.Random(seed)
    ink = np.asarray(alpha, np.float32)
    if ink.max(initial=0) > 1:
        ink = ink / 255.0
    h0, w0 = ink.shape
    k = scale * (1 + rng.gauss(0, 0.045 * jitter))
    ky = k * (1 + rng.gauss(0, 0.03 * jitter))
    angle = math.radians(rng.gauss(0, 1.6 * jitter))
    shear = slant + rng.gauss(0, 0.035 * jitter)
    pad = int(0.18 * max(h0, w0)) + 4
    ink = cv2.copyMakeBorder(ink, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    height, width = ink.shape
    amplitude = 0.035 * h0 * jitter
    elastic_seed = rng.randrange(2 ** 31)
    if amplitude > 0.2 and min(height, width) > 8:
        field = np.random.default_rng(elastic_seed)
        fx = field.uniform(-1, 1, (height, width)).astype(np.float32)
        fy = field.uniform(-1, 1, (height, width)).astype(np.float32)
        sigma = max(2.0, h0 / 5)
        fx = cv2.GaussianBlur(fx, (0, 0), sigma)
        fy = cv2.GaussianBlur(fy, (0, 0), sigma)
        nx = amplitude / max(1e-6, np.abs(fx).max())
        ny = amplitude / max(1e-6, np.abs(fy).max())
        gx, gy = np.meshgrid(np.arange(width, dtype=np.float32), np.arange(height, dtype=np.float32))
        ink = cv2.remap(ink, gx + fx * nx, gy + fy * ny, cv2.INTER_LINEAR, borderValue=0)
    ca, sa = math.cos(angle), math.sin(angle)
    matrix = np.array([[k * ca, -k * sa + shear * ky, 0], [k * sa, ky * ca, 0]], np.float32)
    ow = int(math.ceil(width * k * 1.25 + abs(shear) * height * ky))
    oh = int(math.ceil(height * ky * 1.2))
    matrix[0, 2] = ow / 2 - (matrix[0, 0] * width / 2 + matrix[0, 1] * height / 2)
    matrix[1, 2] = oh / 2 - (matrix[1, 0] * width / 2 + matrix[1, 1] * height / 2)
    ink = np.clip(cv2.warpAffine(ink, matrix, (ow, oh), flags=cv2.INTER_CUBIC, borderValue=0), 0, 1)
    gamma = rng.uniform(0.82, 1.18) / pressure
    ink_factor = min(1.0, rng.uniform(0.86, 1.0) * pressure)
    ink = np.power(ink, gamma) * ink_factor
    ys, xs = np.nonzero(ink > 0.04)
    if len(xs):
        ink = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return ink, {'scale_x': k, 'scale_y': ky, 'rotation_deg': math.degrees(angle),
                 'shear': shear, 'elastic_seed': elastic_seed, 'gamma': gamma, 'ink_factor': ink_factor}
