# Sources and facts

## 1 Readers, purpose and relations between contents

First settle who reads the document, why, and which activity it serves; then decide its parts, the roles of its writers and its visual form.

DG004 serves the processing of archaeological records: the reader checks stratigraphic relations, follows renumbered finds, corrects counts and checks whether the work is complete. The daily diary, the comments, the register of finds, the counts and the field drawings are therefore different records of one activity.

The working instructions are in [document design](prompts/01_document_design.en.txt).

## 2 Searching and selecting material

| Material | Chosen for | Role in construction |
|---|---|---|
| References for documents and carriers | purpose, reading order, organization of information, visual features | design of text, layout and the relation of text and graphics |
| Specialist material | terms, rules, units, temporal and spatial relations | facts and the rules that apply |
| Visual assets | objects, handwriting, fonts, photographs, materials | the key visual elements |

The model reads the material and turns it into the design of the document and into program definitions. Specialist rules state their scope, fictional entities and values stay consistent, and assets go into the corresponding visual steps.

[01_document.py](code/01_document.py) reads the title, domain, image and questions of a document from the public data.

## 3 One set of facts

Entities, values, units, times, rules, states and spatial relations are defined in one place. Text, tables, graphics and reference computations use corresponding facts.

The facts of DG004 comprise the people and trenches, the daily activities, the stratigraphic relations, the descriptions and positions of the finds, the sherd counts and the corrections of their assignment, surface elevations, plan shapes and section boundaries. See [examples/DG004/world.py](code/examples/DG004/world.py).

```python
from examples.DG004 import world
facts = world.make()
```

Shared constants hold stable information such as artefact classes, shapes and units; the facts returned by `make()` hold the activities, relations and corrections recorded on the page.

## 4 Text from the facts

The facts are written as continuous content in the appropriate genre, and the purpose and relations of each part are made explicit. A fact that appears several times is generated from the same variable, so that text, tables and graphics cannot disagree.

[examples/DG004/text.py](code/examples/DG004/text.py) produces the three diary days, the director's comments, the register, the dating slip and the footer.

```python
from examples.DG004 import text
diary = [text.day1(facts), text.day2(facts), text.day3(facts)]
```

The renumbering of a find appears both as a correction in the diary and in the register; the transfer of sherds appears both as a correction note and as an update of the counts. [02_facts_and_text.py](code/02_facts_and_text.py) writes these facts and the text for reading next to the final image.
