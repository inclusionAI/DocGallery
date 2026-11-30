"""Render the system message, the user message and the run settings of one question.

Reads only public fields of the question; it does not load reference answers and does not call any API.
  --mode no_tools   runs without tools (main run; --output-cap 38400 or 51200 for the larger budgets)
  --mode tools      runs with tools: models run in Codex receive the Codex instruction file and the
                    user template with the tool paragraph; the Claude models, run in Claude Code,
                    receive the system and user messages of the runs without tools
"""
import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
SETTINGS = PACKAGE / 'settings'
sys.path.insert(0, str(PACKAGE / 'src'))
sys.path.insert(0, str(PACKAGE / 'code'))
from docgallery.dataset import load_questions
from docgallery.prompts import input_binding
from input_meter import recommendation

CAPS = (25600, 38400, 51200)


def load_json(path):
    return json.loads(Path(path).read_text('utf-8'))


def find_model(name):
    models = load_json(SETTINGS / 'models.json')['models']
    for row in models:
        if row['model'] == name:
            return row
    raise ValueError('unknown model; use one of: ' + ', '.join(row['model'] for row in models))


def model_parameters(model=None, output_cap=25600):
    """Request parameters of a run through a model API (runs without tools, and the model side of Codex runs)."""
    common = load_json(SETTINGS / 'common_parameters.json')
    params = copy.deepcopy(common['api_parameters'])
    params['max_tokens'] = output_cap
    selected = find_model(model) if model else None
    if selected:
        if selected['temperature_requested'] is None:
            params.pop('temperature', None)
        else:
            params['temperature'] = selected['temperature_requested']
        if selected['reasoning_effort_sent'] is None:
            params.pop('reasoning_effort', None)
        else:
            params['reasoning_effort'] = selected['reasoning_effort_sent']
        if selected['thinking'] == 'on, adaptive':
            params['thinking'] = {'type': 'adaptive'}
        if selected.get('budget_file'):
            if output_cap != 25600:
                raise ValueError('separate reasoning and answer budgets are defined for the 25,600 cap only')
            budget = load_json(SETTINGS / selected['budget_file'])
            params.pop('thinking', None)
            params.pop('max_tokens', None)
            params.update(budget['request_fields'])
    return {'api_parameters': params, 'total_output_cap': output_cap}, selected


def run_settings(mode, model, output_cap):
    parameters, selected = model_parameters(model, output_cap)
    if mode == 'no_tools':
        return {'mode': 'no_tools', **parameters}, selected
    agent = selected['tool_agent'] if selected else 'Codex CLI'
    if agent.startswith('Claude Code'):
        claude = load_json(SETTINGS / 'tools_claude_code' / 'config.json')
        return {'mode': 'tools', 'agent': claude['agent'], 'version': claude['version'],
                'reasoning_effort': claude['reasoning_effort'], 'claude_code': claude}, selected
    codex = load_json(SETTINGS / 'tools_codex' / 'config.json')
    cli = selected['codex_cli_config'] if selected else codex['cli_config_files']['default']
    return {'mode': 'tools', 'agent': codex['agent']['name'], 'version': codex['agent']['version'],
            'cli_config_file': 'settings/tools_codex/' + cli, **parameters}, selected


def render(question, mode, output_cap=25600, model=None):
    if mode not in ('no_tools', 'tools'):
        raise ValueError('mode must be no_tools or tools')
    if output_cap not in CAPS:
        raise ValueError('output cap must be one of ' + ', '.join(map(str, CAPS)))
    if mode == 'tools' and output_cap != 25600:
        raise ValueError('the tool runs use the 25,600 cap')
    agent = (find_model(model)['tool_agent'] if model else 'Codex CLI') if mode == 'tools' else None
    if mode == 'no_tools' or agent.startswith('Claude Code'):
        system_path = SETTINGS / 'no_tools' / 'system_prompt.zh.txt'
        template_path = (SETTINGS / 'no_tools' / 'user_prompt_template.zh.txt' if output_cap == 25600
                         else SETTINGS / 'budget_sweep' / f'user_prompt_{output_cap}.zh.txt')
    else:
        system_path = SETTINGS / 'tools_codex' / 'model_instructions.txt'
        template_path = SETTINGS / 'tools_codex' / 'user_prompt_template.zh.txt'
    template = template_path.read_text('utf-8')
    protocol = (SETTINGS / 'answer_protocol.zh.md').read_text('utf-8')
    compact = lambda value: json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    replacements = {'{{ANSWER_PROTOCOL}}': protocol, '{{QUESTION}}': question['question'],
                    '{{OUTPUT_SCHEMA}}': compact(question['output_schema']),
                    '{{FIELD_SPECS}}': compact(question['field_specs'])}
    for token, value in replacements.items():
        if template.count(token) != 1:
            raise ValueError('prompt template placeholder mismatch: ' + token)
        template = template.replace(token, value)
    return system_path.read_text('utf-8'), template


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, required=True, help='data folder (the DocGallery dataset downloaded from Hugging Face)')
    parser.add_argument('--question-id', required=True)
    parser.add_argument('--mode', choices=['no_tools', 'tools'], required=True)
    parser.add_argument('--output', type=Path, required=True, help='new JSON file')
    parser.add_argument('--output-cap', type=int, choices=list(CAPS), default=25600)
    parser.add_argument('--model', help='model name exactly as in settings/models.json; without it the common defaults are used')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--enforce-input-threshold', dest='enforce_input_threshold', action='store_true',
                       help='mark the input-token threshold as enforced; needs --model and a threshold for the question')
    group.add_argument('--record-only', dest='enforce_input_threshold', action='store_false',
                       help='only record the comparison with T (the default)')
    parser.set_defaults(enforce_input_threshold=False)
    args = parser.parse_args()
    if args.enforce_input_threshold and not args.model:
        parser.error('--enforce-input-threshold requires --model')
    question = next((item for item in load_questions(args.root) if item['id'] == args.question_id), None)
    if question is None:
        raise SystemExit('question id not found in ' + str(args.root))
    system, user = render(question, args.mode, args.output_cap, args.model)
    settings, selected = run_settings(args.mode, args.model, args.output_cap)
    value = {'id': question['id'], 'image': question['image'], **input_binding(question, args.root),
             'system': system, 'user': user,
             'rendered_system_sha256': hashlib.sha256(system.encode('utf-8')).hexdigest(),
             'rendered_user_sha256': hashlib.sha256(user.encode('utf-8')).hexdigest(),
             'run_settings': settings, 'model_settings': selected}
    if args.model:
        try:
            value['input_threshold'] = recommendation(args.model, question['id'], args.mode, image_sha256=question['image_sha256'],
                                                      enforce_input_threshold=args.enforce_input_threshold)
        except ValueError as exc:
            raise SystemExit(f'{exc}. Tool runs cover the 93-question subset, and all 932 questions for Claude Fable 5.2, '
                             'GPT-6.1 Sol and Claude Opus 5.5; leave out --enforce-input-threshold to render the prompt anyway.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
