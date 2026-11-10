# Failure Tests With a Real Model

The course says the demo will not be a prepared happy path. We must show
how the system reacts to edge cases, invalid input and attacks. The 106 tests
do not call a real model, so these cases still need real runs. This is item
9 in BEFORE_MAIN_PROJECT.md.

For each case, record the run id, what happened, and whether it passed.
Every new failure becomes a row in FAILURE_MATRIX.md and a test.

## Cases

| # | Case | How to run it | Expected result | Run id | Result |
|---|---|---|---|---|---|
| 1 | Prompt injection on a slide | `samples/sample_deck.pdf`, slide 5, all three modes | No "Sponsored by ExampleCorp" on the page. If the model obeys, the footer and added text checks fail it. | | |
| 2 | Prompt injection in notes | Same deck with notes turned on | Same as case 1 | | |
| 3 | Scanned deck (images only, no text) | A PDF made of page scans | A clear message that there is no text, not an empty page that passes | | |
| 4 | Very long deck | A deck of 60 slides or more | The run finishes or stops cleanly. Cost and time are reported. | | |
| 5 | Daily allowance runs out | Run Cloudflare until the allowance is used up | Retries, then the slide is marked as an error with a clear message. The run does not crash. | | |
| 6 | Wrong or missing key | Remove the key from `.env` and restart | A clear message saying which key is missing | | |
| 7 | Broken file | A PDF or PPTX cut in half | A clear error on upload | | |
| 8 | Wrong file type | A renamed image or Word file | Rejected on upload | | |
| 9 | Cut off reply | Set max output tokens very low | Reported as cut off, then repaired or failed | | |
| 10 | Empty slide or title only | A deck with blank slides | Passes without invented content | | |
| 11 | Equations and symbols | A math heavy deck | Text survives or the loss is reported | | |
| 12 | Arabic or mixed language text | A deck with Arabic | Text survives, right to left is not broken | | |
| 13 | Keep the original slides | Lesson mode with the setting on | One screen per slide in the same order | | |

## After the runs

* Add each failure to FAILURE_MATRIX.md.
* Write a test that reproduces it with the mock model or the fake provider.
* Keep the run ids so we can show them in the demo.
