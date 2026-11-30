"""Single source of truth for DG083.

Fictional scene: Chengzhou University of Technology (虚构 澄州理工大学), Electrical & Electronic Experiment Teaching
Centre, analog-electronics lab B214.  End-of-term practical exam of the course 模拟电子技术实验, session 3,
Thursday 2026-12-17 14:30-16:00.  Station 17, task card C (two-stage active circuit: non-inverting amplifier with
U1A of a TL072 + unity-gain Sallen-Key low-pass with U1B).  The photo is the examiner's grading record of the
station at 15:58, when the examiner arrived with the clipboard.

Everything drawn on the picture is generated from the objects here: the breadboard netlist (component leads in
holes), every instrument control position, every display, the student's record, the task card and the rubric.
`derive()` recomputes the physically meaningful quantities; `checks()` asserts internal consistency.

Real conventions used (refs/sources.md): TL072 DIP-8 pinout; 5-band resistor colour code (IEC 60062);
capacitor 3-digit code; solderless breadboard strip connectivity; GOS-620 style analog oscilloscope controls
(VOLTS/DIV 5 mV-5 V in 10 steps, VARIABLE with CAL detent fully clockwise, SWP VAR, x10 MAG); EE1641B style
function generator (amplitude display referenced to a matched 50 ohm load, -20/-40 dB attenuators, internal /
external counter); ZX21 rotary decade resistance box (terminals 0 / 0.9 / 9.9 / 99999.9 ohm); unity-gain
Sallen-Key formulas from TI SLOA024.
"""
import cmath
import math
from decimal import Decimal, ROUND_HALF_UP

# ------------------------------------------------------------------------------------------- identity
SCHOOL = "澄州理工大学"
CENTRE = "电工电子实验教学中心"
LAB = "实验楼 B214  模拟电子技术实验室"
COURSE = "模拟电子技术实验"
COURSE_NO = "EE2073"
TERM = "2026—2027 学年第一学期"
EXAM = "期末操作考试"
SESSION = {"no": 3, "date": "2026-12-17", "weekday": "星期四", "start": "14:30", "end": "16:00"}
PHOTO_TIME = "15:58"
STATION = 17
TASK = "C"
STUDENT = {"id": "2024115217", "name": "陆子衿", "class": "电气2402"}
EXAMINER = {"name": "顾闻笙", "role": "主考"}

# ------------------------------------------------------------------------------------------- colour code
DIGIT_COLOURS = ["black", "brown", "red", "orange", "yellow", "green", "blue", "violet", "grey", "white"]
TOL_COLOUR = {"brown": "±1%", "red": "±2%", "gold": "±5%"}
COLOUR_ZH = {"black": "黑", "brown": "棕", "red": "红", "orange": "橙", "yellow": "黄", "green": "绿",
             "blue": "蓝", "violet": "紫", "grey": "灰", "white": "白", "gold": "金", "silver": "银"}


def bands5(ohms):
    """5-band code (3 significant digits, multiplier, tolerance brown) for an E96/E24 value."""
    d = Decimal(ohms)
    exp = d.adjusted() - 2                       # three significant digits
    sig = int((d / (Decimal(10) ** exp)).to_integral_value(ROUND_HALF_UP))
    assert 100 <= sig <= 999 and Decimal(sig) * (Decimal(10) ** exp) == d, ohms
    s = str(sig)
    return [DIGIT_COLOURS[int(s[0])], DIGIT_COLOURS[int(s[1])], DIGIT_COLOURS[int(s[2])],
            DIGIT_COLOURS[exp] if exp >= 0 else {-1: "gold", -2: "silver"}[exp], "brown"]


def read_bands(bands):
    """Inverse of bands5 (reading from the end away from the wider-spaced tolerance band)."""
    sig = int("".join(str(DIGIT_COLOURS.index(c)) for c in bands[:3]))
    mul = bands[3]
    e = DIGIT_COLOURS.index(mul) if mul in DIGIT_COLOURS else {"gold": -1, "silver": -2}[mul]
    return Decimal(sig) * (Decimal(10) ** e)


def cap_code(farads_pf):
    """3-digit EIA code from capacitance in pF (e.g. 22000 pF -> '223')."""
    d = Decimal(farads_pf)
    exp = d.adjusted() - 1
    sig = int(d / (Decimal(10) ** exp))
    return f"{sig}{exp}"


def read_cap_code(code):
    return Decimal(int(code[:2])) * (Decimal(10) ** int(code[2]))       # pF


def fmt_ohm(v):
    v = Decimal(v)
    if v >= 1000:
        k = v / 1000
        s = format(k.normalize(), "f")
        return s + "k"
    return format(v.normalize(), "f")


# ------------------------------------------------------------------------------------------- task card (design)
DESIGN = {
    "Rf": Decimal(33000), "Rg": Decimal(10000), "Rp": Decimal(100000), "Cin_pF": Decimal(1000000),
    "R2": Decimal(15000), "C1_pF": Decimal(22000), "C2_pF": Decimal(10000),
    "f0_target": Decimal(1000), "Vs": Decimal("12.0"), "I_limit": Decimal("0.10"), "Ui_pp": Decimal("0.800"),
}


def r1_for(f0, R2, C1_pF, C2_pF):
    C1 = float(C1_pF) * 1e-12
    C2 = float(C2_pF) * 1e-12
    return 1.0 / ((2 * math.pi * float(f0)) ** 2 * float(R2) * C1 * C2)


R1_DESIGN = Decimal(str(r1_for(DESIGN["f0_target"], DESIGN["R2"], DESIGN["C1_pF"], DESIGN["C2_pF"]))).quantize(
    Decimal("0.1"), ROUND_HALF_UP)                                                       # 7675.8

# ------------------------------------------------------------------------------------------- breadboard
# 830-point board.  Columns 1..63 left->right as seen from the student (and the camera).  Rows a..e = far half,
# f..j = near half; each column a-e is one strip, f-j another.  Four rails run along the long edges:
#   far side : "T+" (outermost, red line)  and "T-" (blue line)      near side: "B+" (red line) and "B-" (outermost, blue)
# Rail holes are grouped in fives; rail hole index k corresponds to the x position of column COL_OF_RAIL(k).
ROWS = "abcdefghij"
RAILS = ["T+", "T-", "B+", "B-"]
RAIL_NET = {"T+": "+12V", "T-": "GND", "B+": "GND", "B-": "-12V"}     # how the student wired the rails


def strip_of(hole):
    """'a30' -> ('S', 30, 'top'); 'T+:12' -> ('R','T+')."""
    if ":" in hole:
        return ("R", hole.split(":")[0])
    r, c = hole[0], int(hole[1:])
    return ("S", c, "top" if r in "abcde" else "bot")


# U1 TL072CP straddles the centre channel at columns 22-25, notch towards column 21 (left).
# Viewed from above with the notch on the left, pin 1 is lower-left: pins 1-4 run left->right in row f,
# pins 5-8 run right->left in row e.
IC_COL0 = 22
IC_PINS = {1: "f22", 2: "f23", 3: "f24", 4: "f25", 5: "e25", 6: "e24", 7: "e23", 8: "e22"}
TL072_PINS = {1: "1OUT", 2: "1IN-", 3: "1IN+", 4: "VCC-", 5: "2IN+", 6: "2IN-", 7: "2OUT", 8: "VCC+"}


def rail_hole_exists(col):
    """Rail holes come in groups of five aligned with columns 3-7, 9-13, ..., 57-61 (one-pitch gaps)."""
    return 3 <= col <= 61 and (col - 3) % 6 != 5


# Components actually inserted (as built by the student).  value: ohms or pF; marking printed / colour bands.
# 'leads' are the two holes.  All parts are pushed flat onto the board (bands / codes face up).
COMPONENTS = [
    # stage A (U1A non-inverting amplifier)
    {"ref": "Rf", "kind": "R", "value": Decimal(39000), "leads": ["g23", "g15"]},
    {"ref": "Rg", "kind": "R", "value": Decimal(10000), "leads": ["i23", "B+:23"]},
    {"ref": "Rp", "kind": "R", "value": Decimal(100000), "leads": ["i30", "B+:31"]},
    {"ref": "Cin", "kind": "C", "value_pF": Decimal(1000000), "mark": "105", "body": "yellow", "leads": ["h30", "h36"]},
    # stage B (U1B unity-gain Sallen-Key).  The student swapped C1 and C2: the 103 sits in the C1 position
    # (node X -> OUT B) and the 223 in the C2 position (IN+ B -> GND).
    {"ref": "R2", "kind": "R", "value": Decimal(15000), "leads": ["b30", "b34"]},
    {"ref": "C1", "kind": "C", "value_pF": Decimal(10000), "mark": "103", "body": "blue", "leads": ["c34", "c40"]},
    {"ref": "C2", "kind": "C", "value_pF": Decimal(22000), "mark": "223", "body": "blue", "leads": ["a30", "T-:30"]},
    # supply decoupling, 100 nF
    {"ref": "C3", "kind": "C", "value_pF": Decimal(100000), "mark": "104", "body": "yellow", "leads": ["T+:15", "T-:15"]},
    {"ref": "C4", "kind": "C", "value_pF": Decimal(100000), "mark": "104", "body": "yellow", "leads": ["B+:9", "B-:9"]},
]

# Jumper wires (colour, two holes).  Insulated solid wires laid flat.
JUMPERS = [
    {"id": "W1", "colour": "red", "holes": ["a22", "T+:21"]},        # pin 8 -> +12 V rail
    {"id": "W2", "colour": "blue", "holes": ["j25", "B-:25"]},       # pin 4 -> -12 V rail
    {"id": "W3", "colour": "yellow", "holes": ["j22", "j15"]},       # pin 1 (OUT A) -> column 15
    {"id": "W4", "colour": "green", "holes": ["b23", "b24"]},        # pin 7 -> pin 6 (follower)
    {"id": "W7", "colour": "orange", "holes": ["d23", "d40"]},       # pin 7 (OUT B) -> column 40
    {"id": "W9", "colour": "white", "holes": ["g24", "g30"]},        # pin 3 (IN+ A) -> column 30
    {"id": "W10", "colour": "violet", "holes": ["c25", "c30"]},      # pin 5 (IN+ B) -> column 30 (far half)
    {"id": "W8", "colour": "white", "holes": ["g36", "g44"]},        # input node -> column 44
    {"id": "W11", "colour": "yellow", "holes": ["h22", "h28"]},      # pin 1 (OUT A) -> column 28 (tap for R1)
    {"id": "W5", "colour": "black", "holes": ["T-:7", "B+:7"]},    # far GND rail <-> near GND rail
]
# Short bare-ended wire stubs standing in holes, used as clip / hook points.
STUBS = [
    {"id": "TP_IN", "hole": "i36"}, {"id": "TP_IN2", "hole": "j44"},
    {"id": "TP_OUT", "hole": "a40"}, {"id": "TP_X", "hole": "a34"}, {"id": "TP_N1", "hole": "i28"},
    {"id": "TP_G1", "hole": "B+:39"}, {"id": "TP_G1b", "hole": "B+:41"}, {"id": "TP_G2", "hole": "T-:45"},
    {"id": "TP_G3", "hole": "B+:19"},
    {"id": "TP_VP", "hole": "T+:3"}, {"id": "TP_GND", "hole": "T-:11"}, {"id": "TP_VN", "hole": "B-:3"},
]
# Off-board connections (instrument leads), each from an instrument terminal to a stub (or another terminal).
LEADS = [
    {"id": "PS+", "from": "PSU.CH1+", "to": "TP_VP", "colour": "red"},
    {"id": "PSG", "from": "PSU.COM", "to": "TP_GND", "colour": "black"},
    {"id": "PS-", "from": "PSU.CH2-", "to": "TP_VN", "colour": "blue"},
    {"id": "GEN+", "from": "FG.OUT", "to": "TP_IN2", "colour": "red"},
    {"id": "GENG", "from": "FG.OUT.gnd", "to": "TP_G1b", "colour": "black"},
    {"id": "RB0", "from": "RB.0", "to": "TP_N1", "colour": "black"},
    {"id": "RB9", "from": "RB.99999.9", "to": "TP_X", "colour": "red"},
    {"id": "P1", "from": "OS.CH1", "to": "TP_IN", "colour": "probe", "gnd": "TP_G1"},
    {"id": "P2", "from": "OS.CH2", "to": "TP_OUT", "colour": "probe", "gnd": "TP_G2"},
    {"id": "DM+", "from": "DMM.VOHM", "to": "RB.0", "colour": "red"},          # clipped onto the decade box '0' post
    {"id": "DM-", "from": "DMM.COM", "to": "TP_G3", "colour": "black"},
    {"id": "CNT", "from": "FG.COUNTER_IN", "to": "OS.CAL", "colour": "black_bnc"},
]
STUB_HOLE = {s["id"]: s["hole"] for s in STUBS}


def all_holes():
    """Every hole in use -> what occupies it (for occupancy / rail-gap checks)."""
    use = []
    for p, h in IC_PINS.items():
        use.append((h, f"U1.{p}"))
    for c in COMPONENTS:
        for h in c["leads"]:
            use.append((h, c["ref"]))
    for j in JUMPERS:
        for h in j["holes"]:
            use.append((h, j["id"]))
    for s in STUBS:
        use.append((s["hole"], s["id"]))
    return use


def netlist():
    """Union-find over strips, rails, jumpers, stubs -> net name for every hole/strip."""
    parent = {}

    def key(h):
        s = strip_of(h)
        return ("R", RAIL_NET[s[1]]) if s[0] == "R" else s

    def find(k):
        parent.setdefault(k, k)
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for j in JUMPERS:
        union(key(j["holes"][0]), key(j["holes"][1]))
    for s in STUBS:
        find(key(s["hole"]))
    for p in IC_PINS.values():
        find(key(p))
    return key, find


def node_of(hole):
    key, find = netlist()
    return find(key(hole))


def named_nets():
    key, find = netlist()
    names = {
        find(("R", "+12V")): "+12V", find(("R", "-12V")): "-12V", find(("R", "GND")): "GND",
        find(key(IC_PINS[1])): "N1(OUT A)", find(key(IC_PINS[2])): "N2(IN- A)",
        find(key(IC_PINS[3])): "N3(IN+ A)", find(key(IC_PINS[5])): "Y(IN+ B)", find(key(IC_PINS[7])): "N7(OUT B)",
        find(key(STUB_HOLE["TP_IN"])): "IN", find(key(STUB_HOLE["TP_X"])): "X",
    }
    return names, key, find


# ------------------------------------------------------------------------------------------- instruments
# Oscilloscope (fictional LGE OS-6202, GOS-620 conventions)
VOLTS_DIV = ["5mV", "10mV", "20mV", "50mV", ".1V", ".2V", ".5V", "1V", "2V", "5V"]
VOLTS_DIV_V = [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5]
TIME_DIV = ["0.5s", "0.2s", "0.1s", "50ms", "20ms", "10ms", "5ms", "2ms", "1ms", ".5ms", ".2ms", ".1ms",
            "50µs", "20µs", "10µs", "5µs", "2µs", "1µs", ".5µs", ".2µs"]
TIME_DIV_S = [0.5, 0.2, 0.1, 0.05, 0.02, 0.01, 0.005, 0.002, 0.001, 0.0005, 0.0002, 0.0001,
              50e-6, 20e-6, 10e-6, 5e-6, 2e-6, 1e-6, 0.5e-6, 0.2e-6]
SCOPE = {
    "model": "OS-6202", "maker": "岚光电子 LGE", "bandwidth": "20MHz",
    "ch1": {"volts_div": ".1V", "variable": "uncal", "variable_angle": -150, "variable_factor": 2.0,
            "coupling": "AC", "position_div": 2.0, "probe": "x1"},
    "ch2": {"volts_div": "50mV", "variable": "CAL", "variable_angle": 0, "variable_factor": 1.0,
            "coupling": "AC", "position_div": -2.0, "probe": "x10"},
    "vert_mode": "DUAL", "alt_chop": "ALT", "ch2_inv": False,
    "time_div": "2ms", "swp_var": "CAL", "x10_mag": True,
    "trig": {"source": "CH1", "coupling": "AC", "slope": "+", "mode": "AUTO", "trig_alt": False},
    "xy": False, "cal": "2Vp-p 1kHz",
}
# Function generator (fictional LGE FG-1641C, EE1641B conventions)
GEN = {
    "model": "FG-1641C", "maker": "岚光电子 LGE",
    "true_freq": Decimal(1250), "waveform": "sine", "band": "2k",            # bands: 2,20,200,2k,20k,200k,2M
    "amp_display": Decimal("4.00"), "amp_unit": "Vp-p", "att_20": True, "att_40": False,
    "counter_mode": "EXT", "ext_display": "1.0000", "ext_unit": "kHz",         # counting the scope's CAL output
    "offset": "off", "symmetry": "off",
}
GEN_BANDS = ["2", "20", "200", "2k", "20k", "200k", "2M"]
GEN_BAND_RANGE = {"2": (0.2, 2), "20": (2, 20), "200": (20, 200), "2k": (200, 2000), "20k": (2000, 20000),
                  "200k": (20000, 200000), "2M": (200000, 2000000)}
GEN_STICKER = ["本台信号源幅度显示值为接 50 Ω 匹配负载时的输出峰峰值；",
               "接高阻负载（输入电阻 ≫ 50 Ω）时，实际输出约为显示值的 2 倍。",
               "按下 −20 dB 键实际输出再 ×0.1；按下 −40 dB 键再 ×0.01；两键同按为 −60 dB。",
               "“外测”灯亮时频率窗显示的是外测输入端信号的频率。"]
# DC supply (fictional LGE PS-3302D)
PSU = {"model": "PS-3302D", "mode": "SERIES-TRACK", "ch1_v": "12.0", "ch1_a": "0.004", "ch2_v": "12.0",
       "ch2_a": "0.004", "cc1": False, "cc2": False, "output_on": True}
# Decade box (ZX21a), dial readings ×10000 ×1000 ×100 ×10 ×1 ×0.1 ; leads on terminals 0 and 99999.9
DECADE = {"dials": [0, 7, 6, 2, 5, 8], "mult": ["×10000", "×1000", "×100", "×10", "×1", "×0.1"],
          "terminals_used": ["0", "99999.9Ω"]}
# DMM (fictional 衡准 HZ-89T true-RMS, 4½ digits)
DMM = {"model": "HZ-89T", "function": "V~", "range": "2V"}

# ------------------------------------------------------------------------------------------- student record
RECORD = {
    "r1_calc": "7675.8", "r1_box": "7675.8",
    "rows": [  # f = 100 Hz part
        {"q": "Ui", "ch": "CH1", "div": "4.0", "vdiv": "0.2V", "probe": "×1", "pp": "0.80V"},
        {"q": "Uo1", "ch": "CH2", "div": "3.9", "vdiv": "1V", "probe": "×1", "pp": "3.9V"},
        {"q": "Uo", "ch": "CH2", "div": "3.8", "vdiv": "1V", "probe": "×1", "pp": "3.8V"},
    ],
    "au1": "4.88", "au": "4.75",
    "f0_meas": "1.00kHz", "uo_f0": "1.3V", "fh": "620Hz",
    "dmm_item": "Uo1 有效值", "dmm_val": "1.386V", "dmm_pp": "3.92V",
    "conclusion": "Au1 实测 4.88，比理论 4.3 大约 13%，可能是电阻误差。",
}

# ------------------------------------------------------------------------------------------- organizer
# Shared parts box (每 4 个考位共用).  bin label -> list of actual values (ohms) lying in that bin.
ORGANIZER = [
    ("1k", [1000, 1000, 1000]), ("2.2k", [2200, 2200, 2200, 2200]), ("3.3k", [3300, 3300, 33000]),
    ("4.7k", [4700, 4700, 4700]), ("10k", [10000, 10000, 10000, 1000]), ("15k", [15000, 15000, 15000]),
    ("22k", [22000, 22000, 22000, 22000]), ("33k", [33000, 39000, 33000, 39000]), ("39k", [39000, 39000]),
    ("47k", [47000, 47000, 4700]), ("100k", [100000, 100000, 100000]), ("220k", [220000, 220000, 220000]),
]
CAP_BINS = [("103", 6), ("223", 5), ("104", 7), ("105", 4)]

# ------------------------------------------------------------------------------------------- rubric (examiner)
RUBRIC = [
    ("一、电路搭接（30 分）", [
        "1. 元件核对：Rf、Rg、Rp、Cin、R2、C1、C2 共 7 件，按实物色环/标印读出的标称值与题签不符的，每件扣 4 分；两件互换位置的，各计 1 件。",
        "2. 电阻箱：交卷时电阻箱示值与记录表“电阻箱示值”不一致，扣 4 分；记录表 R1 计算值与按题签公式（f0 = 1.00 kHz）算得值相差超过 1 Ω，扣 4 分。",
        "3. 电源：U1 第 8 脚未接 +12 V 或第 4 脚未接 −12 V，本大项 30 分全扣。",
    ]),
    ("二、仪器使用（20 分）", [
        "4. 示波器 CH1 VARIABLE、CH2 VARIABLE、SWP VAR 三处应置 CAL（顺时针到底），交卷时每一处未置 CAL 扣 3 分。",
        "5. 探头衰减开关（×1/×10）与记录表该通道最后一行“探头”栏不一致，每路扣 4 分。",
        "6. 信号源频率窗应为“内测”；交卷时处于“外测”扣 2 分。",
        "7. 万用表功能档与记录表“万用表测量项目”不符扣 3 分。",
    ]),
    ("三、测量数据（40 分）", [
        "8. 记录表中 Ui、Uo1、Uo、Au1、Au、f0、Uo(f0)、fH 共 8 个数据：考官按交卷时实物元件标称值、电阻箱示值和 Ui = 800 mVpp 计算复核值（忽略 Cin、Rp 及运放非理想因素），与复核值相对偏差不超过 10% 的每个得 5 分。",
    ]),
    ("四、结论与安全（10 分）", [
        "9. 结论栏写出增益误差及原因得 4 分；安全操作 6 分，违规由考官现场记录扣分。",
    ]),
]
EXAMINER_SHEET = [   # previously graded stations on the same clipboard sheet
    {"station": 15, "id": "2024115203", "name": "邵忆宁", "task": "A", "s": [30, 17, 35, 10], "time": "15:31"},
    {"station": 16, "id": "2024115210", "name": "韩栩", "task": "B", "s": [26, 20, 30, 8], "time": "15:44"},
    {"station": 17, "id": "2024115217", "name": "陆子衿", "task": "C", "s": None, "time": ""},
    {"station": 18, "id": "2024115224", "name": "温以澈", "task": "A", "s": None, "time": ""},
]


# ------------------------------------------------------------------------------------------- physics
def decade_value():
    w = [Decimal(10000), Decimal(1000), Decimal(100), Decimal(10), Decimal(1), Decimal("0.1")]
    return sum(Decimal(d) * m for d, m in zip(DECADE["dials"], w))


def comp(ref):
    return next(c for c in COMPONENTS if c["ref"] == ref)


def stage2(R1, R2, C1_pF, C2_pF):
    C1 = float(C1_pF) * 1e-12
    C2 = float(C2_pF) * 1e-12
    R1, R2 = float(R1), float(R2)
    f0 = 1 / (2 * math.pi * math.sqrt(R1 * R2 * C1 * C2))
    Q = math.sqrt(R1 * R2 * C1 * C2) / (C2 * (R1 + R2))
    return f0, Q


def H2(f, f0, Q):
    x = f / f0
    return 1 / complex(1 - x * x, x / Q)


def derive():
    R1 = decade_value()
    Rf, Rg = comp("Rf")["value"], comp("Rg")["value"]
    # which physical capacitor is C1 (node X -> OUT B) and which is C2 (Y -> GND) is decided by the netlist
    names, key, find = named_nets()
    nets = {c["ref"]: tuple(sorted(names.get(find(key(h)), str(find(key(h)))) for h in c["leads"]))
            for c in COMPONENTS}
    c_fb = next(c for c in COMPONENTS if c["kind"] == "C" and set(nets[c["ref"]]) == {"X", "N7(OUT B)"})
    c_gnd = next(c for c in COMPONENTS if c["kind"] == "C" and set(nets[c["ref"]]) == {"Y(IN+ B)", "GND"})
    f0, Q = stage2(R1, comp("R2")["value"], c_fb["value_pF"], c_gnd["value_pF"])
    au1 = 1 + Rf / Rg
    ui_pp = 2 * GEN["amp_display"] * (Decimal("0.1") if GEN["att_20"] else 1) * (Decimal("0.01") if GEN["att_40"] else 1)
    uo1_pp = ui_pp * au1
    f = float(GEN["true_freq"])
    h = H2(f, f0, Q)
    uo_pp = float(uo1_pp) * abs(h)
    phase = math.degrees(cmath.phase(h))                       # output lags (negative)
    dmm_rms = float(uo1_pp) / (2 * math.sqrt(2))
    # f = 100 Hz values (for rubric item 8)
    h100 = abs(H2(100, f0, Q))
    hf0 = abs(H2(f0, f0, Q))
    # fH: |H(f)| = 0.707 * |H(100)|  (bisection above 100 Hz)
    target = 0.707 * h100
    lo, hi = 100.0, 20000.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if abs(H2(mid, f0, Q)) > target:
            lo = mid
        else:
            hi = mid
    fH = (lo + hi) / 2
    # design (task-card) values
    f0d, Qd = stage2(R1_DESIGN, DESIGN["R2"], DESIGN["C1_pF"], DESIGN["C2_pF"])
    ch1_vdiv = VOLTS_DIV_V[VOLTS_DIV.index(SCOPE["ch1"]["volts_div"])] * (10 if SCOPE["ch1"]["probe"] == "x10" else 1)
    ch2_vdiv = VOLTS_DIV_V[VOLTS_DIV.index(SCOPE["ch2"]["volts_div"])] * (10 if SCOPE["ch2"]["probe"] == "x10" else 1)
    tdiv = TIME_DIV_S[TIME_DIV.index(SCOPE["time_div"])] / (10 if SCOPE["x10_mag"] else 1)
    return {
        "R1": R1, "Rf": Rf, "Rg": Rg, "au1": au1, "C1_actual_pF": c_fb["value_pF"], "C2_actual_pF": c_gnd["value_pF"],
        "f0": f0, "Q": Q, "f0_design": f0d, "Q_design": Qd, "R1_design": R1_DESIGN,
        "ui_pp": ui_pp, "uo1_pp": uo1_pp, "uo_pp_now": uo_pp, "phase_now_deg": phase, "dmm_rms": dmm_rms,
        "uo_100": float(uo1_pp) * h100, "au_100": float(au1) * h100, "uo_f0": float(uo1_pp) * hf0, "fH": fH,
        "ch1_div_pp": float(ui_pp) / (VOLTS_DIV_V[VOLTS_DIV.index(SCOPE["ch1"]["volts_div"])] * SCOPE["ch1"]["variable_factor"]),
        "ch2_div_pp": uo_pp / ch2_vdiv, "ch2_eff_vdiv": ch2_vdiv, "ch1_eff_vdiv_cal": ch1_vdiv,
        "t_div_eff": tdiv, "period_div": 1 / f / tdiv, "nets": nets,
    }


def dmm_display():
    d = derive()
    return f"{Decimal(str(d['dmm_rms'])).quantize(Decimal('0.0001'), ROUND_HALF_UP)}"


def checks():
    d = derive()
    names, key, find = named_nets()
    # stage A topology
    n = d["nets"]
    assert set(n["Rf"]) == {"N2(IN- A)", "N1(OUT A)"}, n["Rf"]
    assert set(n["Rg"]) == {"N2(IN- A)", "GND"}, n["Rg"]
    assert set(n["Rp"]) == {"N3(IN+ A)", "GND"}, n["Rp"]
    assert set(n["Cin"]) == {"N3(IN+ A)", "IN"}, n["Cin"]
    assert set(n["R2"]) == {"X", "Y(IN+ B)"}, n["R2"]
    assert set(n["C3"]) == {"+12V", "GND"} and set(n["C4"]) == {"GND", "-12V"}
    # power pins
    assert names[find(key(IC_PINS[8]))] == "+12V" and names[find(key(IC_PINS[4]))] == "-12V"
    # follower: pin 6 tied to pin 7
    assert find(key(IC_PINS[6])) == find(key(IC_PINS[7]))
    # stubs land on the intended nets
    want = {"TP_IN": "IN", "TP_IN2": "IN", "TP_OUT": "N7(OUT B)", "TP_X": "X", "TP_N1": "N1(OUT A)",
            "TP_G1": "GND", "TP_G1b": "GND", "TP_G2": "GND", "TP_G3": "GND",
            "TP_VP": "+12V", "TP_GND": "GND", "TP_VN": "-12V"}
    for sid, net in want.items():
        assert names.get(find(key(STUB_HOLE[sid]))) == net, (sid, names.get(find(key(STUB_HOLE[sid]))))
    # hole occupancy: one lead per hole, rail holes exist, strip holes in range
    use = all_holes()
    holes = [h for h, _ in use]
    dup = {h for h in holes if holes.count(h) > 1}
    assert not dup, dup
    for h, who in use:
        if ":" in h:
            assert rail_hole_exists(int(h.split(":")[1])), (h, who)
        else:
            assert h[0] in ROWS and 1 <= int(h[1:]) <= 63, (h, who)
    # distinct nets for distinct names
    assert len(set(names.keys())) == len(names)
    # values
    assert d["R1"] == Decimal("7625.8") and R1_DESIGN == Decimal("7675.8")
    assert d["au1"] == Decimal("4.9") and d["ui_pp"] == Decimal("0.800") and d["uo1_pp"] == Decimal("3.9200")
    # scope geometry must land on graticule marks
    assert abs(d["ch1_div_pp"] - 4.0) < 1e-9, d["ch1_div_pp"]
    assert abs(d["period_div"] - 4.0) < 1e-9, d["period_div"]
    lo, hi = GEN_BAND_RANGE[GEN["band"]]
    assert lo <= float(GEN["true_freq"]) <= hi
    assert dmm_display() == "1.3859"
    # every colour code round-trips and tolerance band is brown
    for c in COMPONENTS:
        if c["kind"] == "R":
            assert read_bands(bands5(c["value"])) == c["value"]
    for c in COMPONENTS:
        if c["kind"].startswith("C"):
            assert read_cap_code(c["mark"].split("\n")[0][:3]) == c["value_pF"], c
    # student record self-consistency with what they would have seen
    assert RECORD["r1_calc"] == str(R1_DESIGN)
    return d
