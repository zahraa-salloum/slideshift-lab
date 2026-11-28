"""Prototype: an animated explanation of one slide (a chart, a diagram or a small simulation).

One vision call per slide (Flash Lite): the model sees the slide picture and text and picks ONE
animation from a fixed catalogue, filling only labels and numbers from the slide. Code checks them
and draws the animation in the course colours as a looping GIF. Model decides what, code decides how.

Run: protovenv python -I explain_anim.py
"""
from __future__ import annotations

import base64
import io
import json
import math
import random
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import fpa4  # noqa: E402  (font, ease, mix, wrap, short, call_gemini, strings, on_slide)

font, ease, mix, wrap, short = fpa4.font, fpa4.ease, fpa4.mix, fpa4.wrap, fpa4.short
HERE = Path(__file__).parent
OUT = HERE / "explain"
RUNS = Path(r"c:\Users\cis\Desktop\Project-Agentic\slideshift-backend\data\runs")
DECKS = Path(r"c:\Users\cis\Desktop\Project-Agentic\slideshift-backend\data\decks")
W, H, FPS = 960, 540, 12
CASES = [("3bb09a4002a6", 8), ("3bb09a4002a6", 12), ("3bb09a4002a6", 16), ("3bb09a4002a6", 7),
         ("96a88d346a6e", 9), ("96a88d346a6e", 16), ("96a88d346a6e", 4)]

CATALOG = {
    "cycle": "steps that repeat in a loop (observe, reason, act; a lifecycle). 3 to 6 items. Optional center: "
             "what goes round the loop.",
    "flow": "steps in order from start to end, or an evolution from one thing to another. 2 to 5 items.",
    "stack": "levels from basic (item 1, bottom) to advanced (last, top). 3 to 6 items.",
    "compare": "two things side by side, rows of matching points. left, right, and 2 to 5 items "
               "(label = the left point, detail = the right point).",
    "bars": "numbers written on the slide for 2 to 6 things. Each item has value.",
    "particles": "a physics experiment where particles are fired at a target (the gold foil experiment): "
                 "params source, target; items = what happens to the particles (most pass, some deflect, a few "
                 "bounce back), 2 or 3 items in that order.",
    "atom": "atoms drawn from their particle counts (isotopes, a nucleus). 1 or 2 atoms in items: label, and "
            "params protons, neutrons, electrons as numbers written on the slide.",
}
SYSTEM = """You design ONE short looping animation that explains the concept of one lecture slide better
than the slide does. You see the slide picture and its text. Ask yourself: what is the idea, and which
animation from the catalogue makes it obvious? Prefer a simulation (particles, atom) when the slide is a
physical process; a cycle for loops; a flow for sequences; a stack for levels; compare for two sides;
bars only for numbers written on the slide.
Catalogue:
CATALOG
Rules: every label, detail and name uses words from the slide; a label at most 4 words, a detail at most
10 words; every number must be written on the slide; no new facts.
Return JSON {"type": "...", "title": "...", "why": "one sentence", "center": "", "left": "", "right": "",
"params": {}, "items": [{"label": "...", "detail": "...", "value": "", "params": {}}]}""".replace(
    "CATALOG", "\n".join(f"- {k}: {v}" for k, v in CATALOG.items()))
LIMITS = {"cycle": (3, 6), "flow": (2, 5), "stack": (3, 6), "compare": (2, 5), "bars": (2, 6), "particles": (2, 3),
          "atom": (1, 2)}


# ---------------------------------------------------------------- the slide and the call
def slide_of(run_id, n):
    run = json.loads((RUNS / run_id / "run.json").read_text(encoding="utf-8"))
    section = run["results"][0]["spec"]["sections"][n - 1]
    number = (section.get("source_slides") or [1])[0]
    picture = DECKS / run["deck_id"] / f"slide_{number}.png"
    deck = json.loads((DECKS / run["deck_id"] / "deck.json").read_text(encoding="utf-8"))
    own = " ".join(e.get("text") or "" for sl in deck["slides"] if sl["number"] in (section.get("source_slides") or [number])
                   for e in sl.get("elements") or [])
    text = " ".join(fpa4.strings(section)) + " " + own        # the lesson's words and the slide's own words
    return section, text, picture, run["theme"]


def ask(section, text, picture):
    img = Image.open(picture).convert("RGB")
    img.thumbnail((1024, 1024))
    buf = io.BytesIO(); img.save(buf, "JPEG", quality=85)
    content = [{"type": "text", "text": f"Slide: {section.get('heading')}\nText: {text[:1500]}"},
               {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}}]
    return fpa4.call_gemini(SYSTEM, content)


def check(spec, material):
    """Code checks what the model chose: a known type, item counts, words and numbers from the slide."""
    if not isinstance(spec, dict) or spec.get("type") not in LIMITS:
        return None, "unknown type"
    kind = spec["type"]
    lo, hi = LIMITS[kind]
    items = [i for i in spec.get("items") or [] if isinstance(i, dict) and str(i.get("label", "")).strip()]
    if not lo <= len(items) <= hi:
        return None, f"{len(items)} items for {kind}"
    nums = set(re.findall(r"\d+(?:/\d+)?(?:\.\d+)?", material)) | set(re.findall(r"\d+(?:\.\d+)?", material))
    out = []
    for i in items:
        label, detail = str(i["label"]).strip(), str(i.get("detail") or "").strip()
        if not fpa4.on_slide(label, material, 0.6):
            return None, f"label {label!r} not on the slide"
        if detail and not fpa4.on_slide(detail, material, 0.5):
            detail = ""
        item = {"label": label, "detail": detail}
        if kind == "bars":
            v = str(i.get("value", "")).strip().rstrip("%")
            if v not in nums or fpa4.number(v) is None:
                return None, f"value {v!r} not on the slide"
            item["value"] = fpa4.number(v)
            item["shown"] = v                  # drawn as written on the slide (1/2000, not 0.0005)
        if kind == "atom":
            p = i.get("params") or {}
            counts = {}
            for key in ("protons", "neutrons", "electrons"):
                value = str(p.get(key, "")).strip()
                # A neutral atom has as many electrons as protons: allowed even when not written.
                # A neutral atom has as many electrons as protons, and neutrons are the mass number
                # written on the slide minus the protons (hydrogen 1 has 0 neutrons).
                derived = (key == "electrons" and value == str(counts.get("protons"))) or (
                    key == "neutrons" and value.isdigit() and str(int(value) + counts.get("protons", -99)) in nums)
                if not value.isdigit() or not (value in nums or derived) or not 0 <= int(value) <= 30:
                    return None, f"{key} {value!r} not written on the slide"
                counts[key] = int(value)
            item["params"] = counts
        out.append(item)
    spec = {**spec, "items": out}
    for key in ("center", "left", "right", "title"):
        if spec.get(key) and not fpa4.on_slide(str(spec[key]), material, 0.6):
            spec[key] = ""
    if kind == "particles":
        params = spec.get("params") or {}
        spec["params"] = {k: str(params.get(k, "")) if fpa4.on_slide(str(params.get(k, "")), material, 0.6) else ""
                          for k in ("source", "target")}
    return spec, "kept"


# ---------------------------------------------------------------- drawing
class Art:
    def __init__(self, theme):
        self.P, self.A = theme["primary"], theme["accent"]
        self.ink, self.paper = "#2b2f36", "#FFFFFF"
        self.faint, self.soft = mix(self.P, "#ffffff", 0.9), mix(self.A, "#ffffff", 0.75)

    def base(self, title, caption=""):
        img = Image.new("RGB", (W, H), self.paper)
        d = ImageDraw.Draw(img)
        d.text((W / 2, 40), short(title, 9), font=font(30, True), fill=self.P, anchor="mm")
        if caption:
            lines = wrap(d, caption, W - 160, font(22))[:2]
            y = H - 34 - 28 * (len(lines) - 1)
            for line in lines:
                d.text((W / 2, y), line, font=font(22), fill=self.ink, anchor="mm"); y += 28
        return img, d


def caption_of(item):
    return f"{item['label']}: {item['detail']}" if item.get("detail") else item["label"]


def anim_cycle(spec, art):
    items = spec["items"]; n = len(items)
    cx, cy, rx, ry = W / 2, 285, 250, 140
    per = 2.2
    total = per * n * 2
    pts = [(cx + rx * math.cos(-math.pi / 2 + 2 * math.pi * i / n), cy + ry * math.sin(-math.pi / 2 + 2 * math.pi * i / n))
           for i in range(n)]
    for f in range(int(total * FPS)):
        t = f / FPS
        step = t / per
        k, frac = int(step) % n, step - int(step)
        arrive = ease(min(1, frac / 0.55))                       # the token moves, then waits on the node
        img, d = art.base(spec.get("title") or "", caption_of(items[k]) if frac > 0.55 else caption_of(items[k - 1]))
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=art.faint, width=8)
        for i in range(n):                                      # arrows along the loop
            a0 = -90 + 360 * i / n + 14
            d.arc((cx - rx, cy - ry, cx + rx, cy + ry), a0, a0 + 360 / n - 28, fill=art.soft, width=6)
            a1 = math.radians(a0 + 360 / n - 28)
            ex, ey = cx + rx * math.cos(a1), cy + ry * math.sin(a1)
            d.polygon([(ex + 10 * math.cos(a1 + 1.9), ey + 10 * math.sin(a1 + 1.9)),
                       (ex + 14 * math.cos(a1 + math.pi / 2), ey + 14 * math.sin(a1 + math.pi / 2)),
                       (ex + 10 * math.cos(a1 + 1.25), ey + 10 * math.sin(a1 + 1.25))], fill=art.soft)
        if spec.get("center"):
            d.ellipse((cx - 85, cy - 45, cx + 85, cy + 45), fill=art.faint)
            for j, line in enumerate(wrap(d, spec["center"], 150, font(22, True))[:2]):
                d.text((cx, cy - 11 + j * 26), line, font=font(22, True), fill=art.P, anchor="mm")
        for i, ((x, y), item) in enumerate(zip(pts, items)):
            on = i == k and frac > 0.55
            r = 44 + (6 * math.sin(min(1, (frac - 0.55) / 0.45) * math.pi) if on else 0)
            d.ellipse((x - r, y - r, x + r, y + r), fill=art.P if on else art.paper, outline=art.P, width=4)
            d.text((x, y), str(i + 1), font=font(26, True), fill=art.paper if on else art.P, anchor="mm")
            # Labels sit beside their node (top and bottom nodes too: never on the title or caption),
            # wrapped, and kept inside the frame.
            left_side = x < cx - 5
            f_lab = font(20, True)
            lines = wrap(d, short(item["label"], 4), 190, f_lab)[:2]
            width = max(d.textlength(line, font=f_lab) for line in lines)
            if left_side:
                lx = max(x - r - 12, 12 + width)
                anchor = "rm"
            else:
                lx = min(x + r + 12, W - 12 - width)
                anchor = "lm"
            for j, line in enumerate(lines):
                d.text((lx, y + (j - (len(lines) - 1) / 2) * 24), line, font=f_lab,
                       fill=art.P if on else art.ink, anchor=anchor)
        a = math.radians(-90 + 360 * ((k - 1) % n + arrive) / n) if frac <= 0.55 else math.radians(-90 + 360 * k / n)
        tx, ty = cx + rx * math.cos(a), cy + ry * math.sin(a)
        d.ellipse((tx - 13, ty - 13, tx + 13, ty + 13), fill=art.A)
        yield img


def anim_flow(spec, art):
    items = spec["items"]; n = len(items)
    gap = 40
    bw = (W - 80 - gap * (n - 1)) / n
    per = 2.0
    total = per * (n + 1.5)
    for f in range(int(total * FPS)):
        t = f / FPS
        pos = min(n - 1 + 0.999, t / per)
        k = int(pos)
        img, d = art.base(spec.get("title") or "", caption_of(items[min(k, n - 1)]))
        cy = 250
        for i, item in enumerate(items):
            x0 = 40 + i * (bw + gap)
            on, done = i == k, i < k
            fill = art.P if on else art.faint if done else art.paper
            d.rounded_rectangle((x0, cy - 85, x0 + bw, cy + 85), 18, fill=fill, outline=art.P, width=3)
            for j, line in enumerate(wrap(d, item["label"], bw - 24, font(22, True))[:3]):
                d.text((x0 + bw / 2, cy - 22 + j * 28), line, font=font(22, True), fill=art.paper if on else art.P, anchor="mm")
            if i < n - 1:
                ax = x0 + bw + 6
                d.line([(ax, cy), (ax + gap - 14, cy)], fill=art.soft, width=5)
                d.polygon([(ax + gap - 14, cy - 8), (ax + gap - 4, cy), (ax + gap - 14, cy + 8)], fill=art.soft)
        frac = pos - k
        if k < n - 1 and frac > 0.6:                            # the token travels to the next step
            kk = ease((frac - 0.6) / 0.4)
            x = 40 + k * (bw + gap) + bw / 2 + (bw + gap) * kk
            d.ellipse((x - 12, cy + 100, x + 12, cy + 124), fill=art.A)
        yield img


def anim_stack(spec, art):
    items = spec["items"]; n = len(items)
    per = 1.6
    total = per * n + 3
    row = 330 / n
    for f in range(int(total * FPS)):
        t = f / FPS
        img, d = art.base(spec.get("title") or "", caption_of(items[min(n - 1, int(t / per))]))
        for i, item in enumerate(items):
            k = ease((t - i * per) / 0.6)
            if k <= 0:
                continue
            y1 = 430 - i * row
            x0 = 50 + i * 35
            x1 = x0 + 360 + (n - 1 - i) * 20
            drop = -50 * (1 - k)
            col = mix(art.faint, art.P, 0.15 + 0.85 * i / max(1, n - 1))
            d.rounded_rectangle((x0, y1 - row + 8 + drop, x1, y1 + drop), 12, fill=mix("#ffffff", col, k))
            light = i / max(1, n - 1) > 0.45
            d.text((x0 + 20, y1 - row / 2 + 4 + drop), short(item["label"], 4), font=font(22, True),
                   fill=mix("#ffffff", "#ffffff" if light else art.P, k), anchor="lm")
            if item.get("detail"):
                lines = wrap(d, short(item["detail"], 10), W - x1 - 40, font(17))[:2]
                for j, line in enumerate(lines):
                    d.text((x1 + 18, y1 - row / 2 + 4 + drop + (j - (len(lines) - 1) / 2) * 21), line,
                           font=font(17), fill=mix("#ffffff", art.ink, k), anchor="lm")
        if t > per * n:                                          # complexity grows: an arrow climbs the stack
            k = ease((t - per * n) / 1.4)
            d.line([(80, 430), (80, 430 - 330 * k)], fill=art.A, width=7)
            if k > 0.95:
                d.polygon([(68, 108), (80, 88), (92, 108)], fill=art.A)
        yield img


def anim_compare(spec, art):
    items = spec["items"]; n = len(items)
    per = 1.8
    total = per * n + 2.5
    row = min(80, 330 / n)
    for f in range(int(total * FPS)):
        t = f / FPS
        k_all = min(n - 1, int(t / per))
        img, d = art.base(spec.get("title") or "", caption_of(items[k_all]))
        for x, name, col in ((250, spec.get("left") or "", art.P), (710, spec.get("right") or "", art.A)):
            if name:
                w = d.textlength(name, font=font(24, True)) + 40
                d.rounded_rectangle((x - w / 2, 85, x + w / 2, 125), 20, fill=col)
                d.text((x, 105), name, font=font(24, True), fill="white", anchor="mm")
        for i, item in enumerate(items):
            k = ease((t - i * per) / 0.6)
            if k <= 0:
                continue
            y = 145 + i * row
            for x, text, sign in ((250, item["label"], -1), (710, item.get("detail") or "", 1)):
                off = 30 * (1 - k) * sign
                d.rounded_rectangle((x - 200 + off, y, x + 200 + off, y + row - 12), 12,
                                    fill=mix("#ffffff", art.faint, k), outline=mix("#ffffff", art.P, k), width=2)
                d.text((x + off, y + (row - 12) / 2), short(text, 7), font=font(20, True), fill=mix("#ffffff", art.ink, k), anchor="mm")
            if k > 0.8:
                d.line([(455, y + (row - 12) / 2), (505, y + (row - 12) / 2)], fill=art.A, width=4)
        yield img


def anim_bars(spec, art):
    items = spec["items"]; n = len(items)
    top = max(i["value"] for i in items) or 1
    per = 1.3
    total = per * n + 2.5
    for f in range(int(total * FPS)):
        t = f / FPS
        img, d = art.base(spec.get("title") or "", caption_of(items[min(n - 1, int(t / per))]))
        bw = 560 / n
        for i, item in enumerate(items):
            k = ease((t - i * per) / 0.9)
            x0 = 200 + i * bw + bw * 0.15
            x1 = x0 + bw * 0.7
            hgt = 300 * max(item["value"] / top, 0.01) * k
            d.rectangle((x0, 420 - hgt, x1, 420), fill=art.P if i % 2 == 0 else art.A)
            d.text(((x0 + x1) / 2, 440), short(item["label"], 3), font=font(18, True), fill=art.ink, anchor="mm")
            if k > 0.9:
                value = f"{item['value']:g}"
                d.text(((x0 + x1) / 2, 410 - hgt), value, font=font(20, True), fill=art.P, anchor="mb")
        d.line([(180, 420), (800, 420)], fill=art.ink, width=2)
        yield img


def anim_particles(spec, art):
    """The gold foil experiment as a simulation: particles leave the source, most pass the foil, some are
    deflected near the nucleus, a few bounce back. Captions follow what is happening."""
    items = spec["items"]; params = spec.get("params") or {}
    rng = random.Random(7)
    sx, fx = 120, 520                       # source and foil
    shots = []
    for i in range(70):
        y = 270 + rng.uniform(-90, 90)
        fate = 0 if rng.random() < 0.8 else 1 if rng.random() < 0.85 else 2
        if abs(y - 270) < 10:
            fate = 2
        shots.append((i * 0.12, y, fate, rng.uniform(-1, 1)))
    total = 70 * 0.12 + 2.5
    for f in range(int(total * FPS)):
        t = f / FPS
        recent = [s for s in shots if 0 < t - s[0] < 2.6]
        show = max((s[2] for s in recent), default=0) if recent else 0
        fate_now = 2 if any(s[2] == 2 and 0.9 < t - s[0] < 2.2 for s in recent) else \
            1 if any(s[2] == 1 and 0.9 < t - s[0] < 2.0 for s in recent) else 0
        img, d = art.base(spec.get("title") or "", caption_of(items[min(fate_now, len(items) - 1)]))
        d.rounded_rectangle((40, 230, sx, 310), 10, fill=art.P)
        if params.get("source"):
            d.text((80, 330), short(params["source"], 3), font=font(16, True), fill=art.P, anchor="mt")
        d.rectangle((fx - 4, 140, fx + 4, 400), fill="#d4a017")
        d.ellipse((fx - 5, 265, fx + 5, 275), fill=art.P)       # the nucleus, tiny
        if params.get("target"):
            d.text((fx, 410), short(params["target"], 3), font=font(16, True), fill="#8a6d0b", anchor="mt")
        d.arc((fx - 330, 100, fx + 330, 440), -70, 70, fill=art.faint, width=6)   # the screen
        for start, y, fate, spin in shots:
            age = t - start
            if not 0 < age < 2.6:
                continue
            speed = 260
            x = sx + age * speed
            yy = y
            if x > fx:
                after = (x - fx)
                if fate == 1:
                    yy = y + spin * after * 0.45
                elif fate == 2:
                    x = fx - after
                    yy = y + spin * after * 0.3
            if not (0 < x < W and 70 < yy < 470):
                continue
            d.ellipse((x - 6, yy - 6, x + 6, yy + 6), fill=art.A if fate else art.soft)
        yield img


def anim_atom(spec, art):
    items = spec["items"]
    total = 9.0
    rng = random.Random(3)
    for f in range(int(total * FPS)):
        t = f / FPS
        img, d = art.base(spec.get("title") or "", " | ".join(
            f"{i['label']}: {i['params']['protons']} protons, {i['params']['neutrons']} neutrons" for i in items))
        centers = [W / 2] if len(items) == 1 else [W / 4 + 20, 3 * W / 4 - 20]
        for cx, item in zip(centers, items):
            cy = 270
            p, nn, e = item["params"]["protons"], item["params"]["neutrons"], item["params"]["electrons"]
            parts = ["p"] * p + ["n"] * nn
            rng2 = random.Random(len(parts))
            rng2.shuffle(parts)
            shown = int(len(parts) * ease(t / 3.0))
            rad = 14 + 5.5 * math.sqrt(len(parts))
            for j, kind in enumerate(parts[:shown]):
                a = j * 2.399
                r = rad * math.sqrt((j + 0.5) / max(1, len(parts)))
                x, y = cx + r * math.cos(a), cy + r * math.sin(a)
                d.ellipse((x - 11, y - 11, x + 11, y + 11), fill=art.P if kind == "p" else "#9aa0a8", outline="white")
            shells = [min(e, 2)] + ([e - 2] if e > 2 else [])
            for s, count in enumerate(shells):
                R = 95 + s * 45
                d.ellipse((cx - R, cy - R * 0.8, cx + R, cy + R * 0.8), outline=art.faint, width=3)
                if t > 3.0:
                    for q in range(count):
                        a = (t - 3) * (1.6 - 0.4 * s) + 2 * math.pi * q / max(1, count)
                        x, y = cx + R * math.cos(a), cy + R * 0.8 * math.sin(a)
                        d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=art.A)
            d.text((cx, 400), item["label"], font=font(24, True), fill=art.P, anchor="mm")
        # legend
        for j, (name, col) in enumerate((("proton", art.P), ("neutron", "#9aa0a8"), ("electron", art.A))):
            d.ellipse((W - 170, 90 + j * 26, W - 156, 104 + j * 26), fill=col)
            d.text((W - 148, 97 + j * 26), name, font=font(16), fill=art.ink, anchor="lm")
        yield img


DRAW = {"cycle": anim_cycle, "flow": anim_flow, "stack": anim_stack, "compare": anim_compare, "bars": anim_bars,
        "particles": anim_particles, "atom": anim_atom}


def to_gif(frames, path):
    frames = list(frames)
    sample = Image.new("RGB", (W, H * 3))
    for i, f in enumerate((frames[0], frames[len(frames) // 2], frames[-1])):
        sample.paste(f, (0, i * H))
    pal = sample.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    q[0].save(path, save_all=True, append_images=q[1:], duration=round(1000 / FPS), loop=0, disposal=1)
    return frames


def main():
    OUT.mkdir(exist_ok=True)
    report, sheet_tiles = [], []
    for run_id, n in CASES:
        section, text, picture, theme = slide_of(run_id, n)
        cache = OUT / f"{run_id}_{n}.json"
        if cache.is_file():
            spec, usage = json.loads(cache.read_text(encoding="utf-8"))
        else:
            spec, usage = ask(section, text, picture)
            cache.write_text(json.dumps([spec, usage], ensure_ascii=False, indent=1), encoding="utf-8")
        material = text + " " + str(section.get("heading"))
        kept, why = check(spec, material)
        line = {"slide": f"{run_id} section {n}", "heading": section.get("heading"), "type": spec.get("type"),
                "why_model": spec.get("why"), "check": why, "tokens": usage}
        print(json.dumps(line, ensure_ascii=False)[:400], flush=True)
        report.append(line)
        if not kept:
            continue
        kept["title"] = kept.get("title") or section.get("heading")
        frames = to_gif(DRAW[kept["type"]](kept, Art(theme)), OUT / f"{run_id}_{n}_{kept['type']}.gif")
        tile = frames[int(len(frames) * 0.6)].resize((480, 270))
        sheet_tiles.append(tile)
    (OUT / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    sheet = Image.new("RGB", (2 * 486, math.ceil(len(sheet_tiles) / 2) * 276), "#ccc")
    for i, tile in enumerate(sheet_tiles):
        sheet.paste(tile, ((i % 2) * 486, (i // 2) * 276))
    sheet.save(OUT / "sheet.png")


if __name__ == "__main__":
    main()
