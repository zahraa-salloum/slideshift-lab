"""Kit v2 scene writer: the model gives structure (KIT2.md), code checks it, lays it out, runs algorithms and
computes values (compile.py), then the same voice, timing, render checks and report as v1.

Run: protovenv python -I writer2.py <pdf> <slides like 21,22> <name> [--video]
"""
from __future__ import annotations

import base64
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import fpa4  # noqa: E402
import writer  # noqa: E402
import compile as kit  # noqa: E402

KIT2 = (HERE / "KIT2.md").read_text(encoding="utf-8")
PRIVATE = re.compile(r"[-•▪●‣⁃]")


def clean(text: str) -> str:
    return PRIVATE.sub(" ", text)


def write(slide, previous, findings=None, last=None):
    content = [{"type": "text", "text": (f"Previous scene: {previous}\n" if previous else "This is the first scene.\n")
                + f"Slide {slide['n']} text:\n{slide['text'][:2500]}"},
               {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(slide["png"]).decode()}}]
    if findings:
        content.append({"type": "text", "text": "Your scene was refused by these checks. Fix every one and return the whole "
                        "scene again:\n- " + "\n- ".join(findings[:25]) + "\nYour scene was:\n" + json.dumps(last, ensure_ascii=False)[:12000]})
    for attempt in range(3):
        try:
            return fpa4.call_gemini(KIT2, content)
        except Exception as error:   # noqa: BLE001
            print("  call failed, again:", type(error).__name__, flush=True); time.sleep(3)
    raise RuntimeError("the model call failed three times")


# ---------------------------------------------------------------- structure checks
def check_structure(spec, slide):
    material = slide["text"]
    numbers = set(re.findall(r"\d+(?:\.\d+)?", material))
    f = []
    if not isinstance(spec, dict) or not isinstance(spec.get("visual"), dict):
        return ["The reply must be {\"title\", \"say\", \"visual\": {...}, \"notes\", \"formulas\"}."], {}
    ok, why, explained = writer.narration_check(str(spec.get("say") or ""), material + " " + str(spec.get("title") or ""))
    if not ok:
        f.append(f"Narration refused: {why}.")
    if not fpa4.on_slide(str(spec.get("title") or ""), material, 0.6):
        f.append(f"Title {spec.get('title')!r} is not the slide's words.")
    v = spec["visual"]
    kind = v.get("kind")
    marks = {"explained": explained}

    def words(s, where, limit=None, is_tex=False):
        s = str(s or "")
        if limit and len(s.split()) > limit:
            f.append(f"{where}: {len(s.split())} words, at most {limit}.")
        plain = writer.tex_words(s) if is_tex else s
        if plain.strip() and not fpa4.on_slide(plain, material, 0.6):
            f.append(f"{where}: {s[:40]!r} is not on the slide.")
        for n in re.findall(r"\d+(?:\.\d+)?", plain):
            if n not in numbers and not (is_tex and len(n) == 1):
                f.append(f"{where}: the number {n} is not on the slide.")

    if kind == "list":
        items = v.get("items") or []
        lim = {"cards": (2, 4), "steps": (2, 5), "bullets": (2, 6)}.get(v.get("style"), (2, 4))
        if not lim[0] <= len(items) <= lim[1]:
            f.append(f"list {v.get('style')}: {len(items)} items, use {lim[0]} to {lim[1]}.")
        for k, i in enumerate(items):
            words(i.get("title"), f"item {k + 1} title", 6); words(i.get("body"), f"item {k + 1} body", 16)
    elif kind == "compare":
        words(v.get("left"), "left"); words(v.get("right"), "right")
        rows = v.get("rows") or []
        if not 2 <= len(rows) <= 5:
            f.append(f"compare: {len(rows)} rows, use 2 to 5.")
        for k, r in enumerate(rows):
            words(r.get("left"), f"row {k + 1} left", 10); words(r.get("right"), f"row {k + 1} right", 10)
    elif kind in ("cycle", "stack"):
        items = v.get("items") or []
        if not 3 <= len(items) <= 6:
            f.append(f"{kind}: {len(items)} items, use 3 to 6.")
        for k, i in enumerate(items):
            words(i.get("label") or i.get("title"), f"item {k + 1}", 5); words(i.get("body"), f"item {k + 1} body", 14)
        if v.get("center"):
            words(v["center"], "center", 4)
    elif kind == "chart":
        bars = v.get("bars") or []
        if not 2 <= len(bars) <= 6:
            f.append(f"chart: {len(bars)} bars, use 2 to 6.")
        for k, b in enumerate(bars):
            words(b.get("label"), f"bar {k + 1} label", 4)
            raw = str(b.get("value", "")).strip()
            num = fpa4.number(raw)
            if raw.lstrip("-") not in numbers or num is None:
                f.append(f"bar {k + 1}: the value {raw!r} is not on the slide.")
            else:
                b["valueNumber"] = num
    elif kind in ("tree", "graph"):
        ids = [str(n.get("id")) for n in v.get("nodes") or []]
        if not 2 <= len(ids) <= 30 or len(ids) != len(set(ids)):
            f.append(f"{kind}: 2 to 30 nodes with different ids.")
        for n in v.get("nodes") or []:
            words(n.get("label"), f"node {n.get('id')}", 3)
        parents = {}
        for e in v.get("edges") or []:
            if not isinstance(e, list) or len(e) < 2 or e[0] not in ids or e[1] not in ids:
                f.append(f"edge {e}: both ends must be node ids."); continue
            if len(e) > 2 and e[2] not in (None, ""):
                if str(e[2]) not in numbers:
                    f.append(f"edge {e[0]}-{e[1]}: the cost {e[2]} is not on the slide.")
            if kind == "tree":
                if e[1] in parents:
                    f.append(f"tree: {e[1]} has two parents; a tree node has one (use a graph).")
                parents[e[1]] = e[0]
        start = v.get("root") if kind == "tree" else v.get("start")
        if start not in ids:
            f.append(f"{kind}: its {'root' if kind == 'tree' else 'start'} must be a node id.")
        if v.get("goal") not in (None, "", "null") and v.get("goal") not in ids:
            f.append(f"{kind}: the goal must be a node id or null.")
        if v.get("goal") in ("", "null"):
            v["goal"] = None
        if (v.get("run") or "none") not in ("dfs", "bfs", "ucs", "none"):
            f.append("run must be dfs, bfs, ucs or none.")
        if v.get("run") == "ucs" and any(len(e) < 3 or e[2] in (None, "") for e in v.get("edges") or [] if isinstance(e, list)):
            f.append("ucs needs a cost on every edge, written on the slide.")
        if kind == "tree" and start in ids:
            reach, todo = {start}, [start]
            kids = {}
            for e in v.get("edges") or []:
                if isinstance(e, list) and len(e) >= 2:
                    kids.setdefault(e[0], []).append(e[1])
            while todo:
                for c in kids.get(todo.pop(), []):
                    if c in reach:
                        f.append("tree: it has a cycle."); todo = []; break
                    reach.add(c); todo.append(c)
            if len(reach) < len(ids):
                f.append(f"tree: {len(ids) - len(reach)} node(s) not reachable from the root.")
        marks["copied_structure"] = True       # edges copied from a drawing can not be checked: review
    elif kind == "circuit":
        if v.get("circuit") not in ("inverting", "noninverting", "follower", "integrator", "differentiator"):
            f.append(f"circuit {v.get('circuit')!r} can not be drawn.")
        for key in ("r1", "r2", "c", "vin"):
            raw = str(v.get(key) or "").strip()
            if raw:
                d = re.match(r"-?\d+(?:\.\d+)?", raw)
                if not d or d.group(0).lstrip("-") not in numbers or kit.value(raw) is None:
                    f.append(f"circuit {key}: {raw!r} is not a value written on the slide.")
    elif kind == "formulas":
        lines = v.get("lines") or []
        if not 1 <= len(lines) <= 4:
            f.append("formulas: 1 to 4 lines.")
        for k, line in enumerate(lines):
            words(line.get("tex"), f"formula {k + 1}", is_tex=True)
    else:
        f.append(f"unknown visual {kind!r}.")
    for k, n in enumerate(spec.get("notes") or []):
        words(n.get("text"), f"note {k + 1}", 8)
    for k, fm in enumerate(spec.get("formulas") or []):
        if "calc" in fm:
            words(str(fm["calc"]).replace("{}", ""), f"formula {k + 1}", is_tex=True)
        else:
            words(fm.get("tex"), f"formula {k + 1}", is_tex=True)
    return f, marks


def check_calcs(elements, material):
    f = []
    numbers = set(re.findall(r"\d+(?:\.\d+)?", material))
    for el in elements:
        if el["kind"] != "calc":
            continue
        try:
            values = {}
            for name, raw in (el.get("vars") or {}).items():
                v = writer.slide_value(raw)
                d = re.match(r"-?\d+(?:\.\d+)?", str(raw).strip())
                if v is None or not d or d.group(0).lstrip("-") not in numbers:
                    raise ValueError(f"the value {raw!r} of {name} is not on the slide")
                values[name] = v
            if "{}" not in str(el.get("tex")):
                raise ValueError("its tex needs {} for the result")
            el["texDone"] = str(el["tex"]).replace("{}", writer.fmt(writer.evaluate(str(el.get("expr")), values)))
        except Exception as error:   # noqa: BLE001
            f.append(f"{el['id']}: calc refused: {error}.")
    return f


def times(elements, steps, words, seconds, run_at):
    """at words to seconds; algorithm steps spread from the run word to the end."""
    word_elements = [e for e in elements if not isinstance(e.get("at"), (list, tuple))]
    found = writer.resolve_times({"elements": word_elements}, words, seconds)
    start = 0.4 * seconds
    if run_at:
        norm = [re.sub(r"[^a-z0-9]", "", w[0].lower()) for w in words]
        key = re.sub(r"[^a-z0-9]", "", str(run_at).lower())
        hit = next((words[i][1] for i, w in enumerate(norm) if key and (w == key or w.startswith(key[:5]))), None)
        if hit is None:
            found.append(f"run_at word {run_at!r} is not in the narration.")
        else:
            start = hit
    end = max(start + 1.0, seconds - 1.5)
    gap = (end - start) / max(1, len(steps) - 1) if steps else 1.0
    for e in elements:
        for key in ("at", "until"):
            val = e.get(key)
            if isinstance(val, (list, tuple)) and val and val[0] == "step":
                t = start + val[1] * gap
                e["t" if key == "at" else "tEnd"] = round(t, 2)
        if e.get("until") is None:
            e.setdefault("tEnd", None)
        if e["kind"] == "mover" and isinstance(e.get("at"), (list, tuple)):
            e["per"] = round(gap, 2)
    return found


def fallback(slide):
    lines = [re.sub(r"\s+", " ", clean(line)).strip(" -") for line in slide["text"].splitlines()]
    lines = [line for line in lines if len(line.split()) >= 2][1:7] or [slide["title"]]
    items = [{"title": line, "body": "", "at": line.split()[0]} for line in lines]
    return {"title": slide["title"], "say": slide["title"] + ". " + " ".join(line.rstrip(".") + "." for line in lines),
            "visual": {"kind": "list", "style": "bullets", "items": items}}


def main():
    pdf, numbers, name = Path(sys.argv[1]), [int(x) for x in sys.argv[2].split(",")], sys.argv[3]
    out = HERE / "out" / name
    out.mkdir(parents=True, exist_ok=True)
    public = HERE / "public"
    report, scenes, tin, tout, previous = [], [], 0, 0, ""
    started = time.time()
    for slide in writer.slides(pdf, numbers):
        slide["text"] = clean(slide["text"])
        slide["title"] = clean(slide["title"]).strip()
        entry = {"slide": slide["n"], "attempts": []}
        scene, last, status, marks, steps_done = None, None, "fallback", {}, 0
        for attempt in range(2):
            spec, usage = write(slide, previous, entry["attempts"][-1]["findings"] if attempt else None, last)
            tin += int(usage.get("prompt_tokens") or 0); tout += int(usage.get("completion_tokens") or 0)
            last = spec
            findings, marks = check_structure(spec, slide)
            if not findings:
                elements, steps = kit.compile_scene(spec)
                findings += check_calcs(elements, slide["text"])
            if not findings:
                mp3, audio, words = writer.voice(spec, slide["n"], public)
                seconds = round(len(audio) * 8 / 48_000 + 1.5, 2)
                findings += times(elements, steps, words, seconds, (spec.get("visual") or {}).get("run_at"))
            if not findings:
                props = {"theme": writer.THEME, "scene": {"title": spec["title"], "seconds": seconds, "audio": mp3.name,
                                                          "words": words, "elements": elements}}
                pixels, where = writer.overlap_pixels(props, out, f"s{slide['n']}_a{attempt}")
                if pixels > 60:
                    findings.append(f"Rendered frame: {pixels} pixels of text on lines or shapes near {where}.")
            entry["attempts"].append({"findings": findings})
            print(f"slide {slide['n']} attempt {attempt + 1}: {len(findings)} findings  ({(spec.get('visual') or {}).get('kind')}"
                  f"{' run ' + str(spec['visual'].get('run')) if isinstance(spec.get('visual'), dict) and spec['visual'].get('run') else ''})", flush=True)
            for item in findings[:5]:
                print("   -", item[:150], flush=True)
            if not findings:
                scene, status, steps_done = props["scene"], "first time" if attempt == 0 else "repaired", len(steps)
                visual = spec["visual"]
                break
        if scene is None:
            fb = fallback(slide)
            elements, steps = kit.compile_scene(fb)
            mp3, audio, words = writer.voice(fb, slide["n"], public)
            seconds = round(len(audio) * 8 / 48_000 + 1.5, 2)
            times(elements, steps, words, seconds, None)
            scene = {"title": fb["title"], "seconds": seconds, "audio": mp3.name, "words": words, "elements": elements}
            visual, marks = fb["visual"], {}
        entry.update(status=status, visual=visual.get("kind"), style=visual.get("style"), run=visual.get("run"),
                     algorithm_steps=steps_done, ai_explained=bool(marks.get("explained")),
                     review=("copied structure: check the tree or graph against the slide" if marks.get("copied_structure") else ""),
                     say=" ".join(w[0] for w in scene["words"]))
        report.append(entry); scenes.append(scene)
        previous = f"{scene['title']}: it showed a {visual.get('kind')}" + (f" with {visual.get('run')} run" if visual.get("run") else "")
    summary = {"slides": numbers, "first_time": sum(r["status"] == "first time" for r in report),
               "repaired": sum(r["status"] == "repaired" for r in report), "fallback": sum(r["status"] == "fallback" for r in report),
               "visuals": [r["visual"] + (f"/{r['run']}" if r.get("run") and r["run"] != "none" else "") for r in report],
               "tokens_in": tin, "tokens_out": tout, "cost_usd": round(tin / 1e6 * 0.10 + tout / 1e6 * 0.40, 4),
               "minutes_to_plan_and_check": round((time.time() - started) / 60, 1)}
    (out / "report.json").write_text(json.dumps({"summary": summary, "scenes": report}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary), flush=True)
    if "--video" in sys.argv:
        writer.render({"video": {"props": {"theme": writer.THEME, "scenes": scenes}, "out": str(out / f"{name}.mp4")}}, out)
        print("video done", flush=True)


if __name__ == "__main__":
    main()
