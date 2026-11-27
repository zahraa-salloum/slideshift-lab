# Handoff for Codex: Video mode, 26 November 2026

Branch `razan` in `slideshift-backend`, `slideshift-frontend` and `slideshift-lab`. Do not commit.
Run the tests after every change: `.venv\Scripts\python.exe -m pytest tests -q` in the backend.

## Where things are

The illustrated video now works like this, per chapter (`pipeline/video.py`, `make_chapter`):

1. Lesson plan, then the narration script (Gemini 3.5 Flash Lite).
2. **Storyboard director** (`pipeline/storyboard.py`, Gemini 3.8 Flash at low thinking effort):
   each beat becomes a template (transform, compare, timeline, anatomy, picture) with Tabler icons
   (`pipeline/icons.py`, `video_assets/tabler`), book figures or AI images. Code checks every label
   against the book. The templates are JavaScript in `pipeline/illustrated_video.py` (`SS_TRANSFORM`,
   `SS_COMPARE`, `SS_TIMELINE`, `SS_ANATOMY`, `SS_FOCUS`, `SS_COLUMN`).
3. **Scene critic** (`pipeline/video_critic.py`): Gemini looks at a frame of every scene, scores it
   1 to 5, and weak scenes (2 or less) are planned again once.
4. Stage check, safe scene for a failing beat (row R39), voice, MP4.

The measurement report: `python -m pipeline.video_report --since <time>` (`pipeline/video_measure.py`).
Failure rows R1 to R48 are in `slideshift-lab/FAILURE_MATRIX_RAZAN.md`.

**Please do not edit** `pipeline/video.py`, `pipeline/storyboard.py`, `pipeline/video_critic.py` or
`pipeline/illustrated_video.py` while Claude works on them. Everything below avoids them, or says
exactly where to touch.

## Tasks, most useful first

1. **AI image approval in the video page** (frontend, `features/video/video-page.ts`). AI images are
   in the chapter's `ai_texts` list with ids `img<beat>` and text "AI generated image: ...", and the
   approve route already accepts them (`app/api/v1/video.py`, `TEXT_ID`). Show them apart from the
   explanations, labelled as images, with the beat number, so the lecturer knows what they approve.
2. **Chapter title instead of "Pages 1 to 4"** (backend, `pipeline/chapters.py`). When a PDF has no
   bookmarks or chapter titles, the chapter is named by its pages. Name it after the first heading
   of its lesson plan once the plan exists (`pipeline/pipeline.py`, `_process_video`, after
   `_lesson_outcome`), and keep the page range in the chapter record. Add a test.
3. **Decorative pictures out** (backend, `pipeline/figures.py`). The powers PDF's "mathcentre" banner
   (a full width strip at the top of page 1) is offered as a teaching figure. Mark a picture as
   decoration when it is a wide strip at the page edge, or the same picture on most pages, and leave
   it out of `_section_figures` in video and of `source_assets`. Add a test with a banner.
4. **Retry the 5 chapters that hit the network drop** and finish the 20 chapter count. The rerun
   script is `scratchpad/rerun_videos.py` (Claude's scratchpad, copy it). The runs were
   04d78f59ff0c, 5cf2c757bf12, c6097edb3310 and chapters 5 and 6 of 20393e75dd70. Then run the report
   with `--since 2026-11-25T20:15` and add the result to `EVALUATION_PLAN.md`.
5. **A retry for a dropped connection** (`pipeline/llm.py`). "Could not reach ... (ConnectError)"
   failed whole chapters. Retry a connection error two times with a short wait before raising
   LLMError. Add a test with a fake transport.
6. **An offline voice on Linux** (`pipeline/tts.py`, `fallback_voice`). The Docker worker has no
   Windows voice, so an unreachable Edge voice still fails a chapter there. Add Piper or espeak-ng
   as the Linux fallback, in the Dockerfile too. Row R41 says what is open.
7. **Science pictures** (`video_assets/`). Tabler icons are weak metaphors for physics and biology
   (a clock for alpha particles). Find an openly licensed science illustration set (CC0 or MIT,
   for example Bioicons; not CC-BY-NC), add the eligible ones to the catalog with tags, and list
   the licences. Do not wire them into the storyboard yet: tell Claude the catalog format.
8. **Docs.** README credit for Papermorph (MIT) and Tabler (MIT). THREAT_MODEL rows for the
   storyboard director (labels checked against the book) and the scene critic (pictures of the
   lecturer's slides go to Gemini, like the slides do: say so in the privacy notes).
9. **Frontend tests** after task 1 (`ng test`), and the wizard spec for the new video fields
   (`visuals`, `ai_images`, `ai_image_limit`).

## Rules from the project

* The model decides what to show, code decides how it looks. No model output becomes colours,
  positions or raw HTML.
* A new failure found in testing becomes a test first, and a row in `FAILURE_MATRIX_RAZAN.md`.
* Keys stay in `.env`. Never print or log them.
* Projects made by scripts are created as demo@example.com and moved to admin@example.com in
  `local_dev.db` (see `scratchpad/make_atoms.py`), because the admin password is not stored.
