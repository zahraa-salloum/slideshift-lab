# Plan for Codex: make the illustrated video good, and cheaper (26 November 2026)

Branch `razan` in `slideshift-backend`, `slideshift-frontend` and `slideshift-lab`. Do not commit.
Run `.venv\Scripts\python.exe -m pytest tests -q` in the backend after every step. No test may call a
real model. Claude is not editing the video files now, so the "do not edit" list in
`CODEX_HANDOFF_VIDEO.md` does not apply to this plan.

## What is wrong (evidence)

Atoms run `1143d2b982d6` (project e7d14f39-c746-45b9-8361-338bffdd2489), `chapters/ch01/measure.json`:

* Beats 1 to 4 have real pictures (AI nucleus with a magnifier, book chart, gold foil). From beat 5
  on almost every scene is "small Tabler icon, arrow, small icon" or two icons side by side on an
  empty stage. Critic scores: beats 1 and 2 got 4 and 5, then mostly 2.
* Cause 1: the AI image cap (3 in that run) was spent on the first beats, so later beats fell back to
  icons (`storyboard._Checker`, `budget["left"]`).
* Cause 2: icons are weak metaphors for science (a lightbulb for protons, a square for the plum
  pudding model). Planning a weak scene again only swaps one icon for another.
* Cause 3: icon scenes leave most of the 1600×900 stage empty, and "Properties of Isotopes" shows
  two tiny icons with no words.
* Replanned scenes are never scored again, so we cannot show the gain.

Free image models were tried for the same prompts (`flux-2-klein-9b` on Cloudflare): the gold foil
came out as abstract dots and carbon 12/14 had text written inside the picture. Gemini
(`gemini-3.1-flash-lite-image`, $0.034) stays the image model. Savings come from the text calls.

## Part A: the video (do first)

### A1. One picture per section
Files: `pipeline/video_visuals.py`, `pipeline/storyboard.py`, `pipeline/video.py` (`direct_storyboard`).

* Before the storyboard call, give every lesson section one **anchor picture**: its book figure if
  it has a teaching figure (not decoration), otherwise one AI image. The budget is spent per section,
  in section order, so the last sections get pictures too. Limit stays `video_ai_image_limit`.
* The AI image prompt describes the section's main object (the model writes it, as `picture` now),
  never words inside the picture (keep `images.creative_prompt`).
* Pass the anchors to the storyboard prompt: "Section N has picture P. Use it in every beat of
  that section: zoom to a part, label parts, compare it with the next."
* Test: a 6 section chapter with limit 6 gets 6 anchors, one per section, in order. With limit 3,
  sections that have book figures do not use the budget.

### A2. No icon only scene for a thing you can picture
Files: `pipeline/storyboard.py` (`SYSTEM_STORYBOARD`, `check_scene`).

* The prompt says: icons are small helpers next to a picture or a label, never the whole scene.
  `transform` is for a change from one state to another, not for a list. `compare` needs words
  in both columns.
* Code check in `check_scene`: a beat whose section has an anchor must use it (template `picture`,
  `anatomy` on the anchor, or `compare` with the anchor on one side). A scene made only of icons is
  refused with a finding, and the beat gets the anchor scene from code (`SS_FOCUS` on the anchor
  with the beat's points in `SS_COLUMN`).
* At most 2 icon only scenes in a row across the chapter, and only for sections with no anchor.
* Test: a storyboard reply with icon only scenes on anchored sections is turned into anchor scenes,
  and the finding is recorded per beat.

### A3. Fill the stage
Files: `pipeline/illustrated_video.py` (`SS_TRANSFORM`, `SS_COMPARE`, `SS_OBJ`).

* Icons at least 220 px, columns use at least 70 percent of the stage width, points under each
  object in body size text. No scene may leave more than half the stage empty at the beat's end.
* Add an "empty stage" finding to the stage check (`pipeline/checks/animation.py`): union of drawn
  boxes under 35 percent of the stage at 0.9 of the beat is a warning.
* Test: a compare scene with one icon per side and no points gets the warning.

### A4. Score the replanned scenes again
Files: `pipeline/video.py` (`critic_pass`), `pipeline/video_critic.py`, `pipeline/video_measure.py`.

* After the replan, film only the replanned beats and call the critic once more. Keep both
  scores per beat (`quality_first`, `quality`) and say in the critic check summary
  "average X before, Y after".
* A replanned scene that scores lower than the first one goes back to the first scene.
* Report column "Clarity before / after" in the measurement report.
* Test: the fake critic gives 1, then 4: both are kept; a fake second score of 1 against a first
  of 2 keeps the first scene.

### A5. Rerun and record
* Rerun atoms and C3 with the image limit 10 (script `make_atoms.py` in Claude's scratchpad,
  copy it; it creates the project as demo@example.com and moves it to admin@example.com).
* Make a contact sheet of every beat (`contact_sheet.py` in the same scratchpad).
* Add a row to `slideshift-lab/FAILURE_MATRIX_RAZAN.md` for "icon only scenes after the image cap
  runs out" (the next free R number after R48), with the before and after averages, and the cost.

## Part B: free text models (after Part A)

The provider list already has Groq (`providers.json`, id `groq`) and Cloudflare. The lab `.env` has
keys for Groq, OpenRouter, Cloudflare and Gemini. Copy only the needed key names into the backend
`.env` by hand. Never print or log a key.

### B1. A model per step
Files: `pipeline/knobs.py`, `app/core/config.py`, `app/services/run_settings.py`, `pipeline/pipeline.py` (`ask`).

* New settings: `video_text_provider` and `video_text_model` for the lesson plan, the script and
  repairs. The storyboard director and the critic keep `video_director_model` (Gemini, it needs to
  see pictures). Images keep Gemini.
* The `ask` wrapper already supports `use_model`; extend it to a provider too, and price the call
  at that provider's rates (`run["extra_cost"]`, 0 for a free tier).
* Every call records the provider and model that answered, in the chapter record.

### B2. Fallback on rate limit
File: `pipeline/llm.py`.

* On 429 or a connection error: retry twice with a short wait, then try the next provider in a
  list setting `video_text_fallbacks` (for example Groq, then Gemini Flash Lite). Record which one
  answered. Do not use an "auto" router: measurements need to know the model.
* Test with a fake transport: 429 from the first, answer from the second, the record names the second.

### B3. Measure before switching
* Rerun 5 chapters with the script on Groq (`openai/gpt-oss-120b` or the strongest free model
  listed) and 5 on Gemini 3.5 Flash Lite. Compare narration check failures, script repairs,
  critic scores and cost in `EVALUATION_PLAN.md`. Switch the default only if the free model is
  no worse.

### B4. Docs
* `THREAT_MODEL.md`: free tiers may keep prompts or use them for training (Gemini free tier outside
  the EEA, some OpenRouter free models). Lecturer slides go there. The product default stays a
  paid tier unless the lecturer agrees.
* `README.md`: the free providers and their daily limits, with the date checked.
* Optional: Free LLM API (github.com/tashfeenahmed/freellmapi, MIT, self hosted) as a lab only
  provider for reruns, with one model fixed by name, never `auto`.

## Rules

* The model decides what to show, code decides how it looks. No model output becomes colours,
  positions or raw HTML. Every label is checked against the book.
* A new failure becomes a test first and a row in `FAILURE_MATRIX_RAZAN.md`.
* Restart the worker after code changes (it loads code once), with the ffmpeg bin on PATH.
* Stop and report if a real run costs more than $0.50 per chapter.
