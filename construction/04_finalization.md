# Finalization

## 1 Answer format

A question states the fields, types, units, precision, order, times and transcription requirements of its final answer. The final response is only the JSON object the question prescribes.

`output_schema` declares the structure, `field_specs` the rules of each field, and `canonical_answer` holds the reference answer serialized by the common answer protocol.

## 2 Question, answer and process

| Content | Organization |
|---|---|
| Question | target, conditions and answer format |
| Reference answer | result on which the two programs agree |
| Reference solution | evidence, rules, choices, computation and intermediate results |
| Hops | operations, dependencies and evidence references |
| Evidence regions | public region ids and pixel boxes on the final image |

The single-value and list questions of DG004 are wrapped in object fields as the protocol requires.

## 3 Files of the data folder

| Path in the data folder | Content |
|---|---|
| `data/test.jsonl` | public questions, image paths, output schemas and field conventions |
| `annotations/test.jsonl` | reference answers, reference solutions, hops and evidence |
| `documents.jsonl` | title, domain, size and number of questions of each document |
| `images/` | final images |
| `docs/answer_protocol.zh.md` | the common answer protocol |

The prompt construction and the scorer are in `src/docgallery/` of this repository.

## 4 Final checks

The hash of each final image is computed from its bytes and bound to the question records; question ids, image sizes, evidence boxes and hop references are checked. With the scorer, the canonical reference answers score in full and answers with extra explanation are rejected.

[07_checks.py](code/07_checks.py) reads these contents from the data folder and writes the result of each check per question.
