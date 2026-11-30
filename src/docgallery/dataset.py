"""Load the public questions and the reference annotations of a data folder.

Layout of a data folder (the DocGallery dataset on Hugging Face):
  data/test.jsonl               public fields of every question, one JSON object per line (no answers)
  annotations/test.jsonl        reference answer and annotations of every question
  docs/answer_protocol.zh.md    the answer protocol that is part of every prompt
  images/<doc_id>/<file>        page images
"""
from pathlib import Path, PurePosixPath
import json

from .prompts import PUBLIC_FIELDS


def runtime_record(stored):
    result = dict(stored)
    for key in ['output_schema', 'field_specs']:
        if isinstance(result[key], str):
            result[key] = json.loads(result[key])
        if not isinstance(result[key], dict):
            raise ValueError(key + ' must decode to an object')
    return result


def read_jsonl(path):
    seen = set()
    with Path(path).open(encoding='utf-8') as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip():
                raise ValueError(f'{path}:{line_no}: blank JSONL line')
            record = json.loads(line)
            if not isinstance(record, dict) or not isinstance(record.get('id'), str):
                raise ValueError(f'{path}:{line_no}: missing string id')
            if record['id'] in seen:
                raise ValueError('duplicate id: ' + record['id'])
            seen.add(record['id'])
            yield record


def safe_path(root, relative):
    if not isinstance(relative, str) or '\\' in relative:
        raise ValueError('paths must be portable POSIX-relative strings')
    p = PurePosixPath(relative)
    if p.is_absolute() or '..' in p.parts or ':' in relative:
        raise ValueError('path escapes the data folder')
    root = Path(root).resolve()
    target = (root / relative).resolve()
    if not target.is_relative_to(root):
        raise ValueError('resolved path escapes the data folder')
    return target


def load_questions(root, *, doc_ids=None):
    for stored in read_jsonl(Path(root) / 'data/test.jsonl'):
        q = runtime_record(stored)
        extra = set(q) - PUBLIC_FIELDS
        if extra:
            raise ValueError('unexpected or private input fields: ' + str(sorted(extra)))
        if doc_ids is not None and q['doc_id'] not in doc_ids:
            continue
        safe_path(root, q['image'])
        yield q


def load_annotations(root):
    return {x['id']: x for x in read_jsonl(Path(root) / 'annotations/test.jsonl')}
