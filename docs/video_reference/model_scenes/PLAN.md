# Plan: the model writes each scene, code checks it (28 November 2026)

## Why

The op amp and atoms videos looked good partly because a developer (Claude) wrote scene code after
seeing each deck: the scope scene, the Remotion inverting amplifier, the rule that a slide titled
"Integrator" becomes a scope. A new subject would need new code. The goal is that SlideShift does this
alone for any deck. The pipeline's own model writes each scene, and code checks it, so the quality
comes from the system and not from a person.

## Design

1. **A kit, built once.** These are drawing pieces in React (Remotion), in the course colours.
   * Generic: node, box, arrow, line, path, text, tex (maths), highlight, mover (a dot travelling
     along a path), bars.
   * Domain sets: circuit (resistor, capacitor, opamp, ground, source, wire) and scope (traces of
     known waves).
   * The model can not draw anything else, write HTML, set a colour or run code.
2. **A scene language.** For each slide the model writes one JSON scene. Each element has:
   * a kit kind and its properties;
   * a position on the 1920 x 1080 stage;
   * `at`, the narration word that makes it appear (and `until`, when it goes).

   The model also writes the narration (`say`). Maths results never come from the model. A `calc`
   element names an expression and slide values, and code evaluates it and writes the number.
3. **Checks by code**, before anything is rendered or shown.
   * **Schema.** Known kinds only, ids unique, references exist, every element inside the stage,
     at most 40 elements, short strings.
   * **Words.** Every text, label and box comes from the slide (the same share rule as the lesson
     text check).
   * **Numbers.** Every number is written on the slide, or is a `calc` result.
   * **Timing.** Every `at` word is in the narration.
   * **Narration.** Facts, names and numbers from the slide, no symbols.
   * **Overlap.** After rendering, text on drawing is counted by rendering the frame twice, text only
     and drawing only (0 pixels allowed beyond a small tolerance), and text boxes on text boxes are
     measured.
4. **Repair once.** A scene that fails goes back to the model with the findings. If it still fails,
   a catalogue scene (cards of the slide's points) is used, and that is recorded.
5. **Connected chapter.** Scenes are written in order. Each call gets the previous scene's title and
   what it showed, so the narration links them. Scenes are joined with transitions.
6. **Evidence.** Each scene is recorded with:
   * passed first time, repaired, or fell back;
   * the findings;
   * the cost;
   * the render time.

## Test (fair)

* **Deck:** CCEE 562 "Uninformed Search" (CS 188). Not used before, and no scene kind was built
  for it.
* **Slides:** one part of the deck chosen by a fixed rule, from "Tree Search" to "BFS Properties"
  without title only slides: 21, 22, 23, 25, 27, 28, 30, 31.
* **No code change after seeing the results** of the test run. Problems are written down, not
  patched in.
* **Model:** Gemini 3.5 Flash Lite. **Voice:** Edge. **Renderer:** Remotion with the installed Edge.

## Result of the fair test (28 November 2026)

* **Run:** 8 slides, Gemini 3.5 Flash Lite. $0.0098 (35k tokens in, 16k out). 3.5 minutes to write
  and check, then the render. Video: `search.mp4`, 1 min 38 s. One frame per scene: `sheet.png`. Every
  finding: `checks_log.txt`, `report.json`.
* **Outcome per slide:**
  * passed every check the first time: 3 (slides 23, 25, 30);
  * repaired once: 1 (28);
  * fell back to the code scene: 4 (21, 22, 27, 31).
* **One change before the test,** found by a one slide smoke run. The narration rule was the strict
  one of the book reading pipeline, so the voice could not explain a diagram slide with few words.
  It now follows the app's rule:
  * names and numbers must come from the slide;
  * explaining words are allowed, and such a narration is marked "AI explained", for approval.
* **What the checks caught:**
  * The model drew a tree of Romanian cities (Arad, Sibiu, Timisoara, Zerind) on slide 21. They come
    from another slide of the deck.
  * Invented labels ("Plan 1", "Plan 2").
  * Duplicate ids, `at` words the voice never says, text on top of text.
  * The render overlap check never had to act: the geometry check stopped overlaps first.
* **What looks wrong in the video,** written down and not patched:
  1. **Model scenes are small and sparse.** Tiny nodes, most of the stage empty. Slide 23 shows
     scattered nodes with no edges and an unlabelled goal node. The model is poor at choosing
     coordinates.
  2. **Search order is the model's guess.** Nothing checks that the dot visits nodes in true depth
     first or breadth first order.
  3. **The fallback is weak.** The slide's bullet glyph shows as a box, the text is cut with "...",
     and there are 4 cards of headings.
* **Lesson: the kit broke our own rule.** Coordinates are "how", and the model was asked to give
  them. Next version of the kit:
  * The model gives structure only: a tree as children lists, a graph as edges, a list, a
    comparison, the algorithm to run.
  * Code lays it out to fill the stage, so it can never overlap.
  * Code runs the algorithm (DFS, BFS, UCS order, the fringe step by step), the way code computes the
    op amp output. The order shown is then correct by construction.
  * Node and edge labels are still checked against the slide.
  * The fallback strips bullet glyphs and builds the points as a list, without cutting words.

## Kit v2: the model gives structure, code lays it out and runs it (28 November 2026)

Files: `kit_v2/`. Same 8 search slides as v1, plus a second unseen deck: ELEC 340 "Wave equation". Its
slides were chosen by a rule fixed before any code was written: slides 2 to 20 with at least 8 words of
text, the first 8 (2, 4, 7, 8, 9, 11, 13, 14).

| | Search, kit v1 | Search, kit v2 | Wave equation, kit v2 |
|---|---|---|---|
| passed the first time | 3 | 1 | 0 |
| repaired once | 1 | 5 | 5 |
| fell back | 4 | 2 | 3 |
| real scenes (passed) | 4 of 8 | 6 of 8 | 5 of 8 |
| algorithm run by code | none | DFS (23, 25), BFS (30) | none |
| cost | $0.0098 | $0.0062 | $0.0052 |

**What got better (search):**
* The state graph of slide 23 is copied from the slide and laid out by code, and DFS runs on it. The
  same holds for the DFS tree (25) and the BFS tree (30).
* The fringe (stack or queue) and the expansion order are shown step by step. The order is computed
  by code (S d b a c e h p q f r G), so it is correct by construction.
* No overlaps, nothing cut, the stage is filled.

**What is still wrong:**
1. **Wave equation slides are lists only.**
   * Their equations are pictures, and the model's retyped LaTeX can not be checked against picture
     text, so every formula was refused.
   * Next: show the slide's own equation picture (a crop of the slide, the lecturer's own pixels,
     nothing to verify) and let the model only choose it and say when. Later: maths OCR to check
     retyped equations.
2. **Fallback scenes still show the slide's bullet glyph as a box,** and slides with one line of text
   give an almost empty scene.
3. **The goal node's letter is hidden** under the mover's dot at the end of a search.
4. **Copied structure is marked for review, not checked.** Every edge of a tree or graph comes from the
   drawing.

## Then

* If it holds, the same on a second unseen subject (Electromagnetics, wave equation).
* Move into the backend:
  * the scene writer as a video step;
  * the checks in `pipeline/checks/`;
  * the kit and renderer as a Remotion project the worker calls;
  * the per slide "Explain with an animation" button using one scene.
* Plan preview (from Antigravity): show the lecturer the scene plan before rendering, and redo one
  scene from a comment.
