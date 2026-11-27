# Round 4: a director decides, zoom becomes rare (27 November 2026)

Feedback on round 3: the zoom is good, but most scenes zoomed, and moving between parts was
confusing. The model should ask itself how to make each slide simpler, whether the figure is good
enough, and whether a chart would explain it better.

## The director (one vision call per chapter, Flash Lite, about $0.003)

For every slide it gets the text and, for slides with a figure, the picture with facts measured by
code: its pixels, how much it is stretched on screen (`stretched` when over 1.6x), the height of
its small text on screen (`text_px`, lower quartile, so headings do not hide tiny text), and its
word count. For each slide it writes down:

* `simpler`: how to make the slide simpler for a student;
* `figure_ok` and `why`: is the figure sharp, readable and enough;
* `decision`:
  * `keep` the lecturer's figure, still;
  * `rebuild` it as a chart drawn by code (cycle, flow, stack, compare, cards, bars, each card
    with a drawing from the kit);
  * `none` (admin and part titles);
* `zoom`: the one part worth a closer look, only when its text is too small;
* `say`: new narration that explains the slide in the order the visual is built.

The prompt states the trade-off. A chart drawn by code is sharp, uses the theme colours and builds
with the voice. A kept figure is shown still. So a figure is kept only when it holds something a
chart can not show: a photo, an illustration, or a diagram with many connections.

## Checks by code (the model decides what, code decides how)

* Every chart label must be on the slide or in the figure's OCR words: 70 percent of its words,
  and no number that is not on the slide. A refused chart falls back to the figure.
* Every bar value is a number written on the slide.
* Narration is checked the same way, and must not talk about the video. A refused line keeps the
  old one.
* Zoom happens only when the director asks, the part is found, and its text is under 18 px on
  screen. It is capped at a quarter of the scenes, smallest text first: one slow zoom in, held,
  then back out.
* A kept figure no longer moves. The part being spoken about is outlined, and the rest dims to
  half for a moment.

## Result on C3

* The director's decisions are listed in `report.json` under `director`.
* About 5 or 6 slides are rebuilt as charts and about 7 are kept. Zoom is used on 0 or 1 slide.
* The decisions vary a little between calls. The product should use temperature 0 and cache the
  decisions with the run.

## Fixed after review: "Is It an Agent?"

* **The voice said "check mark" again and again.** The backend script for the table slide was a
  raw dump of the table, with ✅ and ❌ in it.
  * Narration with any symbol or emoji is now refused.
  * Narration for a table must name every row by its own words.
* **The narration check refused good explaining words** ("evaluating", "criteria").
  * The check now looks at facts: numbers, and names that are not on the slide (it catches an
    invented "Google Nest").
  * Plain explaining words are allowed.
* **A refused line is asked again once, with the reason.** If it still fails, a table is read row
  by row by code.
* **The table is redrawn:**
  * bigger rows that build with the voice;
  * large tick and cross marks;
  * an "Agent" or "Not an agent" verdict pill in the last column.
* **Backend:** the script step must never pass table symbols to the voice. Add a test with a ✅
  table.

## Fixed after review: sharper pictures, background removed

* **Take the picture from the PDF itself, not a crop of the rendered page.**
  * 12 of 14 C3 figures are one embedded image. Its native pixels are used.
  * 9 of them carry the author's own transparency mask. That is a perfect background removal,
    with no guessing.
  * The other 2 keep the crop. Plain backgrounds are still keyed out from the border.
* **Upscaled with Real-ESRGAN general x4v3** (ONNX, 5 MB, CPU, 1 to 3 s a figure), then sized
  to exactly what the screen needs, zoom included. Compared on the same figures:
  * FSRCNN: soft;
  * vector tracing: breaks the text;
  * Real-ESRGAN: sharp lines, clean text, true colours.
  * See `before_after_17.png` and `before_after_20.png`.
* **Bug found and fixed:** half transparent pixels faded twice (blended on white before
  upscaling, then their alpha applied again). They are now solid in their colour on white.
* **Bug found and fixed:** with sharper originals, OCR read more words and moved the multi agent
  figure onto the Human vs AI slide, pushing out its own figure. Now:
  * a figure never moves into a section that has its own figure;
  * it moves only when it shares almost nothing with its home section.
* **Backend:**
  * `pipeline/figures.py` should save the embedded image (`doc.extract_image` with its `smask`)
    when a figure is one picture, instead of `page.get_pixmap(clip=...)` capped at 1400 px;
  * `pipeline/images.py` or the video step gets the Real-ESRGAN step;
  * the model file stays in `.gitignore`, downloaded at setup.

## Next

* Rerun atoms with round 4 (chemistry: cycle, compare and bars should appear).
* Move into the backend:
  * the director call after the lesson plan, next to the storyboard;
  * `check_visual` and the zoom rules in `pipeline/checks/`;
  * the chart drawings into the illustrated player.
* "Animate this slide" in the lesson editor: the same director for one slide, silent.
