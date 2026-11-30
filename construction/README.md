# How DocGallery is built

This folder describes how the document images and the multi-hop questions of DocGallery are constructed, following Figures 2 and 3 of the paper, and gives code for one worked example and three further visual examples. Document and question ids are the public ids DG001 to DG120.

A document goes from the choice of material, the organization of its facts and its visual design to question planning, checking by two independent programs, review against the final image and finalization.

```mermaid
flowchart TD
    A[Search and select material] --> B[Purpose and one set of facts]
    B --> C[Text, layout and visual elements]
    C --> D[Rendering and page review]
    D --> E[Freeze the document]
    E --> F[Plan the question]
    F --> G[Reading and reasoning sub-questions]
    G --> H[Hops and reference solution]
    H --> I[Two programs agree]
    I --> J[Review against the final image]
    J --> K[Finalize the records]
    D -->|fix text or graphics| C
    I -->|fix conditions or computation| F
    J -->|fix evidence or derivation| G
```

| Reading order | Content |
|---|---|
| [01 Sources and facts](01_sources_and_facts.md) | choice of subject, use of reference material, one set of facts, the text |
| [02 Rendering](02_rendering.md) | structure of Figure 2, key visual elements, rendering and page review |
| [03 Questions](03_questions.md) | structure of Figure 3: planning, sub-questions, hop graph, two programs, review against the page |
| [04 Finalization](04_finalization.md) | answer format, organization of the annotations, final checks |

The worked example is DG004, a fictional handwritten record of an archaeological excavation with three diary days, red-pen comments, a register, a sherd count, a plan and a section. It expresses one set of facts as text, graphics and rules, which shows how the questions connect them. DG012, DG014 and DG083 show the implementation of a 3D station model, a geological model and the perspective projection of an instrument panel.

The working instructions of the three stages are in [prompts/](prompts/): [document design](prompts/01_document_design.en.txt), [question design](prompts/02_question_design.en.txt) and [page review](prompts/03_page_review.en.txt), each in Chinese (`.zh.txt`) with an English translation (`.en.txt`).

## Code

| File | Purpose |
|---|---|
| [01_document.py](code/01_document.py) | title, domain, image and questions of a document in the public data |
| [02_facts_and_text.py](code/02_facts_and_text.py) | the facts of DG004 and the diary text generated from them |
| [03_evidence.py](code/03_evidence.py) | evidence regions of a document, the questions citing them and their pixel boxes |
| [04_render.py](code/04_render.py) | renders an HTML page to an image and records the boxes of the regions marked `data-r` |
| [05_programs_and_hops.py](code/05_programs_and_hops.py) | runs the two solvers of DG004 and checks them against the reference answers, hops and evidence |
| [06_viewer.py](code/06_viewer.py) | writes a self-contained page with a document, its questions, answers, hops and evidence boxes |
| [07_checks.py](code/07_checks.py) | final checks with the scorer of this repository |
| [examples/](code/examples/) | DG004 (facts, text, two solvers), DG012, DG014, DG083, the glyph transformation of the handwriting (`handwriting.py`), the hop catalogue (`hops.py`) and the renderer (`render.mjs`) |

`_dataset.py` resolves paths in the data folder, checks the image hashes and loads the scorer from `src/docgallery/`.

```
python -m pip install -r construction/code/requirements.txt
npm --prefix construction/code install          # only for 04_render.py

python construction/code/01_document.py         --dataset DocGallery --output walkthrough
python construction/code/02_facts_and_text.py   --dataset DocGallery --output walkthrough
python construction/code/03_evidence.py         --dataset DocGallery --output walkthrough
python construction/code/05_programs_and_hops.py --dataset DocGallery --output walkthrough
python construction/code/06_viewer.py           --dataset DocGallery --output walkthrough
python construction/code/07_checks.py           --dataset DocGallery --output walkthrough

# the viewer and the checks take any document
python construction/code/06_viewer.py --dataset DocGallery --doc DG012 --output walkthrough
python construction/code/04_render.py --html page.html --width 3000 --height 4100 --scale 2 --output render_output
```

`--dataset` is the data folder downloaded from Hugging Face; `--output` must lie outside the repository and the data folder. `05_programs_and_hops.py` recomputes the six answers of DG004 with both solvers and stops if either differs from the reference answer in the data. `04_render.py` writes `render.png` and `render.json`; the region boxes are in pixels of the final image.

## What is and is not released

The data on Hugging Face contains the HTML source of the 79 pages rendered from HTML (`source_html/`). The construction code of every individual document is not released at this point: it was written for the authoring workflow and still carries settings of that workflow. This folder releases the method and the complete code of the examples above.
