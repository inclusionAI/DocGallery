# Questions

Figure 3 comprises Plan the Question, Build Sub-questions, Compose Hops and Validate & Revise. A question is planned from the facts of the document and from what is actually visible on the page, its steps form a dependency graph, and two programs and a review of the page check it.

## 1 Planning a question

Settle the target, object, time, scope, conditions, the result sought and the answer format. Prefer targets that require linking regions, applying rules or updating states, so that different contents of the page become necessary evidence.

The questions of DG004 concern dating by stratigraphy and finds, matching find spots to the register, counts after corrections, records across days, elevations and the section, deadlines and a geometric volume. Their design in code is in [examples/DG004/oracle.py](code/examples/DG004/oracle.py); the public question text is read from `data/test.jsonl`. The working instructions are in [question design](prompts/02_question_design.en.txt).

## 2 Reading and reasoning sub-questions

A reading sub-question obtains a value, text, object, symbol or rule; a reasoning sub-question uses these results to link, update a state, apply a rule, compute or decide.

The steps of DG004_Q3:

| Step | Sub-question | Input | Output |
|---|---|---|---|
| 1 | How many sherds of each class do the two units have? | count table | original counts of H21 and H22 |
| 2 | What does the later record correct? | diary of the 16th | count and new assignment of bag 2 |
| 3 | What are the counts after the correction? | steps 1 and 2 | H21 minus bag 2, H22 plus bag 2 |
| 4 | What are the total and the share asked for? | step 3 | total of H21, share of sand-tempered ware in H22 |

After the correction H21 has 63 sherds and H22 has 76, of which 43 are sand-tempered, a share of 56.6%.

## 3 Hop graph and reference solution

Each sub-question records its operation, inputs, upstream nodes, evidence on the page and intermediate result. [examples/hops.py](code/examples/hops.py) defines the nodes, checks the dependencies and counts reading and reasoning steps separately.

```mermaid
flowchart LR
    A[Read the count table] --> C[Update assignment and counts]
    B[Read the correction note] --> C
    C --> D[Compute total and share]
```

The reference solution explains the content of the evidence, the record or edition adopted, the rules that apply, the computation and the key choices; its intermediate results correspond to the outputs of the nodes. The depth of reasoning follows the dependency paths and distinguishes direct reading from operations on earlier results.

## 4 Two programs

The reference program `solve` computes the answers, intermediate results and reference solution; the second program `solve_alt` uses a different method. The two are compared question by question and follow the same rules for units, boundaries, states and rounding.

```python
from examples.DG004 import world, oracle
facts = world.make()
reference = oracle.solve(facts)
alternative = oracle.solve_alt(facts)
for qid in reference:
    assert reference[qid]["answer"] == alternative[qid]
```

The dating questions use tracing of relations and fixed-point propagation; the counting questions use totals after correction and item-by-item transfers. [05_programs_and_hops.py](code/05_programs_and_hops.py) checks the results against the reference answers of the public data and links them to the evidence boxes.

## 5 Checking hops and the meaning of the question

Go back from the final result through every step and confirm that each upstream result is used later and that the evidence supports each conclusion. Look for steps that do nothing, chains that can be bypassed, shorter solutions, leaks in the question and alternative interpretations.

Check object, time, scope, conditions, rules and boundaries question by question, and make the result unique and the answer format explicit. A wrong target or condition is fixed in the question; a wrong split or dependency in the nodes; a wrong computation in the program.

## 6 Review against the final image

Locate the evidence of each step on the final image and check that the facts can be read, corrections are understood correctly, the graphics support the derivation, the evidence boxes are accurate and the reference solution agrees with the page. [06_viewer.py](code/06_viewer.py) shows the questions, final image, reference answers, reference solutions, hops and evidence of a document.

After a change to the document, render again and recompute the affected answers, dependencies and coordinates; after a change to a question, update its answer, reference solution and hops together.
