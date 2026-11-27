# SlideShift Lab

Test bench for SlideShift, a semester project (course 503N / 798S Agentic
Systems, Dr. Ammar Mohanna, Fall 2026) by Zahraa Salloum and Razan Al
Moughrabi. SlideShift converts outdated university lecture slides (PDF, PPTX)
into interactive HTML.

Read `README.md` for the full picture and `KNOBS_GUIDE.md` for every setting.
This file is the short version.

## The design rule

**The model decides what to show. Code decides how it looks.** The model
returns a small JSON description (a slide spec or a lesson plan). Code builds
the HTML from fixed templates and four locked theme colors, then checks it.
Do not add a path where the model writes colors, positions or raw HTML into
the output, except the existing raw HTML mode, which exists to measure how
badly that goes.

## What the instructor cares about

He does not care about the number of features. He cares that the main
feature works well, with evidence. He showed three failures on his own
generated deck, and these are the first regression tests:

1. The brand red was not the right red.
2. Text appeared in the footer that was not on the slide.
3. Diagrams overlapped.

Favour reliability, checks and measurable evidence over new features.

## Run and test

```
run.bat                                   start the lab at http://127.0.0.1:8765
.venv\Scripts\python.exe -m pytest        run the tests (602, none call a real model)
```

The lab loads code once. After any code change it must be restarted.
Windows machine. Edge is used for the layout check, PowerPoint for PPTX images.

## Layout

```
app/pipeline.py        prompt, model call, parse, render, check, repair
app/lesson.py          lesson mode: plan schema, components, prompts, checks, mock planner
app/lesson_render.py   builds the responsive lesson page
app/render.py          fixed slide templates (template mode)
app/checks/            colors, text_source, closeness, lesson_text, structure, layout
app/ingest.py          PDF and PPTX reading
app/llm.py             one call_llm() for every provider, call_with_tools() for the tool loop
app/tools.py           tools the model may call (Use tools knob): check_output, find_text, read_figure, get_slide
app/edits.py           edits after a run (delete a section or slide, keep original figure, chart numbers, new picture, undo), page built and checked again
app/patches.py         change one slide through a prompt: only its sections sent, whole page checked, preview to accept
app/export.py          a template run as one PDF or PPTX (slide pictures), edits included
app/video.py           explainer video of a lesson: script (model), checks, frames, player page, .srt, MP4 (ffmpeg)
app/tts.py             one speak() for every voice (Windows offline, Edge through edge-tts, silent mock)
app/checks/narration.py the video script check: narration from the slides, highlights on screen, length
app/images.py          one generate() for every image model (Gemini, OpenAI, Cloudflare, mock), reply drawn again as a fresh PNG
app/sweep.py           settings sweep, one knob at a time (python -m app.sweep), report in data/sweeps/
app/errors.py          error types, counted per run and in the runs CSV
app/figures.py         pictures cropped at upload, placed by id, the figures check
app/diagrams.py        figure mode "rebuild": diagram spec, figure reading call, labels check, fallback
app/diagram_render.py  draws a diagram spec as SVG or MathML in the theme colors
app/knobs.py           every setting, defined once, used by the UI and the server
app/static/            the single page UI (plain JavaScript, no build step)
providers.json         providers, model shortlists, prices
palettes.json          ready made theme palettes (from colorhunt.co), checked for readability in app/palettes.py
tests/                 regression tests
```

Three output modes: template (one fixed, static slide per slide, nothing to
click, since it is meant to become a PDF or PowerPoint page), raw HTML, and
lesson page (the model plans sections with components, code renders one
responsive page, as a scrolling page or as slides, with the original slide
structure kept or free).

## Conventions

- A new setting goes in `app/knobs.py` with help text and what to expect from
  its values. The UI builds itself from that list.
- A new failure found in testing becomes a test first.
- `FAILURE_MATRIX.md`, `THREAT_MODEL.md` and `EVALUATION_PLAN.md` are course
  deliverables and are updated as we go, not at the end. A new or fixed
  failure updates the matrix, a feature that adds a risk (images, for
  example) updates the threat model, and new decks or results update the
  evaluation plan.
- Everything from a deck or a model is escaped before it reaches HTML.
  Generated pages only load in a sandboxed iframe.
- Keys live in `.env`. Never print, log or commit them.
- Text on a generated page is tagged with `data-role` (`heading`, `ai`, `ui`,
  `label` for card titles, `figure` for rebuilt diagrams, or none for slide
  text). The text checks rely on it. A new picture's caption "AI generated
  image" is `ui` and always allowed by the checks.
- Cloudflare streams values instead of text, so the client falls back to a
  plain request for it. Do not rebuild a reply from non text stream pieces.

## Known gaps

- PPTX output is one picture per slide (template runs, `app/export.py`), not
  editable text yet. Lessons download as HTML.
- Pictures and charts are kept as cropped figures. Equations, diagrams drawn
  with shapes and the numbers inside charts are not, unless figure mode is
  "rebuild", which redraws figures that are pictures. Five real runs so far
  (Gemini 3.5 Flash Lite), two with equations. Pictures with no text inside
  can not be verified. Text and pictures hidden under a shape (animation
  steps) are left out at upload. An animation step and its full slide still
  both become content.
- Only Llama 4 Scout on Cloudflare and Gemini 3.5 Flash Lite have been run for
  real. Scout plans plainly and often leaves out component names. Gemini Flash
  Lite followed the format and planned a richer lesson.
- Not built: petal diagram component, equation component, lecturer rating,
  export to a tracing tool, fallback model (planned, see Future work in
  `README.md`). Edits after a run are built
  (`app/edits.py`): delete a section or slide, keep the original or the
  rebuilt diagram, edit chart numbers, and a new picture from an image model
  for pictures and flows, and a change to one slide through a prompt with a
  preview (`app/patches.py`). The image models and the prompt change are
  tested with fakes only, never called for real.

## Main project (not in this folder)

Angular frontend, FastAPI backend, PostgreSQL. The pipeline files here are
meant to be copied into that backend. Angular replaces only `app/static/`.
The lab exposes every setting. The product hides them and ships with the
values the lab showed work best.

## Writing for Zahraa

Text she will submit or share as her own (Jira, reports, emails) must contain
no hyphens, no dashes and no semicolons. Use the
`anthropic-skills:zahraa-writing-style` skill when it is available. Jira
descriptions: short bold labels with `*` bullets under each.

Keep chat answers short and plain. She often asks questions that need an
answer only, not a code change. Ask before making changes she did not
request.
