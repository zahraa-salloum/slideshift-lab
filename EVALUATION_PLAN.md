# Evaluation Plan

How we show, with evidence, that the main feature works. Based on the
project announcement (pages 3 and 4) and the instructor's three failures.

## Success criteria

* **Correct colors**: every page passes the colors check
* **No added text**: no text on the page that was not on the slide,
  except tagged AI explanations when allowed
* **No lost text**: everything on the slide reaches the page
* **No overlap**: every page passes the layout check
* **Cost**: cost per passed slide stays under a limit we set after the
  first runs

## Metrics

Most of these are already in the runs CSV (`/api/runs.csv`).

| Metric | Asked for by the course | In the lab |
|---|---|---|
| Pass rate (task success) | yes | yes |
| Fails per check | yes (agent errors) | yes |
| Errors by type | yes (tool failures) | yes, one `errors_` column per type |
| Retries | yes | yes |
| Repair calls | yes | yes, as `calls` |
| Input and output tokens | yes | yes |
| Cost and cost per passed slide | yes | yes |
| Model, render, browser and check time | yes (latency) | yes |
| Total time per run | yes | yes |
| Closeness to the source | no | yes |
| Consistency between repeats | no | yes |
| Schema valid on first try | no | not yet |
| Repair success rate | no | not yet |
| Lesson repairs that followed the patch format | no | yes, `errors_full_plan` and `errors_bad_patch` against `calls` |
| Lecturer rating from 1 to 5 | no | not yet |
| Figures rebuilt, unverified, kept and put back | no | yes, `figures_` columns |
| Tool calls by tool, tool errors, model requests | yes (tool use, C5) | yes, `tool_calls_` columns, `tool_errors`, `model_requests` |

## Baselines

* **Raw HTML mode**: the model writes the whole page. This is the "before"
  that shows why the design rule matters.
* **Template mode**: one fixed slide per slide.
* **Lesson mode**: our main feature.

Run all three on the same decks with the same model and compare pass rate,
fails per check and cost.

## Test deck set

* Collect 10 to 15 real lecture decks with public or authorised content.
  Note where each one came from.
* Mix them: text heavy, tables, lists with sub bullets, PDF and PPTX,
  short and long.
* **Development set**: two thirds of the decks. Use them to tune prompts and
  settings.
* **Held out set**: one third. Do not look at it until the settings are
  fixed. The final numbers come only from this set.

### Decks from other subjects, from 3 November 2026

Until now every setting was tuned on one deck. From here each new deck is
run, reviewed run by run, and a problem found is fixed only when the fix is
general, never tuned to one deck.

| Deck | Subject | Slides | Run | What it showed |
|---|---|---|---|---|
| Lecture 1, chapter 2 (PDF) | Digital logic design | 25 | d3273079eec2 | Header and footer read as content (row 122), page numbers counted as lost (row 123), a screen too tall (row 124), a quiz with no source slides (row 125), three figures lost to the free tier rate limit (row 126). Colors, added text and figures passed. 96% of the words kept, $0.036 |
| Same deck, lesson, after the fixes | Digital logic design | 25 | 65b7c3bb4215 | Passed every check. 100% of the words kept, no repair call, $0.027. Only the three rate limit errors are left |
| Same deck, template | Digital logic design | 25 | 27ac8a2e6150 | 25 of 25 slides passed, $0.016, 38 s. Looking at the slides found two problems the checks missed: bullets merged into a figure caption (row 127), lines run together (row 128), small figures (row 129) and the last PDF page with only its title (row 130) |
| Same deck, template, after the fixes | Digital logic design | 25 | f588302c7f3c | 24 of 25 passed, $0.027, 98 s. Slide 17 now keeps its bullets beside the flowchart, slide 1 keeps its lines, figures fill the slide. Slide 6 failed on plain lines written as sub-bullets (row 131). Four figures lost to the free tier rate limit |
| Same deck, template, after row 131 | Digital logic design | 25 | 58417a618495 | 25 of 25 passed, $0.025, 105 s. Slide 6 fixed by code with no model call. Slide 7 order changed by that fix (row 132), one kept figure counted as a failure (row 133), figures side by side swapped (row 134). Four figures lost to the free tier rate limit |

## Slide input: text, auto or both

* **Question:** does sending the slide image only where the rule says it helps
  (auto) give plans as good as always sending it (both), at close to the cost
  of text only?
* Run the same decks with the same model three times each with text, auto and
  both.
* Compare pass rate, cost per passed slide, time and the components chosen.
  The CSV column `slides_with_image` shows how many slides each run sent as an
  image.
* If auto is about as good as both, the main project ships with auto.
* **First observation, one run each, not yet evidence:** on slides 6 to 13 of
  ch01 with Llama 4 Scout, text and image used 35,542 input tokens against
  5,106 for auto (about 7 times more), and the plan was not better.

## Deck context: none, outline or nearby slides

* **Question:** does sending the text of nearby slides make the deck more
  coherent without text leaking in from them?
* Template mode, same decks and model. Compare none, outline, and nearby
  slides with 1 before and 1 after. Then try 0 and 1, 1 and 0, and 2 and 2 to
  see which side matters and whether more helps.
* Compare pass rate, fails of the added text check (a leak shows up there),
  input tokens and cost per passed slide.
* The CSV records `deck_context`, `context_before` and `context_after`.
* Lesson mode already sees all selected slides in one call, so this matters
  for template and raw HTML modes, and for lesson mode only when the lesson is
  split into parts (next section).

## Long lessons: parts and repair input

* **Question:** at what length does one lesson call break, and does planning
  in parts or a focused repair fix it without hurting the page?
* **Step 1, the single call.** One real deck of about 70 slides, lesson mode,
  Slides per lesson part 0. Select 10, 30 and all 70 slides. Compare
  `truncated_calls`, the lost text check, coverage, input tokens, time and
  `repairs_with_hidden_sections`.
* **Step 2, parts.** The same 70 slides with part sizes 10, 15 and 20, cut by
  count and by topic, with Deck context none and nearby slides (1 before,
  1 after). Compare the same columns, plus `lesson_parts` and the added text
  check of each part (a leak from a nearby slide shows there).
* **Step 3, repair input.** The best setting of step 2, with What a lesson
  repair sees on full and on focused. Compare `repair_input_tokens`, pass
  rate after repair, and `repairs_with_hidden_sections`.
* The CSV records `lesson_part_size`, `lesson_part_split` and
  `lesson_repair_input`. Each result also lists its parts.

### Mock run on a 70 slide deck, not evidence

The offline mock model does not judge, so this only shows the knobs work end
to end. Deck 01409138a5d1 (70 slides), 28 October 2026.

| Setting | Calls | Input tokens | Repair input tokens | Hidden failing sections |
|---|---|---|---|---|
| One call, full repair | 2 | 20552 | 12800 | 1 |
| Parts of 15 by topic, nearby slides, focused repair | 6 | 16053 | 1977 | 0 |

Token counts are estimates from the mock. Even here the single call showed
the cut problem: the repair asked the model to fix a section past the 20000
character cut.

## Models

* Run the same decks on two or three models (Llama 4 Scout plus one or two
  more).
* Pick a default and a fallback from pass rate and cost per passed slide.

### First comparison, one run each, not yet evidence

ch01 slides 6 to 18, lesson mode, slides style, temperature 0.7, one repair loop.

| | Llama 4 Scout | Gemini 3.5 Flash Lite |
|---|---|---|
| Run | dac58635639b | 5f0c42bf1154 |
| Source words kept | 87% | 90% |
| Closeness | 66% | 71% |
| Followed the plan format | no, a component name was filled in by code | yes |
| Sections and component types | 9 and 4 | 15 and 5 |
| Model time | 80 s | 34 s |

Both failed the lost text check, mostly on the rank column of the table on
slides 16 and 17. Tables in PDFs are now read as tables (failure matrix row
44), so this comparison has to be run again before it counts.

## Figures: keep or rebuild as diagrams

* **Question:** do rebuilt diagrams stay faithful to the slide, and how many
  figures can be rebuilt at all?
* **Runs:** the same decks with figure mode "keep" and "rebuild", same model,
  3 repeats each. A vision model is needed for rebuild.
* **Figure set:** the 21 figures of ch01 (19 are pictures with no text inside)
  plus one deck with equations and one with native PowerPoint charts, still to collect.
* **Metrics, all in the runs CSV and the figures table of each run:**
  * share of figures rebuilt, kept as pictures by the model, and put back after a problem
  * share of rebuilt figures whose labels were verified, and share unverified
  * reasons for falling back, counted (`errors_diagram_fallback`)
  * extra tokens, cost and time of the figure step (one call per figure, cached on reruns)
  * colors and layout checks on pages with diagrams, at phone, tablet and desktop
* **By hand:** for every rebuilt figure, compare the diagram with the original
  using the Show original button and note whether each value sits on the right
  label. The labels check can not see that (failure matrix row 61).

### First real run, one run, not yet evidence

Gemini 3.5 Flash Lite, run e9fa54586946, 20 October 2026. ch01 slides 11 to 21,
lesson mode in slides style, figure mode rebuild, temperature 0.7.

| Figure | What the model did | Compared with the original by hand |
|---|---|---|
| s12f1 cost of cybercrime | Bar chart, all 12 values exactly right | Put back by two bugs of ours (failure matrix rows 62 and 63). Fixed, it would now show as unverified |
| s15f1 severity by year | Bar chart, 21 years by 3 levels | Values close to the picture, but the chart is stacked and was drawn side by side (row 64, fixed) |
| s19f1 VulnDB against CVE | Bar chart, 7 years by 2 series | Values within about 1% of the picture. Its axis was labelled ten times too small (row 65, fixed) |
| s18f1 scatter plots | Keep | Right, scatter plots are not a kind we draw |
| s21f1 dense chart | Keep, "too many bars to transcribe reliably" | Right, as the prompt asks |

* **Labels check:** none of the three charts could be verified, because their
  numbers are inside the pictures.
* **Cost:** the figure step used 8,239 input and 861 output tokens, $0.0046 of
  the run's $0.0194 at paid prices.
* **Time:** 158 of the 257 model seconds went to the figure step, 18 to 48
  seconds per figure, one figure at a time.
* **The lesson** failed only on lost text, from the table rows of slides 16 and
  17 (row 44). Colors, layout and figures passed.

### Second real run, with the fixes, one run, not yet evidence

Gemini 3.5 Flash Lite, run ec077b829adb, 20 October 2026. ch01 slides 10 to 24,
same settings as the first run.

| Figure | What the model did | Compared with the original by hand |
|---|---|---|
| s12f1 cost of cybercrime | Bar chart, all 12 values exactly right | Rebuilt this time, unverified (rows 62 and 63 fixed) |
| s15f1 severity by year | Stacked bar chart, 21 years by 3 levels | Drawn stacked now. Values rounded to the nearest 50, close to the picture |
| s19f1 VulnDB against CVE | Bar chart, 7 years by 2 series | Values within about 1%, axis now right |
| s18f1 scatter plots | Keep | Right |
| s21f1 word frequency | Bar chart, 50 words | Rebuilt this time, where the first run kept it. Every word right, values within about 2%. The two tallest bars run off the top of the original, so their values are the axis limit, not the real counts |

* **Figures:** 4 of 5 rebuilt, 1 kept by the model, 0 put back. All 4 unverified,
  since their numbers are inside the pictures.
* **Cost:** the figure step used 8,379 input and 1,950 output tokens, about
  $0.0074 of the run's $0.0263 at paid prices.
* **Time:** 87 of the 151 model seconds went to the figure step, 11 to 23
  seconds per figure. The first run took 158 seconds for the same figures, so
  the provider's speed varies a lot.
* **The lesson failed on:**
  * lost text from the table rows of slides 16 and 17 (row 44 again)
  * two figure ids the model made up for the table slides (s16f1, s17f1),
    caught by the figures check. The repair call did not fix them
  * two tall screens. One was caused by the rebuilt chart (row 67, fixed). The
    other comes from the plan, which put the points of two slides and a chart
    on one screen. It is too tall with the picture too
* **What the two runs show:** the model reads chart values well, and keeps a
  figure it can not read. The same figure can get a different answer in two
  runs (s21f1). Our own code caused most of the problems, and each is now a test.
* **To do:** 3 repeats, a deck where figures have their own text so labels can
  be verified, and text recognition for pictures (row 60).

### Third real run, one run, not yet evidence

Gemini 3.5 Flash Lite, run dfe4ecfe81c0, 20 October 2026. ch01 slides 10 to 24,
same settings.

* **Figures:** the same result as the second run. 4 of 5 rebuilt, s18f1 kept,
  none put back. s12f1 exact again, s19f1 within about 1%, s21f1 all 50 words
  right, s15f1 stacked with values a little different from the second run.
* **Cost and time:** $0.0266 at paid prices, $0.0074 for figures. 100 of the
  165 model seconds went to the figure step.
* **As run, the lesson failed on:** lost table rows, a card title the model
  wrote, and one screen 4% too tall. The repair call changed nothing.
* **What was ours:** the lost rows were a false alarm of our check (row 69),
  and the tall screen came from the diagram's text size (rows 70 and 71). The
  card title is now allowed with a warning (row 72).
* **Replayed with the fixes, same model reply:** colors, added text, figures and
  layout pass. One real lost sentence is left ("The six most common
  vulnerability categories:", which the model moved into its reason note). The
  quiz answer warning and the card title are listed for the lecturer.
* **Correction to the first comparison above:** both runs there really did drop
  the rank column. In the three runs since, the model kept it.

### First equation run, one run, not yet evidence

Gemini 3.5 Flash Lite, run f2522d729837, 27 October 2026. Feed Forward Neural
Networks BackProp.pdf, slides 25 and 26, lesson mode in slides style, figure
mode rebuild.

* **Reading:** all four equation pictures were read as LaTeX, and compared by
  hand with the slides they are right. They can not be verified automatically,
  since the pictures have no text of their own (shown as unverified).
* **As run, the lesson failed the layout check:** the equations sat side by
  side and overlapped (row 75). Two empty boxes and a hidden line came from the
  animation step on slide 25 (rows 76 and 77), and one equation line was lost
  at upload (row 78).
* **Replayed with the fixes, same equations:** each equation has its own row,
  the layout check passes on phone, tablet and desktop, and the rendering
  matches the slide (rows 80 and 81). On a phone the two long equations sit at
  14 px and scroll inside their box.
* **Deck read again:** 119 figures on 41 slides instead of 33 on 17. Most of
  the new ones are equation lines that were lost before. The deck has to be
  uploaded again for this, since figures are cut at upload.

### Second equation run, one run, not yet evidence

Gemini 3.5 Flash Lite, run 996411ca6fc3, 28 October 2026. Same slides and
settings, on the deck uploaded again with the fixes.

* **Reading:** 5 equation figures, all read correctly by hand, including the
  line that was lost before (row 78). No blank pictures and no hidden text.
* **As run:** colors, added text, lost text (100%) and figures passed. The
  layout check failed on one screen 28% too tall, slide 26 with four equations
  (row 85).
* **Replayed with the fix, same reply:** the layout check passes.
* **Still open:** the model put both labels before the equations again (row
  83), and slide 25's equation is repeated on slide 26 (row 84).

### Third equation run, one run, not yet evidence

Gemini 3.5 Flash Lite, run 82d28784ae3b, 28 October 2026. Same slides and
settings, with the row 85 fix.

* **Passed every check**, the first equation run to do so. The layout check
  passes on phone, tablet and desktop, and slide 26 fits one desktop screen.
* **Reading:** the 5 equations are right again. Read again from scratch, one
  figure came back as one line joined with a space where the second run gave
  two lines, so the same picture can be read a little differently.
* **Repair:** the first plan added a sentence of its own ("Recall and extension
  to neural networks:"). The repair call removed it.
* **Cost and time:** $0.0063 at paid prices, 12 model seconds, 8 of them for
  the five figures.
* **By hand:** slide 26 became a compare section whose two columns hold only
  the labels, with all four equations below both columns. The labels are
  still not beside their equations (row 83).

## Template mode

### First template run on ch01, one run, not yet evidence

Gemini 3.5 Flash Lite, run 5e0fc2abf03c, 28 October 2026. Slides 6 to 17,
temperature 0.7, input auto, nearby slides 2 before and 2 after, figure mode
rebuild, color tolerance 0, one repair loop.

* **8 of 12 passed.** Colors, added text and footer text passed on every slide.
  21 calls, 88 seconds, $0.018.
* **None of the 4 failures was the model's fault.** Slides 6 and 10 failed the
  structure check on lines the PDF had wrapped (row 87). Slide 12's repair
  put the missing caption where the figure layout does not show it, and
  slide 16 had no place for its caption (row 88). Slide 16 also overlapped
  the page number (row 89).
* **A pass that was wrong:** slide 17's repair turned its table into lines of
  "a | b | c" and passed every check (row 90).
* **Slide 10's first reply** was counted as empty though it had 159 tokens,
  probably a wrong slide mark (row 91).
* **Replayed with the fixes, same replies:** slides 6, 10, 12 and 16 pass the
  checks that failed, and slide 17's callout fails the structure check. A new
  run is still needed.

## Tools: with and without

Use tools lets the model call check_output, find_text, read_figure and
get_slide before it answers (see `KNOBS_GUIDE.md`). The question is whether
the tools pay for their extra requests.

* **Model:** Gemini only. Llama 4 Scout is no longer used.
* **Modes:** template and lesson, on the same decks and seed.
* **Settings per mode:** tools off, all tools on, then one tool at a time.
* **Measure:** pass rate, repair loops (`calls` against slides), format
  failures, added text and footer text failures, tokens, cost per pass,
  model requests and time. One table per mode.
* **Keep a tool if** it raises the pass rate or cuts repairs by more than its
  extra cost. Otherwise the product ships with it off.
* **Watch for:** a model that keeps calling tools until the limit, and tool
  calls with errors (`tool_errors`).

No real run yet. Built and tested with the mock model and a fake provider
on 29 October 2026.

## Settings sweep: the best values for template and lesson mode

`app/sweep.py` finds the values the product ships with, one knob at a time.

* **Model:** Gemini 3.5 Flash Lite.
* **Deck:** `samples/ch01.pdf`. Most stages use 15 slides that cover the hard
  cases: 1, 4, 7, 10, 12, 16, 18, 24, 29, 34, 42, 60, 63, 65, 70 (title and
  quote, colored terms, a diagram picture, dense text, bar and scatter
  charts, a table, numbers, text running into a chart, flow and box
  diagrams, a long numbered list, a short summary). The long lesson knobs
  (max tokens, part size, part split) run on all 70 slides.
* **Method:** start from the knob defaults. Each stage changes one knob
  through its values with every other knob at the best value found so far.
  The winner is kept for the next stage. Every setting runs 3 times.
* **Score:** the share of automatic checks passed. Warnings do not count and
  a failed call scores 0. The spread is half the range between the repeats.
* **Rule:** a value replaces the current one only if it beats it by more
  than the spread of both, and only if it shows no more of the instructor's
  three failures (colors, footer text, layout).
* **Confirm:** the defaults and the best values both run on all 70 slides.
* **Not swept:** color tolerance, text match, minimum font and UI text. They
  change how the checks measure, so loosening them would only raise the
  score without making the output better.
* **Output:** every setting is a normal run labelled `sweep ch01 ...`, so it
  is in the runs CSV. The sweep writes `data/sweeps/ch01/report.md` and
  `results.csv`. A stopped sweep picks up where it stopped.
* **Limit:** one deck. The best values should be checked on a second deck
  before they become the product defaults.

Planned cost: about 25 template runs and 25 lesson runs, under 10 USD and 6
to 8 hours. Built and tested with the mock model on 29 October 2026.

### First real sweep on ch01, 29 October 2026

Gemini 3.5 Flash Lite, 3 repeats per setting, 2.63 USD in total. Full
report in `data/sweeps/ch01/report.md`.

**Template mode**

* Only one value beat the defaults: Slides per call 5 (0.991 against
  0.984 for 1 on the 15 slides).
* On all 70 slides: 0.996 and 97% of slides passing every check, against
  0.982 and 93% for the defaults, and cheaper (0.098 USD against 0.141 USD).
* Every other knob kept its default. Temperature 0.2 was best, but every
  value from 0 to 1.2 was within the noise.
* Figure mode rebuild showed 3 instructor failures (row 96 of the failure
  matrix).
* The most common failure was the structure check: 106 of the 1410 slide
  results. Next was lost text: 32. Most structure failures were a wrong
  reading of the PDF, not the model (row 99 of the failure matrix, fixed).

**Lesson mode**

* On the 15 slides, Figure mode rebuild beat keep (0.952 against 0.857).
* Use tools on and Repair loops 3 both scored 1.000, but the gap was within
  the noise of 3 repeats.
* Lesson layout slides scored 0.238 (row 97). Instruction style negative
  scored 0.524.
* On all 70 slides with no parts, the plan was cut off at 4096 and 8192
  max tokens, so no page was built and the score was 0. 16384 tokens
  scored 0.524. Parts of 10 slides scored 0.476 and parts of 20 scored
  0.667.
* Every lesson overlap came from one rebuilt chart (row 95). Lost text in
  long lessons is row 98.

**Sweep rule flaw:** a page that was never built shows no instructor
failures, so the rule kept the cut off value (0 parts, 4096 tokens) over
values that built a page. The full deck lesson winners and the lesson
confirm rows of the report are therefore not valid. Lesson parts by topic
never ran for the same reason.

**Defaults changed from these results:** Slides per call 1 to 5, and
Slides per lesson part 0 to 20. A selection of 20 slides or fewer is still
one lesson call.

**Still open**

* Figure mode rebuild won in lesson mode but failed in template mode. One
  setting controls both, so the default stays keep. Rows 95, 96 and 97,
  the causes of its layout failures, are fixed since. Rebuild should be
  run again before it becomes the default.
* Check the new defaults on a second deck.
* Use tools and Repair loops 3 in lesson mode need more repeats to tell.

## Editing: one slide patch and delete (planned)

Planned, see Future work in `README.md`. What will be measured once it is
built:

* Built, tested with fake models. Every patch is recorded in the run's
  `patch_log` (checks, calls, tokens, outcome, outside_changed), which is
  where these numbers come from.
* **Patch pass rate:** share of chat patches that pass every check on the
  first try, and after repair, in lesson mode and in template mode.
* **Patch scope:** share of patches that change anything outside their own
  section. The target is zero, checked by comparing the plan before and after.
* **Style requests ignored:** prompts asking for a color, a position or HTML
  leave the theme and the templates unchanged in every run.
* **Delete (built, mock tests only):** slide and section numbers have no gaps
  and every check still passes after a delete, on every test deck. Still to
  do on a real run of each test deck.
* **Kept figures (built, mock tests only):** a figure kept as the original
  makes no model call, shows its picture, and the page still passes every
  check. Still to do on a real rebuild run.

## New pictures from an image model (planned runs)

Built and tested with a mock image model only. What to measure on real runs:

* **Usable share:** for each image model, how many new pictures a person
  would put on the page, out of the ones made for the same figures.
* **Text kept:** on figures with labels, how many labels and numbers the new
  picture still shows correctly, counted by hand.
* **Cost and time:** price and seconds per picture, from the edits of the run.
* Compare the image models on the same 10 figures of ch01, with the default
  prompt, 3 pictures each.

## Explainer video (from 24 November 2026)

On 25 November 2026, we rebuilt three beats from the saved C3 chapter in the
main app using the Windows voice. One beat used the saved model animation
and two used the updated fallback. All three passed the stage check. The
export contained 307 frames at 15 frames per second. FFprobe reported
20.466667 seconds for both picture and sound. The captions used the same
beat boundaries as the export. No new model call was needed for this check.

The same three C3 scenes passed the stage check with Andrew Neural
narration. FFprobe measured 17.733333 seconds for both picture and sound.
The new subtitles use the voice service's word timings.

An illustrated prototype uses the same three scenes, chapter number,
narration and captions. It redraws the course timeline and uses an animated
obstacle to illustrate the difference between fixed instructions and
adaptation. The prototype uses visuals drawn specifically for C3. Compare
it with the earlier preview before evaluating automatic scene selection.

The main app now has an Illustrated explainer option in Video mode. It
selects drawings from the checked lesson and narration, animates short
source labels, and displays the chapter number. Charts and figures without
a suitable drawing still use the source image. Test the option on a
different PowerPoint and record when the drawing explains the concept,
when it is only decorative, and when the original figure carries more
detail. The style adds no model call for animation.

In the first six chapter test of this option, the first chapter's player
and captions were ready roughly seven minutes before its MP4. Illustrated
projects now default to the interactive player and captions. Compare the
time to a playable chapter with and without MP4 export using the same deck.

The next revision makes Illustrated explainer the Video wizard default
and uses Andrew Neural. The narration call also chooses a visual from a
fixed set of drawing elements, with no picture input required. The
renderer copies extracted source figures and readable equation text
independently of that choice. A browser regression verifies that an
original image and equation appear in separate shots when the lesson plan
omits the figure.

Two local runs reached the narration step and failed because the voice
client tried to start a second event loop on Playwright's thread. The
voice client now uses a separate thread when an event loop is already
running. The regression test checks that this path returns the audio
with its word timings.

The failed chapter covering pages 1 to 4 was recovered using its saved
script and Andrew Neural. All 13 scenes passed the stage checks. The
interactive player runs for 151.4 seconds. Three explanations remain for
lecturer review. Recovery used no new model call.

The chapter's four extracted figures appear in the recovered player. Its
illustrated revision also uses subject specific drawings for atoms, nuclei
and subatomic particles in scenes without a source figure. All 13 scenes
passed the stage checks again with the same narration and timings.

Illustrated explainer now adds a short source phrase beside the
illustration while the narration explains it. The browser regression
checks that a phrase appears after its narration mark, clears before
the scene ends, and does not overlap the drawing. The Video maker adds
these phrases during normal generation.

The narration planner can now choose from a shortlist of verified SVGs
stored in the backend. The player embeds a selected file directly. A
comparison generated from the video renderer shows the result for a cube,
an animal cell and the circulatory system. A replay of the saved atoms
chapter reused its narration and selected a matching atom SVG. The tests
also check that a shared word such as nucleus does not suggest an animal
cell in an atomic physics scene. The replay made no model or voice call.

The direct source option fetches eligible diagrams into memory and
embeds the checked pixels in the video. It made successful live lookups
for an animal cell and the circulatory system. Tests cover unrelated
results, wrong hosts, restricted licenses, unreadable images and network
failure. The local powers animation builds a square or cube piece by
piece when the source and narration both use the same small exponent.

### Measuring the video per content kind (from 25 November 2026)

The video has to work for any subject. Subjects differ, but their slides
are made of the same kinds of content: bullets, a definition, steps, a
comparison, a table, a picture, a diagram, code, an equation, a scanned
page. So the video is measured per content kind, not per deck.

* **What is recorded:** for every beat of every chapter, the kinds of its
  slides (`pipeline/content_kinds.py`, plain rules, the reason is kept),
  the scene drawn, who wrote the narration and the animation, and every
  check finding that names the beat (`measure.json`).
* **The report:** `python -m pipeline.video_report` in the backend. It
  gives, per content kind, scene, subject, style and model, the share of
  beats that are clean, failed or warned, read by code, or carry an AI
  explanation. It also lists every kind of problem with an example, and the
  chapters that made no video and where they stopped. Mock runs are left
  out unless `--mock` is given.
* **The decks:** `evaluation/video_corpus.json` gives each deck its subject.
  Still wanted: healthcare, programming with code, a scanned book, an
  Arabic deck, and a PPTX with animation steps.
* **Clean is not correct:** a beat is clean when no check names it. The cut
  equations of row R37 passed every check, so a sample of clean beats per
  kind must still be watched, and each new kind of error becomes a check.

First report, 11 real runs with Gemini 3.5 Flash Lite, 20 chapters, 156
beats, measured from what the runs kept:

* **Chapters:** 4 made a video. 4 failed the stage check, 3 failed the
  lesson check (before R23), 2 lost the voice (R34), 1 failed the script,
  1 failed the plan (R35), 5 did not finish.
* **Per kind:** pictures were the weakest (52 beats, 17% with a failure,
  38% narration read by code), then equations (9% with a failure,
  mostly overlap) and diagrams (10%). Tables, definitions and plain text
  had no failure, but there are few of them (11, 5 and 2 beats).
* **Per subject:** mathematics 17% of beats with a failure, computer
  science 13%, physics 0%.

Since row R39 a beat that fails on the stage is drawn again as a safe
scene instead of failing its chapter. The report has a Safe scene column per
kind and scene: a high share means that kind or scene needs a better design,
even though its chapters now pass. Goal for the rerun of the 11 decks: every
chapter makes a video, and the safe scene share per kind is recorded as the
starting point.

**Rerun of the same 11 decks, 25 November 2026 (after rows R39 to R42).**
Same files, chapters, style and length, Gemini 3.5 Flash Lite, report
`video-20261126` with `--since 2026-11-25T20:15`:

* **Chapters:** 15 of 20 made a video (4 of 20 before): 11 with an MP4 and 4
  illustrated ones without (MP4 off by default for that style). The 5 others
  could not reach Gemini (a network drop, ConnectError), one of the two
  allowed reasons. No chapter failed for a reason of its own.
* **What saved them:** 6 beats were drawn again as a safe scene (R39), mostly
  cut equations in C4 ("adjusted probability = 0.5 / (1 + 1 × 2) =") and lines
  the lesson had reworded. 23% of beats were read from the book by code (R26).
  The C3 deck made all 5 chapters (it lost chapters 4 and 5 before, R40), and
  the atoms chapters reached a voice (R41).
* **Still to judge by eye:** the illustrated videos made in this rerun were
  still text cards, which the visual director (R45) and the equation scene
  (R44) address.

### Section pictures and scene rescoring, 26 November 2026

The comparison uses Atoms pages 1 to 4 and C3 slides 1 to 20. Each rerun
uses the illustrated player, the Edge voice and a limit of ten generated
pictures per chapter. The contact sheets sample each scene halfway
through and near its end.

The Atoms baseline cost $0.1289. Thirteen of its eighteen scenes used
only icons and its first critic scores averaged 2.5 out of 5. The C3
baseline cost $0.0365 and had six icon scenes out of seventeen. The
critic did not run for that C3 baseline. Each rerun records its own first
and final scores to measure the change after replanning.

| Run | Icon scenes | Clarity before and after replanning | Stage | Cost |
|---|---|---|---|---|
| Atoms `bb5b72ff24bf` | 0 of 18 | 2.17 to 2.28 | 5 sparse scenes and no failures | $0.1063 |
| C3 `3bb09a4002a6` | 1 of 20 | 3.15 to 3.15 | 2 sparse scenes and no failures | $0.2660 |
| Atoms with figure matching `96a88d346a6e` | 4 of 17 | 2.29 to 2.47 | 6 sparse scenes and one beat rejected for a number | $0.3075 |

Six of the twelve Atoms replans were kept. The initial rerun averaged
below the older baseline of 2.5. The critic flagged a chart reused during
the explanation of atomic structure and a gold foil diagram reused for
radioactive decay. The next revision checks whether each source figure
depicts the idea in its section before spending the image budget.

C3 used six generated pictures. Its score stayed at 3.15 after the
single completed replan. Both reruns produced a playable chapter with
the Edge voice.

The Atoms figure matching run used seven generated pictures to keep
the combined Atoms test spend to $0.4138. Its particle notation table
passed the word check but contained a number missing from the extracted
source text. The renderer now applies the same number check before
showing text in a fallback scene. An offline replay of the saved Atoms
scenes in Edge cleared all stage failures and left seven sparse scene
warnings. The saved app project keeps the original run result.

The final Atoms clarity score remains
slightly below the older baseline. These are individual runs with
different scripts, so the measured differences also reflect narration
and beat selection.

A short narrated video of a lesson page (`app/video.py`), only for a small
deck. Built and tested with fake replies and the silent voice. Every attempt
is kept in `video_log` in the run. What to measure on real runs:

* **Script pass rate:** share of scripts that pass every check on the first
  call, and after the repair loop, for Gemini 3.5 Flash Lite and Llama 4
  Scout on the same lessons.
* **Made up content:** how often the narration source check fails, and on
  what (a new fact, a changed number). Read 5 passing scripts by hand to see
  whether anything wrong got through.
* **Highlights kept:** share of highlights that were on their screen.
* **Length:** estimated seconds against the real spoken seconds for each voice.
* **Drift:** with the Windows voice, by watching, how far a highlight is from
  the words it marks. The Edge voice gives exact timings.
* **Time and size:** seconds to make the video, size of the player page and
  of the MP4.

### First smoke run, mock model, not evidence

Run d862b3956add: slides 1 to 6 of the sleep classification deck, mock
lesson at temperature 0, Windows voice, Edge for the frames. The script
passed every check on the first call. 7 scenes, 134 seconds of voice
against 92 estimated from the words, made in 17 seconds. The player page was
8.5 MB because the Windows voice is uncompressed WAV. No MP4, since ffmpeg is
not installed on this machine yet.

### Probability chapter replay, 29 November 2026

The saved `probvideo002` chapter had 37 beats, an Ava narration track and a
running time of 499.8 seconds. The stage checker replaced the urn because
the renderer and checker used different reds. The report still counted it
among the 20 maths beats. The scene sheet showed the cumulative distribution
chart during the following density calculation.

The local replay reuses the chapter's lesson plan, saved scene proposals
and cached Ava clips. It adapts the proposals to the new beat format and
switches off generated images and the model critic. This isolates the
drawing and stage checks. The replay has no new model clarity score.

Edge rendered all 37 beats with identical audio clips and a running time
of 499.8 seconds. The urn and coin labels are visible. Beats 28 through 37
show both printed density intervals. The final player shows 22 maths
drawings and two book figures. Beat 10 fell back after an equation check,
and the stage checker flagged 36 beats for unused space. The saved
narration still says the result of adding 0.535 and 0.214 is 0.773. The
printed solution gives that result, but the sum is 0.749.

The rewritten walkthrough uses 16 scenes and US English Ava. Timing comes
from the new clips, which contain 243.4 seconds of speech. The preview
first explains which outcomes or regions count and then shows the relevant
calculation. It checks the urn and coin results from exact combinations
and the rectangle from its exact integral. The printed rounded coin terms
add to 0.749 while the original counts give 0.75. It also explains why
conditioning on a value outside the unit square is undefined, and why the
area on the fixed interval of the last example already exceeds one.

The revised preview used a manually checked script and the application's
renderer. A simulated model reply tested the production script repair.
It did not run a new Gemini generation on the worksheet.

## Diagram layouts in Slides, PDF to Slides and Creative

On 28 November 2026, Gemini 3.5 Flash Lite generated the same ten slides
from C3 after a fresh upload. The number of slides passing all automatic
checks rose from 8 of 10 to 10 of 10. Four of the same pages also passed in
PDF to Slides and stayed one slide per page. Both runs kept the source
figures, and neither kept a newly drawn diagram from the six added layouts.

| Run | Input | Passed | Estimated text cost |
|---|---|---|---|
| smarttry0001 | Original C3 sample | 8 of 10 | $0.0192 |
| e0e101f5f321 | Same ten slides after fresh upload | 10 of 10 | $0.0150 |
| 79362c5397c8 | Four C3 pages in PDF to Slides | 4 of 4 | $0.0055 |
| c6f855aad704 | Ten C3 slides, including workflow examples | 9 of 10 | $0.0155 |
| 118aa801d899 | Creative mode on seven C3 source slides | 8 of 10 generated slides | $0.0102 |
| 6047588e8c2f | Three short examples with explicit relationships | 2 of 3 before the connector color fix | $0.0020 |

Compare each arrow and grouping to the source by eye. The Creative run
showed that a numbered list of features could pass the automatic checks
while implying a sequence. In a browser replay, the feature list became
cards and kept its original numbers. All three short examples passed with
the connector color fixed. The product failure matrix records the
individual regressions.

## Amplifier figures in PDF to Slides

The three page Amplifier example contains two circuit diagrams, a simulation
plot, a breadboard photo and an oscilloscope photo. Run d8b992701148 found
one combined crop and generated 23 slides. Run 3547cca599bb recovered all
five visuals and three calculation crops in 12 slides. Eleven slides passed
the automatic checks. The remaining slide still has fragmented equations.
The cached run cost about one cent. The earlier run with one Gemini vision
call cost about 1.4 cents.

The slide editor recommended Classic with Inter and a white background for
this deck. We rendered slides 1 and 10 in the existing and suggested styles.
Both renders kept the same slide text and figures and passed the Edge layout
check. The comparison was generated locally.

## Repeats

* Run each setting at least 3 times to see how stable it is.
* Report the mean and the spread, not the best run.

## Where results are kept

* Each run is saved by the lab and listed in the runs CSV.
* Save the CSV after each round of runs with the date in the file name.

## Gemini source review for illustrated video

A live Flash Lite test used a synthetic worksheet that supplied two disjoint counts and omitted their sum. Gemini produced separate source and verification records at high reasoning effort. Its structured script used the verified result and the application generated an HTML player with the mock voice. This smoke test uses no original upload or MP4 output. Local regression fixtures cover wrong arithmetic, invalid source references, duplicate joint outcomes, absent cells and the path from review to the player.

For a real chapter, use Gemini and Illustrated in the video wizard. Evaluate the number of source issues flagged, verified calculations used, scene continuity, stage warnings and actual voice timing. MP4 is a separate export choice. Compare the extra analysis and verification cost with the number of unusable videos avoided.

The Probability run `d4544f32c1d0` stopped at source review. The model cited neighboring pages for four claims, including the calculation continued across the first two pages. A local replay of the original understanding reply routes all 16 claims to verification after the citation rule was fixed. The replay verifies the intake step. Approval for another provider request with this PDF is pending.


## Vector Algebra geometry replay

The shared review identified twenty code drawn scenes in the saved first chapter of Vector Algebra. Illustrated mode selected that path by design. The chapter relied mostly on picture templates, including the same kind of annotation in sections that teach distinct geometric objects.

The local replay of run `6208d258b316` replaces eight scenes with Cartesian constructions. It keeps the original audio clips and cue times. All eight changed scenes passed the browser stage checks and retained their measured duration. The before and after sheet and interactive player are in `D:/SlideShift-Video-QA/vector-geometry`. Normal Illustrated runs select the drawings from the narration and source evidence. The replay uses no provider calls or paid images. A new narrated run and a full MP4 export still need verification. The local encoder check could not find FFmpeg.

### Vector component narration timing

The previous replay began the three component arrows at 1.659, 3.629 and 5.599 seconds in scene 10. The revised replay matches the original Ava word timing data and starts the arrows and their equation terms at 6.938, 7.900 and 9.213 seconds. The resulting position vector and the complete equation appear after the last term at 10.012 seconds. Five browser snapshots verified the order of the terms. The stage check passed and the audio and total scene length were identical. The local player and timing evidence are in `D:/SlideShift-Video-QA/vector-scene-10`. No new model request was made for this replay.

### Chapter playback verification

The full replay of the first Vector Algebra chapter retained all 20 original audio clips and captions.
Scene 10 now lasts 12.868 seconds, with 10.368 seconds of narration and a 2.5 second pause.
Its basis labels, component arrows and equation terms follow the original speech timings. The differential scenes
have labeled coordinate planes, perpendicular face arrows, and separate increments from P to P*.

The browser checked all 20 scene registrations, asset decoding, time boundaries, controls and sampled frames.
The replay had no runtime errors, missing assets, overlap or clipping. Twelve scenes still triggered the sparse
stage warning. The full current generation check on the archived teacher script stopped at two beats that say
formulas without explaining the operations. The replay is verification of the saved narration and revised renderer.

The same command checked 32 Statistics scenes, 26 Respiratory System scenes and 20 Introduction to Agents scenes.
The respiratory test exposed an equation split across parentheses. Its replay no longer reports that error.
All three comparisons still report sparse stages. They use local artifacts and did not call a provider.

## Phase 3 video evaluation, 30 November 2026

The backend branch fixed the smart diagram palette, repeated splitting of overflowing slides, default generation config, continuing scene validation and late storyboard labels. The full suite recorded 1,515 passes, three failures and four skips. Each failed case passed a targeted rerun after correction. Three skips require unavailable saved fixtures, and one requires FFmpeg. The focused results include 41 wizard, branding and configuration tests and 38 notation and circuit tests.

The four subject pilot used new synthetic PDFs on Probability, the respiratory system, RC charging and bounded message queues. Gemini Flash Lite generated new content, and Ava narrated the resulting chapters. One fresh player was saved for each subject across eight attempts. Estimated model charges were about $0.13 including the blocked attempts. No paid images or MP4 export were used. The initial respiratory validation rejection and initial theory connection failure were recovered in new runs. A second Probability script was blocked on a claim outside its own section, and the earlier fresh player was retained.

The 24 sparse stage warnings across the earlier chapters were reviewed frame by frame. The new Vector Algebra rendering still has 12 sparse warnings and uses the original narration. The new subject runs still require teaching review, particularly for the conditioning steps, the circuit illustration and the queue state. An engineering retest verified the original charging equation can appear alongside the book graph. A later local replay isolated the corrected notation without additional provider calls. Inspect the sources, before and after sheets, browser playback results and remaining limitations in `D:/SlideShift-Video-QA/phase3/before_after_comparison.html`.

Repeat the pilot on full chapters before drawing conclusions about the default. Separately check each illustration against the precise claim it teaches and the word cue that should reveal it. Record the outcome for every chapter even if the generation stops before rendering.

## Phase 4 mechanism pilot

The first implementation covers a verified series RC charging mechanism and a bounded FIFO queue. It uses evidence cited during source review and converts selected narration to a versioned scene record. The player uses the record to draw the mechanism and its transitions. It records the source references, audio cues and fallback status in semantic-scenes.json.

The RC replay should show an open switch before the spoken closure, increasing capacitor voltage, declining current, the original equation, and the one time constant marker at the source's approximately 63 percent. The queue replay should show the oldest message leaving first, a full queue keeping its messages, and an empty consumer waiting. Inspect event frames and state values alongside continuous playback. The local comparison and telemetry are in D:/SlideShift-Video-QA/phase4.

Verify mathematical and state outcomes independently of stage layout. Distinguish a fresh provider run from a player rebuilt with saved model replies and audio. These fixtures cover two mechanisms. Independent topics and longer lectures remain outside this pilot.

