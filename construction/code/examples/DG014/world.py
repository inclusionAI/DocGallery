"""DG014 world: Geologic map and cross sections of the Corrie Range and Wren Basin (fictional province of Aldmere).

Everything on the sheet comes from this file and from two models built on it:
  terrain.py  - a seeded height field (30 m cells) for the 24 x 18 km map area, with carved drainage;
  geo.py      - a three-dimensional geological model: unit_at(x, y, z) for any point, built from a folded
                stratigraphic stack, the Mallow thrust, two plutons and a dike swarm, two volcanic covers resting
                on old erosion surfaces, the Tamsin Creek normal fault with its basin fill, and surficial deposits.
The map is unit_at() evaluated on the land surface, the cross sections are unit_at() on vertical planes, bedding
symbols are the dip of the folded datum at their stations, and every table row (ages, drill holes, mines) is
placed on the model, so the map, the sections, the symbols and the tables cannot disagree.

Coordinates: x east and y north in metres from the south-west corner of the map; elevations in metres above sea
level.  The province grid (Aldmere Grid, metres) is x + GRID_E0, y + GRID_N0.
Province, survey, people, places, formations and all numbers are fictional.
"""
import copy, math

W_M, H_M = 24000.0, 18000.0
GRID_E0, GRID_N0 = 512000, 4786000
SCALE = 50000

# ------------------------------------------------------------------ map units, youngest first
# code, name, age (as printed in the description heading), group, colour, pattern
UNITS = [
    ('Qal', 'Alluvium', 'Holocene', 'surficial', '#fdf6b5', None),
    ('Qaf', 'Alluvial-fan deposits', 'Holocene and Pleistocene', 'surficial', '#f8e59a', None),
    ('Qt', 'Terrace gravel', 'Pleistocene', 'surficial', '#f0d47c', 'dots'),
    ('Qls', 'Landslide deposits', 'Holocene and Pleistocene', 'surficial', '#ead6a6', 'hachure'),
    ('Qgm', 'Glacial moraine deposits', 'Pleistocene', 'surficial', '#f5e8c6', 'circles'),
    ('Qta', 'Talus', 'Holocene', 'surficial', '#efe3bb', 'triangles'),
    ('Tg', 'Wrenfield Gravel', 'Pliocene', 'basin', '#f3c777', 'dots'),
    ('Tbu', 'Sixmile beds, upper member', 'Miocene', 'basin', '#f7c897', None),
    ('Tbl', 'Sixmile beds, lower member', 'Oligocene', 'basin', '#eeae7f', None),
    ('Tvb', 'Basalt of Ember Mesa', 'Eocene', 'volcanic', '#c06f8f', None),
    ('Tvt', 'Ash-flow tuff of Ember Mesa', 'Eocene', 'volcanic', '#e9aac0', 'vees'),
    ('TKa', 'Aplite and alaskite dikes', 'Paleocene', 'intrusive', '#ff4f4f', None),
    ('Kqm', 'Quartz monzonite of Cairn Peak', 'Late Cretaceous', 'intrusive', '#f394b6', 'crosses'),
    ('Kgd', 'Granodiorite of Tamsin Creek', 'Late Cretaceous', 'intrusive', '#ea6c83', 'crosses'),
    ('Kgdb', 'Hornblende diorite, border phase of the Tamsin Creek pluton', 'Late Cretaceous', 'intrusive', '#c8526b', 'crosses'),
    ('Kev', 'Ember Hills Volcanics', 'Late Cretaceous', 'volcanic', '#b996c6', 'vees'),
    ('Kb', 'Blackwater Formation', 'Upper Cretaceous', 'strata', '#9ec97c', None),
    ('Kk', 'Kettle Formation', 'Lower Cretaceous', 'strata', '#bcdc8f', None),
    ('Jm', 'Marrow Formation', 'Middle and Upper Jurassic', 'strata', '#80d0c4', None),
    ('TRd', 'Dunmore Formation', 'Lower Triassic', 'strata', '#a3d8d9', None),
    ('Pp', 'Penrose Formation', 'Permian', 'strata', '#8bb6d9', None),
    ('PPq', 'Quillan Quartzite', 'Pennsylvanian', 'strata', '#adc9e9', 'dots'),
    ('Mmu', 'Madder Limestone, upper member', 'Upper Mississippian', 'strata', '#7c9dd0', 'bricks'),
    ('Mml', 'Madder Limestone, lower member', 'Lower Mississippian', 'strata', '#97afdc', 'bricks'),
    ('Dj', 'Jessel Dolomite', 'Upper Devonian', 'strata', '#b4a3cf', None),
    ('Cm', 'Marden Limestone', 'Middle and Upper Cambrian', 'strata', '#e3a274', 'bricks'),
    ('Cp', 'Pallis Shale', 'Middle Cambrian', 'strata', '#dbb791', None),
    ('Cf', 'Fenwick Sandstone', 'Middle Cambrian', 'strata', '#cd8d5d', 'dots'),
    ('Yc', 'Corran Formation', 'Middle Proterozoic', 'strata', '#dac6a4', None),
    ('Yq', 'Quarry Quartzite', 'Middle Proterozoic', 'strata', '#eadbbd', 'dots'),
    ('Yl', 'Lessing Argillite', 'Middle Proterozoic', 'strata', '#cab3cb', None),
    ('Xgn', 'Granitic gneiss of Ladder Creek', 'Early Proterozoic and Archean', 'basement', '#c9a08f', 'waves'),
    ('Xam', 'Amphibolite', 'Early Proterozoic and Archean', 'basement', '#7f927a', 'waves'),
]
CODES = [u[0] for u in UNITS]
IDX = {c: i for i, c in enumerate(CODES)}

# the layered sequence, top (youngest) down, with thicknesses in metres (as printed in the descriptions)
STACK = [('Kb', 600), ('Kk', 350), ('Jm', 110), ('TRd', 140), ('Pp', 90), ('PPq', 260), ('Mmu', 220), ('Mml', 200),
         ('Dj', 160), ('Cm', 170), ('Cp', 110), ('Cf', 55), ('Yc', 480), ('Yq', 380), ('Yl', 700)]

# ------------------------------------------------------------------ structure
FOLD = {'trend': 350.0,           # azimuth of fold axes (N. 10 W.)
        'Z0': 3920.0,             # mean elevation of the top of the Blackwater Formation (folded datum)
        'A': 880.0,               # amplitude of the folds
        'wavelength': 7200.0,
        'phase': 10300.0,         # n-coordinate of an anticlinal hinge
        'plunge': 2.6,            # degrees; hinges plunge SSE (datum rises to the NNW)
        'a0': 4000.0,
        'A2': 190.0, 'wavelength2': 2500.0,     # parasitic folds
        'bend': 650.0, 'bend_wl': 5200.0}      # curvature of the fold axes
THRUST = {'name': 'Mallow thrust', 'dip': 25.0, 'dip_az': 80.0, 'z0': 2800.0, 't0': 18100.0, 'slip': 5000.0}
NORMAL = {'name': 'Tamsin Creek fault', 'dip': 60.0, 'dip_az': 260.0, 'f0': 11450.0, 'z0': 1500.0,
          'throw_near': 2600.0, 'throw_grad': 0.22, 'throw_min': 600.0}
PLUTONS = {
    'Kgd': {'name': 'Tamsin Creek pluton', 'cx': 12300.0, 'cy': 5150.0, 'a': 2350.0, 'b': 1650.0, 'az': 60.0, 'zref': 2200.0,
            'flare': 0.30, 'roof': 3350.0, 'rough': 260.0, 'border': 'Kgdb', 'border_w': 210.0},
    'Kqm': {'name': 'Cairn Peak pluton', 'cx': 16250.0, 'cy': 12750.0, 'a': 1750.0, 'b': 1500.0, 'az': 20.0, 'zref': 2800.0,
            'flare': 0.26, 'roof': 3600.0, 'rough': 200.0},
}
# dike swarm: centre x, y, half length, thickness (all metres); trend N. 55 E.
DIKE_TREND = 55.0
DIKES = [(14300, 13900, 1500, 18), (15000, 11200, 1800, 22), (15700, 14600, 1300, 16), (16900, 10600, 1700, 20),
         (17600, 13600, 1600, 24), (18300, 12100, 1400, 15), (14600, 12600, 1100, 14), (16400, 15700, 1200, 18),
         (17900, 15200, 1000, 16)]
KEV = {'region': (17300.0, 7300.0), 'base': 2150.0, 'gx': 0.05, 'gy': -0.03, 'x0': 18000.0, 'y0': 3000.0, 'thick': 520.0, 'paleo': 2200.0}
TV = {'region': (18300.0, 10800.0), 'base': 2468.0, 'gx': 0.012, 'gy': 0.010, 'x0': 18000.0, 'y0': 12000.0, 'tuff': 40.0, 'basalt': 185.0, 'paleo': 1300.0}
TB = {'lower': 300.0, 'gravel_base': 1610.0, 'gravel_min_dist': 3200.0}
XAM = {'scale': 1100.0, 'cut': 0.62}          # amphibolite lenses in the gneiss
# high-angle tear faults across the fold-and-thrust belt (younger than the thrust, older than Kev and the plutons):
# name, a point on the fault, strike, offset along strike of the south-east side (m), length (m)
TEARS = [('Ladder Creek fault', 15600.0, 14400.0, 58.0, 520.0, 9000.0), ('Sallow fault', 13900.0, 9300.0, 63.0, -380.0, 8000.0),
         ('Brann fault', 15200.0, 3900.0, 52.0, 300.0, 7000.0)]


def make():
    w = {'fold': dict(FOLD), 'thrust': dict(THRUST), 'normal': dict(NORMAL),
         'plutons': copy.deepcopy(PLUTONS), 'dikes': list(DIKES), 'tears': list(TEARS)}
    return w


def grid(x, y):
    return GRID_E0 + x, GRID_N0 + y
