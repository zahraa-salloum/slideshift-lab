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
| Lecturer rating from 1 to 5 | no | not yet |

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
* Lesson mode already sees all selected slides, so this matters for template
  and raw HTML modes only.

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

## Repeats

* Run each setting at least 3 times to see how stable it is.
* Report the mean and the spread, not the best run.

## Where results are kept

* Each run is saved by the lab and listed in the runs CSV.
* Save the CSV after each round of runs with the date in the file name.
