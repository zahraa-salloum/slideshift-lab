"""The model writes each scene, code checks it (docs/video_reference/model_scenes/PLAN.md).

For each slide, in order: one Flash Lite call writes a scene in the kit's language (KIT.md); code checks it
(schema, words, numbers, calc, timing, narration, geometry) and, after rendering, the overlap of text on
drawing; one repair with the findings; else a fallback scene made by code. Then the chapter is rendered by
Remotion and a report says what passed, what was repaired and what fell back.

Run: protovenv python -I writer.py <pdf> <slides like 21,22,23> <name>
"""
from __future__ import annotations

import ast
import io
import json
import math
import operator
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import fpa4  # noqa: E402  (call_gemini, narration_ok, on_slide, speak)

NODE_DIR = Path(r"C:\Users\cis\tools\node\node-v24.22.3-win-x64")
KIT = (HERE / "KIT.md").read_text(encoding="utf-8")
STAGE = (60, 190, 1860, 950)
KINDS = {"node", "box", "text", "tex", "arrow", "line", "highlight", "mover", "bars", "calc", "resistor", "capacitor",
         "opamp", "ground", "source", "wire", "scope"}
STYLES = {"primary", "accent", "ink", "soft"}
THEME = {"primary": "#840031", "accent": "#FD6965"}


# ---------------------------------------------------------------- slides
def slides(pdf: Path, numbers: list[int]):
    import pymupdf
    out = []
    with pymupdf.open(pdf) as doc:
        for n in numbers:
            page = doc[n - 1]
            text = page.get_text().strip()
            pix = page.get_pixmap(matrix=pymupdf.Matrix(1280 / page.rect.width, 1280 / page.rect.width))
            out.append({"n": n, "text": text, "png": pix.tobytes("png"),
                        "title": next((line.strip() for line in text.splitlines() if len(line.strip()) > 3), f"Slide {n}")})
    return out


# ---------------------------------------------------------------- the model
def write_scene(slide, previous, findings=None, last=None):
    import base64
    content = [{"type": "text", "text": (f"Previous scene: {previous}\n" if previous else "This is the first scene.\n")
                + f"Slide {slide['n']} text:\n{slide['text'][:2500]}"},
               {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(slide["png"]).decode()}}]
    if findings:
        content.append({"type": "text", "text": "Your scene was refused by these checks. Fix every one and return the "
                        "whole scene again:\n- " + "\n- ".join(findings[:25]) + "\nYour scene was:\n"
                        + json.dumps(last, ensure_ascii=False)[:12000]})
    for attempt in range(3):
        try:
            return fpa4.call_gemini(KIT, content)
        except Exception as error:   # noqa: BLE001 - a broken JSON reply or a dropped connection: ask again
            print("  call failed, again:", type(error).__name__, flush=True)
            time.sleep(3)
    raise RuntimeError("the model call failed three times")


# ---------------------------------------------------------------- checks
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.USub: operator.neg, ast.UAdd: operator.pos}


def evaluate(expr: str, values: dict[str, float]) -> float:
    """+ - * / ( ) numbers and named values only. Anything else is refused."""
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name) and node.id in values:
            return values[node.id]
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.operand))
        raise ValueError(f"not allowed in a calc: {ast.dump(node)[:40]}")
    return walk(ast.parse(expr, mode="eval"))


def slide_value(text: str):
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*([kKMmuµn]?)\s*(?:Ω|ohms?|V|A|s|F)?\s*", str(text))
    if not m:
        return None
    return float(m.group(1)) * {"": 1, "k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "n": 1e-9}[m.group(2)]


def tex_words(tex: str) -> str:
    """The words and numbers of LaTeX, without its commands: \\frac{R_2}{R_1} -> R 2 R 1."""
    return re.sub(r"\\[a-zA-Z]+|[{}_^\\$&]", " ", str(tex))


def fmt(x: float) -> str:
    return f"{x:.3g}" if abs(x) < 1e4 else f"{x:.3e}"


def narration_check(text, material):
    """Facts come from the slide: numbers and names. Explaining words are allowed (the voice explains a
    diagram whose slide has few words) but such a narration is marked as AI explained, for the lecturer to
    approve, as the video page does with AI added text. On screen text keeps the strict rule."""
    words = text.split()
    if not 15 <= len(words) <= 110:
        return False, f"length {len(words)} words (15 to 110)", False
    if not fpa4.speakable(text):
        return False, "has symbols the voice would read out", False
    if re.search(r"\b(slide|slides|scene|video)\b", text.lower()):
        return False, "talks about the slides or the video", False
    have = set(re.findall(r"\d+(?:\.\d+)?", material))
    for n in re.findall(r"\d+(?:\.\d+)?", text):
        if n not in have:
            return False, f"number {n} is not on the slide", False
    known = material.lower()
    names = [m.group(0) for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-zA-Z]{2,}", text)]
    new = [n for n in names if n.lower()[:5] not in known and n not in ("This", "These", "The", "When", "Here", "Now", "So", "But")]
    if new:
        return False, f"names not on the slide: {new[:4]}", False
    content = re.findall(r"[a-z]{7,}", text.lower())
    explained = bool(content) and sum(w[:6] not in known for w in content) / len(content) > 0.5
    return True, "ok", explained


def strings_of(el):
    kind = el["kind"]
    plain = {"node": ["label"], "box": ["title", "body"], "text": ["text"], "arrow": ["label"]}.get(kind, [])
    tex = {"tex": ["tex"], "resistor": ["label"], "capacitor": ["label"], "source": ["label"]}.get(kind, [])
    out = [(str(el.get(k) or ""), False) for k in plain] + [(tex_words(el.get(k) or ""), True) for k in tex]
    if kind == "bars":
        out += [(str(i.get("label") or ""), False) for i in el.get("items") or [] if isinstance(i, dict)]
    if kind == "scope":
        out += [(tex_words(t.get("label") or ""), True) for t in el.get("traces") or [] if isinstance(t, dict)]
    if kind == "calc":
        out += [(tex_words((el.get("tex") or "").replace("{}", "")), True)]
    return [(s, is_tex) for s, is_tex in out if s.strip()]


def check_scene(scene, slide):
    """Findings about a scene the model wrote, before any rendering. Also fills calc results."""
    material = slide["text"]
    numbers = set(re.findall(r"\d+(?:\.\d+)?", material))
    findings = []
    if not isinstance(scene, dict) or not isinstance(scene.get("elements"), list):
        return ["The reply must be {\"title\", \"say\", \"elements\": [...]}."]
    els = scene["elements"]
    if not 1 <= len(els) <= 40:
        findings.append(f"{len(els)} elements: use 1 to 40.")
    ids = [str(e.get("id")) for e in els if isinstance(e, dict)]
    if len(ids) != len(set(ids)):
        findings.append("Element ids must be unique.")
    by_id = {str(e.get("id")): e for e in els if isinstance(e, dict)}
    ok, why, explained = narration_check(str(scene.get("say") or ""), material + " " + str(scene.get("title") or ""))
    if not ok:
        findings.append(f"Narration refused: {why}.")
    scene["explained"] = explained
    if not fpa4.on_slide(str(scene.get("title") or ""), material, 0.6):
        findings.append(f"Title {scene.get('title')!r} is not the slide's words.")
    for el in els:
        if not isinstance(el, dict):
            findings.append("Every element must be an object."); continue
        eid, kind = el.get("id"), el.get("kind")
        if kind not in KINDS:
            findings.append(f"{eid}: unknown kind {kind!r}."); continue
        if el.get("style") is not None and el.get("style") not in STYLES:
            findings.append(f"{eid}: style must be one of {sorted(STYLES)}.")
        for s, is_tex in strings_of(el):
            if len(s) > 90:
                findings.append(f"{eid}: text too long ({len(s)} characters).")
            if not fpa4.on_slide(s, material, 0.6):
                findings.append(f"{eid}: {s.strip()[:40]!r} is not on the slide.")
            for n in re.findall(r"\d+(?:\.\d+)?", s):
                if n not in numbers and not (is_tex and len(n) == 1):     # a subscript digit (R_1) is a name
                    findings.append(f"{eid}: the number {n} is not on the slide (use a calc to compute numbers).")
        for key in ("x", "y"):
            if key in el and not isinstance(el[key], (int, float)):
                findings.append(f"{eid}: {key} must be a number.")
        if kind == "calc":
            try:
                values = {}
                for name, raw in (el.get("vars") or {}).items():
                    v = slide_value(raw)
                    digits = re.match(r"-?\d+(?:\.\d+)?", str(raw).strip())
                    if v is None or not digits or digits.group(0).lstrip("-") not in numbers:
                        raise ValueError(f"the value {raw!r} of {name} is not written on the slide")
                    values[name] = v
                result = evaluate(str(el.get("expr") or ""), values)
                if "{}" not in str(el.get("tex") or ""):
                    raise ValueError("its tex needs {} where the result goes")
                el["texDone"] = str(el["tex"]).replace("{}", fmt(result))
                el["result"] = result
            except Exception as error:   # noqa: BLE001
                findings.append(f"{eid}: calc refused: {error}.")
        if kind == "scope":
            for tr in el.get("traces") or []:
                g = tr.get("gain", 1)
                if isinstance(g, str) and g in by_id and by_id[g].get("kind") == "calc":
                    tr["gainRef"] = g
                elif isinstance(g, (int, float)) and (g == 1 or str(abs(g)).rstrip("0").rstrip(".") in numbers):
                    tr["gainValue"] = float(g)
                elif g not in (None, 1):
                    findings.append(f"{eid}: a trace gain must be a number on the slide or a calc id.")
        for key in ("from", "to", "target"):
            ref = el.get(key)
            if isinstance(ref, str) and ref not in by_id:
                findings.append(f"{eid}: {key} refers to {ref!r}, which is not an element.")
        if kind == "mover" and isinstance(el.get("along"), list):
            missing = [a for a in el["along"] if a not in by_id]
            if missing:
                findings.append(f"{eid}: along refers to {missing[:3]}, which are not elements.")
    for el in els:      # scope gains from calcs, once every calc is computed
        for tr in (el.get("traces") or []) if isinstance(el, dict) else []:
            if tr.get("gainRef") in by_id and "result" in by_id[tr["gainRef"]]:
                tr["gainValue"] = by_id[tr["gainRef"]]["result"]
    return findings


def boxes(el, by_id):
    """The rectangle(s) an element covers: ("shape" | "text", (x0, y0, x1, y1))."""
    k = el["kind"]
    num = lambda v, d=0.0: float(v) if isinstance(v, (int, float)) else d   # noqa: E731
    out = []
    if k == "node":
        r = num(el.get("r"), 40)
        out.append(("shape", (num(el.get("x")) - r, num(el.get("y")) - r, num(el.get("x")) + r, num(el.get("y")) + r)))
    elif k in ("box", "scope", "bars"):
        out.append(("shape", (num(el.get("x")), num(el.get("y")), num(el.get("x")) + num(el.get("w"), 300),
                              num(el.get("y")) + num(el.get("h"), 120))))
    elif k == "opamp":
        out.append(("shape", (num(el.get("x")) - 115, num(el.get("y")) - 115, num(el.get("x")) + 115, num(el.get("y")) + 115)))
    elif k in ("text", "tex", "calc"):
        size = num(el.get("size"), 40 if k != "text" else 32)
        s = str(el.get("text") or "") if k == "text" else tex_words(el.get("texDone") or el.get("tex") or "")
        w = max(20.0, len(re.sub(r"\s+", " ", s).strip()) * size * (0.52 if k == "text" else 0.48))
        x0 = num(el.get("x")) - (w / 2 if el.get("align") == "center" else 0)
        out.append(("text", (x0, num(el.get("y")), x0 + w, num(el.get("y")) + size * 1.3)))
    return out


def geometry(scene):
    """Inside the stage, and no two pieces on top of each other while both are on screen."""
    findings = []
    by_id = {e["id"]: e for e in scene["elements"]}
    placed = []
    x0s, y0s, x1s, y1s = STAGE
    for el in scene["elements"]:
        for what, (a, b, c, d) in boxes(el, by_id):
            if a < x0s - 2 or b < y0s - 2 or c > x1s + 2 or d > y1s + 2:
                findings.append(f"{el['id']}: outside the stage (x {x0s}..{x1s}, y {y0s}..{y1s}).")
            placed.append((el, what, (a, b, c, d)))
    for i in range(len(placed)):
        for j in range(i + 1, len(placed)):
            (e1, w1, r1), (e2, w2, r2) = placed[i], placed[j]
            if e1["kind"] in ("scope", "bars") and w2 == "text" or e2["kind"] in ("scope", "bars") and w1 == "text":
                pass
            together = min(e1.get("tEnd") or 1e9, e2.get("tEnd") or 1e9) > max(e1["t"], e2["t"])
            pad = 12
            if together and r1[0] < r2[2] + pad and r2[0] < r1[2] + pad and r1[1] < r2[3] + pad and r2[1] < r1[3] + pad:
                findings.append(f"{e1['id']} and {e2['id']} overlap. Move one of them (keep 20 px apart).")
    return findings


# ---------------------------------------------------------------- voice and timing
def voice(scene, n, out_dir):
    say = re.sub(r"\s+", " ", str(scene["say"])).strip()
    import hashlib
    path = out_dir / f"s{n}_{hashlib.sha1(say.encode()).hexdigest()[:8]}.mp3"
    for attempt in range(4):
        try:
            audio, words = fpa4.speak(say, path)
            break
        except Exception as error:   # noqa: BLE001
            print("  voice failed, again:", type(error).__name__, flush=True); time.sleep(5)
    else:
        raise RuntimeError("the voice failed four times")
    return path, audio, [[w[0], round(w[1], 3), round(w[2], 3)] for w in words]


def resolve_times(scene, words, seconds):
    """`at` and `until` words become seconds: the first time the voice says the word."""
    findings = []
    norm = [re.sub(r"[^a-z0-9]", "", w[0].lower()) for w in words]

    def when(value, eid, key):
        if isinstance(value, (int, float)):
            return float(min(max(0.0, value), seconds - 0.8))
        word = re.sub(r"[^a-z0-9]", "", str(value or "").lower())
        if not word:
            return 0.3 if key == "at" else None
        for i, w in enumerate(norm):
            if w == word or (len(word) > 3 and w.startswith(word[:5])):
                return float(words[i][1])
        findings.append(f"{eid}: its {key} word {value!r} is not in the narration.")
        return 0.3 if key == "at" else None

    for el in scene["elements"]:
        el["t"] = when(el.get("at"), el["id"], "at")
        el["tEnd"] = when(el.get("until"), el["id"], "until") if el.get("until") is not None else None
    return findings


# ---------------------------------------------------------------- render checks
def render(job, out_dir):
    path = out_dir / "job.json"
    path.write_text(json.dumps(job), encoding="utf-8")
    env = {**os.environ, "PATH": str(NODE_DIR) + os.pathsep + os.environ["PATH"]}
    subprocess.run([str(NODE_DIR / "node.exe"), "render.mjs", str(path)], cwd=HERE, check=True, env=env,
                   stdout=subprocess.DEVNULL)


def overlap_pixels(scene_props, out_dir, tag):
    at = scene_props["scene"]["seconds"] - 0.6
    stills = []
    for layer in ("labels", "drawing"):
        stills.append({"props": {**scene_props, "layer": layer, "atTime": at}, "out": str(out_dir / f"{tag}_{layer}.png")})
    render({"stills": stills}, out_dir)
    text = np.asarray(Image.open(stills[0]["out"]).convert("L")) < 200
    drawing = np.asarray(Image.open(stills[1]["out"]).convert("L")) < 215
    both = text & drawing
    ys, xs = np.nonzero(both)
    where = sorted({(int(x) // 100 * 100, int(y) // 100 * 100) for x, y in zip(xs, ys)})[:6]
    return int(both.sum()), where


# ---------------------------------------------------------------- fallback
def fallback(slide):
    """Made by code when the model's scene fails twice: the slide's points as boxes, built one by one."""
    lines = [line.strip(" \u2022-\u00a0") for line in slide["text"].splitlines()]
    points = [line for line in lines[1:] if len(line.split()) >= 2][:4] or [slide["title"]]
    w = (1800 - 40 * (len(points) - 1)) // len(points)
    els = [{"id": f"p{i}", "kind": "box", "x": 60 + i * (w + 40), "y": 360, "w": w, "h": 300,
            "title": fpa4.short(p, 6), "body": "", "style": "primary" if i % 2 == 0 else "accent",
            "at": p.split()[0]} for i, p in enumerate(points)]
    say = slide["title"] + ". " + " ".join(p.rstrip(".") + "." for p in points)
    return {"title": slide["title"], "say": say, "elements": els}


# ---------------------------------------------------------------- the chapter
def main():
    pdf, numbers, name = Path(sys.argv[1]), [int(x) for x in sys.argv[2].split(",")], sys.argv[3]
    out = HERE / "out" / name
    out.mkdir(parents=True, exist_ok=True)
    public = HERE / "public"
    report, scenes, usage_in, usage_out = [], [], 0, 0
    previous = ""
    started = time.time()
    for slide in slides(pdf, numbers):
        entry = {"slide": slide["n"], "attempts": []}
        scene, last, status = None, None, "fallback"
        for attempt in range(2):
            reply, usage = write_scene(slide, previous, entry["attempts"][-1]["findings"] if attempt else None, last)
            usage_in += int(usage.get("prompt_tokens") or 0); usage_out += int(usage.get("completion_tokens") or 0)
            last = reply
            findings = check_scene(reply, slide)
            if not findings:
                mp3, audio, words = voice(reply, slide["n"], public)
                seconds = round(len(audio) * 8 / 48_000 + 1.2, 2)
                findings += resolve_times(reply, words, seconds)
                findings += geometry(reply) if not findings else []
            if not findings:
                props = {"theme": THEME, "scene": {"title": reply["title"], "seconds": seconds, "audio": mp3.name,
                                                   "words": words, "elements": reply["elements"]}}
                pixels, where = overlap_pixels(props, out, f"s{slide['n']}_a{attempt}")
                if pixels > 60:
                    findings.append(f"Rendered frame: {pixels} pixels of text lie on lines or shapes near (x, y) {where}. "
                                    "Move those labels where no line passes.")
            entry["attempts"].append({"findings": findings})
            print(f"slide {slide['n']} attempt {attempt + 1}: {len(findings)} findings", flush=True)
            for f in findings[:6]:
                print("   -", f[:150], flush=True)
            if not findings:
                scene, status = props["scene"], "first time" if attempt == 0 else "repaired"
                scene_meta = reply
                break
        if scene is None:      # code makes the scene
            fb = fallback(slide)
            scene_meta = fb
            check_scene(fb, slide)
            mp3, audio, words = voice(fb, slide["n"], public)
            seconds = round(len(audio) * 8 / 48_000 + 1.2, 2)
            resolve_times(fb, words, seconds)
            scene = {"title": fb["title"], "seconds": seconds, "audio": mp3.name, "words": words, "elements": fb["elements"]}
        entry.update(ai_explained=bool(scene_meta.get("explained")), status=status, kinds=sorted({e["kind"] for e in scene["elements"]}), elements=len(scene["elements"]),
                     say=" ".join(w[0] for w in scene["words"]))
        report.append(entry)
        scenes.append(scene)
        previous = f"{scene['title']}: it showed {', '.join(entry['kinds'])}."
    cost = usage_in / 1e6 * 0.10 + usage_out / 1e6 * 0.40      # Flash Lite list prices per million tokens
    summary = {"slides": numbers, "first_time": sum(r["status"] == "first time" for r in report),
               "repaired": sum(r["status"] == "repaired" for r in report),
               "fallback": sum(r["status"] == "fallback" for r in report),
               "tokens_in": usage_in, "tokens_out": usage_out, "cost_usd": round(cost, 4),
               "minutes_to_plan_and_check": round((time.time() - started) / 60, 1)}
    (out / "report.json").write_text(json.dumps({"summary": summary, "scenes": report}, indent=1, ensure_ascii=False),
                                     encoding="utf-8")
    print(json.dumps(summary), flush=True)
    if "--video" in sys.argv:
        render({"video": {"props": {"theme": THEME, "scenes": scenes}, "out": str(out / f"{name}.mp4")}}, out)
        print("video done", flush=True)


if __name__ == "__main__":
    main()
