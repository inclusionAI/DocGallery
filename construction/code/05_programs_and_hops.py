"""Run the two solvers of DG004 and link their results to the public questions, hops and evidence regions."""
from _dataset import arguments, load_example, output_dir, scorer, write_json
from examples.DG004 import world as W, oracle as O
from examples import hops as HP


def compute(dataset, doc, output):
    if doc != 'DG004':
        raise ValueError('the two-program example covers DG004')
    root, document, questions, annotations = load_example(dataset, doc)
    world = W.make()
    reference, alternative = O.solve(world), O.solve_alt(world)
    score = scorer()
    rows = []
    for question in questions:
        key = question['id'].rsplit('_', 1)[1]
        answer, second = reference[key]['answer'], alternative[key]
        if answer != second:
            raise ValueError('the two programs disagree: ' + question['id'])
        # the public format wraps a list or a single value in the field the question prescribes
        wrap = lambda x: {'items': x} if key == 'Q4' else {'value': float(x['volume_m3'])} if key == 'Q6' else x
        canonical = score.canonical(wrap(answer), question['field_specs'])
        annotation = annotations[question['id']]
        if canonical != annotation['canonical_answer']:
            raise ValueError('the program result differs from the reference answer: ' + question['id'])
        evidence = annotation['evidence']
        boxes = {e['region_id']: e['bbox_xyxy'] for e in evidence}
        graph, errors = HP.analyse(O.hops(world, key), list(boxes), boxes)
        if errors:
            raise ValueError(question['id'] + ': ' + repr(errors))
        rows.append({'id': question['id'], 'question': question['question'], 'answer': wrap(answer),
                     'second_answer': wrap(second), 'canonical_answer': canonical,
                     'reasoning': reference[key]['reasoning'], 'intermediate_results': reference[key]['trace'],
                     'graph': graph, 'evidence': evidence})
    target = output_dir(output) / '05_programs_and_hops.json'
    write_json(target, {'doc_id': doc, 'questions': rows})
    return target


if __name__ == '__main__':
    args = arguments(__doc__)
    print(compute(args.dataset, args.doc, args.output))
