"""Public fields of a question and the binding of predictions to the version of a question.

prompt_sha256 is a hash of the public content of a question: the answer protocol, the question text,
the output schema and the field specifications. A prediction carries it, together with image_sha256,
question_revision and protocol_id, so that it is always scored against the version of the question the
model received. It is not the hash of the full rendered user message, which also contains the budget
sentence; code/build_prompt.py records that hash separately (rendered_user_sha256).
"""
from pathlib import Path
import hashlib
import json

PUBLIC_FIELDS = {'id', 'doc_id', 'image', 'image_sha256', 'question', 'language', 'protocol_id',
                 'question_revision', 'output_schema', 'field_specs'}
PROTOCOL_FILE = 'docs/answer_protocol.zh.md'


def public_content(question, root):
    if question.get('protocol_id') != 'dg-json-1.0':
        raise ValueError('unknown protocol')
    if set(question) - PUBLIC_FIELDS:
        raise ValueError('unexpected or private input fields')
    if not isinstance(question.get('output_schema'), dict) or not isinstance(question.get('field_specs'), dict):
        raise ValueError('load the question through load_questions before building its content')
    protocol = (Path(root) / PROTOCOL_FILE).read_text(encoding='utf-8')
    schema = json.dumps(question['output_schema'], ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    specs = json.dumps(question.get('field_specs', {}), ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return protocol + '\n\n## 本题\n' + question['question'] + '\n\n## 本题输出模式\n' + schema + '\n\n## 本题字段约定\n' + specs


def input_binding(question, root):
    content = public_content(question, root)
    return {'id': question['id'], 'protocol_id': question['protocol_id'],
            'question_revision': question['question_revision'],
            'prompt_sha256': hashlib.sha256(content.encode()).hexdigest(),
            'image_sha256': question['image_sha256']}
