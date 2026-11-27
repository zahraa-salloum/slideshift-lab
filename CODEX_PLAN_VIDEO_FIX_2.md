# Plan 2 for Codex: what a good video scene looks like (26 November 2026)

Plan 1 (`CODEX_PLAN_VIDEO_FIX.md`) was built as written: section pictures, icon rejection, empty
stage warning, rescoring. Thank you. The video is still not good, because plan 1 described
mechanisms, not the goal. This plan starts from the goal. Branch `razan`, do not commit, run the
backend tests after every step, no test calls a real model.

## 1. Look at these first

All in `slideshift-lab/docs/video_reference/`:

* `good_c3_prototype.png`: the target. Made by hand by `slideshift-lab/data/video-qa/illustrated_preview.py`
  (functions `book`, `terminal`, `robot`, `pill`, `arrow`). Video: `data/video-qa/c3-illustrated-preview.mp4`.
* `bad_atoms_96a88d346a6e.png`: your last atoms run, two frames per beat (middle and end).
* `bad_atoms_1143d2b982d6.png`: the run before plan 1.
* `contact_sheet.py <run id> <chapter>` makes the same sheet for any run. `make_atoms.py` starts a run.

What makes the C3 prototype good, and what the atoms run lacks:

| Good (C3 prototype) | Atoms run 96a88d346a6e |
|---|---|
| Large filled drawings in the theme colours (an open book, a terminal with a folder, a robot), two tones, a soft circle behind | Thin Tabler line icons in pale circles, or AI images in other styles (photo-like, black background, pink) |
| One drawing style through the whole video | Every scene a different style |
| The drawing fills the stage, text is big | The picture takes a quarter of the stage, text is small |
| The scene changes as the voice speaks: a label swaps ("Decision making", "Performance improvement", "Autonomous systems"), a slider moves, the timeline marks "You are here" | A picture appears, then one or two labels. Nothing else moves |
| Every word on screen belongs to that scene | Beat 15 "Nuclear Stability Graph" shows the gold foil points |

## 2. Bugs in run 96a88d346a6e, each one a test first

Beat numbers are from `data/runs/96a88d346a6e/chapters/ch01/measure.json`. Add each to
`FAILURE_MATRIX_RAZAN.md`.

1. **Wrong points beside a figure.** "Nuclear Stability Graph" (near the end) lists the gold foil
   points. Find where a reused figure brings the points of another section, and take the points
   from the beat's own section only.
2. **Title under the chapter badge.** "Particles in Nuclear Reactions" is left aligned and covered
   by the "Chapter 01" badge, and its table is tiny with broken superscripts ("1⁰"). This is the
   `section picture` (code) scene. Use the same centred title as the other scenes, and draw the
   table at body size or as a compare scene.
3. **Timeline for things that are not in time order.** "Nuclear radiation emission types"
   (stable, alpha, beta, gamma) is a timeline with nothing else. A timeline needs dates or an order
   the book states ("first", "then", years). Otherwise refuse it in `check_scene`.
4. **Icon only scenes are still there** (beats 1, 3, 7, 11, 17: "Atomic theory → The atom",
   ions, chemical vs nuclear, alpha particle, isotopes). The rejection only covers sections with an
   anchor. Part 4 below replaces these scenes; until then refuse an icon only scene everywhere
   except the first (title) beat.
5. **AI images in other styles, with text inside.** Plum pudding has a black background and is
   photo-like; "Subatomic particle properties" is an AI picture of a table with words ("Proton",
   "Mass") that no check can verify. Fix the prompt (light plain background, flat two-tone
   illustration in the theme colours, no words, no table, no chart) and add checks on the image:
   refuse it when the average brightness of the border is dark, or when OCR (pytesseract if
   installed, else skip and warn) finds words. A refused image is tried again once with the
   reason, then the beat uses its book figure or a part 4 drawing.
6. **Labels on AI images point at nothing.** "Orbital electrons" points at the nucleus. The
   storyboard model never sees the image, so it guesses positions. Either send the image to the
   vision model once to place the labels (one call per image, cached with the image), or put the
   labels beside the image as a list with no pointer lines. Do the second now, the first later.
7. **Small picture, empty stage.** A picture scene uses at least 60 percent of the stage width or
   height. Points beside it at 30 px or more, at most 4, each at most 12 words (cut at a word,
   never mid sentence).

## 3. Acceptance for parts 2 and 4

Do not stop at green tests. For atoms and C3:

* Run, make the contact sheet, and open it next to `good_c3_prototype.png`.
* Critic average at least 3.5 of 5 after the replan, and no beat below 3.
* Every check passes, cost at most $0.50 per chapter.
* Put both sheets in `docs/video_reference/` as `after_<run>.png` and write the averages in
  `EVALUATION_PLAN.md`. If the target is not met, write what is still wrong under it, beat by beat.

## 4. The main piece: a kit of drawings (like the C3 prototype, made general)

This is the real fix for icons. Instead of a line icon, the model picks a **drawing from a kit**
with a few **parameters**, and code draws it large, in the theme colours, in one style, with its
own motion. Model decides what, code decides how, as the project rule says.

File: a new `pipeline/kit.py` (catalog and checks) and the drawing code as JavaScript functions in
`pipeline/illustrated_video.py`, next to `SS_TRANSFORM`. Look at how `illustrated_preview.py` draws
`book`, `terminal` and `robot` (filled shapes, a soft circle, a shadow ellipse) and match that style.

**Catalog entry** (one per drawing):

```json
{"id": "atom", "kit": "physics", "tags": ["atom", "bohr", "shell", "electron", "nucleus"],
 "params": {"protons": "int 1..20", "neutrons": "int 0..30", "electrons": "int 0..20", "shells": "int 1..4"},
 "steps": ["nucleus", "shells", "electrons", "orbit"],
 "labels": ["nucleus", "electron", "shell", "proton", "neutron"]}
```

* `params` are drawn exactly (6 protons, 8 neutrons for carbon 14), so a number on screen is a
  number the drawing shows, and the numbers are checked against the book like labels are.
* `steps` are the parts that appear one by one at words the narration says (`cue()`), so the
  scene builds and changes while the voice speaks, like the C3 label swap.
* `labels` are anchor points the drawing knows, so a pointer line lands on the right part.

**First kits** (enough for atoms, C3 and one more subject; 6 to 10 drawings each):

* physics: atom (params above), nucleus, alpha particle, beta particle, gamma ray, gold foil
  set up (source, beam, foil, screen; particles fly through, a few bounce back), plum pudding,
  Rutherford model, Bohr model, decay (parent → daughter + particle), ion (+ or −).
* computing (the C3 style): book, terminal, code window, robot, person, database, cloud, gear,
  chat bubble, folder.
* biology (for the generality test): cell, nucleus of a cell, DNA strand, heart, neuron, virus.

**Storyboard:** add `{"kit": "atom", "params": {...}}` as a subject next to `icon` and `figure`.
`check_scene` checks the id, the parameter ranges, the label names and the numbers against the
book. The prompt lists the kit entries whose tags match the section's words (like `icons.shortlist`).
Order of choice: book figure, then a kit drawing, then an AI image, then an icon (small helpers
only).

**Templates use the drawings:** compare with a drawing per side (carbon 12 | carbon 14 as two
atoms), transform with a drawing that changes (atom → ion as an electron leaves), anatomy with
the drawing's own label points.

**Tests:** each drawing renders with no page error in theme colours only (existing colour check);
`atom(6,8,6)` shows 6 + 8 particles in the nucleus; a parameter outside its range or a number not
in the book is refused; steps appear at their cue times; labels sit on their anchor.

Order: part 2 bugs, then the physics and computing kits with the storyboard wiring, then part 3
on atoms and C3, then biology.

## Rules

* No model output becomes colours, positions or raw HTML. Drawings are code; the model gives an
  id, parameters, labels from the book and cue words.
* A new failure is a test first and a row in `FAILURE_MATRIX_RAZAN.md`.
* Restart the worker after code changes, with the ffmpeg bin on PATH.
* Keys stay in `.env`, never printed.
