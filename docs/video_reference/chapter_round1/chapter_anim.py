"""Prototype: one connected chapter video from animated explanations.

One director call for the whole chapter (Flash Lite, sees the slides): a thread through the chapter
(stops named on the slides), one scene per section from the fixed catalogue, what carries over from
each scene into the next, and the narration with link sentences. Code checks every word and number,
the Edge voice speaks each scene, its word timings drive the animation, and code renders the scenes,
the transitions (the carried object travels into the next scene) and the thread map as one MP4.

Run: protovenv python -I chapter_anim.py [run id] [name]
"""
from __future__ import annotations

import base64
import io
import json
import math
import random
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import fpa4  # noqa: E402
import explain_anim as ex  # noqa: E402

font, ease, mix, wrap, short = fpa4.font, fpa4.ease, fpa4.mix, fpa4.wrap, fpa4.short
W, H, FPS = 1920, 1080, 20
HERE = Path(__file__).parent
RUNS, DECKS = ex.RUNS, ex.DECKS
FFMPEG = fpa4.FFMPEG
TRANSITION = 1.0
TYPES = ("cycle", "flow", "cards", "stack", "compare", "bars", "particles", "atom")
LIMITS = {**ex.LIMITS, "cards": (2, 4)}

SYSTEM = """You direct a short teaching video of one chapter, made of connected animated scenes.
You get the chapter's slides (pictures) and its sections. Ask yourself: what is the story of this chapter,
how does each idea lead to the next, and which animation from the catalogue explains each idea best?
Catalogue (one per scene):
CATALOG
- cards: 2 to 4 separate ideas, each with an icon from: KIT.
Plan:
- thread: the chapter's through line as 3 to 6 short stops named on the slides (for example the models of
  the atom in order). Each scene may point to one stop (thread_stop: its index) or null.
- scenes: one per section listed, in order: type, title, items (label, detail, value, params, icon),
  left/right/center/params when the type needs them.
- carry: what continues from the previous scene into this one: {"from": "<a label of the previous scene>",
  "to": "<a label of this scene>"} or null. Use it when the same thing appears in both, or one leads to the
  other (the nucleus found by the gold foil leads to the nucleus of the isotopes).
- say: 30 to 55 words of narration that starts with a link to the previous scene ("So...", "But what is
  inside...?"), then explains the scene in the order it is built, naming each label as it appears.
  Spoken English, never mention slides, scenes or the video.
Rules: every label, detail, title and stop uses words from the slides; labels at most 4 words, details at
most 10 words; every number must be written on the slides; no new facts.
Return JSON {"thread": {"title": "...", "stops": [...]}, "scenes": [{"section": <n>, "type": "...",
"title": "...", "center": "", "left": "", "right": "", "params": {}, "items": [...], "thread_stop": null,
"carry": null, "say": "..."}]}""".replace("CATALOG", "\n".join(f"- {k}: {v}" for k, v in ex.CATALOG.items())) \
    .replace("KIT", ", ".join(fpa4.KIT))


# ---------------------------------------------------------------- the chapter and the plan
def chapter(run_id, sections_wanted):
    run = json.loads((RUNS / run_id / "run.json").read_text(encoding="utf-8"))
    sections = run["results"][0]["spec"]["sections"]
    deck = json.loads((DECKS / run["deck_id"] / "deck.json").read_text(encoding="utf-8"))
    slide_text = {sl["number"]: " ".join(e.get("text") or "" for e in sl.get("elements") or []) for sl in deck["slides"]}
    picked = []
    for n in sections_wanted:
        s = sections[n - 1]
        own = " ".join(slide_text.get(k, "") for k in s.get("source_slides") or [])
        picked.append({"n": n, "section": s, "heading": s.get("heading"),
                       "material": " ".join(fpa4.strings(s)) + " " + own + " " + str(s.get("heading"))})
    numbers = sorted({k for p in picked for k in p["section"].get("source_slides") or []})
    pictures = [DECKS / run["deck_id"] / f"slide_{k}.png" for k in numbers]
    return run, picked, pictures


def plan(run, picked, pictures, out):
    path = out / "plan.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    content = [{"type": "text", "text": "Sections of the chapter, in order:\n" + "\n\n".join(
        f"Section {p['n']}: {p['heading']}\nText: {' '.join(fpa4.strings(p['section']))[:700]}" for p in picked)}]
    for pic in pictures:
        img = Image.open(pic).convert("RGB"); img.thumbnail((1024, 1024))
        buf = io.BytesIO(); img.save(buf, "JPEG", quality=82)
        content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}})
    for attempt in range(3):           # a broken JSON reply or a dropped connection is asked again
        try:
            reply, usage = fpa4.call_gemini(SYSTEM, content)
            break
        except (json.JSONDecodeError, Exception) as error:   # noqa: BLE001
            print("plan call failed, again:", type(error).__name__, flush=True)
    else:
        raise SystemExit("the director call failed three times")
    result = {"plan": reply, "usage": usage}
    path.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    return result


def checked(planned, picked):
    """Code checks the director: types, counts, words and numbers from the slides, the thread, the carries."""
    material_all = " ".join(p["material"] for p in picked)
    by_n = {p["n"]: p for p in picked}
    thread = planned.get("thread") or {}
    stops = [s for s in (thread.get("stops") or []) if isinstance(s, str) and fpa4.on_slide(s, material_all, 0.6)][:6]
    scenes, notes = [], []
    for raw in planned.get("scenes") or []:
        p = by_n.get(raw.get("section"))
        if not p:
            continue
        kind = raw.get("type")
        spec, why = (ex.check({**raw, "type": kind if kind != "cards" else "flow"}, p["material"])
                     if kind in TYPES else (None, "unknown type"))
        if spec and kind == "cards":
            spec["type"] = "cards"
            if not 2 <= len(spec["items"]) <= 4:
                spec, why = None, "cards need 2 to 4 items"
        if spec:
            icons = {str(i.get("label")): i.get("icon") for i in raw.get("items") or [] if isinstance(i, dict)}
            for item in spec["items"]:
                item["icon"] = fitting_icon(icons.get(item["label"]), item)
            chosen = [i["icon"] for i in spec["items"]]
            if len(chosen) > 1 and len(set(chosen)) == 1:     # the same drawing on every card says nothing
                for item in spec["items"]:
                    item["icon"] = None
        if not spec:      # refused: the section's own points as cards, by code
            items = [{"label": short(t or x, 4), "detail": short(x if t else "", 10), "icon": None}
                     for t, x in fpa4.items_of(p["section"])][:4]
            spec = {"type": "cards", "items": items or [{"label": short(p["heading"], 4), "detail": ""}]}
            notes.append({"section": p["n"], "refused": why})
        spec["title"] = spec.get("title") if spec.get("title") and fpa4.on_slide(spec["title"], p["material"], 0.6) else p["heading"]
        stop = raw.get("thread_stop")
        spec["thread_stop"] = stop if isinstance(stop, int) and 0 <= stop < len(stops) else None
        carry = raw.get("carry") if isinstance(raw.get("carry"), dict) else None
        spec["carry"] = carry
        say = str(raw.get("say") or "").strip()
        checked_numbers = " ".join(str(v) for i in spec["items"] for v in (i.get("params") or {}).values())
        ok, why_say = fpa4.narration_ok(say, p["material"] + " " + material_all + " " + checked_numbers)
        if not ok:
            notes.append({"section": p["n"], "narration": why_say})
            say = spec["title"] + ". " + " ".join(caption(i) + "." for i in spec["items"])
        spec["say"], spec["n"] = say, p["n"]
        scenes.append(spec)
    for prev, cur in zip(scenes, scenes[1:]):    # a carry must point at a label of each scene
        c = cur.get("carry")
        if not c:
            continue
        a, b = best_label(prev, c.get("from")), best_label(cur, c.get("to"))
        if a is None or b is None:
            notes.append({"section": cur["n"], "carry refused": c})
            cur["carry"] = None
        else:
            cur["carry"] = {"from": prev["items"][a]["label"], "to": cur["items"][b]["label"]}
    if scenes:
        scenes[0]["carry"] = None
    return stops, thread.get("title") or "", scenes, notes


# A drawing is shown on a card only when it stands for the card's own words: a robot for "Negative ion"
# or a terminal for "Plum pudding" teaches nothing, so such a card has no drawing.
ICON_WORDS = {
    "atom": "atom atoms nucleus nuclei electron electrons proton protons neutron neutrons isotope isotopes ion ions orbit",
    "flask": "chemical chemistry compound compounds reaction reactions element elements mixture",
    "target": "goal goals objective objectives aim target",
    "gear": "process workflow system systems mechanism automate automation",
    "chat": "conversation message messages chat dialogue customer",
    "robot": "agent agents robot autonomous llm",
    "terminal": "code software program programs script scripts computer",
    "book": "book books reading lecture course theory",
    "person": "person people human humans user users student",
    "globe": "world global earth planet",
}


def fitting_icon(icon, item):
    words = fpa4.words_of(item["label"] + " " + item.get("detail", ""))
    if icon in ICON_WORDS and words & set(ICON_WORDS[icon].split()):
        return icon
    for name, tags in ICON_WORDS.items():          # the model's icon did not fit: one that does, or none
        if words & set(tags.split()):
            return name
    return None


def best_label(scene, name):
    """The item whose label shares the most words with `name` (the director may shorten a label)."""
    want = fpa4.words_of(str(name or ""))
    if not want:
        return None
    scores = [len(want & fpa4.words_of(i["label"] + " " + i.get("detail", ""))) for i in scene["items"]]
    best = max(range(len(scores)), key=lambda i: scores[i]) if scores else None
    return best if best is not None and scores[best] > 0 else None


def caption(item):
    return f"{item['label']}: {item['detail']}" if item.get("detail") else item["label"]


# ---------------------------------------------------------------- simulations at 1920
def draw_particles(d, spec, t, C, alpha=1.0):
    items, params = spec["items"], spec.get("params") or {}
    rng = random.Random(7)
    sx, fx, cy = 300, 1040, 560
    shots = []
    for i in range(120):
        y = cy + rng.uniform(-200, 200)
        fate = 0 if rng.random() < 0.8 else 1 if rng.random() < 0.85 else 2
        if abs(y - cy) < 18:
            fate = 2
        shots.append((i * 0.11, y, fate, rng.uniform(-1, 1)))
    d.rounded_rectangle((90, cy - 90, sx, cy + 90), 20, fill=C["primary"])
    if params.get("source"):
        d.text(((90 + sx) / 2, cy + 115), short(params["source"], 3), font=font(30, True), fill=C["primary"], anchor="mt")
    d.rectangle((fx - 8, cy - 290, fx + 8, cy + 290), fill="#d4a017")
    d.ellipse((fx - 9, cy - 9, fx + 9, cy + 9), fill=C["primary"])
    if params.get("target"):
        d.text((fx, cy + 310), short(params["target"], 3), font=font(30, True), fill="#8a6d0b", anchor="mt")
    d.arc((fx - 700, cy - 380, fx + 700, cy + 380), -70, 70, fill=C["faint"], width=12)
    for start, y, fate, spin in shots:
        age = t - start
        if not 0 < age < 3.0:
            continue
        x, yy = sx + age * 520, y
        if x > fx:
            after = x - fx
            if fate == 1:
                yy = y + spin * after * 0.45
            elif fate == 2:
                x, yy = fx - after, y + spin * after * 0.3
        if 0 < x < W and 160 < yy < 940:
            r = 11
            d.ellipse((x - r, yy - r, x + r, yy + r), fill=C["accent"] if fate else C["soft"])


def draw_atoms(d, spec, ks, t, C):
    items = spec["items"]
    centers = [W / 2] if len(items) == 1 else [W / 2 - 430, W / 2 + 430]
    for i, (cx, item) in enumerate(zip(centers, items)):
        k = ks[i] if i < len(ks) else 0
        if k <= 0:
            continue
        cy = 560
        p, nn, e = item["params"]["protons"], item["params"]["neutrons"], item["params"]["electrons"]
        parts = ["p"] * p + ["n"] * nn
        random.Random(len(parts)).shuffle(parts)
        shown = int(len(parts) * ease(k * 1.3))
        rad = 26 + 11 * math.sqrt(len(parts))
        for j, kind in enumerate(parts[:shown]):
            a = j * 2.399
            r = rad * math.sqrt((j + 0.5) / max(1, len(parts)))
            x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            d.ellipse((x - 20, y - 20, x + 20, y + 20), fill=C["primary"] if kind == "p" else "#9aa0a8", outline="white", width=2)
        shells = [min(e, 2)] + ([e - 2] if e > 2 else [])
        for s, count in enumerate(shells):
            R = 190 + s * 90
            d.ellipse((cx - R, cy - R * 0.8, cx + R, cy + R * 0.8), outline=C["faint"], width=5)
            if k > 0.7:
                for q in range(count):
                    a = t * (1.6 - 0.4 * s) + 2 * math.pi * q / max(1, count)
                    x, y = cx + R * math.cos(a), cy + R * 0.8 * math.sin(a)
                    d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=C["accent"])
        d.text((cx, 840), item["label"], font=font(44, True), fill=C["primary"], anchor="mm")
        d.text((cx, 892), f"{p} protons · {nn} neutrons", font=font(32), fill=C["ink"], anchor="mm")
    for j, (name, col) in enumerate((("proton", C["primary"]), ("neutron", "#9aa0a8"), ("electron", C["accent"]))):
        d.ellipse((W - 300, 190 + j * 46, W - 274, 216 + j * 46), fill=col)
        d.text((W - 260, 203 + j * 46), name, font=font(28), fill=C["ink"], anchor="lm")


# ---------------------------------------------------------------- where an item is drawn (for the carries)
def item_pos(spec, i):
    kind, n = spec["type"], len(spec["items"])
    i = max(0, min(n - 1, i))
    if kind == "cycle":
        a = -math.pi / 2 + 2 * math.pi * i / n
        return 960 + 560 * math.cos(a), 560 + 290 * math.sin(a)
    if kind in ("flow", "cards"):
        gap = 90 if kind == "flow" else 44
        tw = min(520, (1740 - gap * (n - 1)) / n)
        x0 = (W - (tw * n + gap * (n - 1))) / 2
        return x0 + i * (tw + gap) + tw / 2, 560
    if kind == "stack":
        row = 730 / n
        y1 = 930 - i * row
        x0 = 220 + i * 70
        return x0 + (760 + (n - 1 - i) * 40) / 2, y1 - row / 2
    if kind == "compare":
        row = min(150, 640 / n)
        return 560, 300 + i * row + (row - 22) / 2
    if kind == "bars":
        return 700, 300 + i * min(130, 620 / n)
    if kind == "particles":
        return 1040, 560
    if kind == "atom":
        return (W / 2 if n == 1 else (W / 2 - 430 if i == 0 else W / 2 + 430)), 560
    return 960, 560


# ---------------------------------------------------------------- one scene at time t
def item_times(spec, cues, dur):
    n = len(spec["items"])
    end = dur * 0.82
    even = [0.4 + (end - 0.4) * i / max(1, n) for i in range(n)]
    times, last = [], 0.0
    for i, item in enumerate(spec["items"]):
        want = fpa4.words_of(item["label"])
        t = next((s for s, text, _ in cues if s >= last and want & fpa4.words_of(text)), None)
        t = max(even[i] if t is None else t, last + (0.5 if i else 0.3))
        times.append(t); last = t
    if times and times[-1] > end:
        k = (end - 0.3) / max(0.01, times[-1] - 0.3)
        times = [0.3 + (x - 0.3) * k for x in times]
    return times


def draw_thread(d, stops, active, C, slide=None):
    """The chapter's thread at the top: its stops as pills, the current one filled."""
    if not stops:
        return
    f = font(24, True)
    widths = [d.textlength(s, font=f) + 44 for s in stops]
    x = W - 60 - sum(widths) - 16 * (len(stops) - 1)
    centers = []
    for i, (s, w) in enumerate(zip(stops, widths)):
        on = active == i
        d.rounded_rectangle((x, 30, x + w, 76), 23, fill=C["primary"] if on else C["faint"])
        d.text((x + w / 2, 53), s, font=f, fill="white" if on else C["primary"], anchor="mm")
        centers.append((x + w / 2, 84))
        if i < len(stops) - 1:
            d.line([(x + w + 2, 53), (x + w + 14, 53)], fill=C["soft"], width=4)
        x += w + 16
    if slide is not None:                      # the marker travels to the next stop during a transition
        a, b, k = slide
        if a is not None and b is not None:
            (x1, y1), (x2, y2) = centers[a], centers[b]
            mx = x1 + (x2 - x1) * ease(k)
            d.polygon([(mx - 12, 98), (mx + 12, 98), (mx, 84)], fill=C["accent"])
            return
    if active is not None:
        mx, my = centers[active]
        d.polygon([(mx - 12, 98), (mx + 12, 98), (mx, 84)], fill=C["accent"])


def scene_frame(spec, times, t, C, stops, subtitles=True, thread_slide=None, show_title=True):
    img = Image.new("RGB", (W, H), C["paper"])
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((42, 33, 230, 77), 22, fill=C["primary"])
    d.text((136, 55), "CHAPTER 01", font=font(22, True), fill="white", anchor="mm")
    draw_thread(d, stops, spec.get("thread_stop"), C, thread_slide)
    if show_title:
        k = ease(t / 0.5)
        d.text((W / 2, 140 - 10 * (1 - k)), short(spec["title"], 9), font=font(52, True), fill=C["primary"], anchor="mm")
    ks = [ease((t - s) / 0.7) for s in times]
    kind = spec["type"]
    if kind == "particles":
        draw_particles(d, spec, t, C)
    elif kind == "atom":
        draw_atoms(d, spec, ks, t, C)
    else:
        fpa4.draw_visual(d, {**spec, "type": kind}, ks, t, C)
    if subtitles:
        for start, text, end in spec.get("cues") or []:
            if start <= t < end + 0.15:
                w = d.textlength(text, font=font(32))
                d.rounded_rectangle((W / 2 - w / 2 - 22, H - 118, W / 2 + w / 2 + 22, H - 64), 18, fill=C["primary"])
                d.text((W / 2, H - 91), text, font=font(32), fill="white", anchor="mm")
    return img


def transition_frames(a, b, C, stops):
    """From the end of scene a to the start of scene b. A carried object travels as a pill from where it is in a
    to where it will be in b while a fades out and b fades in; with no carry, a slides out and b slides in.
    The thread marker moves to b's stop."""
    end_a = scene_frame(a, a["times"], a["dur"], C, stops, subtitles=False)
    start_b = scene_frame(b, b["times"], 0.6, C, stops, subtitles=False)
    carry = b.get("carry")
    frames = []
    count = int(TRANSITION * FPS)
    ia = next((i for i, it in enumerate(a["items"]) if carry and it["label"].lower() == str(carry["from"]).lower()), None)
    ib = next((i for i, it in enumerate(b["items"]) if carry and it["label"].lower() == str(carry["to"]).lower()), None)
    for f in range(count):
        k = ease((f + 1) / count)
        if carry and ia is not None and ib is not None:
            img = Image.blend(end_a, start_b, k)
            d = ImageDraw.Draw(img)
            (x1, y1), (x2, y2) = item_pos(a, ia), item_pos(b, ib)
            x, y = x1 + (x2 - x1) * k, y1 + (y2 - y1) * k - 120 * math.sin(k * math.pi)
            text = b["items"][ib]["label"] if k > 0.5 else a["items"][ia]["label"]
            w = d.textlength(text, font=font(36, True)) + 60
            d.rounded_rectangle((x - w / 2, y - 34, x + w / 2, y + 34), 34, fill=C["accent"])
            d.text((x, y), text, font=font(36, True), fill="white", anchor="mm")
        else:
            img = Image.new("RGB", (W, H), C["paper"])
            shift = int(W * k)
            img.paste(end_a.crop((shift, 0, W, H)), (0, 0))
            img.paste(start_b.crop((0, 0, shift, H)), (W - shift, 0))
        d = ImageDraw.Draw(img)
        d.rectangle((0, 96, W, 182), fill=C["paper"])            # one title at a time: out, then in
        title, fade = (a["title"], 1 - ease(k / 0.5)) if k < 0.5 else (b["title"], ease((k - 0.5) / 0.5))
        d.text((W / 2, 140), short(title, 9), font=font(52, True), fill=mix(C["paper"], C["primary"], fade), anchor="mm")
        d.rectangle((0, 0, W, 96), fill=C["paper"])
        d.rounded_rectangle((42, 33, 230, 77), 22, fill=C["primary"])
        d.text((136, 55), "CHAPTER 01", font=font(22, True), fill="white", anchor="mm")
        both = a.get("thread_stop") is not None and b.get("thread_stop") is not None
        draw_thread(d, stops, b.get("thread_stop") if not both else None, C,
                    (a.get("thread_stop"), b.get("thread_stop"), k) if both else None)
        frames.append(img)
    return frames


# ---------------------------------------------------------------- encode
def encode(frames, path, audio=None, dur=None):
    cmd = [str(FFMPEG), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"]
    if audio:
        cmd += ["-i", str(audio), "-af", "apad", "-t", f"{dur:.2f}"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", f"{dur:.2f}"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "24000", "-ac", "1", str(path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        proc.stdin.write(f.tobytes())
    proc.stdin.close(); proc.wait()


def main():
    run_id = sys.argv[1] if len(sys.argv) > 1 else "96a88d346a6e"
    name = sys.argv[2] if len(sys.argv) > 2 else "atoms"
    wanted = [int(x) for x in (sys.argv[3].split(",") if len(sys.argv) > 3 else "1,4,7,8,9,10,12,16".split(","))]
    out = HERE / "chapter" / name
    out.mkdir(parents=True, exist_ok=True)
    run, picked, pictures = chapter(run_id, wanted)
    planned = plan(run, picked, pictures, out)
    stops, thread_title, scenes, notes = checked(planned["plan"], picked)
    theme = run["theme"]
    P, A = theme["primary"], theme["accent"]
    C = {"primary": P, "accent": A, "ink": "#2b2f36", "paper": "#FFFFFF", "soft": mix(A, "#ffffff", 0.55),
         "faint": mix(P, "#ffffff", 0.9)}
    (out / "tts").mkdir(exist_ok=True)
    for s in scenes:
        import hashlib
        import time
        path = out / "tts" / f"s{s['n']}_{hashlib.sha1(s['say'].encode()).hexdigest()[:8]}.mp3"
        for attempt in range(4):
            try:
                audio, words = fpa4.speak(s["say"], path)
                break
            except Exception as error:   # noqa: BLE001 - the Edge voice dropped the connection
                print("voice failed, again:", type(error).__name__, flush=True)
                time.sleep(5)
        else:
            raise SystemExit("the voice failed four times")
        s["audio"] = audio
        s["dur"] = round(len(audio) * 8 / 48_000 + 0.8, 2)
        s["cues"] = [[g[0][1], " ".join(w[0] for w in g), g[-1][2]] for g in (words[i:i + 7] for i in range(0, len(words), 7))]
        s["times"] = item_times(s, s["cues"], s["dur"])
    report = {"usage": planned.get("usage"), "thread": stops, "notes": notes,
              "scenes": [{k: v for k, v in s.items() if k not in ("audio", "cues", "times")} for s in scenes]}
    (out / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"thread": stops, "notes": notes, "scenes": [(s["n"], s["type"], s.get("carry")) for s in scenes]},
                     ensure_ascii=False), flush=True)
    # contact sheet: each scene near its end, and the middle of each transition
    tiles = []
    for i, s in enumerate(scenes):
        tiles.append(scene_frame(s, s["times"], s["dur"] * 0.92, C, stops).resize((480, 270)))
        if i + 1 < len(scenes):
            tiles.append(transition_frames(s, scenes[i + 1], C, stops)[int(TRANSITION * FPS * 0.5)].resize((480, 270)))
    sheet = Image.new("RGB", (4 * 486, math.ceil(len(tiles) / 4) * 276), "#cccccc")
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % 4) * 486, (i // 4) * 276))
    sheet.save(out / "sheet.png")
    if "--video" in sys.argv:
        parts = []
        for i, s in enumerate(scenes):
            mp3 = out / f"s{s['n']}.mp3"; mp3.write_bytes(s["audio"])
            frames = (scene_frame(s, s["times"], f / FPS, C, stops) for f in range(int(s["dur"] * FPS)))
            encode(frames, out / f"scene_{i}.mp4", mp3, s["dur"]); parts.append(out / f"scene_{i}.mp4")
            if i + 1 < len(scenes):
                encode(transition_frames(s, scenes[i + 1], C, stops), out / f"link_{i}.mp4", None, TRANSITION)
                parts.append(out / f"link_{i}.mp4")
            print("scene", i, "done", flush=True)
        (out / "parts.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
        subprocess.run([str(FFMPEG), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(out / "parts.txt"),
                        "-c", "copy", str(out / f"{name}_connected.mp4")], check=True)
        print("video done", flush=True)


if __name__ == "__main__":
    main()
