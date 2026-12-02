# Video quality plan: nine phases

Started 30 November 2026. Owner: Claude, working for Razan on branch `razan`. Source: the "Video generation:
academic intelligence and scientific animation quality overhaul" brief (19 sections), split into nine phases.
Decisions by Razan: external verification is allowed (short claim queries only); a cost limit is set after
measuring what each video costs today; Claude carries out all phases.

Each phase ends with a measurable gate. The failures found on 30 November become the first regression tests:

| Run | Deck | Failure |
|---|---|---|
| `bd5ee8e169af` | Backpropagation exercise | detected source errors deleted instead of corrected; sigmoid steps dropped (no e^x in the checker); question 2 never answered; 4 of 6 pictures show the wrong network (critic 1/5, kept) |
| `3f48dd662063` | CNN Architectures | chapters 1 and 2 (30 slides) made no video: one repeated objective fails the chapter; chapter 3 is one beat reading a copyright notice |
| `d1cb809b6390` | Probability | "0.535 plus 0.214 equals 0.773" spoken |
| `8f51efa8650d` | Atoms | the gold foil beat shows an N–Z stability chart |

## Phase 1: baseline, audit and scene lifecycle (brief 1, 10)
Rollback tags; cost per video by stage; a lifecycle record for every scene (model, prompt version, request,
parse, schema, verification, render, fallback reason, retries, final status); inventory of where claims,
equations and pictures are lost.
Gate: every beat of the four runs above has a lifecycle record and every lost claim has a named cause.

## Phase 2: canonical scene model and revision store (brief 4, 14 storage)
One authoritative model per scene (claims, equations, assumptions, references, narration segments, visual
entities, events, timing, statuses), merging `beat.scene` and the `edu_intel` VisualComposition. Narration,
animation, subtitles and export derive from it. Every component versioned.
Gate: an old chapter converts and renders identically; edit then restore returns the same bytes.

## Phase 3: shared academic intelligence (brief 2)
One package shared with the slides app: understanding, claims with provenance, maths parsing (SymPy), notation.
Detected source errors become correction claims, never deletions.
Gate: the backprop sheet keeps all its claims and both sheet errors appear as corrections.

## Phase 4: real scientific verification (brief 3, 16)
SymPy, Pint, Gemini Search grounding, PubMed, Europe PMC, Crossref, OpenAlex. Separate statuses: source
fidelity, external evidence, mathematical check, user approval. Minimal claim queries, cached evidence with
dates, job budgets, verification before animation.
Gate: planted wrong claims and equations caught; every citation resolves; cost per stage reported.

## Phase 5: scientific animation engine (brief 5, 6)
Port the registry primitives and model-driven runtime to Papermorph; a visual and temporal specification before
rendering; the five validators; schematic or quantitative labels; no generic pictures.
Gate: the backprop video shows its 2-2-1 network; planted wrong directions and orders are rejected.

## Phase 6: narration and synchronization (brief 7, 8)
Narration from the verified model; level, pace, pronunciation; speech to text check; one timeline from real
audio durations; subtitles from spoken audio.
Gate: no event spoken before it appears on the regression set; subtitles within tolerance of the audio.

## Phase 7: verification layers and repair (brief 9, 10, 11)
Layers A academic, B structural, C sampled rendered frames, D exported MP4, audio and subtitles. Repair of the
defective component only, bounded retries, locks respected, no success reported with an essential scene missing.
Gate: planted blank, frozen, clipped and desynchronized defects caught; no silent skips.

## Phase 8: frontend review, history and export (brief 12, 13, 14, 15)
Three verification levels wired through API, job and worker; review page with original and current, corrections
with references, accept, reject, edit, regenerate, restore, undo, redo; export variants and reports.
Gate: each setting changes worker behaviour; edits survive a refresh.

## Phase 9: generalization, mutation testing and the full workflow (brief 17, 18, 19)
Unfamiliar documents across all listed subjects; every planted defect type with detection rate and false
positives; the 15 step workflow in the real app ending with the exported file played and inspected.
Gate: the completion criteria of brief section 19, limitations reported honestly.

## Progress
* Phase 1 (30 November 2026): rollback tag `video-baseline-2026-11-30` on all three repos. Every model call now
  records model, prompt version and request id. `python -m pipeline.video_cost` gives the cost of each video by
  stage; `python -m pipeline.video_lifecycle` gives every chapter's lifecycle and the loss inventory.
  Findings over 86 saved chapters: 31 made no video (never finished 9, lesson gate 7, script gate 6, provider
  unreachable 5, voice 2, plan unreadable 1, review 1); of 84 recorded claims only 22 were taught (36 approved but
  never spoken, 26 withheld: symbolic form mismatch 13, no reproducible calculation 5, operand not in source 2,
  not evaluable 2, source error detected 2); 64 beats kept a picture the critic scored 1 or 2 of 5. Typical cost
  $0.05 to $0.44 per video with Gemini 3.5 Flash Lite; AI images are up to 87% of it. Matrix rows R95 to R100.
  Gate met for the four regression runs (the probability run predates claim records, so its beats are traced
  but it has no claims to classify).
* Contained generation fixes (30 November to 1 December 2026), rows R95 to R106: detected worksheet errors become
  corrections; exp, ln and sigmoid are checked; indexed formulas, printed chains and printed results are kept;
  input-changing corrections wait for the lecturer; generated pictures below 3 of 5 are replaced; credit lines are
  never narrated; AI images are off by default; repeated objectives merge; failing scenes are left out and listed;
  an unreachable voice gives a silent chapter for review. Backpropagation: 32 of 39 claims taught (7 of 13 before),
  both sheet errors corrected, $0.066 (was $0.237). CNN: 3 of 3 chapters, 29 claims taught (1 before), 4.6 minutes.
* Phase 2 (1 December 2026): `pipeline/scene_model.py` builds one model per scene (claims with separate statuses for
  source fidelity, external evidence, maths and user approval; equations; narration segments with marks and cues;
  visual record; events; duration; audio; verification) from a chapter's files, derives the script and the
  subtitles from it, and keeps versions in `<chapter>/scenes/` (save, restore, restore one component of one scene).
  Chapters now save `timing.json` with exact scene timing, and the pipeline stores the model after every chapter.
  Gate met for new chapters: script and subtitles round trip exactly, restore returns the same bytes (tests in
  `tests/pipeline/test_scene_model.py`). Models built for all 60 saved chapters; 29 round trip exactly, the 31
  older ones differ by milliseconds because their exact timing was never saved. Not yet done: the renderer and the
  studio do not read the model; editing through it comes with phases 7 and 8.
- 1 December 2026, phase 3 (in progress). Reordered formulas are compared with SymPy through the shared
  `math_semantics` module, once their left sides match (`video_plan.equivalent_relationship`). The video and the
  slides now share one verification vocabulary: `pipeline/verification_contract.py` maps each video claim to the
  Academic Review Center item format (verification_status, approval_status, severity, proposed correction) with
  provenance (run, chapter, scene, source entries, the four separate checks, model lifecycle), and reuses
  `academic_verify.compute_summary`. Every stored chapter writes `scenes/verification.json` with a label: verified
  only when claims were checked and no critical issue or withheld claim waits for a decision. A stated sheet
  correction is a critical item pending the lecturer. Over the 60 saved chapters: 8 review, 52 unverified (no
  claims recorded), none falsely verified. Gate status: the backprop rerun already keeps both sheet errors as
  corrections (phase 1 fixes). Not yet done: the studio does not show these records (phase 8).
- 1 December 2026, phase 4 (first part). `pipeline/claim_evidence.py`: each approved fact or relationship that is
  about the subject (not a formula, not about the course, its people, a figure or the exercise) is searched with a
  short query made from the claim alone. Course codes and titled names are stripped. Indexes: OpenAlex, Semantic
  Scholar, arXiv, Crossref, Europe PMC; candidates without an abstract or covering under 40% of the claim are
  dropped. One model call per chapter judges each abstract and must quote it; code keeps a verdict only when the
  quote is in the abstract and shares the claim's words. A contradiction makes the claim a critical item for the
  lecturer, it is not deleted. Knob `video_evidence` (default on), wizard toggle "Check facts in published papers".
  Results (`data/evidence_before_after_2026-12-01.json`, `data/evidence_mutations_2026-12-01.json`):
  CNN, 36 claims searched: 2 now externally supported with a real quote (Ioffe and Szegedy 2015; Ulyanov et al.
  2016), none contradicted, about 19k tokens for 3 chapters. Backprop: no claim searched (formulas and exercise set
  up are checked by code). Mutations, 4 wrong statements a book could print with their correct versions: before,
  all 8 were "source supported"; after, 1 wrong one is a critical item, 2 correct ones are externally supported, no
  wrong one is supported. Limits: OpenAlex and Semantic Scholar answered 429 without a key (free keys can be put in
  `.env` as OPENALEX_API_KEY and S2_API_KEY); most claims stay "related only". Not yet done: Gemini Search
  grounding, Pint unit checks, showing the papers in the studio (phase 8).
- 1 December 2026, phase 4 cache. One server cache for every user (`data/evidence_cache.sqlite`, SQLite): papers
  per query (30 days, 1 day when an index failed, never when all failed) and the judge's verdict per claim wording,
  papers and prompt version. Only public material is kept, never a document or a user. Real check on CNN chapter
  1: first run 118 s and one judging call (6,510 tokens); the same chapter again 3 s, no search, no model call.
- 1 December 2026, phase 5 (first mechanism). `pipeline/network_scene.py`: a feed-forward network rebuilt from the
  approved claims, never drawn by a model. Layer sizes come from the forward formulas, or from the worked
  calculations when a plan states only those (products matched to nodes by position, accepted only when every
  factor is the value of its node). Weights, node values, sigmoid units, the error, gradients and weight updates
  come from the claims; a corrected value replaces a printed one and the printed one is shown as a note. Five
  validators run on the whole chapter before anything is drawn: structure, direction, order, labels, values; a
  scene that fails keeps the beat's other visual. The fixed renderer (`papermorph/semantic.js`) draws it in the
  theme colours and marks highlights by width too. Gate met: on the backpropagation sheet every beat shows its
  2-2-1 network (8 of 8 beats in run 38859faa027d's plan, 15 of 15 in run ccfa49633080's), both sheet errors are
  shown recomputed, the index typos Θ21(2) and Θ13(2) are reported, and planted wrong directions, orders, nodes,
  numbers and sums are rejected (`tests/pipeline/test_network_scene.py`). Screenshots of the real player:
  `data/phase5_network/`. Not yet done: other mechanisms (only the network, the RC circuit and the FIFO queue are
  drawn from their claims), a run where the voice is real so events follow word timings (mock voice uses
  estimated staging), and 3 of 4 reruns today stopped before the animation for model reasons (row R116).
- 1 December 2026, phase 6 (first part). Bare equations: in teacher style a beat that only read an equation
  failed the math narration check, and the backprop rerun 437e104c7602 lost its chapter that way (16 of 26 beats,
  row R116). The rule now judges the beat as a whole (its explanation counts), and when a calculation beat has no
  explanation code adds one fixed sentence naming the operation (weighted sum, sigmoid, sigmoid slope, error,
  partial derivative, chain rule, gradient step), with no numbers, shown as added (`pipeline/operation_words.py`).
  Replayed on that script: 16 failing beats, 0 after. Timing: `pipeline/sync_check.py` checks every chapter
  (new check "Narration and screen in step"): no drawn value after it is spoken (0.3 s tolerance), subtitles
  ordered, not overlapping and inside their beat's voice. All 61 saved chapters' subtitles pass. Network events
  with an estimated voice now follow the subtitle that says the value: before, values appeared 0.9 to 7.9 s
  before they were spoken (mean 2.9 and 4.4 s on two backprop runs); after, 0.2 s before every time. Not yet
  done: subtitles still show the spoken form, formulas are still read symbol by symbol by the mock and
  code voices, and a real voice run (Edge was unreachable).
- 1 December 2026, phase 6 (second part). Captions keep the book's symbols, as the setting promised: they were
  cut from the voice's words ("Z 1 superscript 2 equals 0.48"); each book word now goes to the caption where the
  voice says it, with the voice's timing unchanged (`video.book_words`), and an explanation's captions keep its own
  words. The voice reads a layer index as an index ("Z_1^(2)" was "Z 1 to the power (2)") and says "times" for
  "*". Greek letters written by the model as escape codes are decoded (row R118), and a network whose output
  formula was not approved is still drawn, sized by the nodes the claims name (row R119). Three backprop reruns
  worded the sheet three ways; all give the same 2-2-1 network, the same two corrected updates and the same two
  flagged sheet errors. Still open: a run with the real voice, and the plan schema retry (phase 7).
- 1 December 2026, voiced samples. Six real voiced reruns of the backprop sheet (Edge voice Ava) found why the
  network gave way to plain book text, rows R121 to R124. After the fixes, run 175d193dc6b9: 5 minutes, 23 of 24
  approved steps narrated, the network on 13 of 14 beats, critic 3.9 of 5 (1.7 in the first voiced sample), stage
  check passing except one beat with a generic icon, one drawn value 0.57 s after it is spoken (reported by the
  new sync check). Still open: the generic icon beat, values cued from subtitles when word timings miss, and text
  screens that show printed values uncorrected when no drawing exists (other decks).
- 2 December 2026, benchmark decks (BMEN 610 Origin of Biopotential, C2 Large Language Models), run in the app.
  What held the drawings back, found by reading every frame and the critic's reasons, and what changed:
  * One bad part threw away a whole drawing (15 of 26 beats in run 713e4ced5ee2). Now the part is dropped, and a
    drawing that still fails is planned again once, told why its parts were dropped and which numbers it may write
    (R128, R132). A broken batch reply is asked again one beat at a time; off grid numbers are pulled onto the grid.
  * Weak drawings got no second try. The critic's words now go back to the planner and the redraw is kept only when
    it scores higher (R132).
  * Overlaps sent whole drawings to pages of text, one of them blank. The renderer now measures each text where it
    really is (a transform bug had put every text at the corner, R135), moves loose parts apart, keeps labels off
    drawn parts, crowds and pictures, wraps text in boxes and cards, and a drawing whose only problem is overlap is
    kept with a warning (R133, R134). Maths table labels fit their cells.
  * Concentrations: a crowd part draws more or fewer particles with no number written, marked "Not to scale" (R136).
  * Equations are typeset as MathML, checked against the source; "(RT/zF)" is no longer read as R (T/z) F (R137).
  * Real pictures (deck figures or free Commons images) are explained with labels a vision call places; pixel
    coordinates are converted (R129). The cover is opaque, has a short opening animation, and chapters are named by
    their slides' titles instead of "Pages 1 to 15".
  * The video page shows one notice ("This video is made by AI"), its remarks, an Approve all button, and the
    quality checks folded underneath.
  Critic scores (of 5) move between runs of the same deck by about half a point, so single runs are not compared
  as wins; the trend: BMEN 610 went from 1.9 and 1.8 (run 713e4ced5ee2, 9 and 4 beats drawn) to 2.2 to 3.0 with
  every beat drawn, and text screens went from 8 per run to 0 to 2 (the last ones from a maths table, now fixed).
  Still open: drawings are schematic and the critic still finds some generic (a box called "pump"); the scene critic
  itself is noisy; facts are checked per label and number, not per arrow direction.
