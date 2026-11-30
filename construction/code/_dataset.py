"""Read the documents, images, questions and annotations of a DocGallery data folder given by the reader."""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
CODE = Path(__file__).resolve().parent
REPOSITORY = CODE.parents[1]
DATASET_ROOT = None


def read_jsonl(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        return [json.loads(line) for line in stream if line.strip()]


def inside(root, relative):
    relative = Path(relative)
    if relative.is_absolute():
        raise ValueError('paths in the records must be relative to the data folder')
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError('a path in the records leaves the data folder')
    return path


def load_example(dataset, doc='DG004'):
    """The record of one document, its questions (schemas decoded) and their annotations; images are checked."""
    global DATASET_ROOT
    root = Path(dataset).resolve()
    DATASET_ROOT = root
    questions = [q for q in read_jsonl(root / 'data/test.jsonl') if q['doc_id'] == doc]
    if not questions:
        raise ValueError('no such document in the data folder: ' + doc)
    ids = {q['id'] for q in questions}
    annotations = {a['id']: a for a in read_jsonl(root / 'annotations/test.jsonl') if a['id'] in ids}
    document = next(d for d in read_jsonl(root / 'documents.jsonl') if d['doc_id'] == doc)
    verified_images = {}
    for q in questions:
        for field in ('output_schema', 'field_specs'):
            if isinstance(q.get(field), str):
                q[field] = json.loads(q[field])
        image = inside(root, q['image'])
        if image not in verified_images:
            with image.open('rb') as stream:
                verified_images[image] = hashlib.file_digest(stream, 'sha256').hexdigest()
        if verified_images[image] != q['image_sha256']:
            raise ValueError('the image does not match the question: ' + q['id'])
        if q['id'] not in annotations:
            raise ValueError('no annotation for the question: ' + q['id'])
    return root, document, questions, annotations


def output_dir(value):
    path = Path(value).resolve()
    if path == REPOSITORY or path.is_relative_to(REPOSITORY):
        raise ValueError('write the output outside the repository')
    if DATASET_ROOT and (path == DATASET_ROOT or path.is_relative_to(DATASET_ROOT)):
        raise ValueError('write the output outside the data folder')
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('--dataset', required=True, help='DocGallery data folder (downloaded from Hugging Face)')
    parser.add_argument('--doc', default='DG004', help='document id, for example DG004')
    parser.add_argument('--output', required=True, help='output folder outside the repository and the data folder')
    return parser.parse_args()


def scorer():
    """The scorer of this repository (src/docgallery/scorer.py)."""
    sys.path.insert(0, str(REPOSITORY / 'src'))
    return importlib.import_module('docgallery.scorer')
