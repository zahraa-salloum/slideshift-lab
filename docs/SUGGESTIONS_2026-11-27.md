# Suggestions after the 27 November review

What came up while testing Video mode on main, and what we suggest doing about each point. The
order is the order we would build them. Failure rows are in `FAILURE_MATRIX_RAZAN.md` (R53 to R57).
Prototype evidence is in `docs/video_reference/prototype_round3/` and `prototype_round4/`.

## 1. No text overlaps text (R53)

**Cause:** the video path skips the layout check: `VIDEO_IGNORES = frozenset({"layout"})` in
`slideshift-backend/pipeline/pipeline.py`.

**Suggestion:**
* Add an overlap check to the stage check (`pipeline/checks/animation.py`): at the middle and the
  end of every beat, the boxes of visible text (`[data-role]` and stage labels) must not
  intersect, and none may leave the stage.
* Reuse the slide layout measuring code. Do not invent a second one.
* A beat that fails is drawn again by the safe scene, the same way a stage failure is today.
* Then remove `"layout"` from `VIDEO_IGNORES`.
* Test first: two labels placed on the same spot fail; the same labels apart pass.

## 2. Arrows point only at things that are there (R54)

**Cause:** the storyboard director places labels and pointer lines on a picture it never saw, so
it guesses.

**Suggestion:**
* A pointer line is drawn only when code knows where the part is:
  * the anchor of a kit drawing (plan 2, part 4);
  * the box of the label's own word found by OCR inside the picture (RapidOCR, already used in
    the prototype).
* Otherwise the labels go beside the picture as a list, with no line.
* AI images never get pointer lines.
* Test first: an anatomy scene on an AI image with no OCR match draws no lines.

## 3. Who checks what the model writes (R55)

**Today:**
* Word based, not meaning based.
* Most words of every text on screen and every narration line must come from the slides
  (strictness share), and numbers must match exactly.
* Text in the model's own words is tagged "AI added", and the lecturer approves it.
* Injected instructions are handled:
  * slide text is data;
  * hidden text is dropped at upload;
  * anything added fails the checks.

  This is described in `THREAT_MODEL.md` and so far tested only with a fake model.

**Gaps and suggestions:**

| Gap | Suggestion |
|---|---|
| A wrong paraphrase that reuses the slide's words passes | **Meaning check:** embed each narration sentence and each slide sentence (a small local model, for example bge-small or the CLIP text model we already ship in the prototype). Every narration sentence must be close to at least one slide sentence (faithfulness), and every key point of the slide must be close to some narration sentence (coverage). Report both scores per beat, and set the thresholds from 20 hand-labelled beats |
| Nobody checks that all the information is there | The coverage score above, shown in the Checks tab as "Covers 9 of 10 points" |
| Medical content | Medical slides pass through the same checks. Because numbers and names must be on the slide, doses and drug names can not be invented. Add the meaning check, and a rule that a medical course (a course setting) never gets AI explanations without approval, and never gets AI pictures of anatomy or of patients |
| Violent or harmful content | Run a moderation pass on the model's own words only (explanations, AI picture prompts), never on the lecturer's slides, so a history or medicine course can still teach its subject. Use the provider's safety settings (Gemini safety categories), plus a short blocklist for AI picture prompts |
| Injection tested only with a fake model | Run the injection decks from `THREAT_MODEL.md` once with Gemini Flash Lite through Video mode, and record the result in `EVALUATION_PLAN.md` |
| The model checks itself | Keep the rule: the model proposes, code checks. A second model may score (the critic), but never approves |

## 4. Front end (R56, R57): done, pushed

* **Upload bar.**
  * Angular 21 sends requests with fetch, which reports no upload progress, so the bar stayed at 0.
  * The upload now goes through XHR (`wizard.api.ts`), with the same interceptors.
  * Two phases: "Uploading 31%", then "Reading your slides… 1:14", with a moving bar.
* **Video page.**
  * It uses the editor shell: top bar with Back, title, status badge and a Download menu; chapters
    on the left; the player fitted to the window; To approve, Checks (problems first) and Script on
    the right.
  * A chapter that failed its checks says "Failed checks".

**Next:**
* **Real reading progress.** The server reads every slide during the upload request (77 slides,
  over a minute). Return a deck id at once, read in the background, and let the page poll
  "slide 31 of 77". Then the bar can show real progress instead of a clock.
* **The player page has its own card and shadow** inside the frame (`video_render.py`). Drop
  them when the page is shown inside the app, so the player fills the centre.
* **Thumbnails in the chapter list**, like the slide list (the first frame of each chapter).

## 5. Video quality: what the prototype showed works (round 4)

To move into the backend, in this order:

1. **Pictures from the PDF itself.**
   * Save the embedded image (`doc.extract_image` with its `smask`) when a figure is one picture,
     instead of a page crop capped at 1400 px.
   * 12 of 14 C3 figures qualify, and 9 come with their own transparency: a perfect background
     removal.
2. **Real-ESRGAN general x4v3** (ONNX, 5 MB, CPU, 1 to 3 s a figure), then size the picture to
   what the screen needs.
   * Keep the model file out of git; download it at setup.
   * Composite half transparent pixels on white once, not twice.
3. **A director call per chapter** (one Flash Lite vision call, about $0.003). For each slide it
   decides to keep the figure, rebuild it as a chart drawn by code, or show none, and it writes the
   narration.
   * Code checks every label and number against the slide.
   * Zoom only when the director names one part and its text is under 18 px on screen, at most a
     quarter of the scenes.
   * Use temperature 0, and cache the decisions with the run.
4. **Narration checks.**
   * No symbols or emoji (the voice read "check mark").
   * Names and numbers from the slide.
   * A table is explained row by row.
   * One retry with the reason; still failing, code reads the table.
   * The script step must also get the figure's OCR words: 8 of 20 C3 beats only read the title.
5. **Figure assignment.** A figure moves to another section only when it shares almost nothing
   with its home section, and never into a section that has its own figure.

## 6. Housekeeping

* `local_dev.db.bak` and `local_dev.db.before-move` in the backend are local copies. Keep them
  out of git.
* MP4s stay out of git (already ignored). The contact sheets and before/after pictures are enough
  evidence in the repo.
