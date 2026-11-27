"""Prototype round 2: find a picture, judge it, cut it out, add a chart from the book, animate.

* One cheap planning call (Gemini Flash Lite) per chapter: a search phrase, what a right picture
  shows, and a chart proposal. Every chart number is checked against the book text.
* Find: Wikimedia Commons (free) plus the book's own figures.
* Judge (discriminative, local CLIP): what kind of picture it is (diagram, chart, photo, cartoon,
  badge, text, table, render) and how well it matches; wrong kinds and weak matches are refused.
* Cut out: plain backgrounds keyed out, other backgrounds removed with rembg (local), trimmed.
* Animate: picture + chart or points built step by step. Video: steps on the voice. Slide: silent.

Run: protovenv python -I fpa2.py [--video] [--slides 4,17]
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = Path(__file__).parent
RUN = Path(r"c:\Users\cis\Desktop\Project-Agentic\slideshift-backend\data\runs\96a88d346a6e")
BACKEND_ENV = Path(r"c:\Users\cis\Desktop\Project-Agentic\slideshift-backend\.env")
OUT = HERE / "fpa2"
CACHE = HERE / "fpa" / "cache"
FFMPEG = Path.home() / "tools/ffmpeg/ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe"
W, H, FPS = 1280, 720, 15
PAPER, INK, PRIMARY, ACCENT, SOFT, FAINT = "#FFFFFF", "#1d2530", "#232F3B", "#6463EF", "#ECECFD", "#E6E8EE"
SERIES = [ACCENT, "#232F3B", "#9C9BF5", "#5B6675"]
UA = {"User-Agent": "SlideShiftPrototype/0.2 (university course project; educational diagrams)"}
OK_LICENCES = ("cc0", "public domain", "pd", "cc by", "cc-by")
STOP = set("the a an of and or to in on at for with is are was were be this that these those it its as by from "
           "we our you your they their here there which what how when has have had can will also into than then "
           "notes state shows showing called very most some each one two three diagram figure".split())
KINDS = {"diagram": "a clean labelled scientific diagram on a plain background",
         "illustration": "a simple flat educational illustration of particles",
         "chart": "a chart or graph with axes",
         "photo": "a photograph of a real place or object",
         "cartoon": "a cartoon or comic with characters",
         "badge": "a logo, badge, patch or emblem",
         "text": "a page of text, a sign or a plaque",
         "table": "a table or a periodic table grid",
         "render": "a 3D rendering of a crystal lattice of many coloured balls"}
GOOD_KINDS = ("diagram", "illustration", "chart")


def font(size, bold=False):
    return ImageFont.truetype("C:/Windows/Fonts/" + ("segoeuib.ttf" if bold else "segoeui.ttf"), size)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- the run
def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            if k not in ("figures", "component", "id"):
                yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


def load():
    html = (RUN / "chapters/ch01/video.html").read_text(encoding="utf-8")
    def js(name):
        start = html.find(name) + len(name)
        return json.JSONDecoder().raw_decode(html[start:])[0]
    timings, data, figures = js("window.TIMINGS = "), js("const SS_DATA = "), js("SS_FIGURES = ")
    script = json.loads((RUN / "chapters/ch01/script.json").read_text(encoding="utf-8"))
    run = json.loads((RUN / "run.json").read_text(encoding="utf-8"))
    sections = run["results"][0]["spec"]["sections"]
    beats = []
    for n, (meta, line) in enumerate(zip(data["beats"], script), 1):
        t = timings[f"b{n}"]
        k = line["section"]
        section = sections[k - 1] if k >= 1 else {"heading": "Atoms and nuclear physics", "items": []}
        beats.append({"n": n, "title": section["heading"] if k >= 1 else "Atoms and Nuclear Physics",
                      "section": section, "say": re.sub(r"\[\[\w+\]\]", "", line["say"]),
                      "dur": t["dur"], "cues": t["cues"], "audio": base64.b64decode(t["src"].split(",", 1)[1])})
    for b in beats:
        b["source"] = " ".join(strings(b["section"])) + " " + b["say"]
    return beats, figures


# ---------------------------------------------------------------- one planning call
SYSTEM = """You plan pictures for an educational video. For each section you get its heading and book text.
Return JSON {"sections": {"<n>": {"search": "...", "looks_like": "...", "chart": null or {...}}}}.
search: 3 to 6 words to find a REAL labelled diagram of the section's main idea on Wikimedia Commons
  (for example "Rutherford gold foil experiment diagram", "carbon 12 carbon 14 isotopes nucleus").
  Name the concrete physical thing, never abstract words like "evidence" or "conclusions".
looks_like: one sentence saying what a correct diagram shows.
chart: REQUIRED whenever the text gives two or more numbers about different things (masses, charges, counts of
  protons and neutrons of isotopes, percentages, years). Otherwise null. Either
  {"type": "bars", "title": "...", "unit": "...", "items": [{"label": "...", "value": "<number exactly as written in the text>"}]}
  or {"type": "dots", "title": "...", "items": [{"label": "...", "groups": [{"name": "...", "count": <int>}]}]}
  (dots: counts of particles, for example protons and neutrons of an isotope). Use ONLY numbers written in the text."""


def plan(beats):
    path = OUT / "plan.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    env = dict(line.split("=", 1) for line in BACKEND_ENV.read_text(encoding="utf-8").splitlines()
               if "=" in line and not line.startswith("#"))
    model = env.get("SLIDESHIFT_PIPELINE_MODEL", "models/gemini-3.5-flash-lite").strip()
    user = "\n\n".join(f"Section {b['n']}: {b['title']}\nText: {b['source'][:700]}" for b in beats)
    reply = httpx.post("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                       headers={"Authorization": "Bearer " + env["GEMINI_API_KEY"].strip()},
                       json={"model": model, "temperature": 0.2, "response_format": {"type": "json_object"},
                             "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]},
                       timeout=120)
    reply.raise_for_status()
    body = reply.json()
    usage = body.get("usage", {})
    result = {"plan": json.loads(body["choices"][0]["message"]["content"])["sections"], "usage": usage}
    path.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    return result


def number(text):
    text = str(text).strip().replace("−", "-").replace("–", "-")
    try:
        return float(Fraction(text))
    except (ValueError, ZeroDivisionError):
        return None


def table_chart(section):
    """A table whose column holds numbers for every row becomes bars, by code, from the book itself."""
    rows = section.get("rows") or []
    if len(rows) < 2:
        return None
    for col in range(1, max(len(r) for r in rows)):
        cells = [r[col].strip() if col < len(r) else "" for r in rows]
        if all(number(c) is not None for c in cells):
            return {"type": "bars", "title": "Relative mass" if "mass" in json.dumps(section).lower() or col == 1 else "Values",
                    "unit": "", "items": [{"label": r[0].replace(chr(10), " "), "value": c} for r, c in zip(rows, cells)]}
    return None


def check_chart(chart, source):
    """Keep a chart only when every number in it is written in the book text."""
    if not isinstance(chart, dict) or chart.get("type") not in ("bars", "dots"):
        return None, "no chart"
    written = set(re.findall(r"\d+(?:/\d+)?(?:\.\d+)?", source))
    items = chart.get("items") or []
    if not 2 <= len(items) <= 6:
        return None, "needs 2 to 6 items"
    if chart["type"] == "bars":
        for item in items:
            if str(item.get("value")).strip() not in written or number(item.get("value")) is None:
                return None, f"value {item.get('value')!r} is not in the book"
    else:
        for item in items:
            for g in item.get("groups") or []:
                if str(g.get("count")) not in written or not 0 < int(g.get("count", 0)) <= 40:
                    return None, f"count {g.get('count')!r} is not in the book"
    return chart, "kept"


# ---------------------------------------------------------------- find
def commons(query, limit=12):
    key = CACHE / ("q_" + hashlib.sha1(query.encode()).hexdigest()[:16] + ".json")
    if key.is_file():
        return json.loads(key.read_text(encoding="utf-8"))
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
              "gsrsearch": f"{query} filetype:bitmap|drawing", "gsrlimit": limit,
              "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1280}
    import time
    reply = {}
    for wait in (0, 3, 8):
        time.sleep(wait)
        try:
            reply = httpx.get("https://commons.wikimedia.org/w/api.php", params=params, headers=UA, timeout=30).json()
            break
        except Exception:
            reply = {}
    if not reply:
        return []
    found = []
    for page in (reply.get("query", {}).get("pages", {}) or {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        clean = lambda v: re.sub(r"\s+", " ", re.sub("<[^>]+>", "", v)).strip()
        found.append({"title": page["title"], "thumb": info.get("thumburl"), "w": info.get("width", 0),
                      "h": info.get("height", 0), "licence": clean(meta.get("LicenseShortName", {}).get("value", "")),
                      "artist": clean(meta.get("Artist", {}).get("value", ""))[:50], "page": info.get("descriptionurl")})
    key.write_text(json.dumps(found), encoding="utf-8")
    return found


def usable(c):
    lic = c["licence"].lower()
    return (c["thumb"] and any(lic.startswith(x) for x in OK_LICENCES) and "nc" not in lic and "nd" not in lic
            and c["w"] >= 300 and c["h"] >= 200 and 0.4 < c["w"] / max(1, c["h"]) < 2.8)


def fetch(url):
    key = CACHE / ("i_" + hashlib.sha1(url.encode()).hexdigest()[:16] + ".png")
    if not key.is_file():
        data = httpx.get(url, headers=UA, timeout=60, follow_redirects=True).content
        Image.open(io.BytesIO(data)).convert("RGBA").save(key)
    return Image.open(key).convert("RGBA")


def flat(picture):
    base = Image.new("RGB", picture.size, "white")
    base.paste(picture, mask=picture.split()[3])
    return base


# ---------------------------------------------------------------- judge (discriminative)
class Judge:
    def __init__(self):
        from fastembed import ImageEmbedding, TextEmbedding
        from rapidocr_onnxruntime import RapidOCR
        self.image = ImageEmbedding("Qdrant/clip-ViT-B-32-vision")
        self.text = TextEmbedding("Qdrant/clip-ViT-B-32-text")
        self.ocr = RapidOCR()
        self.kinds = self._texts(list(KINDS.values()))

    def _texts(self, texts):
        v = np.array(list(self.text.embed(texts)))
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def _images(self, pictures):
        paths = []
        for i, p in enumerate(pictures):
            path = CACHE / f"_judge_{i}.png"
            flat(p).save(path)
            paths.append(str(path))
        v = np.array(list(self.image.embed(paths)))
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def judge(self, pictures, looks_like):
        """For each picture: kind probabilities, its kind, and the match with what it should show."""
        v = self._images(pictures)
        want = self._texts(["a diagram of " + looks_like])[0]
        logits = 100 * v @ self.kinds.T
        probs = np.exp(logits - logits.max(axis=1, keepdims=True))
        probs /= probs.sum(axis=1, keepdims=True)
        names = list(KINDS)
        out = []
        for row, match in zip(probs, v @ want):
            kind = names[int(row.argmax())]
            good = float(sum(row[names.index(k)] for k in GOOD_KINDS))
            out.append({"kind": kind, "good": round(good, 2), "match": round(float(match), 3)})
        return out

    def words(self, picture):
        result, _ = self.ocr(np.array(flat(picture)))
        return [{"text": t, "box": (min(p[0] for p in b), min(p[1] for p in b), max(p[0] for p in b), max(p[1] for p in b))}
                for b, t, c in (result or []) if float(c) >= 0.6]


MATCH_MIN, GOOD_MIN = 0.255, 0.5


def choose(beat, entry, judge, book_figures):
    looks = entry.get("looks_like") or beat["title"]
    tried = []
    figs = beat["section"].get("figures") or []
    if figs and figs[0] in book_figures:            # the lecturer's own figure comes first, always right
        data = base64.b64decode(book_figures[figs[0]].split(",", 1)[1])
        return {"picture": Image.open(io.BytesIO(data)).convert("RGBA"), "source": "book figure",
                "credit": "Figure from the lecture notes"}, tried
    queries = [entry.get("search") or beat["title"], (entry.get("search") or beat["title"]) + " diagram"]
    cands, seen = [], set()
    for q in queries:
        for c in commons(q):
            if usable(c) and c["title"] not in seen:
                seen.add(c["title"]); cands.append(c)
    pairs = []
    for c in cands[:14]:
        try:
            pairs.append((c, fetch(c["thumb"])))
        except Exception:
            pass
    if not pairs:
        return None, tried
    verdicts = judge.judge([p for _, p in pairs], looks)
    best = None
    for (c, p), v in zip(pairs, verdicts):
        about = set(re.findall(r"[a-z]{4,}", (c["title"]).lower()))
        wanted = {w[:5] for w in re.findall(r"[a-z]{4,}", " ".join(queries[:1]).lower()) if w not in ("diagram", "model")}
        named = any(a[:5] in wanted for a in about)
        v = {**v, "named": named}
        ok = v["kind"] in GOOD_KINDS and v["good"] >= GOOD_MIN and v["match"] >= MATCH_MIN and named
        tried.append({"title": c["title"], **v, "accepted": ok})
        if ok and (best is None or v["match"] + 0.03 * v["good"] > best[0]):
            best = (v["match"] + 0.03 * v["good"], c, p, v)
    if not best:
        return None, tried
    _, c, p, v = best
    return {"picture": p, "source": "Wikimedia Commons", "verdict": v, "title": c["title"], "page": c["page"],
            "credit": f"{c['artist'] or 'Wikimedia Commons'} · {c['licence']} · Wikimedia Commons"}, tried


# ---------------------------------------------------------------- cut out and enhance
def cutout(picture):
    """Remove the background: key out a plain border colour, else rembg. Trim, sharpen a little."""
    rgba = picture.convert("RGBA")
    arr = np.array(rgba).astype(int)
    alpha = arr[..., 3]
    if (alpha < 20).mean() > 0.05:                 # already transparent (an SVG drawing)
        out = rgba
    else:
        border = np.concatenate([arr[0, :, :3], arr[-1, :, :3], arr[:, 0, :3], arr[:, -1, :3]])
        colour = np.median(border, axis=0)
        plain = (np.abs(border - colour).sum(axis=1) < 40).mean()
        if plain > 0.85:
            mask = Image.fromarray(((np.abs(arr[..., :3] - colour).sum(axis=2) < 40) * 255).astype("uint8"))
            # only the background joined to the border goes, not white inside the drawing
            seed = Image.new("L", mask.size, 0)
            filled = mask.copy()
            ImageDraw.floodfill(filled, (0, 0), 128, thresh=0)
            for xy in [(mask.width - 1, 0), (0, mask.height - 1), (mask.width - 1, mask.height - 1)]:
                if filled.getpixel(xy) == 255:
                    ImageDraw.floodfill(filled, xy, 128, thresh=0)
            bg = np.array(filled) == 128
            arr[..., 3] = np.where(bg, 0, 255)
            out = Image.fromarray(arr.astype("uint8"), "RGBA")
            out.putalpha(out.split()[3].filter(ImageFilter.GaussianBlur(0.8)))
        else:
            from rembg import remove
            out = remove(rgba)
    box = out.split()[3].point(lambda a: 255 if a > 16 else 0).getbbox()
    if box:
        out = out.crop(box)
    rgb = out.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
    rgb.putalpha(out.split()[3])
    return rgb


# ---------------------------------------------------------------- drawing
def wrap(d, text, width, f):
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if d.textlength(trial, font=f) <= width:
            line = trial
        else:
            lines.append(line); line = word
    return lines + ([line] if line else [])


def short(text, words=14):
    parts = text.split()
    return " ".join(parts[:words]) + ("…" if len(parts) > words else "")


def points_of(section):
    items = [i.get("text", "") if isinstance(i, dict) else str(i) for i in section.get("items") or []]
    if not items and section.get("text"):
        items = [x.strip() for x in re.split(r"(?<=[.!?])\s+", section["text"].replace(chr(10), " ")) if len(x.split()) > 3]
    if not items and section.get("rows"):
        items = [" → ".join(c.replace("\n", " ") for c in r) for r in section["rows"]]
    return [short(i) for i in items if i.strip()][:4]


def draw_chart(img, chart, box, k_steps):
    """Bars that grow, or dots that fill, one item per step (k_steps: progress per item 0..1)."""
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    d.text((x0, y0), chart.get("title", ""), font=font(26, True), fill=PRIMARY)
    items = chart["items"]
    top = y0 + 56
    row = min(86, (y1 - top) / len(items))
    if chart["type"] == "bars":
        values = [number(i["value"]) for i in items]
        biggest = max(values) or 1
        for i, (item, v) in enumerate(zip(items, values)):
            k = k_steps[i] if i < len(k_steps) else 0
            if k <= 0:
                continue
            y = top + i * row
            d.text((x0, y), item["label"], font=font(21), fill=INK)
            full = (x1 - x0 - 110) * max(v / biggest, 0.012)
            d.rounded_rectangle((x0, y + 30, x0 + max(6, full * ease(k)), y + 58), 8, fill=SERIES[i % len(SERIES)])
            if k > 0.9:
                d.text((x0 + full + 12, y + 44), f"{item['value']} {chart.get('unit', '')}".strip(), font=font(21, True),
                       fill=PRIMARY, anchor="lm")
    else:
        names = []
        for item in items:
            for g in item["groups"]:
                if g["name"] not in names:
                    names.append(g["name"])
        for i, item in enumerate(items):
            k = k_steps[i] if i < len(k_steps) else 0
            if k <= 0:
                continue
            y = top + i * (row + 10)
            d.text((x0, y), item["label"], font=font(22, True), fill=INK)
            dots = [(names.index(g["name"]), n) for g in item["groups"] for n in range(int(g["count"]))]
            shown = int(len(dots) * ease(k) + 0.5)
            for j, (colour, _) in enumerate(dots[:shown]):
                cx, cy = x0 + 14 + (j % 16) * 27, y + 46 + (j // 16) * 27
                d.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=SERIES[colour % len(SERIES)])
            if k > 0.9:
                text = ", ".join(f"{g['count']} {g['name']}" for g in item["groups"])
                d.text((x0, y + 46 + (len(dots) - 1) // 16 * 27 + 22), text, font=font(18), fill="#5B6675")
        ly = y1 - 10
        for j, name in enumerate(names):
            d.ellipse((x0 + j * 170, ly - 9, x0 + j * 170 + 18, ly + 9), fill=SERIES[j % len(SERIES)])
            d.text((x0 + j * 170 + 26, ly), name, font=font(18), fill=INK, anchor="lm")


def draw_points(img, points, box, k_steps):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    y = y0
    for i, p in enumerate(points):
        k = k_steps[i] if i < len(k_steps) else 0
        if k <= 0:
            continue
        shift = 18 * (1 - ease(k))
        d.ellipse((x0 + shift, y + 11, x0 + 14 + shift, y + 25), fill=ACCENT)
        for j, line in enumerate(wrap(d, p, x1 - x0 - 34, font(25))):
            d.text((x0 + 30 + shift, y + j * 34), line, font=font(25), fill=INK)
        y += 34 * len(wrap(d, p, x1 - x0 - 34, font(25))) + 22


def scene(beat):
    """The parts of a scene and their order: picture, then each chart item or point."""
    parts = []
    if beat.get("pick"):
        parts.append(("picture", 0))
    chart = beat.get("chart")
    if chart:
        parts += [("chart", i) for i in range(len(chart["items"]))]
    else:
        parts += [("point", i) for i in range(len(beat["points"]))]
    return parts


def layout(beat):
    has_pic, has_side = bool(beat.get("pick")), bool(beat.get("chart") or beat["points"])
    if has_pic and has_side:
        return (40, 120, 680, 640), (720, 140, 1240, 620)
    if has_pic:
        return (140, 120, 1140, 650), None
    return None, (200, 150, 1080, 640)


def frame(beat, times, t, silent=False):
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((28, 22, 146, 50), 14, fill=PRIMARY)
    d.text((87, 36), "CHAPTER 01", font=font(15, True), fill="white", anchor="mm")
    k = ease(t / 0.5)
    d.text((W / 2, 78 - 10 * (1 - k)), beat["title"], font=font(36, True), fill=PRIMARY, anchor="mm")
    pic_box, side_box = layout(beat)
    parts = scene(beat)
    progress = {p: ease((t - s) / 0.7) for p, s in zip(parts, times)}
    if beat.get("pick") and pic_box:
        cut = beat["cut"]
        bw, bh = pic_box[2] - pic_box[0], pic_box[3] - pic_box[1]
        s = min(bw / cut.width, bh / cut.height, 2.0)
        kk = progress[("picture", 0)]
        size = (max(1, int(cut.width * s * (0.92 + 0.08 * kk))), max(1, int(cut.height * s * (0.92 + 0.08 * kk))))
        pic = cut.resize(size, Image.LANCZOS)
        x = pic_box[0] + (bw - size[0]) // 2
        y = pic_box[1] + (bh - size[1]) // 2 + int(14 * (1 - kk))
        shadow = Image.new("RGBA", size, (35, 47, 59, 0))
        shadow.putalpha(pic.split()[3].point(lambda a: int(a * 0.18 * kk)).filter(ImageFilter.GaussianBlur(10)))
        img.paste(shadow, (x + 8, y + 12), shadow)
        a = pic.split()[3].point(lambda v: int(v * kk))
        img.paste(pic.convert("RGB"), (x, y), a)
        credit = beat["pick"]["credit"]
        ImageDraw.Draw(img).text((W - 24, H - 18), credit[:120], font=font(13), fill="#8a8f99", anchor="rm")
    if side_box:
        if beat.get("chart"):
            draw_chart(img, beat["chart"], side_box, [progress.get(("chart", i), 0) for i in range(len(beat["chart"]["items"]))])
        else:
            draw_points(img, beat["points"], side_box, [progress.get(("point", i), 0) for i in range(len(beat["points"]))])
    if not silent:
        for start, text, end in beat["cues"]:
            if start <= t < end + 0.15:
                text = text.replace("AI added · ", "")
                w = d.textlength(text, font=font(22))
                d.rounded_rectangle((W / 2 - w / 2 - 14, H - 76, W / 2 + w / 2 + 14, H - 40), 12, fill=PRIMARY)
                d.text((W / 2, H - 58), text, font=font(22), fill="white", anchor="mm")
    d.rectangle((28, H - 8, 28 + (W - 56) * min(1, t / beat["dur"]), H - 4), fill=ACCENT)
    return img


def voice_times(beat):
    """Video: the parts appear spread over the narration (first at 0.3 s, the rest until 80 percent)."""
    parts = scene(beat)
    if not parts:
        return []
    end = beat["dur"] * 0.8
    return [0.3 + (end - 0.3) * i / max(1, len(parts)) for i in range(len(parts))]


def silent_times(beat):
    """Slide: no voice, one part every 1.3 s, then a hold."""
    return [0.4 + 1.3 * i for i in range(len(scene(beat)))]


def encode(frames, path, audio=None, dur=None):
    cmd = [str(FFMPEG), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"]
    if audio:
        cmd += ["-i", str(audio), "-af", "apad", "-t", f"{dur:.2f}", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        proc.stdin.write(f.tobytes())
    proc.stdin.close(); proc.wait()


def main():
    OUT.mkdir(exist_ok=True); CACHE.mkdir(parents=True, exist_ok=True)
    beats, book_figures = load()
    planned = plan(beats)
    judge = Judge()
    report = []
    for b in beats:
        entry = planned["plan"].get(str(b["n"]), {})
        b["chart"], chart_note = check_chart(entry.get("chart"), b["source"])
        if not b["chart"] and table_chart(b["section"]):
            b["chart"], chart_note = table_chart(b["section"]), "from the book table"
        b["points"] = [] if b["chart"] else points_of(b["section"])
        pick, tried = choose(b, entry, judge, book_figures)
        b["pick"] = pick
        if pick:
            b["cut"] = cutout(pick["picture"])
        report.append({"beat": b["n"], "title": b["title"], "search": entry.get("search"),
                       "looks_like": entry.get("looks_like"), "picture": pick and (pick.get("title") or pick["source"]),
                       "verdict": pick and pick.get("verdict"), "refused": [t for t in tried if not t["accepted"]][:6],
                       "chart": chart_note, "chart_type": b["chart"] and b["chart"]["type"]})
        print(json.dumps(report[-1], ensure_ascii=False)[:400], flush=True)
    (OUT / "report.json").write_text(json.dumps({"usage": planned.get("usage"), "beats": report}, indent=1,
                                                 ensure_ascii=False), encoding="utf-8")
    shots = []
    for b in beats:
        times = voice_times(b)
        shots.append(frame(b, times, b["dur"] * 0.97).resize((426, 240)))
    sheet = Image.new("RGB", (4 * 430, math.ceil(len(shots) / 4) * 244), "#dddddd")
    for i, s in enumerate(shots):
        sheet.paste(s, ((i % 4) * 430, (i // 4) * 244))
    sheet.save(OUT / "sheet.png")
    if "--video" in sys.argv:
        parts = []
        for b in beats:
            audio = OUT / f"b{b['n']}.mp3"
            audio.write_bytes(b["audio"])
            times = voice_times(b)
            frames = (frame(b, times, i / FPS) for i in range(int(b["dur"] * FPS) + 1))
            encode(frames, OUT / f"b{b['n']}.mp4", audio, b["dur"])
            parts.append(OUT / f"b{b['n']}.mp4")
        (OUT / "parts.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
        subprocess.run([str(FFMPEG), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                        str(OUT / "parts.txt"), "-c", "copy", str(OUT / "atoms_round2.mp4")], check=True)
        print("video done", flush=True)
    if "--slides" in sys.argv:
        for n in [int(x) for x in sys.argv[sys.argv.index("--slides") + 1].split(",")]:
            b = beats[n - 1]
            times = silent_times(b)
            length = (times[-1] if times else 0) + 2.5
            frames = (frame({**b, "dur": length}, times, i / FPS, silent=True) for i in range(int(length * FPS) + 1))
            encode(frames, OUT / f"slide_{n}.mp4")
            print("slide done", n, flush=True)


if __name__ == "__main__":
    main()
