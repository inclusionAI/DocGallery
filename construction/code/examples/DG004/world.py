"""DG004 world: 槐川西坡遗址 2026 年秋季发掘，探方 T0512 的发掘日记（虚构）。

A field notebook kept by the trench supervisor, written by hand.  The handwriting is
composed from real isolated-character samples (CASIA-HWDB1.1, see tools/handwriting.py),
three hands: the recorder (blue-black ballpoint), the excavation director's comments
(red pen) and the technician's find register (black gel pen).  The site, people and
finds are fictional.

Coordinates: trench T0512 is 5 m x 5 m; origin at the south-west corner, x east
("距西壁"), y north ("距南壁"), centimetres.  Depths are below the ground surface at the
north-west corner (99.40 m on the assumed datum BM2 = 100.00 m).
"""
import copy

SITE = '槐川西坡遗址'
TRENCH = 'T0512'
RECORDER, DIRECTOR, TECH = '许文清', '冯立', '韩宝成'
DATUM = 100.00
CORNERS = {'西南': 99.48, '东南': 99.42, '东北': 99.36, '西北': 99.40}
DAYS = [('10.14', '2026年10月14日', '星期三'), ('10.15', '2026年10月15日', '星期四'), ('10.16', '2026年10月16日', '星期五')]

# Pottery typology slip (printed): key -> (器类, 型式, 特征, (first phase, last phase)); 'han' = 汉代
TYPES = {
    '罐A': ('罐', 'A型', '敞口，斜腹，饰绳纹', (1, 2)),
    '罐B': ('罐', 'B型', '侈口，鼓腹，饰篮纹', (2, 2)),
    '罐C': ('罐', 'C型', '直口，折肩，饰方格纹', (3, 3)),
    '豆I': ('豆', 'I式', '浅盘，粗柄', (1, 1)),
    '豆II': ('豆', 'II式', '深盘，细高柄', (2, 3)),
    '盆A': ('盆', 'A型', '宽沿，斜腹', (2, 3)),
    '鼎足': ('鼎', '足', '扁凿形足', (3, 3)),
    '板瓦': ('板瓦', '', '外饰绳纹，内饰布纹', None),
}

# Units.  Features are drawn on the plan from these shapes (cm).
#   ellipse: (cx, cy, rx, ry); poly: [(x, y), ...]; rect: (x0, y0, x1, y1)
SHAPES = {
    'F4': ('poly', [(0, 236), (60, 226), (150, 232), (232, 222), (262, 240), (290, 330), (292, 410), (280, 470), (170, 476), (60, 468), (0, 462)]),
    'Z1': ('ellipse', (120, 382, 30, 21)),
    'D3': ('ellipse', (52, 262, 11, 11)),
    'D4': ('ellipse', (226, 458, 11, 11)),
    'H22': ('ellipse', (250, 300, 70, 55)),
    'H21': ('ellipse', (370, 270, 75, 55)),
    'H23': ('ellipse', (400, 82, 55, 55)),
    'M7': ('rect', (270, 380, 340, 500)),
}
BELONGS = {'Z1': 'F4', 'D3': 'F4', 'D4': 'F4'}   # parts of F4, same date

# Finds: no, recorded unit, name, type key, x, y, depth(cm below NW surface), day, plotted on plan
FINDS = [
    ('T0512②:1', '②', '板瓦残片', '板瓦', 120, 60, 38, '10.08', False),
    ('T0512③:2', '③', '石斧', None, 410, 330, 70, '10.12', False),
    ('T0512④:1', '④', '罐口沿', '罐A', 60, 120, 112, '10.13', False),
    ('T0512F4:1', 'F4', '罐口沿', '罐A', 232, 290, 96, '10.14', True),
    ('T0512F4:2', 'F4', '石刀', None, 90, 300, 95, '10.14', True),
    ('T0512Z1:1', 'Z1', '豆盘', '豆I', 120, 384, 98, '10.14', True),
    ('T0512H23:1', 'H23', '盆口沿', '盆A', 410, 96, 150, '10.14', True),
    ('T0512M7:1', 'M7', '陶罐', '罐C', 288, 398, 146, '10.15', True),
    ('T0512H21:1', 'H21', '罐口沿', '罐B', 380, 245, 118, '10.15', True),
    ('T0512H21:2', 'H21', '豆盘', '豆I', 338, 280, 112, '10.15', True),
    ('T0512H22:1', 'H22', '罐口沿', '罐B', 205, 318, 110, '10.15', True),
    ('T0512H22:2', 'H22', '盆口沿', '盆A', 240, 262, 115, '10.15', True),
    ('T0512H22:3', 'H22', '鼎足', '鼎足', 262, 328, 119, '10.15', True),   # first numbered H21:3
]
RENUMBERED = {'T0512H22:3': 'T0512H21:3'}

# Stratigraphic statements after the day-3 check: (later, earlier)
RELATIONS = [
    ('①', '②'), ('②', '③'), ('②', 'M7'), ('M7', '③'), ('M7', 'F4'),
    ('③', 'H21'), ('③', 'H22'), ('③', 'H23'), ('③', 'F4'),
    ('H21', 'H22'), ('H21', '④'), ('H22', 'F4'), ('H22', '④'), ('H23', '④'), ('F4', '④'), ('③', '④'),
]

# Sherd count table written on 10.16 (H21 row still includes bag 2): 夹砂灰, 夹砂红, 泥质灰, 泥质黑
SHERD_COLS = ['夹砂灰陶', '夹砂红陶', '泥质灰陶', '泥质黑陶']
SHERDS = {'H21': [38, 12, 21, 6], 'H22': [25, 9, 17, 11], 'H23': [19, 7, 10, 3], 'F4': [14, 5, 8, 2]}
BAG2 = [9, 0, 4, 1]          # H21 bag 2, really fill of H22

# North-wall section: boundary depths (cm below NW surface) at x = 0, 50, ..., 500
XS = list(range(0, 501, 50))
SECTION = {
    'surface': [0, 0, 1, 1, 2, 2, 3, 3, 3, 4, 4],
    '①/②': [22, 21, 20, 22, 24, 23, 21, 22, 23, 24, 25],
    '②/③': [52, 54, 55, 53, 50, 52, 55, 56, 58, 57, 54],
    '③/④': [90, 92, 94, 96, 98, 95, 92, 90, 88, 91, 95],
    '④/⑤': [126, 128, 130, 129, 128, 126, 124, 126, 129, 131, 132],
}
M7_TOP, M7_BOTTOM = 55, 152

# Records required for every fully excavated feature (printed in the notebook footer)
RECORD_ITEMS = ['照相', '平面图', '剖面图', '遗迹登记表']
# unit -> (day cleared or None, {item: day done})
RECORDS = {
    'H23': ('10.14', {'照相': '10.14', '平面图': '10.14', '剖面图': '10.15', '遗迹登记表': '10.16'}),
    'M7': ('10.15', {'照相': '10.15', '平面图': '10.15', '剖面图': '10.16', '遗迹登记表': '10.15'}),
    'H21': ('10.16', {'平面图': '10.16', '剖面图': '10.16', '遗迹登记表': '10.16'}),
    'H22': ('10.16', {'照相': '10.16', '平面图': '10.16', '剖面图': '10.16'}),
    'F4': (None, {'照相': '10.14'}),
}

# Director's comments: key, day written, text label, deadline day or None, day fulfilled
DIRECTIVES = [
    ('H23过筛取样', '10.14', None, '10.15'),
    ('F4居住面暂不下挖', '10.14', None, None),
    ('北壁剖面图', '10.14', '10.15', '10.16'),
    ('H21与H22横向解剖', '10.15', '10.16', '10.16'),
]

BASE = {'workers': [6, 5, 6], 'visit_time': '15:20'}


def make():
    w = copy.deepcopy(BASE)
    w['finds'] = copy.deepcopy(FINDS)
    w['relations'] = copy.deepcopy(RELATIONS)
    w['bag2'] = list(BAG2)
    w['section'] = copy.deepcopy(SECTION)
    w['day3_confirms_old'] = False
    return w


def find(w, no):
    return [f for f in w['finds'] if f[0] == no][0]


def inside(shape, x, y):
    kind, g = shape
    if kind == 'ellipse':
        cx, cy, rx, ry = g
        return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1
    if kind == 'rect':
        x0, y0, x1, y1 = g
        return x0 < x < x1 and y0 < y < y1
    pts = g
    c = False
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            c = not c
    return c


def margin(shape, x, y):
    """Signed normalised distance used to keep plotted points away from outlines."""
    kind, g = shape
    if kind == 'ellipse':
        cx, cy, rx, ry = g
        return abs(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 - 1)
    if kind == 'rect':
        x0, y0, x1, y1 = g
        return min(abs(x - x0), abs(x - x1), abs(y - y0), abs(y - y1)) / 50
    pts = g
    best = 1e9
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        dx, dy = x1 - x0, y1 - y0
        t = max(0, min(1, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
        best = min(best, ((x - x0 - t * dx) ** 2 + (y - y0 - t * dy) ** 2) ** 0.5)
    return best / 50


def later_than(w):
    """unit -> set of units it is later than (transitive)."""
    direct = {}
    for a, b in w['relations']:
        direct.setdefault(a, set()).add(b)
    out = {}

    def walk(u, seen):
        for v in direct.get(u, ()):
            if v not in seen:
                seen.add(v)
                walk(v, seen)
        return seen
    for u in set(direct) | {b for _, b in w['relations']}:
        out[u] = walk(u, set())
    return out


def section_depth(w, key, x):
    ys = w['section'][key]
    i = min(len(XS) - 2, int(x // 50))
    t = (x - XS[i]) / 50
    return ys[i] + t * (ys[i + 1] - ys[i])
