"""多跳节点、依赖引用与图指标。读取节点与推理节点分别统计。"""

GROUPS = {
    'perception': {'read_text', 'read_cell', 'decode_symbol', 'trace_edge', 'locate_object', 'measure'},
    'link': {'lookup', 'join', 'resolve_alias', 'align_time', 'map_coordinate'},
    'rule': {'resolve_version', 'filter', 'apply_rule', 'apply_exception', 'state_transition'},
    'quantity': {'convert_unit', 'normalize', 'aggregate', 'compute', 'geometry', 'count'},
    'decision': {'compare', 'optimize', 'backsolve', 'find_feasible', 'select'},
}
OP_GROUP = {op: g for g, ops in GROUPS.items() for op in ops}
CATALOGUE_VERSION = 'hop-ops-v1'


def H(n, op, text, ev=(), uses=(), out=None):
    """One hop.  n: 1-based index; uses: indices of earlier hops."""
    if op not in OP_GROUP:
        raise ValueError(f'unknown op {op!r}')
    return {'id': f'h{n}', 'op': op, 'group': OP_GROUP[op], 'text': text, 'evidence': list(ev),
            'uses': [f'h{u}' for u in uses], 'out': out}


def analyse(hops, declared_evidence, regions):
    """Validate a hop list and derive its graph metrics.  Returns (info, problems)."""
    problems = []
    ids = [h['id'] for h in hops]
    if not hops:
        return None, ['no hops']
    if ids != [f'h{i + 1}' for i in range(len(hops))]:
        problems.append(f'hop ids not sequential: {ids}')
    pos = {h: i for i, h in enumerate(ids)}
    for h in hops:
        for u in h['uses']:
            if u not in pos or pos[u] >= pos[h['id']]:
                problems.append(f"{h['id']} uses {u}, which is not an earlier hop")
        if not h['evidence'] and not h['uses']:
            problems.append(f"{h['id']} has neither evidence nor inputs")
        for e in h['evidence']:
            if e not in regions:
                problems.append(f"{h['id']} evidence {e} is not a region of this image")
            else:
                x0, y0, x1, y1 = regions[e]
                if x1 - x0 < 2 or y1 - y0 < 2:
                    problems.append(f"{h['id']} evidence {e} has a degenerate box")
    used_ev = {e for h in hops for e in h['evidence']}
    if set(declared_evidence) - used_ev:
        problems.append(f'declared evidence used by no hop: {sorted(set(declared_evidence) - used_ev)}')
    if used_ev - set(declared_evidence):
        problems.append(f'hop evidence missing from the question evidence list: {sorted(used_ev - set(declared_evidence))}')
    children = {h['id']: [] for h in hops}
    for h in hops:
        for u in h['uses']:
            if u in children:
                children[u].append(h['id'])
    sinks = [h['id'] for h in hops if not children[h['id']]]
    # The answer is read off the sink hops (answer_hops).  A sink may be a pure reading
    # when the question asks for that content directly (e.g. what a preface claims).
    for h in hops:
        if h['out'] is None:
            problems.append(f"{h['id']} has no recorded result")
    depth_all, depth_reason = {}, {}
    for h in hops:
        pa = max((depth_all[u] for u in h['uses']), default=0)
        pr = max((depth_reason[u] for u in h['uses']), default=0)
        depth_all[h['id']] = pa + 1
        depth_reason[h['id']] = pr + (0 if h['group'] == 'perception' else 1)
    edges = [[u, h['id']] for h in hops for u in h['uses']]
    parents = {h['id']: len(h['uses']) for h in hops}
    if len(sinks) == 1 and all(p <= 1 for p in parents.values()) and all(len(c) <= 1 for c in children.values()):
        structure = 'linear'
    elif any(p >= 2 for p in parents.values()):
        structure = 'branch_join'
    else:
        structure = 'branching'
    info = {
        'hop_chain': [h['text'] for h in hops],
        'hop_count': len(hops),
        'perception_hops': sum(1 for h in hops if h['group'] == 'perception'),
        'reasoning_depth': max(depth_reason.values()),
        'path_depth': max(depth_all.values()),
        'answer_hops': sinks,
        'dependency_structure': structure,
        'dependency_graph': {'nodes': [{'id': h['id'], 'op': h['op'], 'group': h['group'], 'text': h['text']} for h in hops], 'edges': edges},
        'hops': hops,
        'hop_basis': CATALOGUE_VERSION + '; hop_count counts every operation node, reasoning_depth = longest path over non-perception nodes',
    }
    return info, problems
