# Before moving the feature to the main project

A checklist of what to resolve in the lab first, written on 2026-10-11 from
the work done so far. Tick items off as they are finished.

## Resolve before moving

- [ ] **1. Choose the model with evidence.** Only Llama 4 Scout has run for
  real, and it planned plainly. Run the same decks on two or three models,
  then pick a default and a fallback. This decides whether the feature is
  good enough, so it comes first.

- [ ] **2. Improve the planning quality.** The lesson is only as good as the
  model's component choices. Try a firmer prompt with hints based on the
  shape of the content (terms with definitions suit flip cards, a sequence
  suits steps, two things contrasted suit compare). Compare the old and new
  prompt on the same decks and keep the version that wins.

- [ ] **3. Stop losing pictures, diagrams and charts.** Today that content
  disappears from the output. Keeping each one as a cropped picture is the
  smallest fix. Without it many real decks will look broken.

- [ ] **4. Build the test deck set.** Until several real decks have gone
  through the lab, we only know it works on two slides. Keep a third of the
  decks held out for the final numbers.

- [ ] **5. Run the two new settings with a real model.** Page style and slide
  structure are only tested with hand written plans. Check that a real model
  respects "Keep the original slides" and produces screens that fit.

- [ ] **6. Fix the final settings.** Decide the temperature, text strictness,
  repair loops and components from our runs, using repeats to check
  stability. The main project ships with these values built in.

- [ ] **10. Plan long decks in groups.** Today lesson mode sends every
  selected slide in one call, with no deck outline. Template mode already
  sends one slide per call by default (up to 10) and can add the titles of
  all slides as context.
  * **The problem:** Llama 4 Scout wrote about 115 output tokens per slide,
    and Max output tokens is 4,096 by default. A lesson of about 35 slides
    or more is cut off and the whole plan fails. Many models stop at 4,000
    to 8,000 tokens whatever the setting, so raising it is not a real fix.
  * **One slide per call:** reliable, cheap repairs, but no context (slides
    20 and 21 of ch01 share a title) and the system prompt is paid for on
    every call.
  * **The whole deck in one call:** the model sees the whole flow, but long
    replies get cut off, one mistake fails everything and a repair sends the
    whole deck again.
  * **The plan:** groups of 5 to 10 slides, split at section title slides or
    every 8 to 10 slides, each planned in one call with the outline of all
    slide titles, then joined by code into one lesson page.
  * **Until then:** in lesson mode, tick 5 to 10 related slides per run.
  * **Evidence:** run 20 to 30 slides as one call and as groups of 8, then
    compare pass rate, cut off replies (`errors_truncated`), cost per passed
    slide and time.

## Worth doing if time allows

- [ ] **7. Equations from PowerPoint files**, if our decks have them. Check
  the decks first.
- [ ] **8. Decide on PowerPoint output.** Either build it or state clearly
  that it is out of scope. Do not leave it open.
- [ ] **9. Test the failure cases with a real model**: the prompt injection
  slide in the sample deck, a scanned deck, a very long deck, and what
  happens when the Cloudflare daily allowance runs out.

## Can wait for the main project

- Login, roles, the database and the job queue
- The review screen with approve and reject
- The admin page and model switch
- Saved preferences per lecturer and course
- Export to a tracing tool
- Extras such as the petal diagram

## What we should be able to explain ourselves

The course says the demo will not be a prepared happy path, and that we
remain responsible for understanding the code. Before moving on, both of us
should be able to answer these without help.

- [ ] **The flow.** What happens from upload to result, and which steps use
  the model.
- [ ] **Each check.** What it catches, how it decides, and one example where
  it would be wrong.
- [ ] **The design rule.** Why the model returns a plan and not HTML, and
  what breaks in raw HTML mode.
- [ ] **The numbers.** How cost, time and consistency are calculated, and
  where they are stored.
- [ ] **The limits.** What the lab can not do, and why each limit exists.
- [ ] **One real failure.** The Cloudflare streaming bug is a good story:
  what went wrong, how it was found, and how a test now prevents it.

## Housekeeping

- [ ] **Commit the current changes.** Page style, slide structure, the docs
  and `CLAUDE.md`.
- [ ] **Start a Failure Matrix.** The course requires it. We already have
  real entries:
  - the brand red was not the right red
  - text added in the footer
  - overlapping content
  - a streamed number crashed a run
  - a streamed empty list broke the JSON
  - the lost text check failed on a replaced title and on list wording
  - a small model chose only plain components

## Where to start

Item 1. The answer to "is the model good enough?" shapes everything after it.
