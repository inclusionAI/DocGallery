"""Evidence regions of a document: the questions citing each region and its pixel box in the final image."""
from PIL import Image
from _dataset import arguments, inside, load_example, output_dir, write_json

Image.MAX_IMAGE_PIXELS = None   # the pages are large by design


def inspect(dataset, doc, output):
    root, document, questions, annotations = load_example(dataset, doc)
    with Image.open(inside(root, questions[0]['image'])) as source:
        width, height = source.size
    regions = {}
    for question in questions:
        for evidence in annotations[question['id']]['evidence']:
            # a region id can recur in several questions; group by id and box
            key = (evidence['region_id'], tuple(evidence['bbox_xyxy']))
            entry = regions.setdefault(key, {'region_id': evidence['region_id'], 'bbox_xyxy': evidence['bbox_xyxy'],
                                             'type': evidence.get('type'), 'questions': []})
            entry['questions'].append(question['id'])
    target = output_dir(output) / '03_evidence.json'
    write_json(target, {'doc_id': doc, 'image': questions[0]['image'], 'image_size': [width, height],
                        'coordinate_system': 'final-image pixels, top-left origin, xyxy', 'regions': list(regions.values())})
    return target


if __name__ == '__main__':
    args = arguments(__doc__)
    print(inspect(args.dataset, args.doc, args.output))
