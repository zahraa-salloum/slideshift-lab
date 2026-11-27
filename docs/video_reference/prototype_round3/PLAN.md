# Round 3: find, judge, sharpen, point and animate (27 November 2026)

Tested on a second subject: C3 "Introduction to Agents" (run `3bb09a4002a6`), next to atoms.
Script: `fpa3.py` here (same as the scratchpad copy). One Flash Lite call per chapter, everything
else local and free.

## What was wrong in round 2, and the change

| Problem (round 2, atoms) | Cause | Change in round 3 |
|---|---|---|
| Blurry pictures | Small crops (500 to 700 px) blown up 2x, JPEG specks | Clean the paper to pure white, upscale x2 with a local super resolution model (FSRCNN, 0.5 s a figure; EDSR looked the same and took 3 min), sharpen, and record the sharpness. Commons: vector drawings first, bitmaps under 900 px refused. Video now 1920x1080 |
| Book figure under the wrong section | The lesson plan's figure ids | OCR the figure, score every section by shared words (rare words count more, heading words double), move it only on clear evidence; a crop holding two figures is split at the empty band |
| A figure is only shown, nothing moves | No idea of its parts | Code finds the parts (columns, text blocks, rows), shows the figure faintly, reveals each part when the voice says its words, and the camera moves to it (at most 1.6x), then back to the whole |
| 9 of 17 scenes were bullets | Few Commons hits, no fallback | Several short searches; with no picture: a table drawn by code (rows build, ticks and crosses as shapes), a flow of numbered steps, cards, or a kit drawing in the theme colours (book, terminal, robot, person, gear, chat, target, atom, flask, globe) beside the points |
| One chart only | The model proposed none | Charts by code from book tables and from items that each hold one number; a model chart kept only when every number is in the book |
| Icon like figure filled the stage | Treated as a diagram | A figure with no parts and few words sits beside the points |
| Emoji in subtitles showed as boxes | Font | Dropped from subtitles |

## New problem found on C3: the script reads only the title on picture slides

In every C3 run, 8 of 20 beats are under 12 words ("From Static Code to Intelligent Agents.",
2 seconds). They are exactly the slides that are mostly a picture: the script model never sees what
the figure says, so it has nothing to narrate. Fix in this round: the figure's OCR words go with
the slide text into one more Flash Lite call that rewrites only those beats (30 to 55 words, in
the figure's reading order). Each new line is checked before use: every number is on the slide,
at least half of the content words are on the slide, and it never talks about the video itself
("beat six" was caught). A refused line keeps the old one. It is then voiced with the free Edge
voice, and its word timings drive the figure animation. Backend fix: give the script prompt the
figure words (`pipeline/video.py`, script step) and refuse a beat under 12 words.

## Still to check after this round

* Parts detection on cycles and staircases (fallback is the whole figure, never a wrong cut).
* Zoom on figures with very small text: maybe 2x when the text height is under 14 px.
* Rerun atoms with round 3 and compare the two sheets.
* Then, if it holds: move the steps into the backend (`pipeline/video_visuals.py` for find and
  judge, a parts module for the figure animation, the kit into `pipeline/kit.py` as in plan 2),
  and the silent "animate this slide" action in the lesson editor.
