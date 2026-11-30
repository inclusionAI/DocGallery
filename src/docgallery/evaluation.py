"""Score a set of predictions with explicit denominators and version binding.

Rules (see README.md, section Scoring):
- every question of the selected documents is in the denominator; a question without a prediction is
  scored as an empty answer (incorrect);
- a prediction flagged technical_failure=true (with a failure_reason) is excluded from the denominator.
"""
from collections import defaultdict
from pathlib import Path
import hashlib

from .dataset import load_questions, load_annotations
from .prompts import input_binding, PROTOCOL_FILE
from .scorer import grade, SCORER_VERSION

BINDING_KEYS = ['prompt_sha256', 'image_sha256', 'question_revision', 'protocol_id']


def metric(rs):
    valid = [r for r in rs if not r['excluded']]
    strict = sum(r['strict_pass'] is True for r in valid)
    return {'total': len(rs), 'excluded': len(rs) - len(valid), 'denominator': len(valid),
            'strict_correct': strict, 'strict_accuracy': strict / len(valid) if valid else None,
            'content_correct': sum(r['content_correct'] is True for r in valid),
            'format_compliant': sum(r['format_compliant'] is True for r in valid)}


def evaluate(root, predictions, *, doc_ids=None, skip_unknown=False, question_ids=None):
    questions = {q['id']: q for q in load_questions(root, doc_ids=doc_ids)}
    if question_ids is not None:   # score a list of questions only, e.g. the 93-question tool subset
        questions = {qid: q for qid, q in questions.items() if qid in question_ids}
        if not questions:
            raise ValueError('No questions from the selected list are present in this dataset.')
    gold = load_annotations(root)
    seen, results, skipped = set(), [], 0
    for p in predictions:
        qid = p.get('id')
        if qid not in questions:
            if skip_unknown:
                skipped += 1
                continue
            raise ValueError('unknown or out-of-scope prediction id: ' + str(qid))
        if qid in seen:
            raise ValueError('duplicate prediction: ' + qid)
        seen.add(qid)
        q = questions[qid]
        binding = input_binding(q, root)
        if not isinstance(p.get('answer'), str):
            raise ValueError(qid + ': answer must be the raw final-answer string; do not pass a parsed JSON object or an API response envelope')
        for k in BINDING_KEYS:
            if p.get(k) != binding[k]:
                raise ValueError(f'{qid}: stale or missing {k}; render the inputs again for this data folder')
        failure = p.get('technical_failure', False)
        if type(failure) is not bool:
            raise ValueError(qid + ': technical_failure must be a boolean')
        if failure and not p.get('failure_reason'):
            raise ValueError(qid + ': technical_failure requires failure_reason')
        result = grade(p['answer'], q, gold[qid], technical_failure=failure)
        result['doc_id'] = q['doc_id']
        if failure:
            result['failure_reason'] = p['failure_reason']
        results.append(result)
    # A missing prediction is an unanswered question, not a smaller test set.
    for qid, q in questions.items():
        if qid not in seen:
            result = grade('', q, gold[qid])
            result.update(doc_id=q['doc_id'], issue_type='missing_prediction')
            results.append(result)
    by_doc = defaultdict(list)
    for r in results:
        by_doc[r['doc_id']].append(r)
    summary = {'all': metric(results), 'skipped_unknown_ids': skipped}
    sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
    summary['evaluation_binding'] = {
        'scorer_version': SCORER_VERSION, 'scorer_sha256': sha(Path(__file__).with_name('scorer.py')),
        'annotations_sha256': sha(Path(root) / 'annotations/test.jsonl'),
        'public_questions_sha256': sha(Path(root) / 'data/test.jsonl'),
        'public_protocol_sha256': sha(Path(root) / PROTOCOL_FILE),
        'doc_ids': sorted(doc_ids) if doc_ids else None}
    return results, summary, {k: metric(v) for k, v in sorted(by_doc.items())}
