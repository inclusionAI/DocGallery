"""DG004的两套求解程序、逐步解析与多跳节点。公开题文及作答规则由数据集读取。"""


from decimal import Decimal
from . import world as W
from . import text as T


PH = {1: '一期', 2: '二期', 3: '三期'}
CUT = '“两遗迹重叠处的堆积归打破者”'


def start(f):
    t = W.TYPES.get(f[3]) if f[3] else None
    return t[3][0] if t and t[3] else None


def finds_of(w, units):
    return [f for f in w['finds'] if W.BELONGS.get(f[1], f[1]) in units and start(f) is not None]


def solve(w):
    out = {}
    lt = W.later_than(w)
    # Q1
    chain = {'H21'} | lt['H21']
    fs = finds_of(w, chain)
    best = max(start(f) for f in fs)
    top = [f for f in fs if start(f) == best]
    assert len(top) == 1, top
    f = top[0]
    path = sorted(chain - {'H21'})
    out['Q1'] = {'answer': {'最早期别': best, '决定器物': f[0]}, 'trace': {'earlier_units': path, 'finds': [(x[0], start(x)) for x in fs]},
                 'reasoning': (("15日日记判断“H22打破H21”，但这句已被划去并注“见16日更正”；16日横向解剖确认H21打破H22。" if not w['day3_confirms_old'] else
                                "15日判断H22打破H21，16日横向解剖确认H22打破H21，与15日一致。")
                               + f"按日记，H21早于③层、晚于{'、'.join(path)}（{'H21打破H22，H22又打破F4，' if 'H22' in path else ''}各坑都打破④层）。"
                               "简表规定：单位不早于其中流行期起始最晚的器物，也不早于它打破、叠压的单位。逐件看这些单位里能断代的器物："
                               + '；'.join(f"{x[0]}（{W.TYPES[x[3]][0]}{W.TYPES[x[3]][1]}，{PH[start(x)]}起）" for x in fs)
                               + f"。暂编H21:3的鼎足16日已改编为H22:3。起始最晚的是{f[0]}，为{PH[best]}，所以H21最早只能是{PH[best]}。")}
    # Q2
    def actual(x, y):
        hits = [u for u in W.SHAPES if W.inside(W.SHAPES[u], x, y)]
        best_u = [u for u in hits if not any(W.BELONGS.get(u, u) in lt.get(W.BELONGS.get(v, v), set()) for v in hits if v != u)]
        sub = [u for u in best_u if u in W.BELONGS]
        return (sub or best_u)[0], hits
    bad = []
    for f in w['finds']:
        if f[8]:
            u, hits = actual(f[4], f[5])
            if u != f[1]:
                bad.append((f[0], u, hits))
    assert len(bad) == 1, bad
    out['Q2'] = {'answer': {'小件': bad[0][0], '图上单位': bad[0][1]}, 'trace': bad,
                 'reasoning': (f"逐一看平面图上的小件点：{bad[0][0]} 登记为 {W.find(w, bad[0][0])[1]}，图上的点却在 {'、'.join(bad[0][2])} 的边线范围内重叠处。"
                               f"按页脚规程{CUT}，{bad[0][1]} 打破 F4（图上该处 F4 的边线未画），所以这一点属于 {bad[0][1]}。其余小件都落在各自登记的遗迹之内。")}
    # Q3
    h21 = [a - b for a, b in zip(W.SHERDS['H21'], w['bag2'])]
    h22 = [a + b for a, b in zip(W.SHERDS['H22'], w['bag2'])]
    pct = round(100 * (h22[0] + h22[1]) / sum(h22), 1)
    out['Q3'] = {'answer': {'H22夹砂陶占比': pct, 'H21合计': sum(h21)}, 'trace': {'H21': h21, 'H22': h22},
                 'reasoning': (f"表中H21为{W.SHERDS['H21']}（合计{sum(W.SHERDS['H21'])}），H22为{W.SHERDS['H22']}（合计{sum(W.SHERDS['H22'])}），顺序为夹砂灰、夹砂红、泥质灰、泥质黑。"
                               f"更正说明：袋2（{w['bag2']}）在表中仍算在H21，应移到H22。移后H21为{h21}，合计{sum(h21)}；H22为{h22}，合计{sum(h22)}，"
                               f"其中夹砂陶{h22[0]}＋{h22[1]}＝{h22[0] + h22[1]}片，占{h22[0] + h22[1]}/{sum(h22)}＝{pct}%。")}
    # Q4
    rows = []
    for u in sorted(W.RECORDS):
        day, done = W.RECORDS[u]
        if day is None:
            continue
        miss = [i for i in W.RECORD_ITEMS if i not in done]
        if miss:
            rows.append({'遗迹': u, '缺项': miss})
    out['Q4'] = {'answer': rows, 'trace': W.RECORDS,
                 'reasoning': ("已清理完毕的有：H23（14日）、M7（15日）、H21和H22（16日）；F4到16日仍“尚未清理完”，不计。"
                               "H23：14日照相、画入总平面图，15日补画剖面图，16日补填登记表，齐全。M7：15日照相、画墓葬平面图、填墓葬登记表，剖面16日画在北壁剖面中，齐全。"
                               "H21：16日平面（总平面图补全）、剖面图P5、登记表已填，但天色已暗，照相留待明早，照相记录里也没有H21清理完毕的照片。"
                               "H22：16日照相P0512-22至24、平面、剖面P5都有，登记表未填。")}
    # Q5
    elev = round(W.CORNERS['西北'] - W.M7_BOTTOM / 100, 2)
    layers = set()
    for x in range(272, 339, 4):
        b34, b45 = W.section_depth(w, '③/④', x), W.section_depth(w, '④/⑤', x)
        layers.add('生土' if W.M7_BOTTOM > b45 else '④层' if W.M7_BOTTOM > b34 else '③层')
    assert len(layers) == 1, layers
    lay = layers.pop()
    b45 = W.section_depth(w, '④/⑤', 305)
    ne = round(W.CORNERS['东北'] - elev, 2)
    out['Q5'] = {'answer': {'墓底高程': elev, '东北角起算深度': ne, '墓底所在层': lay}, 'trace': {'④/⑤ at 305': b45},
                 'reasoning': (f"14日测得西北角地表高程{W.CORNERS['西北']:.2f}米，并说明本方深度一律从西北角地表起算；15日记M7墓底距地表{W.M7_BOTTOM / 100:.2f}米，"
                               f"所以墓底高程为{W.CORNERS['西北']:.2f}−{W.M7_BOTTOM / 100:.2f}＝{elev:.2f}米。改从东北角起算：东北角地表高程{W.CORNERS['东北']:.2f}米，"
                               f"墓底深度应记为{W.CORNERS['东北']:.2f}−{elev:.2f}＝{ne:.2f}米。剖面图上M7一带④层与⑤生土的界线深约{b45 / 100:.2f}米，"
                               f"墓底（{W.M7_BOTTOM / 100:.2f}米）在这条线{'之下，已挖入生土' if lay == '生土' else '之上，仍在④层中'}。")}
    # Q6
    late = [d for d in W.DIRECTIVES if d[2] and d[3] and d[3] > d[2]]
    assert len(late) == 1
    d = late[0]
    assert d[0] == '北壁剖面图'
    length, width, top, bottom = (Decimal('1.20'), Decimal('0.70'), Decimal(W.M7_TOP) / 100, Decimal(W.M7_BOTTOM) / 100)
    volume = f'{length * width * (bottom - top):.4f}'
    out['Q6'] = {'answer': {'volume_m3': volume},
                 'trace': {'directives': W.DIRECTIVES, 'overdue': d[0], 'actual_day': d[3], 'pit': 'M7',
                           'length_m': str(length), 'width_m': str(width), 'top_depth_m': str(top),
                           'bottom_depth_m': str(bottom)},
                 'reasoning': ("14日红笔意见三条：H23过筛并取土样两袋（无时限，15日补取第2袋）；F4居住面暂不下挖（无时限，一直未挖）；北壁剖面图须于15日收工前画完。"
                               "15日意见：明日（16日）在两坑相接处横向解剖，16日上午已完成。北壁剖面图15日因雨未画，16日下午才画，逾期一天。"
                               f"该图内画有M7墓坑；15日日记给出探方内长{length}米、宽{width}米、墓口深{top}米、墓底深{bottom}米。"
                               f"理想化几何体积＝{length}×{width}×({bottom}−{top})＝{volume}立方米；这不是日记中约1.1立方米的当日总出土工作量。")}
    return out


def solve_alt(w):
    res = {}
    # Q1: fixed-point iteration over direct relations
    e = {}
    arg = {}
    units = set(W.SHAPES) | {'①', '②', '③', '④'}
    for u in units:
        own = [f for f in w['finds'] if W.BELONGS.get(f[1], f[1]) == u and start(f)]
        if own:
            m = max(start(f) for f in own)
            e[u], arg[u] = m, [f[0] for f in own if start(f) == m]
        else:
            e[u], arg[u] = 0, []
    changed = True
    while changed:
        changed = False
        for a, b in w['relations']:
            if e.get(b, 0) > e.get(a, 0):
                e[a], arg[a] = e[b], list(arg[b])
                changed = True
            elif e.get(b, 0) == e.get(a, 0) and e[a] and set(arg[b]) - set(arg[a]):
                arg[a] = sorted(set(arg[a]) | set(arg[b]))
    res['Q1'] = {'最早期别': e['H21'], '决定器物': arg['H21'][0] if len(arg['H21']) == 1 else arg['H21']}
    # Q2: direct statements "X 打破 Y" decide overlap; rasterised containment
    direct = {(a, b) for a, b in w['relations']}
    out = None
    for f in w['finds']:
        if not f[8]:
            continue
        hits = [u for u in ['H21', 'H22', 'H23', 'M7', 'Z1', 'D3', 'D4', 'F4'] if W.inside(W.SHAPES[u], f[4], f[5])]
        u = hits[0]
        for v in hits[1:]:
            if (v, W.BELONGS.get(u, u)) in direct:
                u = v
        if u != f[1]:
            out = {'小件': f[0], '图上单位': u}
    res['Q2'] = out
    # Q3
    tbl = {u: list(v) for u, v in W.SHERDS.items()}
    for i, n in enumerate(w['bag2']):
        tbl['H21'][i] -= n
        tbl['H22'][i] += n
    res['Q3'] = {'H22夹砂陶占比': round(1000 * sum(tbl['H22'][:2]) / sum(tbl['H22'])) / 10, 'H21合计': sum(tbl['H21'])}
    # Q4/Q5/Q6 from the written text itself
    import re
    days = [T.day1(w), T.day2(w), T.day3(w)]
    paras = [(di, ''.join(x if isinstance(x, str) else x[1] for x in p)) for di, d in enumerate(days) for p in d]
    cleared = set()
    for di, t in paras:
        for u in ['H21', 'H22', 'H23', 'M7', 'F4']:
            if re.search(u + r'[^。]*清理完毕', t) or re.search(r'H21、H22[^。]*清理完毕', t) and u in ('H21', 'H22'):
                cleared.add(u)
            if u + '尚未清理完' in t:
                cleared.discard(u)
    photo = {r[1].split('、')[0][:3].rstrip('人居') for r in T.PHOTOS if '工作照' not in r[1]}
    rows = []
    for u in sorted(cleared):
        have = {'照相': any(x.startswith(u) for x in photo)}
        have['平面图'] = any((u in t and '平面已画入' in t) or (u + '清理完毕' in t and '墓葬平面图' in t) or ('总平面图' in t and u in t and '补全' in t) for _, t in paras)
        have['剖面图'] = any(re.search(u + r'剖面图，图号', t) or (u in t and '墓坑剖面画在其中' in t) or (u in t and '合画剖面图' in t) for _, t in paras)
        have['遗迹登记表'] = any(u + '遗迹登记表已填' in t or u + '遗迹登记表今日补填' in t or (t.startswith(u + '清理完毕') and '墓葬登记表已填' in t) for _, t in paras)
        miss = [k for k in W.RECORD_ITEMS if not have[k]]
        if miss:
            rows.append({'遗迹': u, '缺项': miss})
    res['Q4'] = rows
    t1 = ''.join(t for di, t in paras if di == 0)
    t2 = ''.join(t for di, t in paras if di == 1)
    nw = float(re.search(r'西北角(\d+\.\d+)米', t1).group(1))
    bottom = float(re.search(r'墓底距地表(\d+\.\d+)米', t2).group(1))
    b = w['section']['④/⑤']
    xs = [i for i, x in enumerate(W.XS) if 250 <= x <= 350]
    lay = '生土' if bottom * 100 > max(b[i] for i in xs) else '④层' if bottom * 100 < min(b[i] for i in xs) else 'mixed'
    ne_s = float(re.search(r'东北角(\d+\.\d+)米', t1).group(1))
    res['Q5'] = {'墓底高程': round(nw - bottom, 2), '东北角起算深度': round(ne_s - round(nw - bottom, 2), 2), '墓底所在层': lay}
    late = None
    lead = ''.join(T.LEAD1)
    m = re.search(r'北壁剖面图须于(\d+)日', lead)
    due = int(m.group(1))
    done = [10 + 4 + di for di, t in paras if re.search(r'(上午|下午)画北壁剖面图', t)]
    if done and done[0] > due:
        late = {'要求': '北壁剖面图', '实际完成': f'10月{done[0]}日'}
    dissect = [10 + 4 + di for di, t in paras if '横向解剖' in t and '解剖沟' in t]
    if late is None and dissect and dissect[0] > 16:
        late = {'要求': 'H21与H22横向解剖', '实际完成': f'10月{dissect[0]}日'}
    assert late and late['要求'] == '北壁剖面图'
    m = re.search(r'探方内长(\d+\.\d+)米，宽(\d+\.\d+)米。墓口距地表(\d+\.\d+)米。[^。]*墓底距地表(\d+\.\d+)米', t2)
    assert m, 'M7 dimensions not found in the rendered day-2 diary text'
    length, width, top, bottom = map(Decimal, m.groups())
    assert '北壁剖面图' in T.SEC_TITLE and 'M7墓坑剖面画在其中' in ''.join(str(x) for x in T.day3(w))
    res['Q6'] = {'volume_m3': f'{length * width * (bottom - top):.4f}'}
    return res


def hops(w, qid):
    from ..hops import H
    s = solve(w)
    if qid == 'Q1':
        a = s['Q1']['answer']
        t = s['Q1']['trace']
        rel = 'H22打破H21（16日确认15日判断）' if w['day3_confirms_old'] else 'H21打破H22（15日判断已划去，16日更正）'
        return [H(1, 'resolve_version', '15日“H22打破H21”与16日横向解剖的结论：以16日记录为准', ['DG004.d2.p4', 'DG004.d3.p1'], [], rel),
                H(2, 'join', '沿打破关系列出H21所打破的全部单位（H22打破F4，各坑都打破④层）', ['DG004.d2.p5', 'DG004.d2.p7', 'DG004.d1.p4'], [1], '、'.join(t['earlier_units'])),
                H(3, 'resolve_version', '16日更正：暂编H21:3的鼎足改编为H22:3', ['DG004.d3.p2', 'DG004.register'], [], 'T0512H22:3'),
                H(4, 'lookup', '这些单位中各件可断代器物的描述与登记现编号', ['DG004.d1.p4', 'DG004.d1.p5', 'DG004.d2.p5', 'DG004.d2.p7', 'DG004.register'], [2, 3],
                  '、'.join(x for x, _ in t['finds'])),
                H(5, 'apply_rule', '按分期简表，由器类与特征定型式及其流行期的起始期别', ['DG004.slip'], [4], '、'.join(f'{x}:{p}期' for x, p in t['finds'])),
                H(6, 'apply_rule', '简表的单位年代判定：不早于其中及其所打破单位里流行期起始最晚的器物', ['DG004.slip'], [5], f"{a['最早期别']}期，{a['决定器物']}")]
    if qid == 'Q2':
        a = s['Q2']['answer']
        b = s['Q2']['trace'][0]
        return [H(1, 'locate_object', '在总平面图上找到各小件的点位与旁注编号', ['DG004.plan', 'DG004.plan.legend'], [], f"{len([f for f in w['finds'] if f[8]])}个点"),
                H(2, 'map_coordinate', '判断每个点落在哪些遗迹边线之内（被打破处不画边线）', ['DG004.plan', 'DG004.plan.legend'], [1], f"{b[0]}在{'、'.join(b[2])}范围内"),
                H(3, 'apply_rule', '页脚规程：两遗迹重叠处的堆积归打破者；打破关系据日记（含16日更正）', ['DG004.p19.footer', 'DG004.d1.p4', 'DG004.d3.p1'], [2], f'归{b[1]}'),
                H(4, 'compare', '与小件登记表的出土单位逐一比较（Z1、D3、D4记在F4附属遗迹名下）', ['DG004.register'], [3], a)]
    if qid == 'Q3':
        a = s['Q3']['answer']
        t = s['Q3']['trace']
        return [H(1, 'read_cell', '陶片统计表中H21、H22两行（夹砂灰、夹砂红、泥质灰、泥质黑）', ['DG004.sherd', 'DG004.d3.p7'], [], f"H21 {W.SHERDS['H21']}，H22 {W.SHERDS['H22']}"),
                H(2, 'read_text', '16日更正：袋2陶片应归H22，表中H21一行仍含袋2；袋2的各类片数', ['DG004.d3.p2'], [], w['bag2']),
                H(3, 'state_transition', '从H21减去袋2，加到H22', [], [1, 2], f"H21 {t['H21']}，H22 {t['H22']}"),
                H(4, 'compute', 'H22夹砂陶占比与H21更正后合计', [], [3], a)]
    if qid == 'Q4':
        rows = s['Q4']['answer']
        return [H(1, 'read_text', '页脚规程：遗迹清理完毕须完成照相、平面图、剖面图、遗迹登记表', ['DG004.p17.footer'], [], '四项'),
                H(2, 'filter', '逐日找出已清理完毕的遗迹（F4到16日仍未清理完，不计）', ['DG004.d1.p3', 'DG004.d2.p3', 'DG004.d3.p3', 'DG004.d3.p5'], [], 'H23、M7、H21、H22'),
                H(3, 'aggregate', '跨三天日记与照相记录，汇总各遗迹每一项的完成情况', ['DG004.d1.p3', 'DG004.d2.p1', 'DG004.d2.p3', 'DG004.d3.p3', 'DG004.d3.p4', 'DG004.d3.p6', 'DG004.photo'], [2],
                  '；'.join(f"{u}:{'、'.join(d[1])}" for u, d in sorted(W.RECORDS.items()) if d[0])),
                H(4, 'compare', '与四项要求比对，列出缺项', [], [1, 3], rows)]
    if qid == 'Q5':
        a = s['Q5']['answer']
        return [H(1, 'read_text', '14日：西北角地表高程（基点BM2假定100.00米），本方深度一律从西北角地表起算', ['DG004.d1.p7'], [], f"{W.CORNERS['西北']:.2f}米"),
                H(2, 'read_text', '15日：M7墓底距地表的深度', ['DG004.d2.p2'], [], f'{W.M7_BOTTOM / 100:.2f}米'),
                H(3, 'compute', '墓底高程＝西北角地表高程－墓底深度', [], [1, 2], a['墓底高程']),
                H(4, 'read_text', '14日：东北角地表高程', ['DG004.d1.p7'], [], f"{W.CORNERS['东北']:.2f}米"),
                H(5, 'compute', '新规定下的深度＝东北角地表高程－墓底高程', [], [3, 4], a['东北角起算深度']),
                H(6, 'measure', '北壁剖面图上M7一带③/④、④/⑤界线的深度（图注：自西北角地表起算，单位米）', ['DG004.section', 'DG004.section.notes'], [],
                  f"④/⑤约{s['Q5']['trace']['④/⑤ at 305'] / 100:.2f}米"),
                H(7, 'compare', '比较墓底深度与层位界线，判定墓底所在层', [], [2, 6], a['墓底所在层'])]
    if qid == 'Q6':
        a = s['Q6']['answer']
        return [H(1, 'read_text', '14日红笔意见三条：只有“北壁剖面图须于15日收工前画完”写明时限', ['DG004.d1.lead'], [], '北壁剖面图限15日'),
                H(2, 'align_time', '15日红笔意见：“明日”在两坑相接处横向解剖，即限16日', ['DG004.d2.lead'], [], '横向解剖限16日'),
                H(3, 'filter', '写明时限的两项要求', [], [1, 2], '北壁剖面图、H21与H22横向解剖'),
                H(4, 'lookup', '在后续日记中找各项的实际完成：15日北壁剖面未画（因雨），16日下午画；横向解剖16日上午完成；H23取样15日补齐',
                  ['DG004.d2.p1', 'DG004.d2.p8', 'DG004.d3.p1', 'DG004.d3.p4'], [3], '北壁剖面图16日；横向解剖16日'),
                H(5, 'compare', '实际完成晚于时限的图件是北壁剖面图', [], [3, 4], '北壁剖面图'),
                H(6, 'locate_object', '在逾期的北壁剖面图中找出标记的M7墓坑', ['DG004.section', 'DG004.section.notes'], [5], 'M7'),
                H(7, 'read_text', '15日日记给出M7探方内长宽及墓口、墓底距地表深度', ['DG004.d2.p2'], [6],
                  '1.20m×0.70m；0.55m至1.52m'),
                H(8, 'compute', '按直壁平底长方体求几何体积，固定四位小数', [], [7], a['volume_m3'])]
    raise KeyError(qid)
