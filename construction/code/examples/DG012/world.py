"""DG012 world: 滨江中心站 Binjiang Center, a cross-platform interchange of Lines 2, 5 and 9 of the fictional Linlan Metro
(临澜地铁), drawn as a cutaway 3D guide map: B1 concourse with a round atrium, B2 Line 2 island platform (north-south),
B3 Lines 5 and 9 on two island platforms (east-west) crossing beneath, exits A-G to the streets above.

Positions are metres: x east, z south, y up.  Display heights (LEVEL_Y) stretch the true depths (TRUE_DEPTH) so the
levels read apart in the cutaway.  The station data below (exits, connectors, facilities, platforms, timetable,
transfer times) is what the questions use; model.py draws exactly these objects.
"""
import copy

CITY = '临澜 Linlan'
STATION = ('滨江中心站', 'Binjiang Center')
OPERATOR = '临澜地铁 Linlan Metro'
EDITION = '2026年10月版 · Edition 10/2026'

LEVEL_Y = {'G': 0.0, 'B1': -12.0, 'B2': -25.0, 'B3': -38.0}       # display (floor / platform top)
TRUE_DEPTH = {'G': 0.0, 'B1': -9.5, 'B2': -17.0, 'B3': -25.5}      # true levels below the street, m
PLAT_H = 1.1                                                       # platform top above the trackbed

LINES = {2: ('#2f9e4f', '2号线', 'Line 2'), 5: ('#f08c1e', '5号线', 'Line 5'), 9: ('#2a6fd1', '9号线', 'Line 9')}
# tracks: id: (line, level, terminus cn, terminus en, platform no., axis, track centre)
TRACKS = {
    'T2N': (2, 'B2', '北站', 'North Railway Station', 1, 'z', -9.5),
    'T2S': (2, 'B2', '南湖', 'Nanhu', 2, 'z', 9.5),
    'T5W': (5, 'B3', '西客站', 'West Railway Station', 3, 'x', -17.0),
    'T9E': (9, 'B3', '国际机场', 'International Airport', 4, 'x', -3.0),
    'T9W': (9, 'B3', '科学城', 'Science City', 5, 'x', 3.0),
    'T5E': (5, 'B3', '东港', 'Donggang', 6, 'x', 17.0),
}
ISLANDS = {'A': (-14.0, -6.0, ('T5W', 'T9E')), 'B': (6.0, 14.0, ('T9W', 'T5E'))}     # B3 islands: z range, tracks served
B2_ISLAND = (-6.0, 6.0)                                                             # x range of the Line 2 island

CONCOURSE = {'x0': -64, 'x1': 64, 'z0': -26, 'z1': 26, 'chamfer': 10, 'paid': (-40, 40), 'atrium_r': 13.0}

# exits: id: (pavilion x, z, kind of connection from B1 ('esc' / 'stairs' / 'passage'), start on B1 (x, z, heading),
#             status, destinations [(cn, en)], bus stop (cn, en, routes) or None)
EXITS = {
    'A': (-46, -47.5, 'esc', (-46, -26, 270), 'open', [('澜江国际金融中心', 'Lanjiang IFC'), ('滨江大道', 'Binjiang Ave')], ('金融中心站', 'IFC', '18, 52, 夜3 N3')),
    'B': (46, -47.5, 'esc', (46, -26, 270), 'open', [('滨江天地购物中心', 'Binjiang Mall'), ('滨江大道', 'Binjiang Ave')], ('滨江天地站', 'Binjiang Mall', '18, 27, 103')),
    'C': (46, 47.5, 'esc', (46, 26, 90), 'open', [('澜湖公园', 'Lanhu Park'), ('澜湖美术馆', 'Lanhu Art Museum')], ('澜湖公园站', 'Lanhu Park', '6, 27')),
    'D': (-46, 47.5, 'stairs', (-46, 26, 90), 'open', [('临澜市图书馆', 'City Library'), ('文澜街', 'Wenlan St')], ('图书馆站', 'Library', '6, 52, 113')),
    'E': (88, 0, 'esc', (64, 0, 0), 'open', [('滨江公交枢纽', 'Binjiang Bus Hub'), ('机场大巴', 'Airport coach')], ('滨江公交枢纽', 'Bus Hub', '18, 27, 52, 103, 113, 机场1线 Airport 1')),
    'F': (-88, 0, 'esc', (-64, 0, 180), 'closed', [('市第一人民医院', "First People's Hospital"), ('新河路', 'Xinhe Rd')], ('第一医院站', 'Hospital', '6, 113')),
    'G': (52, -74, 'passage', (52, -26, 270), 'open', [('滨江天地 B1 层', 'Binjiang Mall B1'), ('地下美食街', 'Food court')], None),
}
EXIT_NOTICE = ('F口因扶梯更换暂停使用，至2026年12月31日；请经D口或E口出站。', 'Exit F is closed for escalator replacement until 31 Dec 2026; please use Exit D or E.')

# connectors: id, kind, from (level, x, z, heading of travel), to (level, x, z), label (cn, en)
CONNECTORS = [
    ('E1', 'esc', ('B1', -2.5, -13.0, 90), ('B2', -2.5, 12.5), ('往2号线站台', 'Down to Line 2')),
    ('E2', 'esc', ('B1', 2.5, 13.0, 270), ('B2', 2.5, -12.5), ('往2号线站台', 'Down to Line 2')),
    ('E3', 'esc', ('B1', -20.0, -10.0, 180), ('B3', -68.0, -10.0), ('往5/9号线A岛（3、4站台）', 'Down to island A (3, 4)')),
    ('E4', 'esc', ('B1', 20.0, 10.0, 0), ('B3', 68.0, 10.0), ('往5/9号线B岛（5、6站台）', 'Down to island B (5, 6)')),
    ('T1', 'esc', ('B2', 0.0, -10.0, 180), ('B3', -26.5, -10.0), ('换乘5/9号线A岛', 'Transfer to island A')),
    ('T2', 'esc', ('B2', 0.0, 10.0, 0), ('B3', 26.5, 10.0), ('换乘5/9号线B岛', 'Transfer to island B')),
    ('L1', 'lift', ('B2', 4.9, -8.0, 0), ('B3', 4.9, -8.0), ('无障碍电梯 B2–B3 A岛', 'Lift B2–B3 island A')),
    ('L2', 'lift', ('B1', 4.5, -24.0, 0), ('B2', 4.5, -24.0), ('无障碍电梯 B1–B2', 'Lift B1–B2')),
    ('L3', 'lift', ('G', 58.0, 16.0, 0), ('B1', 58.0, 16.0), ('无障碍电梯 地面–B1（滨江广场）', 'Lift street–B1 (Binjiang Plaza)')),
    ('L4', 'lift', ('B2', -4.9, 8.0, 0), ('B3', -4.9, 8.0), ('无障碍电梯 B2–B3 B岛', 'Lift B2–B3 island B')),
    ('S1', 'bridge', ('B3', -72.0, -6.0, 90), ('B3', -72.0, 6.0), ('A、B岛连通天桥', 'Footbridge, island A–B')),
]

# facilities: (level, x, z, kind, cn, en)
FACILITIES = [
    ('B1', -50, -10, 'tvm', '自助售票机', 'Ticket machines'), ('B1', 50, 10, 'tvm', '自助售票机', 'Ticket machines'),
    ('B1', -54, 13, 'service', '客服中心', 'Customer service'), ('B1', 54, -13, 'service', '客服中心', 'Customer service'),
    ('B1', -45, 1, 'security', '安检', 'Security check'), ('B1', 45, -1, 'security', '安检', 'Security check'),
    ('B1', 26, -20, 'toilet', '卫生间', 'Toilets'), ('B1', 33, -20, 'nursing', '母婴室', 'Nursing room'),
    ('B1', -48, -21, 'shop', '便利店', 'Convenience store'), ('B1', 48, 21, 'shop', '面包房', 'Bakery'),
    ('B1', -58, 6, 'atm', '自助银行', 'ATM'), ('B1', -58, -8, 'police', '警务室', 'Police'),
    ('B1', 58, 6, 'locker', '寄存柜', 'Lockers'), ('B1', 0, -20, 'aed', '急救设备', 'AED / first aid'),
    ('B2', -3.0, 55.0, 'toilet', '卫生间', 'Toilets'), ('B3', 74.0, 10.0, 'toilet', '卫生间', 'Toilets'),
]
GATES = {'W': -40, 'E': 40}

# timetable from this station (minutes after midnight): first, last Mon-Thu & Sun, last Fri-Sat
TIMES = {
    'T2N': (6 * 60 + 9, 23 * 60 + 5, 23 * 60 + 35), 'T2S': (6 * 60 + 2, 23 * 60 + 18, 23 * 60 + 48),
    'T5W': (5 * 60 + 58, 22 * 60 + 51, 23 * 60 + 21), 'T5E': (6 * 60 + 4, 23 * 60 + 12, 23 * 60 + 42),
    'T9E': (6 * 60 + 15, 22 * 60 + 40, 22 * 60 + 40), 'T9W': (6 * 60 + 11, 23 * 60 + 2, 23 * 60 + 32),
}
HEADWAY = {2: ('3.5', '7'), 5: ('4', '8'), 9: ('5', '10')}

# streets above (centre lines and widths) and context
ROADS = [('滨江大道', 'Binjiang Ave', 'x', -59.0, 14.0), ('文澜街', 'Wenlan St', 'x', 62.0, 12.0),
         ('澜湖路', 'Lanhu Rd', 'z', 103.0, 14.0), ('新河路', 'Xinhe Rd', 'z', -103.0, 12.0)]


CAMERA = {'az': -32.0, 'el': 34.0}         # camera south-west of the station, looking north-east and down

def make():
    w = {'exits': copy.deepcopy(EXITS), 'times': dict(TIMES), 'facilities': list(FACILITIES), 'connectors': list(CONNECTORS),
         'tracks': dict(TRACKS), 'islands': dict(ISLANDS), 'true_depth': dict(TRUE_DEPTH), 'notice': EXIT_NOTICE, 'camera': dict(CAMERA)}
    return w


def fmt(t):
    return f'{t // 60:02d}:{t % 60:02d}'
