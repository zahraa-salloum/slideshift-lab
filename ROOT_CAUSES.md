# Why Plans Need Repair

The repair loop is a safety net. This file lists where the mistakes behind it
come from, what could remove them, and how to test each fix. Written on
15 October 2026 from the real Llama 4 Scout runs of that day.

## The evidence

All five real runs used Llama 4 Scout on Cloudflare at temperature 0.7, with
one repair loop and Force JSON reply off. The lab default for temperature is
0.2.

| Run | What went wrong | Failure Matrix row |
|---|---|---|
| fd737ef0cfad | Figures with no heading, charts placed above their titles | 31 |
| 813877ec9f08 | A chart put on the cover layout, which can not show figures | 33 |
| 1643ea583b66 | A reveal with empty details, then one closing brace too many | 34 |
| 1643ea583b66, 27eb80fe4259 | The numbered headings "1. Confidentiality", "2. Integrity" and "3. Availability" dropped | 35 |
| 94662eaf6e7e | Points written as text instead of a list, and the repair sent back the same plan | 36 |
| 94662eaf6e7e | The caption of slide 12 dropped | 37 |
| several | Bullet dashes copied into the text | none yet |

## Where the mistakes come from

### 1. The model has to copy every word

The model types all the slide text again inside its JSON, word for word,
while it also chooses components and groups the content. Most failures come
from this copying: dropped headings, a dropped caption, dashes copied as text
and an invented reveal detail.

The model does not need to copy text. It only needs to decide the structure.
Figures already work this way: the model writes `s18f1` and code places the
picture.

### 2. Nothing forces the right shape while the model writes

The model writes free text and the lab hopes it is valid JSON in the right
shape. The extra brace, points in the wrong field and a figure on the cover
layout are all shape mistakes.

* The lab has a Force JSON reply setting, but it is only used in template
  mode with one slide per call, and it only promises valid JSON, not the
  right fields.
* The lesson schema lets every section have every field (`text`, `items`,
  `groups`, `rows`), so nothing stops `text` being used where `items`
  belongs.

### 3. The settings and the model

* **Temperature 0.7** adds randomness to a task that needs exactness.
* **Llama 4 Scout** is a mid size model following a long list of rules. A
  stronger model may make fewer mistakes, at a higher price.

## Fixes to test

### Fix A: lower the temperature

* **Effort:** none. It is a setting.
* **Removes:** some random format slips.
* **Test:** run slides 6 to 13 and 18 to 21 of ch01 at temperature 0.7, 0.2
  and 0, three repeats each, with repair loops set to 0 so the first attempt
  is measured on its own.
* **Measure:** first attempt pass rate, the error types in the runs CSV
  (`errors_bad_schema`, `errors_bad_json`, `errors_extra_text`,
  `errors_points_moved`) and the lost text failures.
* **Keep it if** the first attempt passes more often with no loss in
  component choices.

### Fix B: structured output with one shape per component

* **Effort:** medium.
* **Removes:** broken JSON, wrong fields, figures where they can not go.
* **How:** send a JSON schema with the request, so the provider only lets the
  model write replies that match it. Each component gets its own shape, so a
  key points section can only have `items` and a figure section only
  `figures`.
* **First check:** which of our providers and models support a JSON schema in
  the request. Cloudflare, OpenAI and Gemini have a form of it, and Claude can
  do it through tool use. Each model on Cloudflare must be checked on its own.
* **Test:** the same runs as fix A, with the schema on and off.
* **Measure:** format failures and the error types above, cost and time (a
  schema can make replies slower).
* **Keep it if** format failures drop to near zero.

### Fix C: text by id instead of copied

* **Effort:** large. It changes the plan format, the prompts, the renderer,
  the mock model and the text checks.
* **Removes:** lost text, added text, changed numbers and copied dashes, by
  design instead of by checking.
* **How:** every paragraph of the slides gets an id, such as `s8p2`. The model
  writes `"items": ["s8p2", "s8p3"]` and code fills in the exact words. The
  model still writes its own headings and labels, and those stay checked.
* **Open questions:**
  * Components that split a sentence, such as flip cards (term and definition)
    and reveal (first and second half). Either they take two ids, or code
    splits a paragraph at a colon or a dash, or they keep copied text with
    the checks.
  * Whether a model chooses components as well when it sees ids and text
    together.
* **Test:** build it for key points, steps and text first. Run the same decks
  with copied text and with ids.
* **Measure:** lost and added text failures (expected to drop to zero),
  repair calls, cost per passed slide and the components chosen.
* **Keep it if** the text failures disappear and the plans are not plainer.
* **Why it matters for the project:** it removes the instructor's kind of
  failure by design. The model decides what to show and code decides every
  word that appears.

### Fix D: a stronger model

* **Effort:** none, but it costs more.
* **Removes:** a bit of everything.
* **Test:** this is the model comparison in MODEL_OPTIONS.md and item 1 of
  BEFORE_MAIN_PROJECT.md.
* **Do it after** fixes A and B, so the comparison measures the models and not
  the way we ask them.

## Order to test

1. Fix A, today, with no code change.
2. Fix B, after checking which models support a schema.
3. Fix D, the model comparison, with fixes A and B in place.
4. Fix C, decided before the main project, since it changes the plan format
   the main project will use.

Every new failure found while testing goes into FAILURE_MATRIX.md.
