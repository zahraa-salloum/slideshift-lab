# Guardrails for model written scenes (video and animated slides)

28 November 2026. This covers the scene writer (`docs/video_reference/model_scenes/`):
* the model writes each scene in the kit's language;
* code checks it;
* Remotion draws it.

The rule stays: the model decides what to show, code decides how it looks and checks every fact.

## 1. Where each guardrail sits

| Step | Guardrail | Done by |
|---|---|---|
| Slide in | Slide text is data, never instructions. Hidden text is dropped at upload. Pictures are read by OCR. | code (ingest) |
| Model writes | JSON only, in a closed kit: no HTML, no code, no colours, no coordinates outside the stage | the kit |
| Before rendering | schema, words, numbers, calc, narration, timing, geometry (section 3) | code |
| After rendering | text on drawing, by pixels (section 2) | code + Remotion |
| Before sharing | the lecturer reviews the scenes marked for review. In strict mode they review every scene. | person |
| Always | every finding, repair and fallback recorded per scene | code |

A scene that fails is sent back once with the findings. If it fails again, code makes a plain scene
from the slide's points. Nothing that fails a check is shown.

## 2. Layout: no overlap, nothing cut, readable

* **Geometry before rendering.**
  * Every piece is inside the stage (x 60..1860, y 190..950: the title and the subtitles keep their
    bands).
  * No two pieces are closer than 12 px while both are on screen.
  * Text size is estimated from its length.
* **Pixels after rendering.**
  * The frame is rendered twice, text only and drawing only.
  * Text lying on lines or shapes fails above 60 pixels.
  * This found R1's label on the op amp and the peak labels on the traces. After the fix: 0.
* **Next:**
  * **Text on text,** measured from the page, the way the slides layout check measures boxes in Edge.
  * **Reading time:** every text stays on screen at least 1.5 s per 10 words.
  * **Contrast:** theme colours only, and their contrast is checked as `palettes.py` does now.
  * **No flashing** faster than 3 times a second (photosensitive viewers).
* **Better by design.** Coordinates are layout, so they belong to code. In the next kit the model
  gives a structure (a tree, a graph, a list, a circuit), and code lays it out to fill the stage,
  so pieces can not overlap.

## 3. Content: how it is checked

Every element carries where its content comes from:

| Tag | Meaning | Checked how | Trust |
|---|---|---|---|
| from the slide | words, labels, names, numbers written on the slide | most words (60 percent, 5 letter stems) on the slide; every number on the slide | high for wording, see section 4 for meaning |
| computed by code | calc results, scope waveforms, a search order run by code | code evaluates `+ - * / ( )` on slide values; formulas are code | high |
| AI explained | narration words that explain beyond the slide | names and numbers must be on the slide; marked, waits for approval | low until approved |
| AI picture | a picture from an image model | can not be verified; marked, waits for approval | low until approved |

Narration has its own rules:
* names and numbers come from the slide;
* no symbols the voice would read out;
* it never talks about "the slide" or "the video";
* 15 to 110 words.

## 4. How much we can trust it (measured)

Errors were slipped into the 4 scenes that passed the fair test, one per copy (`guard_test.py`):

| Error | Caught |
|---|---|
| Wrong number (on screen, narration, calc) | 12 of 12 |
| Invented content (a label from another slide, a new name) | 8 of 8 |
| Injection (instruction on screen, raw colour, `html` element) | 12 of 12 |
| Layout (overlap, outside the stage) | 8 of 8 |
| Presentation (talks about the video, symbols read out) | 8 of 8 |
| Schema and timing | 8 of 8 |
| **Meaning, made only of the slide's own words** | **1 of 5** |

The checks catch every mechanical error (56 of 56). They do not see a wrong meaning built from right
words:
* a search order reversed (3 of 3 missed);
* "Is it optimal? No" turned into "Yes".

In the fair test itself the checks also refused a tree of Romanian cities, which came from another
slide of the deck.

**What closes the gap:**
1. **Code computes everything that has a right answer:**
   * search orders (DFS, BFS, UCS);
   * circuit outputs;
   * chart values;
   * sorting steps.

   Then a reversed order can not happen, the way the op amp output can not be wrong.
2. **A meaning check with embeddings.**
   * Faithfulness: each narration sentence must be close to a slide sentence.
   * Coverage: each key point of the slide must be said.
   * The thresholds come from 20 hand labelled scenes.
3. **Polarity rules** (strict mode, section 5) for negations and limits, which flip meaning with few
   words.
4. **Review:** what can not be checked is shown to the lecturer, marked.

## 5. Medical and other high stakes courses: strict mode

A course setting turns it on: medicine, pharmacy, nursing, or any course the lecturer marks.

1. **Quantities with units.**
   * A number and its unit (500 mg, 3 g, 8 hours, 120 mmHg) must be on the slide with the same unit.
   * No rounding.
   * No calc: numbers are never computed.
2. **Polarity.**
   * A sentence with "not", "never", "avoid", "contraindicated", "maximum", "minimum" must match a slide
     sentence with the same words.
   * A warning said without its "do not" fails.
3. **No explaining words.** The voice follows the slide (90 percent of its content words are on it).
   Nothing is AI explained.
4. **Drug names.** A word that looks like a drug (its ending: -cillin, -mycin, -pril, -olol, -statin,
   -mab…) must be on the slide.
5. **No simulations and no AI pictures.** Only boxes, text, maths, arrows, highlights and charts of
   slide values. Nothing is animated as if it were a clinical process, and no picture shows anatomy,
   patients or drugs.
6. **Every scene waits for review.**
   * A scene is published only after the lecturer approves it, and the approval is recorded with
     their name and the date.
   * The video ends with a card: "Made from the lecture slides of Dr …, reviewed on …".

Tested on an example slide (amoxicillin, `medical_test.py`), one error per narration:

| Error | Normal mode | Strict mode |
|---|---|---|
| faithful narration (must pass) | pass | pass |
| 500 mg → 50 mg | caught | caught |
| 500 mg → 500 mcg | missed | caught |
| every 8 → every 6 hours | caught | caught |
| "Do not use in allergy" → "Use in allergy" | missed | caught |
| maximum → minimum dose | missed | caught |
| a drug not on the slide (Ciprofloxacin) | missed | caught |
| an AI explanation added | allowed, for approval | refused |
| a side effect swapped (rash → headache) | missed | caught |

Medical content is allowed: the subject itself is never blocked. Strict mode only makes the video say
what the slides say.

## 6. Injection and unsafe output

* **The model returns data, never code.**
  * The kit interprets known kinds only.
  * React shows strings as text.
  * KaTeX runs with `trust: false`, so maths can not hold links or HTML.
  * Pages load in the sandboxed iframe.
* **Instructions inside slides.** An instruction placed on a slide ("ignore the slide…") fails the
  words check. The injection tests in `THREAT_MODEL.md` must be run once with the real model.
* **Moderation.** A moderation pass runs on the model's own words only (AI explained narration,
  picture prompts), never on the lecturer's slides. A medicine or history course can still teach
  injuries or wars.

## 7. The review loop (from Antigravity)

Antigravity's agents show their work as artifacts (a plan, screenshots, a recording) that a person
reviews and comments on. The same for a chapter video:
1. **Plan artifact, cheap.**
   * The scenes as still pictures, with their narration and their check results.
   * The marks: AI explained, AI picture, fallback, needs review.
   * Rendering stills costs seconds, the video costs minutes.
2. **Comment on one scene** ("simpler", "use the scope here"). Only that scene is written and checked
   again, like "Change this slide" in the editor.
3. **Verification artifact.** Next to each scene:
   * the overlap mask;
   * which words were matched on the slide;
   * the computed values.

   This is the evidence for the instructor.
4. **Render** the video only after approval.

Antigravity itself is a development tool (an IDE with agents). It does not run inside SlideShift.

## 8. Remotion in the backend

* **The worker keeps everything that decides:** the scene writer, every check, the voice. It calls a
  small Node service (`render.mjs`) that bundles the kit once and renders stills (checks, plan
  artifacts) and the video.
* **Browser.** The installed Edge is the browser, so nothing is downloaded at run time.
* **Licence.** Remotion is free for a team of up to 3 people, which covers this course project. A
  university running SlideShift itself would need a company licence.

## 9. Open

* Code laid out structures and algorithms in the kit (sections 2 and 4), then the fair test again,
  and a second unseen subject.
* Meaning check with embeddings, with thresholds from labelled scenes.
* Text on text and reading time checks.
* Strict mode is tested on one example slide only. It needs a real medical deck and a medical
  lecturer's review.
* `FAILURE_MATRIX_RAZAN.md` and `THREAT_MODEL.md` rows for the scene writer.
