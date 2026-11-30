"""The facts of DG004 and the text generated from them (three diary days, comments, dating slip, footer)."""
from _dataset import arguments, load_example, output_dir, write_json
from examples.DG004 import world as W, text as T


def make(dataset, doc, output):
    if doc != 'DG004':
        raise ValueError('the facts-and-text example covers DG004')
    load_example(dataset, doc)
    world = W.make()
    constants = {name: getattr(W, name) for name in ('SITE', 'TRENCH', 'RECORDER', 'DIRECTOR', 'TECH',
        'DATUM', 'CORNERS', 'DAYS', 'TYPES', 'SHAPES', 'BELONGS', 'SHERD_COLS', 'SHERDS', 'RECORD_ITEMS')}
    text = {'diary': [T.day1(world), T.day2(world), T.day3(world)], 'director_comments': [T.LEAD1, T.LEAD2, T.LEAD3],
            'dating_slip': T.slip_rows(), 'footer': [T.FOOTER, T.FOOTER2]}
    target = output_dir(output)
    write_json(target / '02_facts.json', {'doc_id': doc, 'constants': constants, 'facts': world})
    write_json(target / '02_text.json', text)
    return target


if __name__ == '__main__':
    args = arguments(__doc__)
    print(make(args.dataset, args.doc, args.output))
