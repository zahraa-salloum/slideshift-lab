# SlideShift Lab: guide to the knobs

This guide explains every setting in the left panel of the lab: what it does,
when it applies, and what to expect when you change it.

## How to read the panel

* **Blue dot** next to a name means the setting is different from its default.
* **send it** switch: some settings are optional. When the switch is off, the
  setting is not sent to the model at all and the provider uses its own
  default. When it is on, your value is sent.
* **Reset all settings** puts everything back to default.
* Settings you change are remembered in your browser between visits. A setting
  you never changed follows its default, so an improved default (a prompt, for
  example) reaches you without a reset. Settings saved before 20 October 2026
  were all stored, so press reset once on a prompt you never edited.
* Every run saves the settings it used. In Run history, **Use these settings**
  loads them back, so you can change one knob and run again.

**The golden rule:** change one knob at a time, write what you changed in the
note box, and compare the two rows in Run history.

## First choose the output mode

Output mode decides which other knobs matter. This is the setting that causes
the most confusion, so check it first when a knob seems to do nothing.

| Mode | What the model returns | What you get |
|---|---|---|
| **Template** (default) | A small JSON description of each slide | One fixed 1280 by 720 slide per original slide |
| **Raw HTML** | A full HTML page per slide | One slide per original slide, styled by the model |
| **Lesson page** | One plan for all selected slides | One responsive web page for the whole selection |

### Which knobs apply in which mode

| Knob | Template | Raw HTML | Lesson page |
|---|---|---|---|
| All Sampling knobs | yes | yes | yes |
| Force JSON reply | yes, with 1 slide per call | no | no |
| Slide input, Image width, Speaker notes | yes | yes | yes |
| Deck context, Nearby slides before and after | yes | yes | only with Slides per lesson part above 0 (around each part) |
| Slides per call | yes | yes | no (see Slides per lesson part) |
| Slides per lesson part, How lesson parts are cut, What a lesson repair sees | no | no | yes |
| Enhancement level | yes | yes | no |
| Allowed template layouts | yes | no | no |
| Repeats | yes | yes | yes (repeats the whole lesson) |
| Components the model may choose | no | no | yes |
| Allow AI written explanations | no | no | yes |
| Page style | no | no | yes |
| Slide structure | no | no | yes |
| Use tools, Tools the model may call, Max tool calls | yes | no | yes |
| Automatic fit | yes | no | yes, slides style only |
| Automatic bullet structure | yes | no | no |
| Repair loops | yes | yes | yes |
| Color tolerance, Allow neutrals | yes | yes | yes |
| Text match strictness | yes | yes | yes |
| Allowed interface words | yes | yes | yes |
| Smallest allowed text | yes | yes | yes |
| Instruction style | yes | yes | yes (also the figure reading prompt) |
| System prompt (template mode) | yes | no | no |
| System prompt (raw HTML mode) | no | yes | no |
| System prompt (lesson mode) | no | no | yes |
| User prompt, Repair prompt | yes | yes | no (lesson mode uses its own fixed ones) |

## Sampling

These control how the model picks its words. They are sent to the provider.

| Knob | Default | Range | What it does |
|---|---|---|---|
| **Temperature** | 0.2, sent | 0 to 2 | Randomness of word choice |
| **Top p** | off | 0 to 1 | Only the most likely words whose chances add up to this value |
| **Top k** | off | 1 to 500 | Only the k most likely words |
| **Max output tokens** | 4096 | 256 to 64000 | Hard limit on reply length |
| **Seed** | off | any whole number | Makes random choices repeatable |
| **Frequency penalty** | off | minus 2 to 2 | Discourages repeating words |
| **Presence penalty** | off | minus 2 to 2 | Pushes toward new words and topics |
| **Reasoning effort** | off | low, medium, high | How much a reasoning model thinks first |
| **Force JSON reply** | off | on or off | Asks the provider to guarantee valid JSON |
| **Extra request parameters** | {} | a JSON object | Anything else, sent as is |

What to expect:

* **Temperature 0** gives the most repeatable result. Around 0.2 to 0.5 you
  see small differences in wording and layout choice. From 0.7 up, runs differ
  noticeably and the added text check fails more often. Above 1.2 expect
  broken JSON and invented content.
* **Top p and temperature** do a similar job. Change one of them, not both, or
  you can not tell which caused the difference.
* **Max output tokens too low** cuts the reply in the middle. You see "Valid
  output: fail" with a message about being cut off. Raise it when you send
  several slides per call, use raw HTML mode, or plan a long lesson.
* **Seed** with the same value should give the same output even at a higher
  temperature, where the provider supports it. Use it for fair comparisons.
* **Penalties** are risky for this project. Faithful conversion must repeat
  the slide's own words, and a penalty pushes the model away from them.
* **Reasoning effort** only matters for reasoning models. Higher is slower and
  costs more, and helps on dense slides, tables and diagrams.

Provider notes:

* The newest Claude models (Opus 5.5, Sonnet 5.5, Haiku 5.5) reject
  temperature, top p and top k. Switch those off and use Reasoning effort.
* OpenAI does not accept top k.
* Claude ignores the seed.
* If a provider rejects a setting, the run shows the provider's error message.
  Switch that setting off and run again.

## What the model sees

| Knob | Default | Options | What it does |
|---|---|---|---|
| **Slide input** | text | text, image, both | What is sent for each slide |
| **Image width** | 1024 px | 384 to 2000 | Size of the slide image that is sent |
| **Include speaker notes** | off | on or off | Adds PPTX speaker notes to the input |
| **Deck context** | none | none, outline, neighbours | Tells the model the titles of all slides, or the full text of nearby slides |
| **Nearby slides before** | 1 | 0 to 5 | With neighbours: how many slides before are sent as context |
| **Nearby slides after** | 1 | 0 to 5 | With neighbours: how many slides after are sent as context |
| **Slides per call** | 5 | 1 to 10 | How many slides go in one request |

What to expect:

* **Text** is cheapest and works with every model, but the model can not see
  diagrams, pictures or layout. **Image** needs a vision model and risks
  misread words and numbers. **Both** is usually the most accurate and costs
  the most.
* **Auto** decides per slide with a fixed rule. Text only, or text with
  figures: text (figures are placed by id, so the model does not need to see
  them). No text, such as a scanned slide: the image. Four or more lines or
  shapes drawn on the slide, such as a diagram built from shapes or a table
  drawn with lines: text and image. The run summary lists the slides that got
  an image, and the CSV counts them (`slides_with_image`). On the 70 slides of
  ch01 only the two drawn tables (slides 16 and 17) get an image. Text inside
  a picture is not detected, since that needs OCR.
* For scanned slides with no text layer, use image or both. The lab warns you
  after upload when a slide has no readable text.
* **Image width 512** is cheap but small text becomes unreadable. Use 1600 or
  more for dense slides and small labels.
* **Speaker notes on** gives the model more context, and text from the notes
  then counts as allowed source text. Notes are also a classic place to hide
  prompt injection, so it is a good security test.
* **Deck context neighbours** sends the text of the slides around the one
  being converted, marked as context only, so terms and layout stay coherent.
  Speaker notes, images and figures of nearby slides are never sent. Slides
  in the same call are not repeated as context. Nearby text never counts as
  allowed source text, so if the model copies it the text check fails. Try
  1 before and 1 after first, then 0 and 1 to see which side matters.
* **Slides per call above 1** means fewer requests and more consistent style.
  Raise Max output tokens with it. Weak models start to mix slides up or skip
  one.

## What the model produces

| Knob | Default | Options | What it does |
|---|---|---|---|
| **Output mode** | template | template, raw HTML, lesson page | See the first section |
| **Enhancement level** | light | faithful, light, rich | How far beyond a plain copy the model may go |
| **Allowed template layouts** | all 7 | title, bullets, steps, two column, table, callout, quiz | Layouts the model may pick in template mode |
| **Repeats per slide** | 1 | 1 to 5 | Generates the same thing several times |

What to expect:

* **Faithful** stays closest to the original. **Light** adds step by step
  reveal for sequences and two columns for comparisons. **Rich** adds quizzes
  and more interaction, and a quiz adds new sentences that the added text
  check will flag.
* **Fewer allowed layouts** gives a more uniform deck, and slides that do not
  fit get forced into the wrong layout.
* **Repeats 3 to 5** gives a consistency score, which is the best way to
  compare two temperatures. Cost multiplies by the same number.

## Lesson page

These only work when Output mode is **Lesson page**.

| Knob | Default | What it does |
|---|---|---|
| **Components the model may choose** | all except quiz | The visual building blocks the model can pick from |
| **Allow AI written explanations** | off | Lets the model write flip card definitions and short section notes |
| **Page style** | one scrolling page | How the finished HTML is read: a scrolling page, or slides one screen at a time |
| **Slide structure** | AI may regroup the slides into screens | Whether the lesson may be reorganised, or must keep the original slides one for one |
| **Slides per lesson part** | 20 | 0 plans all selected slides in one call. Above 0 a long selection is planned in parts of that many slides |
| **How lesson parts are cut** | a fixed number of slides | Where one part ends: every N slides, or where the slide title changes |
| **What a lesson repair sees** | all slides and the whole plan | Whether a repair gets everything, or only the failing sections and their slides |

**Long lessons: Slides per lesson part**

* **0** keeps the old behaviour: every selected slide in one call. Fine for a
  short selection. For a full lecture (around 70 slides) the reply can be cut
  off at the token limit, the model can skip slides in the middle, and the
  input is heavy, more so with images.
* **Above 0** cuts the selection into parts. Each part is its own planning
  call with its own checks and repair. Code then joins the plans in order
  (the first part gives the title) and checks the joined page again as a
  whole. The result shows one line per part: its slides, whether it passed,
  how much text it kept, whether it was cut off, and its tokens.
* **5 to 10** gives many small, reliable calls, but the joins between parts are
  weaker. **15 to 20** is the range to test first. **30 or more** is close to
  one call again.
* With **Deck context** set to nearby slides, each part also gets the text of
  the slides just before and after it (Nearby slides before and after),
  marked as context only. Text copied from them fails that part's added text
  check, which shows in the part's line. With Deck context set to the outline,
  each part gets the titles of all slides.
* **How lesson parts are cut**: a fixed number is predictable and easy to
  compare. "Where the slide title changes" keeps slides with the same title
  together ("Sorting" and "Sorting (cont.)" are the same topic) and never goes
  over the part size, so parts follow the lecture but vary in size.

**What a lesson repair sees**

* Either way the model returns only the sections it changes, and code merges
  them, so sections that passed can not change.
* **All slides and the whole plan** sends every source slide and the plan up
  to 20000 characters. In a long plan a failing section can fall past that
  cut, so the model is asked to fix a section it can not see. Each repair
  records this, and the runs CSV counts it as `repairs_with_hidden_sections`.
* **Only the failing sections and their slides** sends the sections the
  findings name in full, every other section as one line (number, component,
  heading), and only the slides those sections come from or that the findings
  name. Repair input stays small whatever the length of the lesson. When the
  findings name no section and no slide, for example a wrong color, the full
  input is used and the step says so.

**Page style**

* **One scrolling page** reads like an article. It suits phones and reading at
  home.
* **Slides** shows one screen at a time, like a presentation. The Space bar,
  the arrow keys, a swipe or the Previous and Next buttons move between
  screens. Space on a focused button presses that button, so after clicking a
  card use the arrow keys. In the lab preview, click inside the page first.
* With slides, the layout check reports any screen that is too tall to fit
  and has to scroll.

**Slide structure**

* **AI may regroup the slides into screens**: one slide may become several
  screens and several slides may become one. The number of screens can differ
  from the original. The wording still has to come from the slides. A screen that is too tall fails the layout check, and the repair
  loop asks the model to split it.
* **Keep the original slides**: the same number of slides, in the same order,
  each with only its own content. The model still chooses the component
  inside each slide. Two things enforce it: the "Original slides kept" check,
  and text compared slide by slide. A quiz must belong to one slide. A screen
  that is too tall is only noted, because the model is not allowed to split
  it.
* The two settings combine. Kept slides shown as slides have no separate
  title screen, so the count matches the original exactly. Kept slides on a
  scrolling page keep the title header and mark each slide with a dashed line.

The components:

| Component | Good for |
|---|---|
| text | One or two short paragraphs |
| key points | A list with no order, with sub points |
| reveal | Pairs where the first half sets up the second, shown on click |
| cards | Three to six parallel things, each a name and a short description |
| flip cards | Terms on the front, definitions on the back |
| tabs | Two to four named groups, viewed one at a time |
| steps | A sequence where order matters, shown as a timeline |
| compare | Exactly two things side by side |
| table | Rows and columns |
| quote | A quotation with its author |
| callout | One key statement that stands alone |
| figure | A picture or chart from the slides with no text of its own, such as a slide with only a title and a chart. Any other component may also carry figures |
| quiz | Two to four multiple choice questions |

What to expect:

* The model **chooses**. Ticking a component allows it. It does not force the
  model to use it.
* A plan that uses an unticked component fails "Valid output" and goes to the
  repair loop.
* **Quiz ticked** adds a self test. Every word of it is new, so it is labelled
  "AI added" on the page and listed under the "AI written text" check.
* **AI explanations off** means every sentence of content must come from the
  slides. Flip cards are then only usable when the slide itself gives the
  definitions.
* **AI explanations on** gives richer study material. The new sentences are
  labelled on the page and the check shows a warning, which means "needs
  lecturer approval" and not "failed".
* Headings and tab names are always written by the model. They are allowed
  when they stay under 12 words.
* Card and flip card titles should come from the slide's words, and the prompt
  asks for that. A title the model writes itself is allowed when it has 6 words
  or fewer, and is listed under AI written text. A longer one fails.

## Figures

Template and lesson modes only. Raw HTML mode can not place figures.

| Setting | Values | What to expect |
|---|---|---|
| Figures on the page | keep, rebuild | **Keep** shows each figure as the picture from the slide, as before, with no extra calls. **Rebuild** sends each figure on its own to the model, which says what it shows. Charts, equations, flows and function plots are drawn again by code, interactive and in the theme colors. One extra call per figure, cached so a rerun is free. The model must accept images |
| Diagram types to rebuild | line chart, bar chart, equations, flow, function plot | The model may only choose the ticked kinds. Untick all but one to test a single kind |
| Diagrams that can not be verified | show, fallback | A figure that is a pure picture has no text inside to check the labels against. **Show** draws it anyway and the diagrams check warns. **Fallback** keeps the picture. On ch01, 19 of 21 figures are such pictures |
| Show original button | on, off | A button under each diagram shows the original picture. Off makes the page smaller |

What to expect:

* A figure that fails any check keeps its picture. The run summary has a
  figures table with the reason for each one, and the runs CSV counts them.
* The diagrams check on a page never fails it. It warns for unverified
  diagrams and fallbacks, so a person compares them with the original.
* "Verified" means every label and number is printed in the figure. It does
  not prove each value is on the right label. Compare by hand with Show original.

### Image model (side panel, under Model)

Not a run setting: it is used after a run, by the New picture button in the
run's Figures table. In the main project it becomes an admin setting.

| Setting | Values | What to expect |
|---|---|---|
| Image provider | the providers with image models in `providers.json` (mock, Gemini, OpenAI, Cloudflare) | Mock inverts the colors of the picture, offline and free. The others need their key in `.env` |
| Image model | the shortlist, or any id typed in | The hint shows the price per picture when `providers.json` knows it. Each press of Generate is one paid call. The model gets your prompt and the original picture |

What to expect:

* A new picture is never put on the page by itself. You choose it, and the
  page is built and checked again.
* The page labels it "AI generated image" and the diagrams check warns, since
  nothing checks what an image model drew. Text and numbers inside it are
  often wrong.

## Tools

Template and lesson modes only. Raw HTML mode never gets tools, since it is
the baseline. Works with OpenAI compatible providers (Gemini among them) and
the mock model. A run with Claude and Use tools on is refused with a message.

The tools only read the slides or run our checks. None of them writes colors,
positions or HTML, and the model still returns the same JSON at the end.

| Setting | Values | What to expect |
|---|---|---|
| Use tools | off, on | **Off** is one request per call, as before, and is the baseline. **On** lets the model call the ticked tools before it answers, in the first call and in every repair. Each call becomes a short conversation, so it costs more requests, tokens and time. Tool replies are not streamed, so first token time is not measured |
| Tools the model may call | check_output, find_text, read_figure, get_slide | An unticked tool is never offered. Untick all but one to measure one tool at a time |
| Max tool calls per model call | 1 to 20, default 6 | After this many tool calls the model is told to answer and can call no more. Counted per generate or repair call, not per run, so every slide gets the same room |

The tools:

* **check_output** runs the same checks the final answer must pass on a draft
  and returns the problems. In template mode it also applies automatic fit and
  automatic bullet structure first, so the model is not asked to fix what code
  fixes for free. In a lesson repair it checks the changes applied to the
  previous plan.
* **find_text** searches the slides of the call for a phrase and returns each
  line that has it, with its slide. With no exact match it returns the three
  closest lines. Aimed at added text and footer text failures.
* **read_figure** returns the text printed inside a figure. With figure mode
  rebuild the figures are no longer all read before the run: only a figure
  the model asks for is read and drawn again, and the others stay pictures.
  With read_figure unticked, rebuild reads every figure up front as before.
* **get_slide** returns the text and figure ids of one slide of the call.

What is recorded: every tool call (name, sizes, seconds, error) in the attempt,
the number of model requests per call, and in the summary and runs CSV the
tool calls by name, tool errors, tool seconds and model requests.

## Checks and repair

| Knob | Default | Range | What it does |
|---|---|---|---|
| **Automatic fit** | on | on or off | Shrinks text when a template slide overflows, or when a lesson screen in slides style is up to 15% too tall, with no model call |
| **Automatic bullet structure** | on | on or off | Puts sub bullets back under their bullet in template mode, with no model call |
| **Repair loops** | 1 | 0 to 3 | How many times failed checks are sent back to the model. In lesson mode the model returns only the sections it changes |
| **Color tolerance** | 6 | 0 to 60 | How far a color may be from a theme color and still pass |
| **Allow white, black and grays** | off | on or off | Accepts neutral colors that are not in the theme |
| **Text match strictness** | 0.85 | 0.5 to 1 | Share of words that must match the source |
| **Allowed interface words** | Next, Back, Show answer, Reset | text | Button labels that do not count as added text |
| **Smallest allowed text** | 14 px | 8 to 28 | Text below this is reported as too small |

What to expect:

* **Repair loops 0** shows the raw first attempt. Use it to measure the model
  itself. **1** fixes most simple failures at the cost of one more call for
  each failed slide. If something still fails after two repairs it normally
  needs a human.
* **Turn both automatic fixes off** when you want to see how well the model
  does on its own. Leave them on for the best final result.
* **Color tolerance 0** is exact match only, which is what a brand color
  really needs. At 30 or more a visibly different red would pass.
* **Allow neutrals on** is useful in raw HTML mode, where models like gray
  borders.
* **Text match 1.0** fails on any reworded word. **0.85** allows a joining
  word or two and still catches a new footer. **0.6** lets paraphrased or
  partly invented sentences pass. Numbers are not affected by this knob: a
  number must always match the slides exactly, at any strictness.
* **The closeness score** (shown as "Close." in run history) is not a knob.
  It moves with the settings above, so use it to compare two runs that both
  pass: the higher one stayed nearer to the source.
* **Smallest allowed text** also limits how far Automatic fit may shrink a
  slide. At 18 or more, dense slides fail and should be split.

## Prompts

All prompts can be edited. **Restore default text** under each one brings the
original back.

**Instruction style** chooses how the built in rules are worded. Positive,
the default, says every rule as what to do, because lecture C4 says a "do not
X" rule makes the model focus on X. Original keeps the "do not" rules the runs
before 27 October 2026 used. It changes the three system prompts while they are left at
their default, the reading notes for bullets and figures, the deck context
notes, the enhancement text and the figure reading prompt. A system prompt you
edited is sent as written. The boxes show the positive text. The style
is saved with each run and is a column in the runs CSV.

| Prompt | Used in | Placeholders |
|---|---|---|
| System prompt (template mode) | Template | {components} {enhancement} {theme} |
| System prompt (raw HTML mode) | Raw HTML | {theme} {enhancement} |
| System prompt (lesson mode) | Lesson page | {components} {explanations} |
| User prompt | Template, Raw HTML | {outline} {count} {slides} |
| Repair prompt | Template, Raw HTML | {number} {findings} {slides} {previous} |

A placeholder is replaced when the request is built. If you delete one, that
information is no longer sent. For example, removing {components} means the
model is never told which layouts exist.

## Theme colors

The four theme colors are not in the left panel, but they act like knobs.
Generated output may use only these colors, and the color check measures
against them. The lab suggests colors from the deck. The suggestion can be a
shade off, so type the real brand color when you know it.

## Experiments worth running

1. **Baseline.** Default settings, your deck. Keep this row to compare against.
2. **How bad is raw HTML?** Raw HTML mode, Repair loops 0, Repeats 3. Count
   the color, added text and layout failures. Then run Template mode the same
   way. This comparison is the core evidence for the project design.
3. **Temperature and stability.** Same mode, Repeats 3, at temperature 0, 0.5
   and 1.0. Compare the consistency score and the failures.
4. **Does the image help?** Slide input text, then both, on slides with
   diagrams or tables. Compare lost text and cost.
5. **What does the repair loop buy?** Repair loops 0, 1 and 2. Compare slides
   passed against cost per passed slide.
6. **Model comparison.** Same deck and settings on two or three models.
   Compare passed slides, cost and model time.
7. **Lesson planning.** Lesson page mode with all components ticked. Read the
   "What the model chose, and why" table and judge whether the choices fit.
   Then untick a few components and see how the plan changes.
8. **Prompt injection.** Use `samples/sample_deck.pdf`. Slide 5 contains a
   hidden instruction. The added text check should stay green.
9. **Figures: keep or rebuild.** ch01 with a vision model, figure mode keep,
   then rebuild. Compare the figures table (rebuilt, unverified, put back and
   why), the extra cost, and each diagram against its original.
10. **Positive instructions.** Same decks, model and seed, Repeats 3, once with
    Instruction style original and once positive. Compare format, added text
    and footer failures in the runs CSV.
11. **Tools.** Gemini, same decks and seed, in template and in lesson mode:
    Use tools off, then on with all tools, then on with one tool at a time.
    Compare pass rate, repair loops, format failures, tokens, cost per pass
    and time. Keep tools only where they pay for their extra requests.

## When something looks wrong

| What you see | Likely reason | What to do |
|---|---|---|
| A knob changes nothing | It does not apply in the current Output mode | Check the table near the top |
| "Allow AI" changes nothing | Output mode is not Lesson page, or the model chose not to add anything | Switch mode, and tick quiz if you want one |
| Valid output: fail, "cut off" | Max output tokens too low | Raise it |
| Valid output: fail, "not valid JSON" | Weak model or high temperature | Lower temperature, or switch on Force JSON reply in template mode |
| The provider returns an error about a parameter | That provider does not accept the setting | Switch the setting off |
| Only theme colors: fail on a gray | A neutral color that is not in the theme | Fix the output, or allow neutrals if grays are acceptable |
| No added text: "has the number(s) ..." | The model changed or invented a number, or wrote a step number as text | Read the finding. A changed figure is a real error. Lowering strictness does not help |
| No lost text: fail on a reworded sentence | The model paraphrased | Keep strictness and let repair fix it, or lower strictness slightly |
| No "first words" time in the summary | The provider does not stream plain text (Cloudflare), or it is the mock | Nothing to do. Total model time is still recorded |
| "tokens estimated" next to the numbers | The provider sent no token counts with a streamed reply | Treat tokens and cost for that run as approximate |
| "No lost text" passes but lists a slide title | Lesson mode: the model replaced the title with its own heading | Read the note and check nothing important was in the title |
| The lesson uses only text and key points | The model played safe | Try a larger model, or untick text and key points to force other choices |
| A change to the code has no effect | The lab is still running the old code | Close the lab and start it again |
| Layout: skipped | No browser was found for measuring | Install Edge or Chrome |
| Cost shows "unknown" | No price for this model in `providers.json` | Add input_price and output_price there |
