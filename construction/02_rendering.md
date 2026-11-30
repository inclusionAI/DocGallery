# Rendering

Figure 2 organizes image construction into World Facts, Structure, Key Elements and Rendering. The facts define the content, the structure organizes reading, dedicated drawing programs produce the visual elements, and rendering produces the image and the coordinates of its regions.

## 1 Content and page structure

Design the canvas size, the positions of the regions, the reading order, the roles of the fonts and the relations between pieces of information. Text, tables, legends, rules and graphics express the facts together.

The four pages of DG004 are three diary pages and one page with plan, section and register. The record, the director's comments and the technician's register use different hands and ink colours; the dating slip is printed. Corrections in the diary change how the reader interprets the register or the drawings.

```text
facts -> text and tables -> page layout
                   \-> handwriting, graphics and labels -> page composition
```

## 2 Handwriting

Handwriting chooses the ink of each character according to the writer, applies an independent variation to every occurrence of a character, and arranges the characters by spacing, line spacing, baseline, indentation and line breaking. Ink colour, crossings-out, comments and hand-drawn lines complete the page.

The character ink of DG004 comes from the isolated-character samples of CASIA-HWDB1.1 (Liu et al., ICDAR 2011). The processing is: character index, sampling by writer, smooth elastic deformation, scaling, rotation and shear, variation of pen pressure, arrangement and composition.

[examples/handwriting.py](code/examples/handwriting.py) gives the numerical implementation of the variation of one character. `transform_glyph` takes an ink array and returns the transformed array and the transformation parameters; the samples themselves are not part of the release and must be obtained from the database.

## 3 Programs for different visual content

| Example | Order of processing | Code |
|---|---|---|
| DG004 handwritten record | facts and text, glyph variation, line arrangement, composition of ink and graphics | [facts and text](code/examples/DG004/), [glyph variation](code/examples/handwriting.py) |
| DG012 3D station model | layered facts, solids, triangle meshes, transparent materials, lighting and outlines | [3D model and rendering](code/examples/DG012/) |
| DG014 geological map | terrain and stratigraphic facts, deformation, faults and intrusions, classification of units, map and section | [terrain and geological model](code/examples/DG014/) |
| DG083 instrument scene | instrument facts, textures of panels and objects, planar perspective transformation, scene composition | [facts and projection](code/examples/DG083/) |

These implementations show how different visual branches turn facts into graphics. The result on each final image can be read with [03_evidence.py](code/03_evidence.py) and [06_viewer.py](code/06_viewer.py).

## 4 Rendering and coordinates

Text, graphics and materials are organized as HTML and CSS or as image layers. Once the browser has loaded fonts and images, it writes the pixel image at the given canvas size and scale and reads the boxes of the regions marked with `data-r`.

[04_render.py](code/04_render.py) calls [render.mjs](code/examples/render.mjs), which uses a browser managed by Puppeteer; the page, the output folder, the size and the scale are arguments.

```text
coordinate in the final image = CSS coordinate of the page x rendering scale
```

Handwritten ink and projected scenes are mapped into the final image by their own geometric transformations, which gives the evidence regions the questions refer to.

## 5 Page review and freezing the document

Review the whole page for the relations between its contents, the reading order, the visual organization and the density of useful information, then check text, numbers, legends, labels, leader lines, graphics and rules region by region. Check that every fact is actually shown on the page and that key content can be read reliably.

After changes to text, graphics or layout, render again. Once the document is settled, its facts, text, visual design and final image are frozen and question design starts from them. See [page review](prompts/03_page_review.en.txt).
