# Visual engine: contract for the video interface

Written for: Codex (video interface and production integration), and anyone extending the drawings.

## What it is

Every narrated beat of a video gets an explanatory drawing composed from ten reusable parts. Gemini plans
the parts and the steps per beat (`pipeline/visual_scene.py`, about one call per six beats); code checks
every label and number against the source and draws it in the theme colours
(`pipeline/video_assets/papermorph/semantic.js`, system `"visual"`). No topic has its own renderer.

| Part | What it draws | Main fields |
|---|---|---|
| particle | a circle with a sign or short symbol | sign, tone, size |
| cluster | packed particles (a nucleus, a molecule) | members [{sign, tone, count}], size |
| ring | a dashed circle, optionally with particles on it | size, count, sign |
| box | a container, a stage, or a tall slab when narrow (a foil) | text, size |
| label | text with a pointer to a part | text, to |
| arrow | a straight change or flow | from, to, text |
| path | a curved trajectory, from a part or a point | from or start, to or end, bend |
| dimension | a measuring bar | text, size |
| notation | a symbol with superscript and subscript | text, sup, sub |
| card | a comparison column with key and value rows | text, sign, tone, rows |

Positions are on a 100 x 100 grid (x, y the centre). Tones: positive, negative, neutral, accent, muted.
Steps: `{words, show, hide, counts, caption}`; `words` are narration words that time the step.

## Where it is stored

Each chapter's `semantic-scenes.json` lists the scenes. A scene with `"system": "visual"` holds `parts`,
`steps`, `note` and `timing`. The player code for each beat is in `animation.json` (`fallbacks`).

## Rules the interface should keep

* A visual is a scene envelope; edit the parts or steps, then render again with `semantic_scenes.render`.
  Do not write SVG or positions by hand into the page.
* Every edited label must still pass `visual_scene.validate` (text from the source, numbers approved).
* The knob `video_illustrations` (default on) turns the engine off for a project.

## Measured

Atoms deck (Physics), same chapter: book figures 2.3 of 5, first word-box drawings 2.0, this engine 3.35
(critic average over 20 beats, run 0fa9e49cea44). Tests: `tests/pipeline/test_visual_scene.py`.

## More subjects (2 December 2026)

New parts: **chart** (axes, a formula sampled by code or points, line, points, bars or area, marked values; no
tick numbers), **grid** (a matrix or table with highlighted cells), **code** (source lines, one lit per step), and
box **shapes** (rect, round, diamond, circle, cylinder). Formulas are read by a whitelist parser on the server
(x, numbers, + - * / **, sin cos tan exp log sqrt abs pi e) and never run as code in the page. Chart data drawn only
to show a shape must be marked illustrative and is labelled "Illustrative data."

The exemplar library (`pipeline/visual_exemplars.json`) holds two checked example visuals per subject: math,
AI and machine learning, code, physics, chemistry, biology, engineering, medicine. The planner receives the two
examples of the chapter's subject (chosen by its words). Rendered gallery: `docs/visual_gallery/`. Inspiration
boards: `docs/visual_inspiration/`. Photo realistic subjects (anatomy, tissue, lab apparatus) keep the book's
figures: they can not be drawn honestly from parts.
