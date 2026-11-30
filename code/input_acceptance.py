"""Input-token threshold of a request and the acceptance test (settings/image_input.md, steps 3 and 4).

In the runs of the paper a request was accepted when the input tokens reported by the API reached the threshold T
of the question for that model; otherwise the page was sent again at a higher retained resolution, up to the
original size. By default this script only records the input tokens reported by the API and whether they reach
the threshold. --enforce-input-threshold turns the acceptance test on: a request whose input tokens are below
the threshold, or missing, is then not accepted.

Examples (from the archive root):
  python code/input_acceptance.py --list-models
  python code/input_acceptance.py --model "Qwen3.8-27B" --question-id DG003_Q6 --mode tools
  python code/input_acceptance.py --model "Qwen3.8-27B" --question-id DG003_Q6 --mode tools --actual-tokens 18168
  python code/input_acceptance.py --model "Qwen3.8-27B" --question-id DG003_Q6 --mode tools --actual-tokens 18168 --enforce-input-threshold
The third command prints meets_threshold: false (T = 18,169) and exits with status 0; the last one prints
accepted: false and exits with status 1.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from input_meter import lookup, read_json, recommendation, registry


def thresholds(recommended_size, original_size, text_tokens, visual_counter):
    """T and R of a new model from its whole-canvas visual counter and the text tokens of the question."""
    if type(text_tokens) is not int or text_tokens < 0:
        raise ValueError('text_tokens must be the non-negative text count used for the threshold')
    if (len(recommended_size) != 2 or len(original_size) != 2
            or any(type(v) is not int or v <= 0 for v in (*recommended_size, *original_size))):
        raise ValueError('expected two positive integer dimensions per canvas')
    if any(target > source for target, source in zip(recommended_size, original_size)):
        raise ValueError('recommendation exceeds original')
    original_visual = visual_counter(*original_size)
    recommended_visual = visual_counter(*recommended_size)
    if any(type(v) is not int or v < 1 for v in (original_visual, recommended_visual)):
        raise ValueError('counter must return positive integer visual tokens')
    original = text_tokens + original_visual
    return {'T': min(original, text_tokens + recommended_visual), 'R': original}


def accept(actual_tokens, threshold, *, enforce_input_threshold=False):
    """Report the numeric comparison separately from the decision to accept a request."""
    if threshold is not None and (type(threshold) is not int or threshold < 1):
        raise ValueError('threshold must be a positive integer or None')
    if actual_tokens is not None and (type(actual_tokens) is not int or actual_tokens < 0):
        raise ValueError('actual_tokens must be a non-negative integer or None')
    if type(enforce_input_threshold) is not bool:
        raise ValueError('enforce_input_threshold must be a boolean')
    meets = actual_tokens >= threshold if actual_tokens is not None and threshold is not None else None
    return {'accepted': not enforce_input_threshold or meets is True,
            'enforce_input_threshold': enforce_input_threshold, 'meets_threshold': meets,
            'api_input_tokens': actual_tokens, 'threshold_T': threshold}


def evaluate_input(model, question_id, mode, actual_tokens, *, profile=None, enforce_input_threshold=False):
    row = recommendation(model, question_id, mode, profile=profile, enforce_input_threshold=enforce_input_threshold)
    return {**row, **accept(actual_tokens, row['T'], enforce_input_threshold=enforce_input_threshold)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--list-models', action='store_true')
    parser.add_argument('--model')
    parser.add_argument('--question-id')
    parser.add_argument('--mode', choices=['no_tools', 'tools'], default='no_tools')
    parser.add_argument('--actual-tokens', type=int, help='total input tokens of the first request reported by the API, cache hits included')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--enforce-input-threshold', dest='enforce_input_threshold', action='store_true',
                       help='reject a request whose input tokens are below T or missing (exit status 1)')
    group.add_argument('--record-only', dest='enforce_input_threshold', action='store_false',
                       help='only record the comparison with T (the default)')
    parser.set_defaults(enforce_input_threshold=False)
    parser.add_argument('--meter-profile', type=Path, help='JSON profile of a new model, e.g. {"model": "MyModel", "rule": "patch28"}')
    args = parser.parse_args()
    if args.list_models:
        print('\n'.join(registry()['models']))
        return
    if not args.model or not args.question_id:
        parser.error('--model and --question-id are required')
    enforce = args.enforce_input_threshold
    try:
        profile = read_json(args.meter_profile) if args.meter_profile else None
        if args.actual_tokens is not None or enforce:
            result = evaluate_input(args.model, args.question_id, args.mode, args.actual_tokens,
                                    profile=profile, enforce_input_threshold=enforce)
        else:
            result = lookup(args.model, args.question_id, args.mode, profile=profile)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False))
    if 'accepted' in result and not result['accepted']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
