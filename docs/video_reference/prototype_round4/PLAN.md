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

## Next

* Rerun atoms with round 4 (chemistry: cycle, compare and bars should appear).
* Move into the backend:
  * the director call after the lesson plan, next to the storyboard;
  * `check_visual` and the zoom rules in `pipeline/checks/`;
  * the chart drawings into the illustrated player.
* "Animate this slide" in the lesson editor: the same director for one slide, silent.
