# SlideShift Lab

A small test bench for the main feature of SlideShift: turning old lecture
slides into interactive HTML without the wrong colors, added text or
overlaps. Upload a deck, pick four theme colors, change one setting, run, and
read the automatic checks.

It runs only on this computer (127.0.0.1). It is a lab, not the product.

One rule runs through all of it: **the model decides what to show, our code
decides how it looks.** The model never writes a color or a position unless
you choose the raw HTML mode on purpose.

For a full explanation of every setting, see [KNOBS_GUIDE.md](KNOBS_GUIDE.md).

## Start

Double click `run.bat`. The first start creates the Python environment. The
page opens at http://127.0.0.1:8765.

Or from a terminal:

```
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Needs Python 3.11 or newer, and Edge or Chrome for the layout check.
PowerPoint or LibreOffice is needed only to get slide images out of a PPTX.

After any change to the code, close the lab and start it again.

## What the lab does

1. **Reads the deck** (PDF or PPTX) with plain code: text, which lines are
   bullets and sub-bullets, tables, speaker notes and one image per slide.
2. **Asks a model** for a description of the output. Which description
   depends on the output mode below.
3. **Builds the HTML** from that description, with the four theme colors.
4. **Checks the result** automatically and shows what failed and where.
5. **Repairs**: first with fixes that need no model call, then by sending
   the findings back to the model.
6. **Saves the run** with every setting it used, its tokens, cost and
   timings, so runs can be compared.

## Output modes

| Mode | What the model returns | What you get |
|---|---|---|
| **Template** (default) | A small JSON description per slide | One fixed 1280 by 720 slide per original slide |
| **Raw HTML** | A full HTML page per slide | The same, styled by the model |
| **Lesson page** | One plan for all selected slides | One responsive web page |

- **Template**: `app/render.py` builds the HTML from seven fixed layouts
  (title, bullets, steps, two column, table, callout, quiz). Colors and
  positions can not drift. A list item can carry one level of sub-bullets.
- **Raw HTML**: the model writes the page itself. Use it to measure how often
  the three known failures happen (wrong brand color, added footer text,
  overlapping content).
- **Lesson page**: described in the next section.

## Lesson mode

Set **Output mode** to *Lesson page*. The model then reads all the selected
slides together and returns a plan: a list of sections, each naming the
component that shows that content best, with a one line reason.
`app/lesson_render.py` builds one responsive page from the plan. The structure
follows the model's judgment. Colors, spacing and layout are fixed in code.

The thirteen components: text, key points, reveal (click to show the second
half), cards, flip cards, tabs, steps (a timeline), compare, table, quote,
callout, figure and quiz.

## Figures

Pictures, charts and diagrams that are pictures on the slide are kept.

- **At upload** every picture is cropped from its page at full quality (up to
  1400 pixels wide) and saved next to the deck with an id such as `s18f1`.
  Small icons, pictures that repeat on most pages (logos) and full page
  backgrounds are left out. PowerPoint files go through the PDF export first.
- **The model only lists ids.** It is told `[figures] s18f1` for each slide and
  puts the id in the `figures` list of a slide spec or a lesson section. A
  slide with only a title and a chart uses the `figure` layout or component.
- **Code places the picture.** It is embedded in the page as a `data:` image,
  so the page stays self contained. In template mode a wide figure goes under
  the text and a tall one beside it. The alt text is the slide title, since
  the text checks read alt text and anything else would be added text.
- **The figures check** reads the built page, not the model's list, so a
  figure listed where it can not be shown (such as on the cover layout) still
  counts as missing. It fails a figure that is missing, an id that does not
  exist, a figure shown twice, and, with "Keep the original slides", a figure
  placed with another slide. In raw HTML mode the model can not embed the
  pictures, so the check is skipped and says so.
- The color check does not look inside a figure. Its pixels are the
  lecturer's own.
- With "Keep the original slides", code puts a figure section that has no
  heading after the slide's text, and shows the slide's own title when its
  screen would start without one. Llama 4 Scout left every figure untitled
  and put charts above their titles.
- Diagrams drawn with PowerPoint shapes, and numbers inside charts, are not
  read. A chart that is a picture stays a picture, unless figures are rebuilt.

### Rebuilding figures as diagrams

The **Figures on the page** setting has two values. **Keep** (the default) is
everything above. **Rebuild** draws figures again as live diagrams:

- **A vision model reads each figure** on its own, with only the slide title,
  and returns a small JSON spec (`app/diagrams.py`): a line or bar chart,
  equations in LaTeX, a flow of boxes and arrows, a function plot, or "keep"
  for a photo or anything else. It never writes colors, positions or markup.
  One call per figure, cached in the deck folder so a rerun is free.
- **Code draws the spec** (`app/diagram_render.py`) as inline SVG or MathML,
  using only the theme colors. Bar charts may be stacked. Charts show values on hover, series can be
  switched off, and a "Show the numbers" table is there for screen readers
  and print. Function plots get a slider per parameter. Flows are laid out by
  code, and arrows only travel through free space, so boxes can not overlap.
  Each drawing comes in a wide and a narrow version, so its text never gets
  under 14 px on a phone.
- **Checks before a diagram is shown:** the spec fits its rules, the LaTeX
  converts with no colors or links, the expression uses only a small grammar,
  the flow has no overlaps, and every label and number is printed in the
  figure (the PDF text inside its area). Any problem puts the original picture
  back, and the reason is listed in the run's figures table and counted as
  `diagram_fallback`.
- **Pictures with no text inside** (most of ch01) can not be verified. The
  **Diagrams that can not be verified** setting shows them with a warning or
  keeps the picture. A **Show original** button under every diagram lets
  anyone compare.
- The page's **diagrams check** says how many of its figures were rebuilt,
  and warns for unverified ones and fallbacks. It never fails a page, since a
  problem already put the picture back.

### A new picture from an image model

After a run, the run's Figures table has a **New picture** button for every
figure shown as a picture (never rebuilt, kept by the model, or put back after
a problem) and for every rebuilt flow diagram. Charts, equations and function
plots do not get it, since code draws them from what the model read, which a
new picture could only make less exact.

- **What is sent:** your prompt (it starts from the slide title, at most 1000
  characters) and the original picture as a reference. One paid call per
  picture, to the **Image model** chosen in the side panel, under the run's
  model. That panel is kept apart from the run settings, since it is used
  after a run, and in the main project it becomes an admin setting.
- **Providers:** Gemini (Interactions API, with generateContent as a fallback
  for older models), OpenAI (`/images/edits`), Cloudflare FLUX.2 (`/ai/run`,
  the reference picture made smaller than 512 px), and a mock that inverts the
  colors, for offline tests. Models and prices per picture are in
  `providers.json` (`image_api`, `image_models`). Only some prices are known.
  None of them has been called for real yet.
- **What is kept:** every new picture, with its prompt, model and cost, as an
  edit of the run. A new picture changes no page until you press **Use this
  picture**. Then the page is built again and checked again, and Keep the
  original or undo brings the original back.
- **On the page:** the picture is drawn again as a fresh PNG by code, scaled
  to at most 1600 px, and shown with the caption "AI generated image". The
  diagrams check warns for it, because nothing can check what an image model
  drew. Image models often get text and numbers inside a picture wrong, so
  compare it with the original.

### Downloads

- **Lesson page:** **Download as HTML** saves the interactive page as one
  file, pictures included. Code wrote every part of it and escaped all text
  from the deck and the model, but opened from disk it is no longer in the
  lab's sandbox.
- **Template slide:** each slide card has **Download as PDF**, one 1280 by
  720 page printed by the same browser that runs the layout check.
- **Template run:** the run summary has **Download all slides** as one PDF
  (every slide printed and joined) or as a PowerPoint file (`app/export.py`).
  Both use the slides as they are now, edits included, in slide order,
  without deleted slides. The PPTX holds one picture of each slide on a 16:9
  slide, so it looks exactly like the page but its text can not be edited in
  PowerPoint yet.
- **Explainer video:** a lesson card has **Make a video**, for a small deck
  (see the Explainer video settings). It follows the approach of
  [Papermorph](https://github.com/DozenTwelve/Papermorph) (MIT): a script,
  a voice with a timing for each word, the page shown to those timings. The
  model writes only the script (what to say over each section and which of
  its phrases to highlight). Code checks that the narration comes from the
  slides, then makes the voice (`app/tts.py`: the Windows voice offline, the
  Edge voice through edge-tts, or silent), draws each frame from the lesson
  page with the phrase marked in the accent color, and writes a player page
  (one HTML file), captions as .srt and, when ffmpeg is found, an MP4. The
  video sits beside the PDF and the PowerPoint, not inside them. Code is in
  `app/video.py` and `app/checks/narration.py`.

- **Components the model may choose** is a list of checkboxes. Untick what
  you do not want. The quiz is unticked by default. A plan that uses an
  unticked component is rejected.
- **Allow AI written explanations** lets the model write flip card
  definitions and short notes. They are labelled "AI added" on the page.
- Text is sorted into four kinds: slide text (must match the slides),
  headings (the model writes them, kept under 12 words), AI text (only where
  you allowed it, listed for approval) and fixed interface words.
- The layout check measures the page at phone, tablet and desktop width.
- **Page style** chooses how the HTML is read: one scrolling page, or slides
  shown one screen at a time. Slides move with the Space bar, the arrow keys,
  a swipe or the Previous and Next buttons, and print one screen per page.
  If the script does not run, the screens are simply stacked, so the page
  still works. Space on a focused button presses that button, so after
  clicking a card use the arrow keys.
- **Slide structure** chooses how closely the lesson follows the original.
  With *AI may regroup the slides into screens* the model groups content as it sees fit,
  so the number of screens can differ from the deck. With *Keep the original
  slides* there is one screen for each original slide, in the same order,
  each holding only its own content. The model still picks the component
  inside each slide.
- The result card shows the original slides, the page at three preview
  widths, and a table of what the model chose and why.

To see the page style without a model, open `samples/ch01_lesson.html` and
`samples/ch01_lesson_rich.html`. They were built from two plans written by
hand (`samples/ch01_lesson_plan.json` and `ch01_lesson_plan_rich.json`).
Rebuild them with:

```
.venv\Scripts\python.exe samples\render_sample_lesson.py
```

## Tools

With **Use tools** on, the model may call tools before it answers, in
template and lesson mode, in the first call and in every repair. It is a knob
so the same decks can be run with and without tools and compared.

| Tool | What it does |
|---|---|
| check_output | runs our checks on a draft and returns the problems |
| find_text | finds the exact wording of a phrase on the slides |
| read_figure | the text inside a figure. With figure mode rebuild, only the figures the model asks for are read and drawn again |
| get_slide | the text and figure ids of one slide |

The tools only read or check. The model still returns the same JSON, and code
still builds and checks the page. Each tool can be unticked, and Max tool
calls stops a model that keeps calling. Tools work with OpenAI compatible
providers (Gemini among them) and the mock model. Details in `KNOBS_GUIDE.md`.

## Models

The lab starts on the **Mock** provider, which needs no key. It is a fake
model that gets sloppier as temperature rises, so you can watch every check
work before spending anything. In lesson mode the mock follows simple rules,
so its component choices are much plainer than a real model's.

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
| Mistral | Yes | A free tier for trying things out, with low rate limits |
| GitHub Models | Yes | Free with a GitHub account, with low daily request and size limits |
| Cerebras | Yes | A free tier with rate limits, running open models |
| Hugging Face | Partly | A small free monthly credit, then pay per use |
| NVIDIA | Partly | Free credits for hosted open models, then a limit |
| Ollama | Yes | Runs on this computer, so it is free and private, but slow without a strong GPU |
| Anthropic Claude | No | Pay per token, and you must buy credit first |
| OpenAI | No | Pay per token, and you must buy credit first |

On Gemini's free tier, Google may use what you send to improve its models,
so only upload decks you are allowed to share.

On Cloudflare, some of the largest models need the paid plan, and requests
fail once the daily allowance is used up until it resets.

### Cost on Cloudflare

Cloudflare bills in Neurons, not tokens. `providers.json` holds the price per
million tokens for the four shortlisted Cloudflare models (taken from
Cloudflare's pricing page on 2026-10-10) and a `usage_unit` entry with the
price of one Neuron and the free daily allowance. With those the lab shows,
for every Cloudflare run:

- the cost at the paid rate, even while you are on the free plan
- about how many Neurons the run used
- what share of the free 10,000 per day that is, and roughly how many runs
  like it fit in a day

These are estimates worked out from the token counts. The Cloudflare
dashboard is the real record. Prices change, so check the page again before
quoting them in a report. Runs saved before the prices were added show their
cost too, because cost is filled in when a run is opened.

Any other provider with its own billing unit can be given a `usage_unit` the
same way.

### Provider differences the lab handles

- **A setting the provider rejects.** The run shows the provider's own error
  message. Switch that setting off. The newest Claude models reject
  temperature, top p and top k.
- **Streaming.** The lab asks for a streamed reply so it can time the model's
  first words. A provider that refuses streaming, or the option that adds
  token counts to a stream, is asked again in a simpler way. This is not
  counted as a retry.
- **Cloudflare streams values, not text.** Its streamed pieces arrive as
  numbers and lists when they look like JSON (the piece `137` as a number,
  `[]` as an empty list), which can not be put back together exactly. The lab
  notices this, abandons the stream and asks for the whole reply in one
  request. It remembers that until the lab is restarted. Cloudflare runs
  therefore show total model time only, with no first words time.
- **A reply that is an object.** When a whole reply is JSON, some providers
  return it as an object and not as text. It is written back out as JSON.
- **No token counts.** If a streamed reply carries no counts, they are
  estimated from the text length and marked "tokens estimated".
- **A reply that can not be read** fails that one model call with a clear
  message. It does not stop the run.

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

If a knob seems to do nothing, check the output mode first. Many knobs apply
to one mode only. KNOBS_GUIDE.md has the full table.

### Settings sweep

The sweep does the steps above automatically for every knob that matters,
one knob at a time, and keeps the best value of each for the next knob.
See "Settings sweep" in `EVALUATION_PLAN.md` for the method.

```
.venv\Scripts\python.exe -m app.sweep --mode both --dry-run   show the plan, call nothing
.venv\Scripts\python.exe -m app.sweep --mode template         template mode on Gemini
.venv\Scripts\python.exe -m app.sweep --mode lesson           lesson mode on Gemini
```

Options: `--provider`, `--model`, `--repeats` (3), `--name` (ch01, the folder
under `data/sweeps`), `--budget` (stop at 10 USD). Run the same command again
to continue a stopped sweep. The lab does not need to be running.

## The checks

| Check | What it catches | Modes |
|---|---|---|
| Valid output | Broken JSON, a cut off reply, an empty answer, a component that is not ticked | all |
| Only theme colors | Any color that is not one of the four theme colors, in the code and as rendered | all |
| No added text | Text that is not in the source slides, such as an invented footer. A number that is not on the slides fails even when every other word matches | all |
| No lost text | Source text that is missing or changed, and any number from the slides that is missing or changed. Also gives the closeness score (below) | all |
| No added footer text | Text in a footer or header that is not on the source slide. A footer is a `<footer>` or `<header>` tag or any element whose class or id names one, such as `div.slide-footer`. A page number is allowed | template, raw HTML |
| Structure kept | A leftover bullet mark shown as text, a sub-bullet shown as a main bullet, a plain line shown with a bullet, one paragraph split into several items | template, raw HTML |
| AI written text | Lists the headings the model wrote and any new AI text that needs lecturer approval. Also flags a quiz whose correct answer is not in the slides. A warning, not a failure | lesson |
| Figures from the slides | A figure from the slides that is missing, a figure shown twice, and with "Keep the original slides" a figure placed with another slide | template, lesson |
| Original slides kept | With "Keep the original slides": a section built from more than one slide, slides out of order, a slide with no section. Text is then also compared slide by slide, so content moved to another slide shows as added there and lost here | lesson |
| Layout | Content outside the slide, overlaps, clipped boxes, tiny text, external files. In lesson mode: measured at phone, tablet and desktop width, and sideways scrolling counts as a failure. With the slides page style, a screen too tall to fit is reported: it fails when the model is free to split it, and is only noted when the slides are kept | all |

When a check fails the lab first tries a fix with no model call (in template
mode: moving a sub-bullet back under its bullet, taking the bullet off a plain
line, and shrinking text), then sends the findings back to the model, up to the
number of repair loops you set. If a repair is worse than what it replaces,
the earlier version is kept.

In lesson mode a repair returns only the sections it changes, not a whole new
plan. Every section on the page carries its number, so a finding says where it
is ("Section 3", "from slide 2"), and the previous plan is sent with numbered
sections. The model answers with `replace`, `insert_after` and `remove` by
section number. Code merges that into the previous plan, then builds and checks
the whole page again. A section the repair does not name can not change. A
reply with a whole plan is still used, counted as `full_plan`. A patch that
names a section that does not exist fails, counted as `bad_patch`. When the
first reply gave no usable plan there is nothing to patch, so the repair asks
for the whole plan.

Template and lesson plans are also rejected as invalid output when steps have
fewer than two items (template) or a table has rows of different lengths.

### Numbers and the closeness score

Numbers are compared whole and must match exactly: "3.14" is one number,
"1,500" and "1500" are the same number. Before this, a changed year in a ten
word sentence still had 90% of its words matching and passed. A piece of text
that is only a page number ("3" or "3 / 12") is ignored.

Every slide also gets a closeness score from 0 to 100%, the average of three
parts: the share of source words on the page, the share found in the same
order, and how well the numbers agree. It sits beside pass or fail and does
not change them. It is shown under "No lost text", as "Close." in run history
and as `closeness` in the CSV, so runs can be compared by more than a count
of failures. In lesson mode it uses only slide text, not the model's headings,
and a regrouped lesson scores lower on order by design.

The reading step records which lines are bullets and which are sub-bullets,
and the structure check needs that. A deck uploaded before this was added
shows "Structure kept: skipped". Upload it again to get the check.

### How text is compared in lesson mode

A lesson regroups sentences, so the comparison is a little more forgiving
than in the slide modes, without letting real changes through.

- Small joining words and plural endings are ignored ("encompasses" matches
  "encompass").
- Words that only introduce a list ("include", "as well as", "following") do
  not count as lost when a sentence becomes a list or a set of cards.
- A slide title that the model replaced with its own heading is reported as a
  note under "No lost text". It does not fail the check.
- A heading longer than 12 words fails, so content can not be hidden in one.
- Real paraphrasing and invented sentences still fail.

## Where the time goes

Every run records how its time was spent, shown under the result summary and
in the CSV download.

- **Model time**, split into the wait for the first words and the generation
  after that, with tokens per second. This needs a streamed reply, so it is
  missing for providers that do not stream text (see Cloudflare above) and
  for the mock.
- **Our own steps** per attempt: building the HTML, measuring in the browser,
  and the text and color checks.
- **Starting the browser**, once per run, and **everything else** (saving
  files, waits between retries).
- **Reading the deck**, recorded when it is uploaded: text, PowerPoint export,
  slide images and the theme guess.

The parts add up to the run's total time. The browser measurement is the
slowest step of our own code.

## What is recorded for every run

Shown in the page, saved in `data/runs/<id>/run.json`, and summarised in the
CSV download.

- Every setting, the model, the theme and the prompts that were used
- Outputs that passed, and pass, fail and warning counts per check
- Tokens in and out, number of model calls and retries
- Errors by type: failed calls (rate limit, timeout, no connection, provider
  error, wrong key, refusal), unusable replies (empty, cut off, not valid
  JSON, not fitting the spec or plan, not HTML) and a browser that did not
  measure the page. One CSV column per type. Runs saved before this show 0.
- Cost and cost per passed output, when the model has a price in
  `providers.json`
- Consistency across repeats
- The timings above
- For each attempt: what the model wrote, the check results, tokens and time
- The generated HTML and the screenshot the checks used

With Use tools on: every tool call (name, sizes, seconds, error), the model
requests per call, and in the CSV the tool calls by name.

Not recorded yet: a lecturer's rating of the result, and export to a tracing
tool such as Langfuse.

## Known limits

- **PowerPoint output is pictures only.** A template run downloads as a PPTX
  of slide pictures, not editable text. A PPTX filled from PowerPoint
  templates with the slide spec is the main project's next piece.
- **Equations and diagrams drawn with shapes are not carried into the
  output** in keep mode. Pictures and charts are (see Figures above).
  Equations come through as text, often garbled. A diagram built from
  PowerPoint shapes keeps its text but loses its drawing. Rebuild mode can
  redraw equations and diagrams that are pictures, but no real model has read
  a figure yet, and native PowerPoint charts are not read from the PPTX.
- **Rebuilt diagrams are only partly verified.** The labels check confirms
  that each label and number is printed in the figure, not that a value
  belongs to the right label, and a picture with no text inside can not be
  checked at all.
- **Real models are lightly tested.** So far only Llama 4 Scout on Cloudflare
  and Gemini 3.5 Flash Lite have been run for real. The Claude path and the other providers have only
  been run against a fake provider in the tests.
- **Small models plan plainly.** In the first real lesson run, Llama 4 Scout
  used only text and key points even with every component ticked. Compare a
  larger model before judging the feature.
- **The theme suggestion is a guess** and can be a shade off the real brand
  color.
- **One theme, no dark mode.** A lesson page uses the four colors and see
  through tints of them.
- **Old runs** in the history lack the newer numbers (timings, lesson checks).

## Future work

### Fallback model

When the main model fails, try a second model from the same provider instead
of giving up. Plain Python around `call_llm()`, no agent framework.

- **Setting:** one new knob, "Fallback model", off by default so current runs
  do not change.
- **When it switches:** only in two cases. The model call fails after the
  normal retries (rate limit, provider down). Or the repair loops are used up
  and the checks still fail, then the fallback gets one repair attempt and the
  better version is kept.
- **When it does not switch:** a bad reply such as broken JSON stays with the
  repair loop, so we still see how often the main model breaks.
- **Evidence:** every attempt records its model. Each run counts slides passed
  by the main model, rescued by the fallback and still failing, also in the
  runs CSV.
- **Cost:** priced per attempt by that attempt's model, since today cost is
  worked out once from the run's model.
- **Tests first:** call fails then fallback passes, checks fail then fallback
  fixes, fallback is worse so the earlier version is kept, fallback off
  changes nothing, cost adds up across two models.
- **Docs:** a line in `FAILURE_MATRIX.md`, the knob in `KNOBS_GUIDE.md`, the
  rescued count in `EVALUATION_PLAN.md`.
- **Left out:** chains of several models and switching provider in the middle
  of a run.

### Editing a generated lesson

In the main project the lecturer sees the generated slides and can change
them. Every change edits the saved plan (the JSON) and code builds the page
again and runs the checks again. The HTML is never patched directly, so the
design rule still holds. The lab builds and tests the pipeline functions, the
main project adds the buttons, the chat window and the database.

- **Saved plan with stable ids (built):** each section gets an id (`s1`,
  `s2`, ...) from code, never from the model. A repair that replaces a
  section keeps its id, a new section gets the next free one, and the id is
  left out of what a repair sends to the model. The plan was already saved
  with every result.
- **1. Keep the original or the generated diagram (built in the lab).**
  - Lab: in the Figures table of a run, each rebuilt figure has a Keep the
    original or Use the diagram button. It is one more edit in the same list
    as delete, so it has undo and works together with deletes. The page is
    built again from the saved diagram spec (`diagrams.restore()`), with no
    model call, and checked again. A figure kept as the original is recorded
    as "kept by the lecturer", so the diagrams check does not warn about it.
    In template mode only the slides with that figure get a note.
  - Only a figure that was rebuilt has a choice. Any other figure is already
    its picture, and asking for it is refused.
  - The choice belongs to the run. A new run of the deck reads its figures
    again. Keeping the choice for later runs is the main project's job, saved
    per lecturer in the database.
  - Main project: a "Show original" or "Show generated" button under each
    diagram, the choice saved per lecturer, and no buttons in the downloaded
    HTML.
  - Tests: `tests/test_edits.py`, 5 tests. The picture replaces the diagram
    and the checks pass, choosing the diagram again and undo bring it back,
    a choice and a delete together, a figure with nothing to choose, a
    template slide keeps its number.
- **2. Edit the numbers of a chart (built in the lab).**
  - Lab: in the Figures table, a rebuilt line or bar chart has an Edit
    numbers button. It opens a table with one box per value, and Save the
    numbers sends them as one more edit (`figure_data`), with undo like the
    others. Only the numbers change. The categories, series names and chart
    kind stay as the model read them, so no new text reaches the page.
  - Each value must be a number (an empty box is a gap in the chart), one per
    category for each series. The edited chart goes through the same diagram
    schema and chart rules as a model reply, then code draws it again. A
    refused edit writes nothing.
  - The edited numbers can not be checked against the picture any more, so
    the figure's labels are recorded as "edited", and the page note says the
    numbers are the lecturer's. The run keeps what the model read.
  - Main project: the editable table and the save button.
  - Tests: `tests/test_edits.py`, 6 tests. The new numbers are on the page and
    it still passes, an empty value, bad values (text, markup, wrong counts,
    huge numbers, not a number), only a rebuilt chart, undo back to the
    model's numbers, a template slide.
- **3. Change one slide through a prompt (built in the lab, `app/patches.py`).**
  - Lab: a Change with a prompt button next to each slide. With the original
    slides kept it is under each original slide and changes the sections of
    that slide. With the slides regrouped it is on each row of the plan table
    and changes that section. In template mode it is on each slide card.
  - The model gets the prompt, only those sections (or that slide spec) and
    the original slides they come from, with the run's model. It returns the
    same JSON, never HTML. The prompt asks for wording and structure only.
    Code swaps in only those sections, builds the whole page again and runs
    every check, with the run's repair loops when one fails.
  - Preview: the original slide, the part as it is now and the proposed
    version side by side, with the checks of the whole page. Accept makes it
    an edit like the others (undo, and later edits replay it with no model
    call). Reject drops it. A change that still fails after its repairs can
    not be accepted, and the slide keeps its current version.
  - One prompt per change: each prompt starts from the current version, with
    no memory of earlier prompts. The preview step gives the history.
  - The checks stay strict: a prompt such as "shorter" that drops slide
    content fails the lost text check, the same as in a run.
  - Evidence: every patch is kept in the run's `patch_log` with its checks,
    calls, tokens, outcome (accepted, rejected, failed) and whether anything
    outside its part changed.
  - Main project: the chat box, the history and undo.
  - Tests: `tests/test_patches.py`, 11 tests. Only a preview until accepted,
    only that slide's text is sent, another section never changes, colors and
    HTML in a reply never reach the page, a failure is repaired, a patch that
    still fails keeps the slide, undo and replay with later edits, wrong
    requests, template mode keeps its number after a delete, the offline mock.
- **4. Delete one slide (built in the lab, `app/edits.py`).**
  - Lab: a Delete button on each row of the lesson plan table, a Delete
    slide button under each original slide of a lesson and on each template
    slide card, and Undo last edit. The edit goes to the saved plan, then code
    builds the page again and runs every check again, with no model call.
    Sections and screens are numbered again by the renderer. In template mode
    the footers close up over the deleted slide ("3 / 20" becomes "2 / 19").
  - Every edit is kept in the run as an action, and a page is always built
    from the model's version with every action applied in order, so undo is
    the same list without its last action. The run summary is not changed: it
    stays the evidence for what the model did.
  - Slide text that only a deleted section showed is no longer asked for by
    the checks, since the lecturer removed it. Text that another section
    still shows is still checked.
  - Not done: references inside the text such as "see slide 5" are left as
    they are. They are the lecturer's own words, and changing them would fail
    the added text check.
  - Main project: the delete button, a confirm step, and the edits saved per
    lecturer in the database in place of the run file.
  - Tests: `tests/test_edits.py`, 15 tests. Numbering, footers, undo back to
    the model's page, a wrong target changes nothing, no model call, the
    summary is unchanged, a running run can not be edited.
- **Order in the lab:** all four are built, tested with mock and fake models
  only. Next is a real run of each on Gemini.
- **Docs:** each new failure found becomes a row in `FAILURE_MATRIX.md`, the
  patch and number edits are in `THREAT_MODEL.md`, the patch results go in
  `EVALUATION_PLAN.md`.

## Files

```
app/
  pipeline.py        prompt, model call, parse, render, check, repair
  lesson.py          lesson mode: plan schema, components, prompts, checks, mock planner
  lesson_render.py   builds the responsive lesson page from a plan
  render.py          the fixed slide templates
  checks/
    colors.py        only theme colors
    text_source.py   added, lost and footer text (slide modes)
    closeness.py     numbers compared whole, and the closeness score
    lesson_text.py   added, lost and AI written text (lesson mode)
    structure.py     bullets keep their shape
    layout.py        measures the page in a real browser
  ingest.py          PDF and PPTX reading
  llm.py             one call_llm() for every provider, and call_with_tools() for the tool loop
  tools.py           the tools the model may call (Use tools)
  sweep.py           the settings sweep, one knob at a time
  figures.py         crops pictures at upload, places them by id, the figures check
  replies.py         reads the JSON object out of a model reply
  errors.py          error types, so every failure in a run is counted by kind
  mock.py            the offline fake model
  knobs.py           every setting, its limits and its help text
  prompts.py         default prompts for the slide modes
  schemas.py         SlideIR, SlideSpec, Theme
  main.py            the HTTP routes
  static/            the page
tests/
  test_checks.py     the slide checks, starting with the instructor's three failures
  test_lesson.py     lesson mode
  test_lesson_layout.py  page style and slide structure
  test_llm_stream.py the model client against a fake provider
  test_errors.py     every unusable reply and failed call gets its error type
  test_figures.py    pictures and charts reach the page and are checked (samples/ch01_images.pdf)
  test_slide_input.py the auto slide input rule and the drawn shape count
  test_tools.py      Use tools: each tool, the call limit, tool results as data
  test_sweep.py      the settings sweep: score, winner rule, resume, budget
samples/             sample decks, two hand written lesson plans and their pages
data/                uploaded decks and saved runs (not in git)
KNOBS_GUIDE.md       every setting explained
providers.json       providers and model shortlists
```

To move the feature into the main project, copy `pipeline.py`, `lesson.py`,
`lesson_render.py`, `checks/`, `render.py`, `ingest.py`, `llm.py`, `errors.py`, `figures.py`, `mock.py`,
`knobs.py`, `prompts.py` and `schemas.py`. None of them depend on the lab
page.

## Tests

```
.venv\Scripts\python.exe -m pytest
```

474 tests. No test calls a real model. The model client is tested against a
small fake provider that runs on this computer and behaves the way real
providers do, including the awkward ways.

When testing finds a new kind of failure, add it as a test first. Slide
checks go in `tests/test_checks.py`, lesson behaviour in `tests/test_lesson.py`
and provider behaviour in `tests/test_llm_stream.py`. A new kind of error gets a
type in `app/errors.py` and a test in `tests/test_errors.py`.

## Safety notes

- Keys stay in `.env`, which git ignores. They are never sent to the page.
- Generated slides and pages are untrusted. They are shown in a sandboxed
  iframe with no network access, and the layout check blocks all network
  requests.
- In template and lesson mode, everything from a deck or a model is escaped
  before it reaches the HTML. In raw HTML mode the model's page is shown as
  it is, which is why it only ever loads inside the sandbox.
- Slide text is passed to the model as data. Slide 5 of the sample deck
  tests that an instruction hidden in a slide is not followed.
- Only upload decks you are allowed to send to the provider you selected.

## Change log

**Settings sweep**
- `app/sweep.py` tests the knobs one at a time for template and lesson mode,
  3 repeats each, and keeps a new value only when it wins by more than the
  noise. Every test is a normal run in the runs CSV, and the sweep writes a
  report. First real run on ch01 with Gemini 3.5 Flash Lite (2.63 USD),
  results in `EVALUATION_PLAN.md`. Slides per call is now 5 by default and
  Slides per lesson part 20.

**Sweep findings fixed**
- A bar chart whose names do not fit under its bars runs across, one name
  per row, so every name is shown and none sits on the axis numbers
  (failure matrix row 95).
- A rebuilt flow too tall for a slide that can not scroll (template slides,
  lesson slides style) shows its picture, and the diagrams check warns
  (rows 96 and 97). A scrolling lesson keeps the diagram.
- A repair reply that can not be read no longer beats a readable plan. It
  counted as one failure, so a whole lesson part of 20 slides could be
  dropped from the page (row 98). Template mode had the same rule.
- PDF bullets are read as the slide shows them: a bullet mark stored as a
  line of its own still marks its text, and numbered items keep their
  wrapped lines together (row 99). This caused most structure check
  failures in template mode. Opening quotes hang like numbers, so a quote
  stays one paragraph. A deck uploaded before this keeps the old reading
  until it is uploaded again.
- New lesson check, Every slide on the page: it names each slide that is
  missing, as ranges, so a dropped part or a skipped slide is named and the
  repair is told to add it back (row 98).
- A bullet three levels deep is shown to the model as a sub-bullet, where an
  item can hold it (row 100). Step titles are labels like card titles
  (row 101). A repair that swaps one failure for a new one is not kept
  (row 102). The structure check accepts sub-bullets under their bullet
  shown as a column heading (row 103).

**Full deck run 5b131f7b42c7 fixed**
- Key points, steps, flip cards and tables draw their lead line, which was
  dropped and counted as lost (row 104).
- A stacked chart closes the gap when a series is hidden (row 105).
- A NOT or EXCEPT quiz question checks its other options against the slides
  instead of its answer (row 106).
- The table component asks to keep a column with an empty header, such as
  a rank (row 107).
- Lost text says when a table shows fewer columns than its slide (row 107),
  and a stacked chart in billions no longer loses its bars after a click
  (row 108). Both found in run a5f536acdb43.
- A lesson split into parts gets one quiz at the end instead of one after
  every part (row 109).
- Key points, steps, flip cards and tables offer a lead in line in the
  prompt (row 110). Hints and tags are 16 px so automatic fit can shrink
  their screens (row 111). A flow of groups is drawn as columns (row 112).

**Template slides are static**
- A template slide is meant to become a PDF or PowerPoint page, so it has
  nothing to click: every step shows, a quiz shows its options, answer and
  explanation, and a rebuilt diagram keeps only its legend (row 113). Lesson
  pages stay interactive.
- Steps with the slide's own numbers get no second number (row 114). The
  structure check catches two items merged into one (row 115). A numbered
  line in a PDF never joins the line above (row 116).

**Run 97ba95d27d7f fixed**
- The lead in line offer asks for the slide's own line only (row 117).
- A flow box may sit "in" another: code draws panels with their boxes
  inside, as on the original figure (row 118).

**Run 8badce5a4fb2 fixed**
- Code leaves out a lead in line that is not on the slides (row 119) and
  puts back a rank column the plan left out, from the slide (row 120). Both
  show as warnings and are counted as `lead_dropped` and `column_restored`.

**Run d3273079eec2 fixed (first deck from another subject)**
- The header and footer repeated on most slides (course name, lecturer,
  page number) are left out of the content and of the slide title at
  upload, with a warning naming them (row 122). Decks uploaded before this
  keep the old reading until they are uploaded again.
- A block that is only a number is not lost text (row 123).
- A section with no heading moves to its own screen, under the heading it
  continues, when it makes the screen too tall (row 124).
- A section with no source slides or reason is a format warning, counted as
  `missing_fields` (row 125).
- The free tier rate limit is left as it is on purpose (row 126).
- Delete deck button next to the list of uploaded decks. Runs made from it
  are kept.

**Run 27ac8a2e6150 fixed (same deck, template)**
- A slide whose source has bullets and whose page shows no list fails the
  structure check (`list_lost`), so the repair moves it to the bullets
  layout (row 127).
- The text of a caption or callout keeps its line breaks (row 128).
- Figures under the content are placed in the grid that shows them
  biggest, with no margins, so four figures make two by two (row 129).
- A slide a little taller than the page still prints on one page, so the
  PDF download keeps its content (row 130).
- A plain line written as a sub-bullet is moved back out as a plain line
  by the automatic bullet structure step (row 131), in its own place, so
  the order is kept (row 132).
- A long reason for keeping a figure is cut, not a failed reading (row 133).
- Figures side by side are numbered left to right at upload, so they keep
  their places on the slide (row 134). Upload a deck again to get this.

**Tools the model may call**
- Use tools lets the model call check_output, find_text, read_figure and
  get_slide in template and lesson mode, each with its own switch, and a
  limit on tool calls per model call. Tools off is exactly as before. Every
  tool call is recorded and counted in the runs CSV. Not yet run on a real
  model.

**A figure shares the screen with its text when it fits**
- In slides style a figure with no heading, or from the same slide as the
  section above, first joins that screen. It only moves to a screen of its own
  when the browser finds the screen more than a little too tall. Failure
  matrix row 49.

**Figure captions and fitting tall screens**
- The text of a figure section, usually the chart's caption, is now shown
  above the figure. Before, it was left out and counted as lost text.
  Failure matrix row 47, and row 37 is corrected.
- Automatic fit now also works for lesson pages in slides style. A screen up
  to 15% too tall has its content shrunk to fit, never below the smallest
  allowed text. A taller screen still fails. Failure matrix row 48.

**PDF tables, quizzes and a Gemini shortlist**
- Tables in a PDF are read as tables, with the cells of a row joined by " | ",
  like PowerPoint tables. Each row is its own source text for the checks.
  Decks uploaded before this keep the old reading until they are uploaded
  again. Failure matrix row 44.
- In slides style a quiz shows one question per screen and keeps one score.
  Failure matrix row 45.
- Gemini has a shortlist in `providers.json` with prices from Google's
  pricing page, so its runs show cost. Failure matrix row 46.

**Long tables and several figures**
- In slides style a table with more than 8 rows is split over several screens,
  each with the heading and header row. Failure matrix row 42.
- Several figures in one section are shown side by side instead of stacked.
  Failure matrix row 43.

**Figure screens and broken lines**
- In slides style a figure always gets its own screen, so it no longer makes
  the screen above too tall. Failure matrix row 40.
- Text copied with the PDF's line breaks is cleaned when the page is built.
  A line that starts with a lower case letter joins the line above, and lines
  that start with a bullet mark become a list. Failure matrix row 41.

**Missing component names**
- When a lesson section has no component name but its content makes it clear
  (a key named after a component, a figure id, or only text), code fills it in
  and shows a warning, counted as `component_named` in the runs CSV. Before,
  the whole plan was rejected. Failure matrix row 39.

**Figure ids that do not exist**
- When the model lists a figure id that is not a figure of the slides (s16f1
  for a table slide), code leaves it out and shows a warning, counted as
  `figure_dropped` in the runs CSV. A figure section left with nothing to show
  is removed. Before, the figures check failed the page and the repair call did
  not fix it. Failure matrix row 68.

**Ready made palettes**
- Added a palette list above the theme colors. Picking one fills the four
  locked colors, which can still be edited. Ten palettes from colorhunt.co,
  listed in `palettes.json` with a link to each source.
- A palette is only used when the color pairs our pages put together stay
  readable (WCAG contrast, see `app/palettes.py`). Only 16 of the 320 most
  popular Color Hunt palettes passed, since most are pastels with no dark
  color for text.

**Nearby slides as context**
- Added "Full text of nearby slides" to Deck context, with two settings for how
  many slides before and after are sent. Template and raw HTML modes only.
- Nearby slides are marked as context only and never count as allowed source
  text, so a leak fails the text check.

**Page style and slide structure**
- Added "Page style": one scrolling page, or slides moved with Space and the
  arrow keys.
- Added "Slide structure": let the model regroup and expand, or keep one
  screen for each original slide with only that slide's content.
- Added the "Original slides kept" check and the slide by slide text check.

**Lesson mode**
- Added the lesson page mode: a planner step, twelve components, a
  responsive renderer and its own text checks.
- Added the "AI written text" check and the "AI added" label on the page.
- Added the lesson result card with phone, tablet and full width previews and
  the table of what the model chose and why.

**Timings**
- Added model time split into first words and generation, tokens per second,
  the time of our own steps, browser start and deck reading.

**Fixes after the first real runs on Cloudflare**
- A run crashed with "expected str instance, int found" because a streamed
  piece arrived as a number. A later run failed with "The JSON is not valid"
  because `[]` arrived as an empty list and was dropped. The lab now abandons
  such a stream and asks for the whole reply in one request.
- An unreadable reply now fails one model call, not the whole run.
- The lesson "No lost text" check failed on a replaced slide title and on a
  sentence that lost only "include" and "as well as". Both now pass, and the
  replaced title is still reported as a note.

**Earlier**
- Added the structure check and the automatic bullet structure fix.
- The layout check only reports a page as too large when it can really
  scroll.
