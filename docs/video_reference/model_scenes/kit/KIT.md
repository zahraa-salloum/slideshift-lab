# Scene kit

You write ONE animated scene that explains one lecture slide, as JSON. The scene is drawn on a stage of
1920 x 1080 pixels. Code draws the title at the top and the subtitles at the bottom: use only the area
x 60..1860, y 190..950. Colours are named, never written: "primary", "accent", "ink", "soft".

Every element: {"id": "short_id", "kind": "...", "at": "<a word of your narration>" or a number of seconds,
"until": optional word or seconds when it disappears, ...its properties}. An element appears when the voice
says its `at` word, so build the scene in the order you explain it.

## Generic pieces
- node: {"x","y","r" (20..90), "label" (max 20 chars), "style", "filled": true|false} a circle with a label
  inside. Use for states, tree nodes, items.
- box: {"x","y","w","h","title","body" (optional, max 80 chars), "style"} a rounded box. (x,y) is its top left.
- text: {"x","y","text" (max 60 chars), "size" (20..60), "align": "left"|"center", "style"}
- tex: {"x","y","tex" (LaTeX maths), "size" (24..64), "style"}
- arrow: {"from": an element id or [x,y], "to": an element id or [x,y], "label" (optional, max 20 chars),
  "style", "dashed": true|false}
- line: {"points": [[x,y], ...], "style", "width" (2..10)}
- highlight: {"target": an element id, "style"} a ring that pulses around an element (to point at it).
- mover: {"along": [element ids in order] or "path": [[x,y],...], "style"} a dot that travels along them,
  for example the order a search visits nodes.
- bars: {"x","y","w","h","items": [{"label","value"}], "style"} a bar chart. Values must be on the slide.
- calc: {"x","y","size","tex": "LaTeX with {} where the result goes", "expr": "an expression with + - * / ( )
  and variable names", "vars": {"name": "a value written on the slide, like 10k or 0.25"}} code computes the
  result and puts it in place of {}. Never write a computed number yourself.

## Circuits
- resistor / capacitor: {"from": [x,y], "to": [x,y] (horizontal or vertical), "label" (LaTeX, like
  "R_1 = 10\\,k\\Omega")}
- opamp: {"x","y"} its centre. Its pins: minus input at (x-115, y-55), plus input at (x-115, y+55),
  output at (x+115, y).
- ground: {"x","y"}  source: {"x","y","label" (LaTeX)}  wire: {"points": [[x,y], ...]}
- scope: {"x","y","w","h","traces": [{"label" (LaTeX), "wave": "sine"|"square"|"triangle"|"step"|"ramp",
  "gain": a number written on the slide or the id of a calc, "invert": true|false}]} waveforms that draw
  themselves over time.

## Rules
- Words, labels and numbers come from the slide. No new facts.
- Nothing may overlap: leave at least 20 px between pieces, and put labels where no line passes.
- Prefer motion that shows the idea working (a dot visiting nodes in order, a value being computed, a wave
  being shaped) over boxes of text. At most 40 elements.
- say: 35 to 70 words of spoken narration. Begin with one short link to the previous scene, then explain in
  the order the scene builds. Never mention slides, scenes or the video. No symbols the voice would read out.

Return JSON: {"title": "...", "say": "...", "elements": [ ... ]}
