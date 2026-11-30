"""Final checks of a document with the scorer: reference answers, image binding, evidence boxes and hop references."""
from PIL import Image
from _dataset import arguments, inside, load_example, output_dir, scorer, write_json

Image.MAX_IMAGE_PIXELS = None   # the pages are large by design


def validate(dataset, doc, output):
    root, document, questions, annotations = load_example(dataset, doc)
    score = scorer()
    rows = []
    for q in questions:
        a = annotations[q['id']]
        if not score.grade(a['canonical_answer'], q, a)['strict_pass']:
            raise ValueError('the reference answer fails the scorer: ' + q['id'])
        for changed in ('Answer: ' + a['canonical_answer'], a['canonical_answer'] + '\nNote'):
            if score.grade(changed, q, a)['strict_pass']:
                raise ValueError('an answer with extra text is accepted: ' + q['id'])
        with Image.open(inside(root, q['image'])) as image:
            width, height = image.size
        evidence_ids = {e['region_id'] for e in a['evidence']}
        for e in a['evidence']:
            x1, y1, x2, y2 = e['bbox_xyxy']
            if not 0 <= x1 < x2 <= width or not 0 <= y1 < y2 <= height:
                raise ValueError('an evidence box leaves the image: ' + q['id'])
        prior = set()
        for hop in a['hops']:
            if set(hop.get('depends_on', [])) - prior:
                raise ValueError('a hop depends on a later hop: ' + q['id'])
            if set(hop.get('evidence_ids', [])) - evidence_ids:
                raise ValueError('a hop cites an unknown evidence region: ' + q['id'])
            prior.add(hop['id'])
        rows.append({'id': q['id'], 'reference_answer_passes': True, 'extra_text_rejected': True,
                     'image_binding': True, 'evidence_and_hop_references': True})
    target = output_dir(output) / '07_checks.json'
    write_json(target, {'doc_id': doc, 'questions': rows})
    return target


if __name__ == '__main__':
    args = arguments(__doc__)
    print(validate(args.dataset, args.doc, args.output))
