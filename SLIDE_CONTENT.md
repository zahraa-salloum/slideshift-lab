# What Lecture Slides Contain

A list of what a PDF or PowerPoint lecture deck can hold, and a plan for
handling each one. Written on 15 October 2026.

## The main five

* **Text**: titles, paragraphs, bullets and sub bullets
* **Images**: photos, screenshots, figures
* **Diagrams**: drawn as one picture, or built from PowerPoint shapes
* **Tables**
* **Equations**

## Other content

* **Charts and graphs**: bar, line and pie charts. In PowerPoint they are often
  real chart objects with the numbers inside, not pictures.
* **Code snippets**: very common in computer science lectures
* **Shapes and SmartArt**: arrows, boxes, flowcharts and process diagrams
* **Icons and clip art**
* **Hyperlinks** to websites, papers or other slides
* **Video and audio**: PowerPoint only
* **Speaker notes**: PowerPoint only, sometimes kept in a PDF
* **Callouts and highlights**: text boxes, colored words, underlines

## Structure

* **Title and section slides** that split the lecture into parts
* **Agenda or outline slides**
* **Summary or recap slides**
* **References slides**
* **Exercise, question and quiz slides**

## Design and template

* **Logos**, usually on every slide
* **Headers and footers**: course name, lecturer, date
* **Slide numbers**
* **Backgrounds and theme colors**
* **Watermarks** such as "Draft"

## Behaviour (PowerPoint only)

* **Animations and builds**: bullets that appear one by one. The order often
  follows the teaching flow.
* **Transitions** between slides

## Problem cases

* **Scanned slides**: the whole page is one image with no text layer
* **Handwriting and annotations** added with a pen
* **Text inside images**, such as a screenshot of a table
* **Mixed languages**, such as Arabic and English on one slide

## Plan for handling each one

The design rule stays the same for everything below. The model decides what
to show and refers to content by its id. Code decides how it looks and where
it goes. The model never writes a position, a size, a color or raw HTML.

Priority: **1** before the real model runs, **2** if time allows, **3** out of
scope for now (state it clearly in the report).

| Content | What the lab does today | Plan | Priority |
|---|---|---|---|
| Text, bullets, sub bullets | Read from PDF and PowerPoint with bullet levels. Checked for added, lost and changed text and for bullet structure. | Keep as it is | done |
| Images | Done. Cropped at upload and placed by id. The figures check fails a missing, unknown, repeated or moved figure. | Crop each picture from the slide, give it an id, and let the model place it by id in a component. Code sizes it. The layout check treats it as a box so overlap is still caught. A new check fails a page where a picture from the slides is missing. | 1 |
| Diagrams drawn as one picture | Done, same as images | Same as images | done |
| Diagrams built from shapes | Text inside shapes is read, the drawing is lost | Crop the area of the slide image that holds the shape group and treat it as one picture | 1 |
| Charts | Done as pictures | Crop as a picture first. Later, for PowerPoint charts, read the numbers and offer them as a table. | 1 (picture), 2 (data) |
| Tables | PowerPoint tables are read as rows of text. PDF tables are not detected. Lesson mode has a table component. | Read PowerPoint tables as real rows and cells. Detect PDF tables with PyMuPDF. A check fails a page where a row or cell is lost. | 1 |
| Equations | Read as plain text, often broken | First check whether our test decks have equations. If they do, crop each one as a picture so it is never shown wrong. | 2 |
| Code snippets | Read as normal text, so spacing and line breaks can be lost | Detect monospace text and keep it as a code block with its spacing. Add a code component. A check fails code that was changed. | 2 |
| Icons and clip art | Counted as pictures | Skip very small pictures and logos so they do not clutter the lesson | 2 |
| Hyperlinks | Only the visible text is kept | Keep the address and show it as a link. Escape it like any other text. | 2 |
| Video and audio | Lost | Out of scope. Show a note on the page that the original slide had a video. | 3 |
| Speaker notes | Read from PowerPoint, off by default. When on, notes count as allowed source text. | Keep as it is. Notes are a known place for prompt injection, so they stay off by default. | done |
| Callouts and highlights | The text is kept, the emphasis is lost | Let the model mark a point as important by id. Code shows it with the callout component. | 2 |
| Title, section, agenda, summary slides | Treated like any other slide | Let lesson mode use them for the page structure (sections and headings) instead of repeating them as content | 2 |
| References slides | Treated as normal text | Keep as a plain list at the end of the lesson | 2 |
| Exercise and quiz slides | Treated as normal text | Map them to the quiz component. Answers must come from the slides. | 2 |
| Logos, headers, footers, slide numbers | Could leak into the lesson as content | Detect text and pictures that repeat on most slides and leave them out. This is close to the instructor's footer failure, so it needs a test. | 1 |
| Backgrounds and theme colors | Theme colors are guessed and then locked | Keep as it is | done |
| Watermarks | Could be read as text | Remove with the repeated content rule above | 2 |
| Animations and builds | Lost | Read the build order from PowerPoint and use it as a hint for the steps or reveal component | 3 |
| Transitions | Lost | Out of scope. They do not carry teaching content. | 3 |
| Scanned slides | No text, so the model only gets the slide image | Detect a slide with no text layer and show a clear warning. OCR is a later option. | 1 (warning), 3 (OCR) |
| Handwriting and annotations | Lost or read badly | Out of scope. Say so in the report. | 3 |
| Text inside images | Lost, but kept visually once images are cropped | Covered by images. OCR is a later option. | 3 |
| Mixed languages and right to left text | Not tested | Test with an Arabic deck. Make the page set the text direction for Arabic. | 2 |

## Order of work

1. Images, diagrams and charts as cropped pictures, with the missing picture check (done, except
   diagrams built from shapes)
2. Tables read as real rows and cells, with the lost cell check
3. Leaving out logos, headers, footers and slide numbers
4. A clear warning for scanned slides
5. Then the priority 2 items, starting with code snippets if our decks have many

Every item adds rows to FAILURE_MATRIX.md as it is built. Images also add a
row to THREAT_MODEL.md, since a picture can hide instructions.
