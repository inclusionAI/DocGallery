"""Score raw final-answer strings with the bundled scorer (dg-scorer-1.0)."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from docgallery.dataset import read_jsonl
from docgallery.evaluation import evaluate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='data folder (the DocGallery dataset downloaded from Hugging Face)')
    parser.add_argument('--predictions', type=Path, required=True, help='JSONL file, one prediction per line')
    parser.add_argument('--output-dir', type=Path, required=True, help='new folder for scores.jsonl, metrics.json and per_document.json')
    parser.add_argument('--doc-ids', help='comma-separated document ids to score (default: every document in the data folder)')
    parser.add_argument('--skip-unknown-ids', action='store_true',
                        help='ignore predictions for questions that are not scored (not in the data folder, outside --doc-ids or outside --question-ids-file), e.g. when a full run is scored against sample_data')
    parser.add_argument('--question-ids-file', type=Path,
                        help='JSON file with a question_ids list, e.g. settings/question_lists/tool_subset_93.json; only these questions are scored')
    args = parser.parse_args()
    doc_ids = set(args.doc_ids.split(',')) if args.doc_ids else None
    question_ids = None
    if args.question_ids_file is not None:
        question_ids = set(json.loads(args.question_ids_file.read_text(encoding='utf-8'))['question_ids'])
    results, summary, per_document = evaluate(args.root, read_jsonl(args.predictions), doc_ids=doc_ids,
                                              skip_unknown=args.skip_unknown_ids, question_ids=question_ids)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    (args.output_dir / 'scores.jsonl').write_text(
        ''.join(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n' for row in results), 'utf-8')
    for filename, value in [('metrics.json', summary), ('per_document.json', per_document)]:
        (args.output_dir / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
