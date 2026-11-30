"""Locate a document in the public data: title, domain, image and questions."""
from _dataset import arguments, load_example, output_dir, write_json


def describe(dataset, doc, output):
    root, document, questions, annotations = load_example(dataset, doc)
    public = {key: document[key] for key in ('doc_id', 'title', 'domain', 'width', 'height', 'image')}
    public['questions'] = [q['id'] for q in questions]
    target = output_dir(output) / '01_document.json'
    write_json(target, public)
    return target


if __name__ == '__main__':
    args = arguments(__doc__)
    print(describe(args.dataset, args.doc, args.output))
