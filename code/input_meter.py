"""Input-token threshold of every question for every model (settings/image_input.md, step 3). Works offline.

T and R are computed on whole canvases: R = B + V(original page) and T = min(R, B + V(page at its recommended
size)), where V is the visual-token estimate of the model (settings/visual_token_rules.json) and B the text
tokens of the question. Tiles, their overlap and the overview are not counted again in V.
B is the same for every model, with and without tools: the smaller of the token counts of the public prompt of
the question (answer protocol, question, output schema and field conventions) under the GLM and Qwen tokenizers
(native_text_counts in settings/input_thresholds.json). Nothing is added for the system message, the tool
instructions or the envelope of the request, so a question has the same threshold in both modes.
This module is a library used by input_acceptance.py and build_prompt.py.
settings/input_thresholds.json lists [T, R] for the 18 models: 932 questions without tools; with tools, the
93-question subset, and all 932 questions for the three models also run with tools on all questions.
"""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

SETTINGS = Path(__file__).resolve().parents[1] / 'settings'
RULES = SETTINGS / 'visual_token_rules.json'
TABLE = SETTINGS / 'input_thresholds.json'
SIZES = SETTINGS / 'recommended_sizes.json'
MODES = ('no_tools', 'tools')


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def fingerprint(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return sha256(data.encode('utf-8')).hexdigest()


@lru_cache(maxsize=1)
def registry():
    return read_json(RULES)


@lru_cache(maxsize=1)
def catalog():
    data = read_json(TABLE)
    if (data['schema_version'] != 1 or data['rules_hash'] != fingerprint(registry())
            or data['dimensions_hash'] != fingerprint(read_json(SIZES))):
        raise ValueError('input table does not match its rules or the recommended-size table')
    return data


def integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f'expected an integer >= {minimum}, got {value!r}')
    return value


def ceildiv(value, divisor):
    return (value + divisor - 1) // divisor


def visual_tokens(rule, width, height):
    integer(width, 1)
    integer(height, 1)
    kind = rule['kind']
    if kind == 'patch':
        edge = integer(rule['edge'], 1)
        columns = ceildiv(width, edge) + integer(rule.get('extra_columns', 0))
        count = columns * ceildiv(height, edge) * integer(rule.get('tokens_per_patch', 1), 1)
        count = count * integer(rule.get('scale_numerator', 1), 1) // integer(rule.get('scale_denominator', 1), 1)
        count = min(count, integer(rule.get('maximum', count)))
    elif kind == 'nearest_patch':
        edge = integer(rule['edge'], 1)
        count = max(1, round(width / edge)) * max(1, round(height / edge))
    elif kind == 'area':
        count = max(integer(rule.get('minimum', 0)),
                    ceildiv(width * height, integer(rule['pixels_per_token'], 1)))
    elif kind == 'step_windows':
        long_side, short_side = max(width, height), min(width, height)
        if long_side < 728 and 2 * long_side <= 3 * short_side:
            count = 174
        else:
            window = min(504, short_side) if long_side > 4 * short_side else 504
            count = 174 + 84 * ceildiv(width, window) * ceildiv(height, window)
    else:
        raise ValueError(f'no numeric visual rule: {kind}')
    return count + integer(rule.get('framing', 0))


def calculate(rule, question, dimensions, mode):
    """Return (T, R) for a question from the published text measurements."""
    if mode not in MODES:
        raise ValueError('mode must be no_tools or tools')
    if rule['text'] != 'min_public_count':
        raise ValueError('unknown text rule')
    counts = question['native_text_counts']
    text = min(integer(counts['glm']), integer(counts['qwen']))
    w, h, ow, oh = dimensions
    if not (0 < w <= ow and 0 < h <= oh):
        raise ValueError('invalid recommended or original dimensions')
    original = visual_tokens(rule, ow, oh) + text
    return min(original, visual_tokens(rule, w, h) + text), original


def lookup(model, question_id, mode='no_tools', *, profile=None, image_sha256=None):
    """[T, R] of a listed model, or computed from a JSON profile for a new model."""
    table = catalog()
    if mode not in MODES or question_id not in table['questions']:
        raise ValueError('unknown mode or question')
    question = table['questions'][question_id]
    if image_sha256 is not None and image_sha256 != question['image_sha256']:
        raise ValueError('the threshold belongs to different image bytes')
    dimensions = table['dimensions'][question['doc_id']]
    if profile is None:
        if model not in registry()['models']:
            raise ValueError('unknown model; supply a meter profile for a new model')
        rows = table['thresholds'][model].get(mode, {})
        if question_id not in rows:
            raise ValueError('question outside the runs of this model in this mode')
        target, original = rows[question_id]
        rule_name = registry()['models'][model]
    else:
        if model in registry()['models'] or profile['model'] != model:
            raise ValueError('a meter profile must name a new model')
        if mode == 'tools' and not question['tool_subset']:
            raise ValueError('question outside the 93-question tool subset')
        supplied = profile['rule']
        rule = registry()['profiles'][supplied] if isinstance(supplied, str) else supplied
        target, original = calculate(rule, question, dimensions, mode)
        rule_name = supplied if isinstance(supplied, str) else rule['kind']
    if integer(target, 1) > integer(original, 1):
        raise ValueError('invalid threshold pair')
    return {'model': model, 'question_id': question_id, 'mode': mode, 'rule': rule_name,
            'recommended_size': dimensions[:2], 'original_size': dimensions[2:], 'T': target, 'R': original}


def recommendation(model, question_id, mode, *, enforce_input_threshold=False, profile=None, image_sha256=None):
    """Threshold record attached to a run; a missing threshold only blocks enforced use."""
    if type(enforce_input_threshold) is not bool:
        raise ValueError('enforce_input_threshold must be a boolean')
    try:
        row = lookup(model, question_id, mode, profile=profile, image_sha256=image_sha256)
    except (OSError, ValueError, KeyError) as exc:
        if enforce_input_threshold:
            raise
        row = {'model': model, 'question_id': question_id, 'mode': mode,
               'T': None, 'R': None, 'status': 'threshold_unavailable', 'detail': str(exc)}
    return {**row, 'enforce_input_threshold': enforce_input_threshold}
