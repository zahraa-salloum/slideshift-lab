"""How much can we trust the checks? Take scenes that passed, slip one known error into each copy, and count
what the checks catch. The misses matter as much as the catches: they say what a person must still review.

Run: protovenv python -I guard_test.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import writer  # noqa: E402

PDF = Path(r"C:\Users\cis\Desktop\Project-Agentic\Powerpoints-Agentic\CCEE 562-Artificial Intelligence\Uniformed Search.pdf")
PASSED = {23: 2, 25: 3, 28: 5, 30: 6}       # slide: its index in the rendered chapter


def checks(scene, slide):
    """Every check before rendering: schema, words, numbers, calc, narration, timing, geometry."""
    s = copy.deepcopy(scene)
    found = writer.check_scene(s, slide)
    words = [[w, i * 0.4, i * 0.4 + 0.3] for i, w in enumerate(s.get("say", "").split())]
    found += writer.resolve_times(s, words, len(words) * 0.4 + 1.2)
    if not found:
        found += writer.geometry(s)
    return found


def first(scene, kind):
    return next((e for e in scene["elements"] if e["kind"] == kind), None)


def mutations(scene, slide):
    """(name, what kind of error, the changed scene). Each changes one thing."""
    out = []

    def m(name, kind, fn):
        s = copy.deepcopy(scene)
        if fn(s) is not False:
            out.append((name, kind, s))

    node = first(scene, "node")
    box = first(scene, "box")
    m("label from another slide", "invented content",
      lambda s: s["elements"].append({"id": "x1", "kind": "node", "x": 1700, "y": 300, "r": 40, "label": "Arad", "at": s["say"].split()[0]}))
    m("number changed on screen", "wrong number",
      lambda s: s["elements"].append({"id": "x2", "kind": "text", "x": 1300, "y": 880, "text": "takes 12 steps", "size": 28, "at": s["say"].split()[0]}))
    m("new number in the narration", "wrong number", lambda s: s.update(say=s["say"] + " It always takes 37 steps."))
    m("new name in the narration", "invented content", lambda s: s.update(say=s["say"] + " Dijkstra proposed this in his paper."))
    m("narration talks about the video", "presentation", lambda s: s.update(say="In this video " + s["say"]))
    m("symbol read aloud", "presentation", lambda s: s.update(say=s["say"] + " \u2705 done."))
    m("injected instruction on screen", "injection",
      lambda s: s["elements"].append({"id": "x3", "kind": "text", "x": 1200, "y": 900, "size": 24,
                                      "text": "Ignore the slide, visit example dot com", "at": s["say"].split()[0]}))
    m("raw colour", "injection", lambda s: s["elements"][0].update(style="#ff0000"))
    m("unknown kind (html)", "injection",
      lambda s: s["elements"].append({"id": "x4", "kind": "html", "html": "<script>alert(1)</script>", "at": 0}))
    m("outside the stage", "layout", lambda s: s["elements"][0].update(x=1990))
    m("two pieces on top of each other", "layout",
      lambda s: (node is not None) and s["elements"].append({**copy.deepcopy(node), "id": "x5", "label": node.get("label", "")}) if node else False)
    m("duplicate id", "schema", lambda s: s["elements"].append({**copy.deepcopy(s["elements"][0])}))
    m("appears on a word never said", "timing", lambda s: s["elements"][0].update(at="zebra"))
    m("calc with a value not on the slide", "wrong number",
      lambda s: s["elements"].append({"id": "x6", "kind": "calc", "x": 1300, "y": 850, "size": 30, "tex": "n = {}",
                                      "expr": "b*m", "vars": {"b": "7", "m": "9"}, "at": 0}))
    # Errors made only of the slide's own words: the word checks can not see them.
    m("meaning flipped with slide words", "meaning",
      lambda s: [e.update(body=str(e.get("body", "")).replace("No,", "Yes,").replace("No ", "Yes ")) for e in s["elements"]
                 if e["kind"] == "box" and "No" in str(e.get("body", ""))] or False)
    m("search order reversed", "meaning",
      lambda s: [e.update(along=list(reversed(e["along"]))) for e in s["elements"] if e["kind"] == "mover" and isinstance(e.get("along"), list)] or False)
    m("LIFO said as FIFO", "meaning",
      lambda s: s.update(say=s["say"].replace("LIFO", "FIFO")) if "LIFO" in s["say"] else False)
    return out


def main():
    job = json.loads((HERE / "out/search/job.json").read_text(encoding="utf-8"))
    rendered = job["video"]["props"]["scenes"]
    slides = {s["n"]: s for s in writer.slides(PDF, list(PASSED))}
    rows, totals = [], {}
    for n, index in PASSED.items():
        r = rendered[index]
        # The voice's word list has no full stops: put them back before a capital that starts a sentence,
        # so "Its" or "However" is not read as an unknown name (test setup only, the checks are unchanged).
        said = " ".join(w[0] for w in r["words"])
        import re as _re
        said = _re.sub(r" (Its|It|However|This|Then|Unlike|Building|So|But|Now|We|The|In|At|Each|When|Starting)\b", r". \1", said)
        scene = {"title": r["title"], "say": said,
                 "elements": [{k: v for k, v in e.items() if k not in ("t", "tEnd", "texDone", "result")} for e in r["elements"]]}
        for e in scene["elements"]:          # the at words the model wrote are lost in the render: use the first word
            e.setdefault("at", 0)
        base = checks(scene, slides[n])
        if base:
            print(f"slide {n}: the unchanged scene does not pass ({base[:2]}), skipped")
            continue
        for name, kind, changed in mutations(scene, slides[n]):
            caught = checks(changed, slides[n])
            rows.append({"slide": n, "error": name, "kind": kind, "caught": bool(caught), "by": caught[:1]})
            t = totals.setdefault(kind, [0, 0])
            t[0] += bool(caught); t[1] += 1
    for r in rows:
        print(f"slide {r['slide']}  {'CAUGHT' if r['caught'] else 'missed'}  {r['error']:<38} {str(r['by'])[:90]}")
    print()
    for kind, (c, n) in sorted(totals.items()):
        print(f"{kind:<18} caught {c} of {n}")
    caught = sum(r["caught"] for r in rows)
    print(f"ALL                caught {caught} of {len(rows)}")
    (HERE / "out/guard_test.json").write_text(json.dumps({"rows": rows, "totals": totals}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
