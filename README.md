# SlideShift Lab

A small test bench for the main feature of SlideShift: turning an old lecture
slide into an interactive HTML slide without the wrong colors, added text or
overlaps. Upload a deck, pick four theme colors, change one setting, run, and
read the automatic checks.

It runs only on this computer (127.0.0.1). It is a lab, not the product.

## Start

Double click `run.bat`. The first start creates the Python environment. The
page opens at http://127.0.0.1:8765.

Or from a terminal:

```
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Needs Python 3.11 or newer, and Edge or Chrome for the layout check.
PowerPoint or LibreOffice is needed only to get slide images out of a PPTX.

## Models

The lab starts on the **Mock** provider, which needs no key. It is a fake
model that gets sloppier as temperature rises, so you can watch every check
work before spending anything.

For real models, copy `.env.example` to `.env`, fill in the keys you have,
and press **Reload providers** in the page. Providers and their model
shortlists live in `providers.json`. Any OpenAI compatible API can be added
there with a base URL and the name of its key variable. **Fetch model list**
asks the provider which models exist, so the shortlist does not need to be
complete. Add `input_price` and `output_price` (USD per million tokens) to a
model if you want the cost columns filled in.

### Which providers are free

Free limits change often, so confirm on each provider's pricing page.

| Provider | Free? | What you get |
|---|---|---|
| Mock | Yes | The offline fake model, no key needed |
| Cloudflare Workers AI | Yes | A free daily allowance (10,000 "neurons" per day), no card needed |
| Google Gemini | Yes | A free tier through Google AI Studio, limited by requests per minute and per day |
| Groq | Yes | A free tier with rate limits, running open models such as Llama |
| OpenRouter | Partly | Only the models whose name ends in `:free`, with a low daily request cap |
| Anthropic Claude | No | Pay per token, and you must buy credit first |
| OpenAI | No | Pay per token, and you must buy credit first |

On Gemini's free tier, Google may use what you send to improve its models,
so only upload decks you are allowed to share.

## How to test a setting

1. Upload a PDF or PPTX (or use `samples/sample_deck.pdf`).
2. Confirm the four theme colors. The suggestion is a guess from the slide
   images, so type the real brand color if you know it.
3. Run once with default settings. This is your baseline.
4. Change **one** knob, write what you changed in the note box, run again.
5. Compare the two rows in Run history, or download the CSV.

Every knob shows what to expect from low and high values right under it. An
optional knob has a **send it** switch. When it is off the setting is not
sent at all and the provider default applies.

Use **Repeats per slide** to measure stability: the same slide is generated
several times and you get a consistency score.

## The checks

| Check | What it catches |
|---|---|
| Valid output | Broken JSON, a cut off reply, an empty answer |
| Only theme colors | Any color that is not one of the four theme colors, in the code and as rendered |
| No added text | Text that is not in the source slide, such as an invented footer |
| No lost text | Source text that is missing or changed |
| Structure kept | A leftover bullet mark shown as text, a sub-bullet shown as a main bullet, a plain line shown with a bullet, one paragraph split into several items |
| Layout | Content outside the 1280 by 720 slide, overlaps, clipped boxes, tiny text, external files |

When a check fails the lab first tries a fix with no model call (in template
mode: moving a sub-bullet back under its bullet, taking the bullet off a plain
line, and shrinking text), then sends the findings back to the model, up to the
number of repair loops you set.

The reading step records which lines are bullets and which are sub-bullets,
and the structure check needs that. A deck uploaded before this was added
shows "Structure kept: skipped". Upload it again to get the check.

## Output modes

- **Template**: the model returns a small JSON description and
  `app/render.py` builds the HTML. Colors and positions can not drift.
  A list item can carry one level of sub-bullets.
- **Raw HTML**: the model writes the page itself. Use it to measure how often
  the three known failures happen.

## Lesson mode

Set **Output mode** to *Lesson page*. The model then reads all the selected
slides together and returns a plan: a list of sections, each naming the
component that shows that content best (cards, flip cards, tabs, a timeline,
a comparison, a quote and so on) with a one line reason. `app/lesson_render.py`
builds one responsive page from the plan. The structure follows the model's
judgment. Colors, spacing and layout are fixed in code.

- **Components the model may choose** is a list of checkboxes. Untick what
  you do not want. The quiz is unticked by default.
- **Allow AI written explanations** lets the model write flip card
  definitions and short notes. They are labelled "AI added" on the page.
- Text is sorted into four kinds: slide text (must match the slides),
  headings (the model writes them, kept short), AI text (only where you
  allowed it, listed for approval) and fixed interface words.
- The layout check measures the page at phone, tablet and desktop width.
- The result card shows the original slides, the page at three preview
  widths, and a table of what the model chose and why.

`samples/ch01_lesson_plan.json` is a plan written by hand for a two slide
deck, to show what a good plan looks like. To use the feature in the main
project copy `lesson.py`, `lesson_render.py` and `checks/lesson_text.py`
along with the files listed below.

## Files

```
app/
  pipeline.py     prompt, model call, parse, render, check, repair
  checks/         colors.py, text_source.py, structure.py, layout.py
  render.py       the fixed templates
  ingest.py       PDF and PPTX reading
  llm.py          one call_llm() for every provider
  mock.py         the offline fake model
  knobs.py        every setting, its limits and its help text
  prompts.py      default prompts
  schemas.py      SlideIR, SlideSpec, Theme
  main.py         the HTTP routes
  static/         the page
tests/            regression tests, starting with the instructor's three failures
samples/          a synthetic deck (slide 5 contains a prompt injection on purpose)
data/             uploaded decks and saved runs (not in git)
```

To move the feature into the main project, copy `pipeline.py`, `checks/`,
`render.py`, `ingest.py`, `llm.py`, `prompts.py` and `schemas.py`. None of
them depend on the lab page.

## Tests

```
.venv\Scripts\python.exe -m pytest
```

When testing finds a new kind of failure, add it to `tests/test_checks.py`.

## Safety notes

- Keys stay in `.env`, which git ignores. They are never sent to the page.
- Generated slides are untrusted. They are shown in a sandboxed iframe with
  no network access, and the layout check blocks all network requests.
- Slide text is passed to the model as data. Slide 5 of the sample deck
  tests that an instruction hidden in a slide is not followed.
- Only upload decks you are allowed to send to the provider you selected.
