"""Prototype round 3: find, judge, sharpen, point and animate. Any run, 1080p.

What changed from round 2 (why in brackets):
* Book figures are split into panels, read with OCR and given to the section whose words they
  share (the lesson plan put figures under the wrong sections).
* Every picture is cleaned and upscaled x2 by a local super resolution model when it would be
  shown larger than its pixels, and its sharpness is measured (blurry pictures).
* The lecturer's own figure is animated: code finds its parts (columns, rows or text blocks),
  reveals each part when the narration says its words, and moves the camera to it (a figure was
  only shown, nothing moved).
* Commons: several short searches, vector drawings first, thumbnails at display size, small
  bitmaps refused (few pictures found, blurry pictures).
* No picture: a table drawn by code, a flow of steps, cards, or a kit drawing in the theme
  colours with the points, never bullets alone (9 of 17 scenes were bullets).
* Charts: from book tables and from numbers in the book text by code; a model chart is kept only
  when every number is in the book.

Run: protovenv python -I fpa3.py <run id> <name> [--video] [--slides 5,17]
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
import time
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
RUNS = Path(r"c:\Users\cis\Desktop\Project-Agentic\slideshift-backend\data\runs")
BACKEND_ENV = Path(r"c:\Users\cis\Desktop\Project-Agentic\slideshift-backend\.env")
CACHE = HERE / "fpa" / "cache"
MODELS = HERE / "models"
FFMPEG = Path.home() / "tools/ffmpeg/ffmpeg-master-latest-win64-gpl/bin/ffmpeg.exe"
W, H, FPS = 1920, 1080, 20
UA = {"User-Agent": "SlideShiftPrototype/0.3 (university course project; educational diagrams)"}
OK_LICENCES = ("cc0", "public domain", "pd", "cc by", "cc-by")
KINDS = {"diagram": "a clean labelled scientific diagram on a plain background",
         "illustration": "a simple flat educational illustration",
         "chart": "a chart or graph with axes",
         "photo": "a photograph of a real place or object",
         "cartoon": "a cartoon or comic with characters",
         "badge": "a logo, badge, patch or emblem",
         "text": "a page of text, a sign or a plaque",
         "table": "a table with rows and columns of text",
         "render": "a 3D rendering of a crystal lattice of many coloured balls"}
GOOD_KINDS = ("diagram", "illustration", "chart")
KIT = ["book", "terminal", "robot", "person", "gear", "chat", "target", "atom", "flask", "globe"]
STAGE = (90, 165, 1830, 945)          # where scenes are drawn
STOP = set("the a an of and or to in on at for with is are was were be this that these those it its as by from "
           "we our you your they their here there which what how when has have had can will also into than then "
           "about more most some each one two three such other only very".split())


@lru_cache(maxsize=None)
def font(size, bold=False):
    return ImageFont.truetype("C:/Windows/Fonts/" + ("segoeuib.ttf" if bold else "segoeui.ttf"), int(size))


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def mix(a, b, k):
    a, b = [tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) for h in (a, b)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * k) for x, y in zip(a, b))


def words_of(text):
    text = str(text)
    found = {w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOP}
    return found | {w.lower() for w in re.findall(r"\b[A-Z]{3,5}\b", text)}


# ---------------------------------------------------------------- the run
def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            if k not in ("figures", "component", "id", "reason", "source_slides"):
                yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


DECKS = RUNS.parent / "decks"


def pdf_originals(run, figure_ids):
    """For a figure that is one embedded picture of the PDF, that picture at its native pixels, with the
    author's transparency mask when it has one. A figure cut from drawn shapes or several pictures is left out."""
    import pymupdf
    deck_dir = DECKS / str(run.get("deck_id"))
    pdf, deck = deck_dir / "source.pdf", deck_dir / "deck.json"
    if not pdf.is_file() or not deck.is_file():
        return {}, {}
    slides = json.loads(deck.read_text(encoding="utf-8"))["slides"]
    doc = pymupdf.open(pdf)
    found, notes = {}, {}
    for slide in slides:
        for f in slide.get("figures") or []:
            if f["id"] not in figure_ids:
                continue
            page = doc[slide["number"] - 1]
            box = pymupdf.Rect(f["box"])
            hits = []
            for info in page.get_images(full=True):
                for r in page.get_image_rects(info[0]):
                    both = (r & box).get_area()
                    if both > 0.85 * box.get_area() and both > 0.85 * r.get_area():
                        hits.append(info[0])
            if len(set(hits)) != 1:
                notes[f["id"]] = "kept the crop (not one picture)"
                continue
            xref = hits[0]
            try:
                pix = pymupdf.Pixmap(doc, xref)
                smask = doc.extract_image(xref).get("smask")
                if pix.colorspace and pix.colorspace.n not in (1, 3):
                    pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
                if pix.alpha:
                    pix = pymupdf.Pixmap(pix, 0)
                if smask:
                    pix = pymupdf.Pixmap(pix, pymupdf.Pixmap(doc, smask))
                img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGBA")
            except Exception as exc:
                notes[f["id"]] = f"kept the crop ({type(exc).__name__})"
                continue
            found[f["id"]] = img
            notes[f["id"]] = f"PDF original {img.width}x{img.height}" + (" with its own transparency" if smask else "")
    return found, notes


def load(run_id):
    run_dir = RUNS / run_id
    html = (run_dir / "chapters/ch01/video.html").read_text(encoding="utf-8")

    def js(name):
        start = html.find(name) + len(name)
        return json.JSONDecoder().raw_decode(html[start:])[0]

    timings, figures = js("window.TIMINGS = "), js("SS_FIGURES = ")
    script = json.loads((run_dir / "chapters/ch01/script.json").read_text(encoding="utf-8"))
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    spec = run["results"][0]["spec"]
    sections = spec["sections"]
    theme = run.get("theme") or {}
    beats = []
    for n, line in enumerate(script, 1):
        t = timings[f"b{n}"]
        k = line["section"]
        title = spec.get("title") or "Chapter 1"
        section = sections[k - 1] if k >= 1 else {"heading": title, "items": [], "figures": [], "component": "title"}
        beats.append({"n": n, "k": k, "title": section.get("heading") or title, "section": section,
                      "say": re.sub(r"\[\[\w+\]\]", "", line["say"]), "dur": t["dur"], "cues": t["cues"],
                      "audio": base64.b64decode(t["src"].split(",", 1)[1])})
    for b in beats:
        b["source"] = " ".join(strings(b["section"])) + " " + b["say"]
    book = {}
    for key, value in figures.items():
        if re.fullmatch(r"s\d+f\d+", key):
            try:
                book[key] = Image.open(io.BytesIO(base64.b64decode(value.split(",", 1)[1]))).convert("RGBA")
            except Exception:
                pass
    originals, notes = pdf_originals(run, set(book))
    for key, img in originals.items():
        book[key] = img
    print("originals", json.dumps(notes), flush=True)
    return beats, book, theme, spec.get("title") or "Chapter 1"


# ---------------------------------------------------------------- one planning call
SYSTEM = """You plan pictures for an educational video, one entry per section.
Return JSON {"sections": {"<n>": {"searches": [...], "looks_like": "...", "kit": "...", "chart": null or {...}}}}.
searches: 0 to 3 SHORT phrases of 2 or 3 words to find a real diagram on Wikimedia Commons, most specific first
  (for example ["gold foil experiment", "Rutherford scattering", "alpha scattering"]). Name a concrete thing you can
  draw. Use [] when the section already has a book figure, or is about course admin, thanks, or an abstract idea.
looks_like: one sentence saying what a correct diagram shows.
kit: the drawing that best stands for the section when there is no picture, one of: KIT.
chart: whenever the text gives two or more numbers about different things (masses, counts, percentages, years,
  hours, weeks), else null:
  {"type": "bars", "title": "...", "unit": "...", "items": [{"label": "...", "value": "<number exactly as written>"}]}
  Use ONLY numbers written in the text.""".replace("KIT", ", ".join(KIT))


def plan(beats, out):
    path = out / "plan.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    env = dict(line.split("=", 1) for line in BACKEND_ENV.read_text(encoding="utf-8").splitlines()
               if "=" in line and not line.startswith("#"))
    model = env.get("SLIDESHIFT_PIPELINE_MODEL", "models/gemini-3.5-flash-lite").strip()
    user = "\n\n".join(f"Section {b['n']}: {b['title']}" + (" (has a book figure)" if b.get("figs") else "")
                       + f"\nText: {b['source'][:600]}" for b in beats)
    for attempt in range(4):
        reply = httpx.post("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                           headers={"Authorization": "Bearer " + env["GEMINI_API_KEY"].strip()},
                           json={"model": model, "temperature": 0.2, "response_format": {"type": "json_object"},
                                 "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]},
                           timeout=180)
        if reply.status_code != 429:
            break
        time.sleep(20)
    reply.raise_for_status()
    body = reply.json()
    result = {"plan": json.loads(body["choices"][0]["message"]["content"])["sections"], "usage": body.get("usage", {}),
              "model": model}
    path.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    return result


# ---------------------------------------------------------------- charts and tables, checked against the book
def number(text):
    text = str(text).strip().replace("−", "-").replace("–", "-").rstrip("%")
    try:
        return float(Fraction(text))
    except (ValueError, ZeroDivisionError):
        return None


def table_chart(section):
    rows = section.get("rows") or []
    if len(rows) < 2:
        return None
    for col in range(1, max(len(r) for r in rows)):
        cells = [r[col].strip() if col < len(r) else "" for r in rows]
        if all(number(c) is not None for c in cells):
            head = (section.get("headers") or [None] * (col + 1))
            title = head[col] if col < len(head) and head[col] else "Values"
            return {"type": "bars", "title": title, "unit": "",
                    "items": [{"label": r[0].replace(chr(10), " "), "value": c} for r, c in zip(rows, cells)]}
    return None


def text_chart(section):
    """Items that each hold one number (12%, 3 hours, 1911) become bars, by code."""
    items = [i.get("text", "") if isinstance(i, dict) else str(i) for i in section.get("items") or []]
    found = []
    for item in items:
        nums = re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)(\s?%)?", item)
        if len(nums) != 1:
            return None
        label = re.split(r"[:–—-]", item)[0].strip()[:40] or item[:40]
        found.append({"label": label, "value": nums[0][0], "pct": bool(nums[0][1])})
    if len(found) < 2:
        return None
    return {"type": "bars", "title": section.get("heading", ""), "unit": "%" if all(f["pct"] for f in found) else "",
            "items": [{"label": f["label"], "value": f["value"]} for f in found]}


def check_chart(chart, source):
    if not isinstance(chart, dict) or chart.get("type") != "bars":
        return None, "no chart"
    written = set(re.findall(r"\d+(?:/\d+)?(?:\.\d+)?", source))
    items = chart.get("items") or []
    if not 2 <= len(items) <= 6:
        return None, "needs 2 to 6 items"
    for item in items:
        if str(item.get("value")).strip().rstrip("%") not in written or number(item.get("value")) is None:
            return None, f"value {item.get('value')!r} is not in the book"
    return chart, "model chart, numbers checked"


# ---------------------------------------------------------------- find on Commons
def commons(query, limit=10):
    key = CACHE / ("q3_" + hashlib.sha1(query.encode()).hexdigest()[:16] + ".json")
    if key.is_file():
        return json.loads(key.read_text(encoding="utf-8"))
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
              "gsrsearch": f"{query} filetype:drawing|bitmap", "gsrlimit": limit,
              "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1600}
    reply = {}
    for wait in (0, 3, 8):
        time.sleep(wait)
        try:
            reply = httpx.get("https://commons.wikimedia.org/w/api.php", params=params, headers=UA, timeout=30).json()
            break
        except Exception:
            reply = {}
    found = []
    for page in ((reply or {}).get("query", {}).get("pages", {}) or {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        clean = lambda v: re.sub(r"\s+", " ", re.sub("<[^>]+>", "", v)).strip()
        found.append({"title": page["title"], "thumb": info.get("thumburl"), "w": info.get("width", 0),
                      "h": info.get("height", 0), "mime": info.get("mime", ""),
                      "licence": clean(meta.get("LicenseShortName", {}).get("value", "")),
                      "artist": clean(meta.get("Artist", {}).get("value", ""))[:50], "page": info.get("descriptionurl")})
    if reply:
        key.write_text(json.dumps(found), encoding="utf-8")
    return found


def usable(c):
    lic = c["licence"].lower()
    vector = "svg" in c["mime"]
    big = vector or (c["w"] >= 900 and c["h"] >= 500)       # a bitmap shown large must have the pixels
    return (c["thumb"] and any(lic.startswith(x) for x in OK_LICENCES) and "nc" not in lic and "nd" not in lic
            and big and 0.4 < c["w"] / max(1, c["h"]) < 2.8)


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


# ---------------------------------------------------------------- judge (discriminative, local)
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
            path = CACHE / f"_judge3_{i}.png"
            flat(p).save(path)
            paths.append(str(path))
        v = np.array(list(self.image.embed(paths)))
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def judge(self, pictures, looks_like):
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
        key = CACHE / ("ocr_" + hashlib.sha1(picture.tobytes()[::97]).hexdigest()[:16] + ".json")
        if key.is_file():
            return json.loads(key.read_text(encoding="utf-8"))
        result, _ = self.ocr(np.array(flat(picture)))
        out = [{"text": t, "box": [min(p[0] for p in b), min(p[1] for p in b), max(p[0] for p in b), max(p[1] for p in b)]}
               for b, t, c in (result or []) if float(c) >= 0.6]
        key.write_text(json.dumps(out), encoding="utf-8")
        return out


# ---------------------------------------------------------------- clean, sharpen, upscale
_SR = None


def super_res(picture):
    """x2 with a local super resolution model (EDSR, else FSRCNN, else Lanczos)."""
    global _SR
    key = CACHE / ("sr_" + hashlib.sha1(picture.tobytes()[::53]).hexdigest()[:16] + ".png")
    if key.is_file():
        return Image.open(key).convert("RGBA")
    rgb = np.array(flat(picture))[..., ::-1]
    out = None
    try:
        import cv2
        if _SR is None:
            for name in ("fsrcnn",):
                path = MODELS / f"{name.upper()}_x2.pb"
                if path.is_file():
                    _SR = cv2.dnn_superres.DnnSuperResImpl_create()
                    _SR.readModel(str(path)); _SR.setModel(name, 2)
                    break
        if _SR is not None:
            out = Image.fromarray(_SR.upsample(rgb)[..., ::-1])
    except Exception as exc:
        print("super resolution failed:", exc, flush=True)
    if out is None:
        out = flat(picture).resize((picture.width * 2, picture.height * 2), Image.LANCZOS)
    alpha = picture.split()[3].resize(out.size, Image.LANCZOS)
    out = out.convert("RGBA"); out.putalpha(alpha)
    out.save(key)
    return out


_ESRGAN = None


def esrgan(picture, tile=128, pad=12):
    """Real-ESRGAN general x4v3 (ONNX, CPU) on overlapping tiles; the alpha mask is upscaled with Lanczos."""
    global _ESRGAN
    key = CACHE / ("esr2_" + hashlib.sha1(picture.tobytes()[::41] + str(picture.size).encode()).hexdigest()[:16] + ".png")
    if key.is_file():
        return Image.open(key).convert("RGBA")
    import onnxruntime as ort
    if _ESRGAN is None:
        _ESRGAN = ort.InferenceSession(str(MODELS / "esrgan/model.onnx"), providers=["CPUExecutionProvider"])
    rgb = np.array(flat(picture)).astype(np.float32) / 255
    h, w, _ = rgb.shape
    step = tile - 2 * pad
    out = np.zeros((h * 4, w * 4, 3), np.float32)
    padded = np.pad(rgb, ((pad, pad + tile), (pad, pad + tile), (0, 0)), mode="edge")
    for y in range(0, h, step):
        for x in range(0, w, step):
            block = padded[y:y + tile, x:x + tile].transpose(2, 0, 1)[None]
            up = _ESRGAN.run(None, {"image": block})[0][0].transpose(1, 2, 0)
            core = up[pad * 4:(pad + step) * 4, pad * 4:(pad + step) * 4]
            ch, cw = min(step * 4, (h - y) * 4), min(step * 4, (w - x) * 4)
            out[y * 4:y * 4 + ch, x * 4:x * 4 + cw] = core[:ch, :cw]
    img = Image.fromarray((np.clip(out, 0, 1) * 255).astype("uint8")).convert("RGBA")
    # The colours were already blended on white (the stage is white), so a half transparent pixel is made
    # solid here: applying its alpha again would fade it twice. Only the empty background stays clear.
    img.putalpha(picture.split()[3].resize(img.size, Image.LANCZOS).point(lambda a: min(255, a * 8)))
    img.save(key)
    return img


def clean(picture):
    """Paper white stays pure white (no JPEG specks), then a light sharpen."""
    arr = np.array(picture.convert("RGBA")).astype(int)
    light = (arr[..., :3].min(axis=2) > 236)
    arr[light, :3] = 255
    out = Image.fromarray(arr.astype("uint8"), "RGBA")
    rgb = out.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.4, percent=70, threshold=3))
    rgb.putalpha(out.split()[3])
    return rgb


def sharpness(picture, shown_width):
    """Variance of the Laplacian at the size it is shown: low means blurry."""
    g = flat(picture).convert("L")
    g = g.resize((max(1, int(shown_width)), max(1, int(g.height * shown_width / g.width))), Image.LANCZOS)
    a = np.array(g).astype(float)
    lap = a[1:-1, 1:-1] * 4 - a[:-2, 1:-1] - a[2:, 1:-1] - a[1:-1, :-2] - a[1:-1, 2:]
    return float(lap.var())


def cutout(picture, allow_rembg=True):
    rgba = picture.convert("RGBA")
    arr = np.array(rgba).astype(int)
    if (arr[..., 3] < 20).mean() > 0.05:
        out = rgba
    else:
        border = np.concatenate([arr[0, :, :3], arr[-1, :, :3], arr[:, 0, :3], arr[:, -1, :3]])
        colour = np.median(border, axis=0)
        plain = (np.abs(border - colour).sum(axis=1) < 40).mean()
        if plain > 0.8:
            mask = Image.fromarray(((np.abs(arr[..., :3] - colour).sum(axis=2) < 40) * 255).astype("uint8"))
            filled = mask.copy()
            for xy in [(0, 0), (mask.width - 1, 0), (0, mask.height - 1), (mask.width - 1, mask.height - 1)]:
                if filled.getpixel(xy) == 255:
                    ImageDraw.floodfill(filled, xy, 128, thresh=0)
            bg = np.array(filled) == 128
            arr[..., 3] = np.where(bg, 0, 255)
            out = Image.fromarray(arr.astype("uint8"), "RGBA")
            out.putalpha(out.split()[3].filter(ImageFilter.GaussianBlur(0.8)))
        elif allow_rembg:
            from rembg import remove
            out = remove(rgba)
        else:
            out = rgba
    box = out.split()[3].point(lambda a: 255 if a > 16 else 0).getbbox()
    return out.crop(box) if box else out


def prepare(picture, box_w, box_h, zoom=1.0):
    """Cut out (the PDF's own transparency, else the plain border), then Real-ESRGAN x4 and sized to exactly what
    the screen needs (zoom included). A picture already much bigger than its place is only resized."""
    cut = clean(cutout(picture, allow_rembg=False))
    scale = min(box_w / cut.width, box_h / cut.height) * zoom
    notes = {"pixels": f"{cut.width}x{cut.height}", "scale": round(scale, 2),
             "transparent": bool(cut.split()[3].getextrema()[0] < 20)}
    if scale > 0.75 and max(cut.size) * 4 <= 8000:
        up = esrgan(cut)
        notes["upscaled"] = "Real-ESRGAN x4"
        target = (max(1, round(cut.width * scale)), max(1, round(cut.height * scale)))
        cut = up.resize(target, Image.LANCZOS) if target[0] < up.width else up
    notes["sharpness"] = round(sharpness(cut, min(box_w * zoom, cut.width)), 1)
    return cut, notes


# ---------------------------------------------------------------- figure panels and parts
def gaps(profile, min_gap):
    """Runs of empty positions at least min_gap long, as (start, end)."""
    runs, start = [], None
    for i, v in enumerate(list(profile) + [True]):
        if not v and start is None:
            start = i
        elif v and start is not None:
            if i - start >= min_gap:
                runs.append((start, i))
            start = None
    return runs


def segments(profile, min_gap, min_size):
    cuts = [0] + [x for g in gaps(profile, min_gap) for x in g] + [len(profile)]
    segs = [(cuts[i], cuts[i + 1]) for i in range(0, len(cuts), 2)]
    return [(a, b) for a, b in segs if b - a >= min_size and profile[a:b].any()]


def ink(picture):
    arr = np.array(flat(picture)).astype(int)
    return np.abs(arr - 255).sum(axis=2) > 45


def split_panels(picture):
    """A crop that holds two figures one above the other (a big empty band between) becomes two."""
    mask = ink(picture)
    rows = segments(mask.any(axis=1), max(14, int(0.05 * picture.height)), max(90, int(0.18 * picture.height)))
    if len(rows) < 2:
        return [picture]
    return [picture.crop((0, a, picture.width, b)) for a, b in rows]


def find_parts(picture, words):
    """Parts to reveal one by one: columns, else rows, else blocks of text. Boxes in picture pixels."""
    mask = ink(picture)
    w, h = picture.size
    cols = segments(mask.any(axis=0), max(8, int(0.012 * w)), int(0.07 * w))
    widths = [b - a for a, b in cols]
    if 2 <= len(cols) <= 7 and max(widths) < 1.8 * min(widths):
        return "columns", [(a, 0, b, h) for a, b in cols]
    rows = segments(mask.any(axis=1), max(8, int(0.015 * h)), int(0.07 * h))
    # text blocks: word boxes that touch (padded) are one block
    for pad_k in (0.012, 0.018, 0.025, 0.035):
        blocks = text_blocks(words, pad_k * max(w, h), w, h)
        if 3 <= len(blocks) <= 8:
            break
    else:
        blocks = text_blocks(words, 0.025 * max(w, h), w, h)
    return blocks_to_parts(blocks, rows, w, h)


def text_blocks(words, pad, w, h):
    blocks = []
    for word in words:
        x0, y0, x1, y1 = word["box"]
        box = [x0 - pad, y0 - pad, x1 + pad, y1 + pad]
        merged = True
        while merged:
            merged = False
            for other in blocks:
                if box[0] < other[2] and other[0] < box[2] and box[1] < other[3] and other[1] < box[3]:
                    blocks.remove(other)
                    box = [min(box[0], other[0]), min(box[1], other[1]), max(box[2], other[2]), max(box[3], other[3])]
                    merged = True
                    break
        blocks.append(box)
    return [b for b in blocks if (b[2] - b[0]) * (b[3] - b[1]) > 0.004 * w * h]


def blocks_to_parts(blocks, rows, w, h):
    if not 2 <= len(blocks) <= 8:
        if 3 <= len(rows) <= 7:
            return "rows", [(0, a, w, b) for a, b in rows]
        return "whole", []
    ys = [(b[1] + b[3]) / 2 for b in blocks]
    xs = [(b[0] + b[2]) / 2 for b in blocks]
    if max(ys) - min(ys) < 0.15 * h:            # one line of blocks: they are columns
        blocks.sort(key=lambda b: b[0])
        mids = [0] + [(blocks[i][2] + blocks[i + 1][0]) / 2 for i in range(len(blocks) - 1)] + [w]
        return "columns", [(int(mids[i]), 0, int(mids[i + 1]), h) for i in range(len(blocks))]
    if max(xs) - min(xs) < 0.15 * w:            # one column of blocks: they are rows
        blocks.sort(key=lambda b: b[1])
        mids = [0] + [(blocks[i][3] + blocks[i + 1][1]) / 2 for i in range(len(blocks) - 1)] + [h]
        return "rows", [(0, int(mids[i]), w, int(mids[i + 1])) for i in range(len(blocks))]
    blocks.sort(key=lambda b: (round(b[1] / (0.2 * h)), b[0]))   # reading order
    return "blocks", [tuple(int(max(0, v)) for v in b) for b in blocks]


def assign_figures(beats, book, judge, report):
    """Split book figures into panels, read them, and give each panel to the section that shares its words."""
    owner = {}
    for b in beats:
        for f in b["section"].get("figures") or []:
            owner.setdefault(f, b["n"])
    df = {}
    for b in beats:
        for word in words_of(b["source"]):
            df[word] = df.get(word, 0) + 1
    out = {b["n"]: [] for b in beats}
    for fid, picture in book.items():
        if fid not in owner:
            continue
        home = owner[fid]
        placed = []
        for pi, panel in enumerate(split_panels(picture)):
            found = judge.words(panel)
            pw = words_of(" ".join(w["text"] for w in found))
            scores = {b["n"]: sum(1 / df[x] for x in pw & words_of(b["source"]))
                      + sum(2 / df[x] for x in pw & words_of(b["title"]) if x in df)
                      for b in beats if b["k"] >= 1}
            best = max(scores, key=scores.get) if scores else home
            home_score = scores.get(home, 0)
            has_own = any(n == best for n in owner.values())       # a section with its own figure keeps it
            moved = (bool(scores) and best != home and not has_own and home_score < 1.0
                     and scores[best] > 3 * home_score + 1.5)
            placed.append((pi, panel, found, best if moved else home, round(home_score, 2), round(scores.get(best, 0), 2)))
        if all(x[3] == home for x in placed):      # nothing moves: keep the figure whole
            out[home].append({"id": fid, "picture": picture, "words": judge.words(picture)})
            continue
        for pi, panel, found, target, hs, bs in placed:
            out[target].append({"id": f"{fid}.{pi}", "picture": panel, "words": found})
            report.append({"figure": f"{fid} panel {pi}", "from": home, "to": target, "score_home": hs, "score_new": bs})
    return out


# ---------------------------------------------------------------- choose the scene of a beat
def choose_commons(beat, entry, judge):
    queries = [q for q in (entry.get("searches") or []) if isinstance(q, str) and q.strip()][:3]
    tried, cands, seen = [], [], set()
    for q in queries:
        for c in commons(q):
            if usable(c) and c["title"] not in seen:
                seen.add(c["title"]); cands.append((q, c))
        if len(cands) >= 12:
            break
    pairs = []
    for q, c in cands[:14]:
        try:
            pairs.append((q, c, fetch(c["thumb"])))
        except Exception:
            pass
    if not pairs:
        return None, tried
    verdicts = judge.judge([p for _, _, p in pairs], entry.get("looks_like") or beat["title"])
    best = None
    for (q, c, p), v in zip(pairs, verdicts):
        wanted = {w[:5] for w in words_of(q + " " + beat["title"])}
        named = any(a[:5] in wanted for a in words_of(c["title"]))
        ok = v["kind"] in GOOD_KINDS and v["good"] >= 0.5 and v["match"] >= 0.255 and named
        tried.append({"title": c["title"], **v, "named": named, "accepted": ok})
        if ok and (best is None or v["match"] + 0.03 * v["good"] > best[0]):
            best = (v["match"] + 0.03 * v["good"], c, p, v)
    if not best:
        return None, tried
    _, c, p, v = best
    return {"picture": p, "source": "Wikimedia Commons", "title": c["title"], "verdict": v,
            "credit": f"{c['artist'] or 'Wikimedia Commons'} · {c['licence']} · Wikimedia Commons"}, tried


def short(text, words=12):
    parts = text.split()
    if len(parts) <= words:
        return text.strip()
    cut = " ".join(parts[:words])
    return cut.rstrip(",;:") + "…"


def items_of(section):
    out = []
    for i in section.get("items") or []:
        if isinstance(i, dict):
            title = (i.get("title") or i.get("label") or "").strip()
            body = (i.get("text") or i.get("body") or "").strip()
            out.append((title, body))
        else:
            out.append(("", str(i).strip()))
    if not out and section.get("text"):
        out = [("", x.strip()) for x in re.split(r"(?<=[.!?])\s+", section["text"].replace(chr(10), " "))
               if len(x.split()) > 3]
    return [(t, b) for t, b in out if t or b][:5]


def b_points(sec):
    return [short((t + ": " + x) if t and x else (t or x)) for t, x in items_of(sec)][:4]


def build(beats, figures_of, planned, judge, report):
    for b in beats:
        entry = planned["plan"].get(str(b["n"]), {})
        sec = b["section"]
        note = {"beat": b["n"], "title": b["title"]}
        b["kit"] = entry.get("kit") if entry.get("kit") in KIT else None
        b["credit"] = ""
        figs = figures_of.get(b["n"], [])
        # 1. a chart from the book, by code first, then the model's (checked)
        chart = table_chart(sec) or text_chart(sec)
        chart_note = "from the book by code" if chart else None
        if not chart:
            chart, chart_note = check_chart(entry.get("chart"), b["source"])
        b["chart"] = chart
        note["chart"] = chart_note
        # 2. scene kind
        if b["k"] == 0:
            b["kind"] = "title"
        elif b.get("visual"):
            b["kind"] = "visual"
            b["credit"] = "Chart drawn from the lecture notes"
            note.update({"visual": b["visual"]["type"], "decision": "rebuild", "why": b.get("why")})
        elif figs:
            fig = max(figs, key=lambda f: f["picture"].width * f["picture"].height)
            kind = judge.judge([fig["picture"]], b["title"])[0]
            if kind["kind"] == "table" and sec.get("rows"):
                b["kind"] = "table"
                note["figure"] = f"{fig['id']} is a table: drawn by code"
            else:
                box_w, box_h = STAGE[2] - STAGE[0], STAGE[3] - STAGE[1]
                trimmed = clean(cutout(fig["picture"], allow_rembg=False))
                fig = {**fig, "picture": trimmed, "words": judge.words(trimmed)}
                mode, parts = find_parts(fig["picture"], fig["words"])
                if (b.get("decision") == "none" or not parts and len(fig["words"]) < 8) and b_points(sec):
                    pic, notes = prepare(fig["picture"], 860, 760)
                    b.update(kind="picture", pic=pic, credit="Figure from the lecture notes", points=b_points(sec))
                    note.update({"figure": fig["id"], "kind": kind, **notes, "scene": "picture beside points"})
                    report.append(note)
                    print(json.dumps(note, ensure_ascii=False, default=str)[:300], flush=True)
                    continue
                pic, notes = prepare(fig["picture"], box_w, box_h, zoom=1.5 if b.get("zoom") else 1.0)
                k = pic.width / fig["picture"].width
                b["kind"] = "figure"
                b["pic"] = pic
                b["parts"] = [tuple(int(v * k) for v in p) for p in parts]
                b["part_words"] = [words_of(" ".join(w["text"] for w in fig["words"]
                                                     if p[0] <= (w["box"][0] + w["box"][2]) / 2 <= p[2]
                                                     and p[1] <= (w["box"][1] + w["box"][3]) / 2 <= p[3]))
                                   for p in parts]
                b["credit"] = "Figure from the lecture notes"
                b["zoom_part"] = None
                if b.get("zoom") and parts:
                    want = words_of(b["zoom"])
                    hits = [len(want & pw) for pw in b["part_words"]]
                    if max(hits) > 0:
                        b["zoom_part"] = hits.index(max(hits))
                b["text_px"] = figure_facts(fig)["text_px"]
                note.update({"figure": fig["id"], "parts": f"{len(parts)} {mode}", "kind": kind, **notes,
                             "decision": b.get("decision"), "zoom": b.get("zoom"), "zoom_part": b["zoom_part"]})
        elif sec.get("rows") and not chart:
            b["kind"] = "table"
        elif chart:
            b["kind"] = "chart"
        else:
            pick, tried = choose_commons(b, entry, judge) if entry.get("searches") else (None, [])
            note["searches"] = entry.get("searches")
            note["refused"] = [t["title"] for t in tried if not t["accepted"]][:5]
            if pick:
                pic, notes = prepare(cutout(pick["picture"]), 860, 760)
                b.update(kind="picture", pic=pic, credit=pick["credit"])
                note.update({"picture": pick["title"], "verdict": pick["verdict"], **notes})
            elif sec.get("component") == "steps" and 2 <= len(items_of(sec)) <= 5:
                b["kind"] = "flow"
            elif sec.get("component") == "cards" and 2 <= len(items_of(sec)) <= 4:
                b["kind"] = "cards"
            else:
                b["kind"] = "kit"
                b["kit"] = b["kit"] or "book"
        b["points"] = b_points(sec)
        note["scene"] = b["kind"] + (f" ({b['kit']})" if b["kind"] == "kit" else "")
        report.append(note)
        print(json.dumps(note, ensure_ascii=False, default=str)[:300], flush=True)


# ---------------------------------------------------------------- kit drawings (one flat two tone style)
def kit_draw(d, name, cx, cy, s, t, C):
    P, A, L, F, INK = C["primary"], C["accent"], C["soft"], C["faint"], C["ink"]
    S = lambda v: v * s
    d.ellipse((cx - S(190), cy - S(190), cx + S(190), cy + S(190)), fill=F)            # soft circle behind
    d.ellipse((cx - S(150), cy + S(150), cx + S(150), cy + S(180)), fill=mix(F, P, 0.12))  # shadow
    if name == "book":
        d.polygon([(cx - S(145), cy - S(71)), (cx - S(26), cy - S(102)), (cx, cy - S(80)), (cx + S(27), cy - S(102)),
                   (cx + S(146), cy - S(71)), (cx + S(146), cy + S(76)), (cx + S(25), cy + S(99)), (cx, cy + S(85)),
                   (cx - S(26), cy + S(99)), (cx - S(145), cy + S(76))], fill=P)
        for sign in (-1, 1):
            d.polygon([(cx, cy - S(71)), (cx + sign * S(31), cy - S(93)), (cx + sign * S(131), cy - S(65)),
                       (cx + sign * S(131), cy + S(60)), (cx + sign * S(35), cy + S(77)), (cx, cy + S(68))], fill="white")
            for j, off in enumerate((0, 24, 48)):
                k = ease(t * 1.5 - j * 0.3)
                if k > 0:
                    x0, y0 = cx + sign * S(30), cy - S(51) + S(off)
                    d.line([(x0, y0), (x0 + sign * S(77) * k, y0 + S(14) * k)], fill=L, width=int(S(6)))
        d.line([(cx, cy - S(73)), (cx, cy + S(83))], fill=P, width=int(S(5)))
    elif name == "terminal":
        d.rounded_rectangle((cx - S(155), cy - S(105), cx + S(155), cy + S(97)), radius=S(25), fill=INK)
        for i in range(3):
            d.ellipse((cx - S(125) + S(23) * i, cy - S(82), cx - S(115) + S(23) * i, cy - S(72)), fill=A)
        n = min(3, int(t * 3) + 1)
        for j in range(n):
            w = [180, 120, 210][j] * (1 if j < n - 1 else ease((t * 3) % 1 + 0.2))
            d.rounded_rectangle((cx - S(120), cy - S(40) + S(40) * j, cx - S(120) + S(w), cy - S(26) + S(40) * j),
                                radius=S(7), fill=L if j % 2 else A)
    elif name == "robot":
        arm = 6 * math.sin(t * 6)
        d.line([(cx, cy - S(92)), (cx + S(arm), cy - S(132))], fill=P, width=int(S(8)))
        d.ellipse((cx + S(arm) - S(13), cy - S(146), cx + S(arm) + S(13), cy - S(120)), fill=A)
        d.rounded_rectangle((cx - S(120), cy - S(62), cx + S(120), cy + S(59)), radius=S(23), fill=P)
        d.rounded_rectangle((cx - S(99), cy - S(92), cx + S(99), cy + S(82)), radius=S(45), fill=L, outline=P, width=int(S(7)))
        d.rounded_rectangle((cx - S(77), cy - S(51), cx + S(77), cy + S(45)), radius=S(25), fill=INK)
        blink = 0.15 if (t * 2.3) % 1 < 0.06 else 1
        for x in (cx - S(36), cx + S(36)):
            d.ellipse((x - S(10), cy - S(8) - S(10) * blink, x + S(10), cy - S(8) + S(10) * blink), fill="white")
        d.arc((cx - S(17), cy - S(2), cx + S(17), cy + S(23)), 0, 180, fill=A, width=int(S(4)))
    elif name == "person":
        d.ellipse((cx - S(55), cy - S(130), cx + S(55), cy - S(20)), fill=P)
        d.pieslice((cx - S(120), cy - S(5), cx + S(120), cy + S(235)), 180, 360, fill=A)
        wave = 10 * math.sin(t * 5)
        d.line([(cx + S(110), cy + S(60)), (cx + S(150), cy - S(10) + S(wave))], fill=A, width=int(S(22)))
    elif name == "gear":
        ang = t * 0.8
        for big, (gx, gy, r, sp, col) in enumerate([(cx - S(40), cy + S(10), 105, 1, P), (cx + S(105), cy - S(85), 60, -1.7, A)]):
            teeth = 10 if r > 80 else 8
            pts = []
            for i in range(teeth * 2):
                a = ang * sp + i * math.pi / teeth
                rr = S(r) if i % 2 == 0 else S(r * 0.78)
                pts.append((gx + rr * math.cos(a), gy + rr * math.sin(a)))
            d.polygon(pts, fill=col)
            d.ellipse((gx - S(r * 0.35), gy - S(r * 0.35), gx + S(r * 0.35), gy + S(r * 0.35)), fill=F)
    elif name == "chat":
        d.rounded_rectangle((cx - S(160), cy - S(110), cx + S(70), cy + S(20)), radius=S(30), fill=P)
        d.polygon([(cx - S(120), cy + S(15)), (cx - S(140), cy + S(60)), (cx - S(80), cy + S(18))], fill=P)
        d.rounded_rectangle((cx - S(40), cy + S(10), cx + S(170), cy + S(120)), radius=S(30), fill=A)
        for i in range(3):
            up = S(6) * math.sin(t * 6 - i * 0.8)
            x = cx + S(20) + S(45) * i
            d.ellipse((x - S(11), cy + S(65) - S(11) - up, x + S(11), cy + S(65) + S(11) - up), fill="white")
        for j in range(2):
            d.rounded_rectangle((cx - S(130), cy - S(80) + S(40) * j, cx + S(30 - 50 * j), cy - S(64) + S(40) * j),
                                radius=S(8), fill=L)
    elif name == "target":
        for i, r in enumerate((150, 110, 70, 32)):
            d.ellipse((cx - S(r), cy - S(r), cx + S(r), cy + S(r)), fill=P if i % 2 == 0 else "white")
        k = ease(t * 1.2)
        sx = cx + S(260) * (1 - k)
        d.line([(sx + S(10), cy - S(10)), (sx + S(150), cy - S(150))], fill=INK, width=int(S(9)))
        d.polygon([(sx, cy), (sx + S(35), cy - S(10)), (sx + S(10), cy - S(35))], fill=A)
    elif name == "atom":
        for i, ang in enumerate((0, 60, 120)):
            pts = []
            for j in range(73):
                a = j * math.pi / 36
                x, y = S(160) * math.cos(a), S(55) * math.sin(a)
                r = math.radians(ang)
                pts.append((cx + x * math.cos(r) - y * math.sin(r), cy + x * math.sin(r) + y * math.cos(r)))
            d.line(pts, fill=L, width=int(S(6)))
            a = t * 2.2 + i * 2.1
            x, y = S(160) * math.cos(a), S(55) * math.sin(a)
            r = math.radians(ang)
            ex, ey = cx + x * math.cos(r) - y * math.sin(r), cy + x * math.sin(r) + y * math.cos(r)
            d.ellipse((ex - S(14), ey - S(14), ex + S(14), ey + S(14)), fill=A)
        for i, (dx, dy) in enumerate([(-14, -10), (12, -12), (-4, 12), (16, 10), (-18, 8)]):
            d.ellipse((cx + S(dx) - S(18), cy + S(dy) - S(18), cx + S(dx) + S(18), cy + S(dy) + S(18)),
                      fill=P if i % 2 else A)
    elif name == "flask":
        d.rectangle((cx - S(35), cy - S(140), cx + S(35), cy - S(40)), fill=L)
        d.polygon([(cx - S(35), cy - S(40)), (cx + S(35), cy - S(40)), (cx + S(130), cy + S(120)),
                   (cx - S(130), cy + S(120))], fill=L)
        lv = 0.55 + 0.05 * math.sin(t * 3)
        top = cy + S(120) - S(160) * lv
        half = S(35) + (S(95) * (top - (cy - S(40))) / S(160))
        d.polygon([(cx - half, top), (cx + half, top), (cx + S(130), cy + S(120)), (cx - S(130), cy + S(120))], fill=A)
        for i in range(3):
            yy = top - S(30) - ((t * 60 + i * 40) % 90) * s
            d.ellipse((cx - S(30) + S(30) * i - S(9), yy - S(9), cx - S(30) + S(30) * i + S(9), yy + S(9)), fill=P)
        d.rounded_rectangle((cx - S(50), cy - S(155), cx + S(50), cy - S(135)), radius=S(8), fill=P)
    else:  # globe
        d.ellipse((cx - S(150), cy - S(150), cx + S(150), cy + S(150)), fill=P)
        off = (t * 40) % 300
        for j in range(-1, 2):
            x = cx - S(150) + S(off) + S(300) * j
            d.ellipse((x - S(60), cy - S(90), x + S(40), cy + S(10)), fill=A)
            d.ellipse((x + S(40), cy + S(20), x + S(130), cy + S(100)), fill=A)
        d.ellipse((cx - S(150), cy - S(150), cx + S(150), cy + S(150)), outline=F, width=int(S(30)))
        d.ellipse((cx - S(160), cy - S(160), cx + S(160), cy + S(160)), outline=F, width=int(S(14)))


# ---------------------------------------------------------------- drawing helpers
def wrap(d, text, width, f):
    lines, line = [], ""
    for word in text.split():
        trial = (line + " " + word).strip()
        if d.textlength(trial, font=f) <= width or not line:
            line = trial
        else:
            lines.append(line); line = word
    return lines + ([line] if line else [])


def draw_points(d, points, box, ks, C, size=42):
    x0, y0, x1, y1 = box
    f = font(size)
    lines = [wrap(d, p, x1 - x0 - 50, f) for p in points]
    total = sum(len(l) * (size * 1.3) + size * 0.8 for l in lines)
    y = y0 + max(0, (y1 - y0 - total) / 2)
    for i, (p, ls) in enumerate(zip(points, lines)):
        k = ks[i] if i < len(ks) else 0
        if k > 0:
            shift = 24 * (1 - ease(k))
            col = mix("#ffffff", C["ink"], ease(k))
            d.ellipse((x0 + shift, y + size * 0.42, x0 + 20 + shift, y + size * 0.42 + 20), fill=mix("#ffffff", C["accent"], ease(k)))
            for j, line in enumerate(ls):
                d.text((x0 + 44 + shift, y + j * size * 1.3), line, font=f, fill=col)
        y += len(ls) * size * 1.3 + size * 0.8


def draw_chart(d, chart, box, ks, C):
    x0, y0, x1, y1 = box
    d.text((x0, y0), chart.get("title", ""), font=font(40, True), fill=C["primary"])
    items = chart["items"]
    top = y0 + 90
    row = min(130, (y1 - top) / len(items))
    values = [number(i["value"]) for i in items]
    biggest = max(values) or 1
    label_w = 0
    for item in items:
        label_w = max(label_w, d.textlength(item["label"], font=font(32)))
    label_w = min(label_w + 30, 0.4 * (x1 - x0))
    for i, (item, v) in enumerate(zip(items, values)):
        k = ks[i] if i < len(ks) else 0
        if k <= 0:
            continue
        y = top + i * row
        d.text((x0 + label_w - 20, y + row * 0.35), short(item["label"], 5), font=font(32), fill=C["ink"], anchor="rm")
        full = (x1 - x0 - label_w - 160) * max(v / biggest, 0.012)
        d.rounded_rectangle((x0 + label_w, y + row * 0.12, x0 + label_w + max(8, full * ease(k)), y + row * 0.58), 10,
                            fill=[C["accent"], C["primary"]][i % 2])
        if k > 0.85:
            d.text((x0 + label_w + full + 18, y + row * 0.35), f"{item['value']}{chart.get('unit', '')}",
                   font=font(32, True), fill=C["primary"], anchor="lm")


def draw_table(d, section, box, ks, C):
    """Rows build as the voice reaches them; big ticks and crosses; a yes/no last column becomes a verdict pill."""
    headers = section.get("headers") or []
    rows = (section.get("rows") or [])[:7]
    x0, y0, x1, y1 = 120, 200, 1800, 930
    cols = max([len(headers)] + [len(r) for r in rows])
    verdict = bool(rows) and all(str(r[-1]).strip() in YES + NO for r in rows) and cols >= 3
    first_w = 420
    last_w = 330 if verdict else 0
    mid_cols = cols - 1 - (1 if verdict else 0)
    cw = (x1 - x0 - first_w - last_w) / max(1, mid_cols)

    def col_x(c):
        if c == 0:
            return x0 + first_w / 2
        if verdict and c == cols - 1:
            return x1 - last_w / 2
        return x0 + first_w + (c - 1) * cw + cw / 2

    fh, fc = font(32, True), font(36, True)
    y = y0
    if headers:
        d.rounded_rectangle((x0, y, x1, y + 80), 16, fill=C["primary"])
        for c, h in enumerate(headers):
            d.text((col_x(c), y + 40), short(h, 4), font=fh, fill="white", anchor="mm")
        y += 96
    rh = min(150, (y1 - y) / max(1, len(rows)))
    for r, row in enumerate(rows):
        k = ks[r] if r < len(ks) else 0
        if k <= 0:
            continue
        off = 30 * (1 - ease(k))
        top, bot = y + off, y + rh - 14 + off
        my = (top + bot) / 2
        d.rounded_rectangle((x0, top, x1, bot), 16, fill=mix("#ffffff", C["faint"], ease(k)))
        for c, cell in enumerate(row):
            mark = str(cell).strip()
            mx = col_x(c)
            if verdict and c == cols - 1:
                good = mark in YES
                label = ("" if good else "Not ") + (headers[-1].rstrip("?") if headers else "Yes")
                label = label if good else label.replace("Not Agent", "Not an agent")
                kk = ease((k - 0.4) / 0.6)
                if kk > 0:
                    w = d.textlength(label, font=font(32, True)) + 56
                    d.rounded_rectangle((mx - w / 2, my - 32, mx + w / 2, my + 32), 32,
                                        fill=mix("#ffffff", C["primary"] if good else "#8b929b", kk))
                    d.text((mx, my), label, font=font(32, True), fill="white", anchor="mm")
                continue
            if mark in YES + NO:
                good = mark in YES
                col = mix("#ffffff", C["accent"] if good else "#b7bcc4", ease(k))
                d.ellipse((mx - 32, my - 32, mx + 32, my + 32), fill=col)
                if good:
                    d.line([(mx - 15, my + 1), (mx - 4, my + 12), (mx + 16, my - 12)], fill="white", width=8)
                else:
                    d.line([(mx - 12, my - 12), (mx + 12, my + 12)], fill="white", width=8)
                    d.line([(mx - 12, my + 12), (mx + 12, my - 12)], fill="white", width=8)
                continue
            width = first_w - 40 if c == 0 else cw - 30
            lines = wrap(d, short(str(cell).replace(chr(10), " "), 10), width, fc if c == 0 else font(30))[:2]
            for j, line in enumerate(lines):
                d.text((mx, my + (j - (len(lines) - 1) / 2) * 42), line, font=fc if c == 0 else font(30),
                       fill=mix("#ffffff", C["primary"] if c == 0 else C["ink"], ease(k)), anchor="mm")
        y += rh


def draw_flow(d, items, box, ks, C):
    x0, y0, x1, y1 = box
    n = len(items)
    gap = 70
    bw = (x1 - x0 - gap * (n - 1)) / n
    cy = (y0 + y1) / 2
    for i, (title, body) in enumerate(items):
        k = ks[i] if i < len(ks) else 0
        if k <= 0:
            continue
        bx = x0 + i * (bw + gap)
        lift = 40 * (1 - ease(k))
        d.rounded_rectangle((bx, cy - 200 + lift, bx + bw, cy + 200 + lift), 26, fill=mix("#ffffff", C["faint"], ease(k)),
                            outline=mix("#ffffff", C["primary"], ease(k)), width=4)
        d.ellipse((bx + bw / 2 - 36, cy - 236 + lift, bx + bw / 2 + 36, cy - 164 + lift), fill=C["primary"])
        d.text((bx + bw / 2, cy - 200 + lift), str(i + 1), font=font(38, True), fill="white", anchor="mm")
        y = cy - 140 + lift
        for line in wrap(d, title or short(body, 6), bw - 40, font(32, True))[:3]:
            d.text((bx + bw / 2, y), line, font=font(32, True), fill=C["primary"], anchor="mm"); y += 42
        if title and body:
            y += 10
            for line in wrap(d, short(body, 16), bw - 40, font(27))[:6]:
                d.text((bx + bw / 2, y), line, font=font(27), fill=C["ink"], anchor="mm"); y += 36
        if i < n - 1 and k > 0.6:
            ax = bx + bw + 12
            kk = ease((k - 0.6) / 0.4)
            d.line([(ax, cy), (ax + (gap - 24) * kk, cy)], fill=C["accent"], width=8)
            if kk > 0.9:
                d.polygon([(ax + gap - 24, cy - 14), (ax + gap - 10, cy), (ax + gap - 24, cy + 14)], fill=C["accent"])


def draw_cards(d, items, box, ks, C, kits):
    x0, y0, x1, y1 = box
    n = len(items)
    gap = 40
    bw = (x1 - x0 - gap * (n - 1)) / n
    for i, (title, body) in enumerate(items):
        k = ks[i] if i < len(ks) else 0
        if k <= 0:
            continue
        s = 0.9 + 0.1 * ease(k)
        bx = x0 + i * (bw + gap)
        cxm, cym = bx + bw / 2, (y0 + y1) / 2
        hw, hh = bw / 2 * s, (y1 - y0) / 2 * s
        d.rounded_rectangle((cxm - hw, cym - hh, cxm + hw, cym + hh), 28, fill=mix("#ffffff", C["faint"], ease(k)))
        d.rounded_rectangle((cxm - hw, cym - hh, cxm + hw, cym - hh + 14), 7, fill=C["accent"] if i % 2 else C["primary"])
        y = cym - hh + 70
        for line in wrap(d, title or short(body, 6), bw - 50, font(36, True))[:2]:
            d.text((cxm, y), line, font=font(36, True), fill=C["primary"], anchor="mm"); y += 46
        if title and body:
            y += 16
            for line in wrap(d, short(body, 20), bw - 60, font(29))[:7]:
                d.text((cxm, y), line, font=font(29), fill=mix("#ffffff", C["ink"], ease(k)), anchor="mm"); y += 40


def draw_visual(d, v, ks, t, C):
    items = [(i["label"], i.get("detail", "")) for i in v["items"]]
    kind = v["type"]
    if kind in ("flow", "cards"):
        draw_tiles(d, v["items"], ks, t, C, arrows=kind == "flow")
    elif kind == "bars":
        draw_chart(d, {"title": v["title"], "unit": "", "items": [{"label": i["label"], "value": i["value"]}
                                                                    for i in v["items"]]}, (260, 210, 1660, 920), ks, C)
    elif kind == "cycle":
        draw_cycle(d, items, ks, t, C)
    elif kind == "stack":
        draw_stack(d, items, ks, C)
    elif kind == "compare":
        draw_compare(d, v, items, ks, C)


def draw_tiles(d, items, ks, t, C, arrows):
    """Cards (or steps with arrows): a drawing on top, the label big, the detail under it."""
    n = len(items)
    gap = 90 if arrows else 44
    tw = min(520, (1740 - gap * (n - 1)) / n)
    x_start = (W - (tw * n + gap * (n - 1))) / 2
    fl, fd = font(40 if n <= 3 else 34, True), font(31 if n <= 3 else 27)
    texts = [(wrap(d, i["label"], tw - 50, fl)[:2], wrap(d, short(i.get("detail") or "", 14), tw - 50, fd)[:4]) for i in items]
    th = max(len(a) * fl.size * 1.25 + (len(b) * fd.size * 1.3 + 20 if b else 0) for a, b in texts)
    box_h = 300 + th + 50
    y0 = 175 + max(0, (760 - box_h) / 2)
    for i, (item, (lab, det)) in enumerate(zip(items, texts)):
        k = ks[i] if i < len(ks) else 0
        if k <= 0:
            continue
        x0 = x_start + i * (tw + gap)
        lift = 40 * (1 - ease(k))
        d.rounded_rectangle((x0, y0 + lift, x0 + tw, y0 + box_h + lift), 30, fill=mix("#ffffff", C["faint"], ease(k)))
        d.rounded_rectangle((x0, y0 + lift, x0 + tw, y0 + 16 + lift), 8, fill=C["primary"] if i % 2 == 0 else C["accent"])
        if k > 0.15:
            kit_draw(d, item.get("icon") or KIT[i % len(KIT)], x0 + tw / 2, y0 + 165 + lift, 0.62 * ease(k), t, C)
        y = y0 + 330 + lift
        for line in lab:
            d.text((x0 + tw / 2, y), line, font=fl, fill=mix("#ffffff", C["primary"], ease(k)), anchor="mm")
            y += fl.size * 1.25
        y += 14
        for line in det:
            d.text((x0 + tw / 2, y), line, font=fd, fill=mix("#ffffff", C["ink"], ease(k)), anchor="mm")
            y += fd.size * 1.3
        if arrows and i < n - 1 and k > 0.6:
            kk = ease((k - 0.6) / 0.4)
            ax, ay = x0 + tw + 12, y0 + box_h / 2
            d.line([(ax, ay), (ax + (gap - 34) * kk, ay)], fill=C["accent"], width=9)
            if kk > 0.9:
                d.polygon([(ax + gap - 34, ay - 16), (ax + gap - 16, ay), (ax + gap - 34, ay + 16)], fill=C["accent"])


def draw_cycle(d, items, ks, t, C):
    n = len(items)
    cx, cy, rx, ry = 960, 560, 560, 290
    pts = [(cx + rx * math.cos(-math.pi / 2 + 2 * math.pi * i / n), cy + ry * math.sin(-math.pi / 2 + 2 * math.pi * i / n))
           for i in range(n)]
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=C["faint"], width=10)
    for i in range(n):                                   # arrows grow from a step to the next
        k = ks[(i + 1) % n] if i + 1 < n else (ks[-1] if all(x > 0.99 for x in ks) else 0)
        if k <= 0:
            continue
        a0 = -90 + 360 * i / n + 9
        a1 = a0 + (360 / n - 18) * ease(k)
        d.arc((cx - rx, cy - ry, cx + rx, cy + ry), a0, a1, fill=C["accent"], width=10)
        if k > 0.95:
            ex, ey = cx + rx * math.cos(math.radians(a1)), cy + ry * math.sin(math.radians(a1))
            d.ellipse((ex - 14, ey - 14, ex + 14, ey + 14), fill=C["accent"])
    if all(x > 0.99 for x in ks):                        # once complete, a dot keeps going round
        a = math.radians(-90 + (t * 50) % 360)
        ex, ey = cx + rx * math.cos(a), cy + ry * math.sin(a)
        d.ellipse((ex - 18, ey - 18, ex + 18, ey + 18), fill=C["primary"])
    for i, ((label, detail), (x, y)) in enumerate(zip(items, pts)):
        k = ks[i] if i < len(ks) else 0
        if k <= 0:
            continue
        r = 62 * (0.6 + 0.4 * ease(k))
        d.ellipse((x - r, y - r, x + r, y + r), fill=C["primary"])
        d.text((x, y), str(i + 1), font=font(44, True), fill="white", anchor="mm")
        lines = wrap(d, label, 330, font(34, True))[:2] + wrap(d, short(detail, 10), 330, font(26))[:2]
        below = y > cy - 40
        ty = y + (r + 14 if below else -r - 14 - 40 * len(lines))
        if abs(x - cx) > rx * 0.5:                       # side nodes: text beside the circle, inside the stage
            tx = x + (r + 190 if x > cx else -r - 190)
            tx = min(max(tx, 260), W - 260)
            ty = y - 20 * len(lines)
        else:
            tx = x
        for j, line in enumerate(lines):
            bold = j < len(wrap(d, label, 330, font(34, True))[:2])
            d.text((tx, ty + 20 + j * 40), line, font=font(34 if bold else 26, bold),
                   fill=mix("#ffffff", C["primary"] if bold else C["ink"], ease(k)), anchor="mm")


def draw_stack(d, items, ks, C):
    n = len(items)
    top, bottom = 200, 930
    row = (bottom - top) / n
    for i, (label, detail) in enumerate(items):          # item 0 is the basic level, at the bottom
        k = ks[i] if i < len(ks) else 0
        if k <= 0:
            continue
        y1 = bottom - i * row
        y0 = y1 - row + 14
        x0 = 220 + i * 70
        x1 = x0 + 760 + (n - 1 - i) * 40
        shift = -120 * (1 - ease(k))
        col = mix("#ffffff", mix(C["faint"], C["primary"], 0.15 + 0.85 * i / max(1, n - 1)), ease(k))
        d.rounded_rectangle((x0 + shift, y0, x1 + shift, y1), 16, fill=col)
        light = i / max(1, n - 1) > 0.45
        d.text((x0 + 36 + shift, (y0 + y1) / 2), label, font=font(36, True),
               fill="white" if light else C["primary"], anchor="lm")
        if detail:
            d.text((x1 + 40 + shift, (y0 + y1) / 2), short(detail, 10), font=font(29),
                   fill=mix("#ffffff", C["ink"], ease(k)), anchor="lm")


def draw_compare(d, v, items, ks, C):
    lx, rx = 560, 1360
    first = ks[0] if ks else 0
    for x, name, col in ((lx, v["left"], C["primary"]), (rx, v["right"], C["accent"])):
        if first > 0:
            w = d.textlength(name, font=font(40, True)) + 70
            d.rounded_rectangle((x - w / 2, 190, x + w / 2, 262), 36, fill=mix("#ffffff", col, ease(first)))
            d.text((x, 226), name, font=font(40, True), fill="white", anchor="mm")
    row = min(150, 640 / max(1, len(items)))
    for i, (label, detail) in enumerate(items):
        k = ks[i] if i < len(ks) else 0
        if k <= 0:
            continue
        y = 300 + i * row
        off = 40 * (1 - ease(k))
        for x, text, col, sign in ((lx, label, C["primary"], -1), (rx, detail or "", C["accent"], 1)):
            d.rounded_rectangle((x - 330 + sign * off, y, x + 330 + sign * off, y + row - 22), 18,
                                fill=mix("#ffffff", C["faint"], ease(k)), outline=mix("#ffffff", col, ease(k)), width=3)
            lines = wrap(d, short(text, 10), 600, font(32, True))[:2]
            for j, line in enumerate(lines):
                d.text((x + sign * off, y + (row - 22) / 2 + (j - (len(lines) - 1) / 2) * 40), line,
                       font=font(32, True), fill=mix("#ffffff", C["ink"], ease(k)), anchor="mm")
        if k > 0.6:
            kk = ease((k - 0.6) / 0.4)
            my = y + (row - 22) / 2
            d.line([(lx + 345, my), (lx + 345 + (rx - lx - 690) * kk, my)], fill=C["accent"], width=7)
            if kk > 0.95:
                d.polygon([(rx - 345, my), (rx - 365, my - 13), (rx - 365, my + 13)], fill=C["accent"])
                d.polygon([(lx + 345, my), (lx + 365, my - 13), (lx + 365, my + 13)], fill=C["accent"])


# ---------------------------------------------------------------- the scene over time
def parts_of(b):
    kind = b["kind"]
    if kind == "figure":
        return ["fig"] + [("part", i) for i in range(len(b["parts"]))]
    if kind == "picture":
        return ["fig"] + [("point", i) for i in range(len(b["points"]))]
    if kind == "chart":
        return [("bar", i) for i in range(len(b["chart"]["items"]))]
    if kind == "table":
        return [("row", i) for i in range(min(7, len(b["section"].get("rows") or [])))]
    if kind in ("flow", "cards"):
        return [("item", i) for i in range(len(items_of(b["section"])))]
    if kind == "visual":
        return [("item", i) for i in range(len(b["visual"]["items"]))]
    if kind == "kit":
        return ["fig"] + [("point", i) for i in range(len(b["points"]))]
    return ["fig"]


def voice_times(b):
    """A part appears when the voice says its words; otherwise parts are spread over the narration."""
    parts = parts_of(b)
    words = []
    if b["kind"] == "figure":
        words = [set()] + b.get("part_words", [])
    elif b["kind"] in ("flow", "cards"):
        words = [words_of(t + " " + x) for t, x in items_of(b["section"])]
    elif b["kind"] == "visual":
        words = [words_of(i["label"]) or words_of(i["detail"]) for i in b["visual"]["items"]]
    elif b["kind"] in ("picture", "kit"):
        words = [set()] + [words_of(p) for p in b["points"]]
    elif b["kind"] == "table":
        words = [words_of(" ".join(map(str, r))) for r in b["section"].get("rows") or []]
    end = b["dur"] * 0.82
    even = [0.3 + (end - 0.3) * i / max(1, len(parts)) for i in range(len(parts))]
    times, last = [], 0.0
    for i, part in enumerate(parts):
        t = None
        want = words[i] if i < len(words) else set()
        if want:
            for start, text, _ in b["cues"]:
                if start >= last and len(want & words_of(text)) >= 1:
                    t = start
                    break
        t = even[i] if t is None else t
        t = max(t, last + (0.6 if i else 0.3))
        times.append(t)
        last = t
    if times and times[-1] > end:
        k = (end - 0.3) / max(0.01, times[-1] - 0.3)
        times = [0.3 + (x - 0.3) * k for x in times]
    return times


def silent_times(b):
    return [0.4 + 1.4 * i for i in range(len(parts_of(b)))]


def view_at(b, times, t):
    """The whole figure; one slow zoom to the part the director named (small text only), held, then back."""
    pic = b["pic"]
    aspect = (STAGE[2] - STAGE[0]) / (STAGE[3] - STAGE[1])
    vw, vh = (pic.width, pic.width / aspect) if pic.width / pic.height > aspect else (pic.height * aspect, pic.height)
    full = ((pic.width - vw) / 2, (pic.height - vh) / 2, (pic.width + vw) / 2, (pic.height + vh) / 2)
    zi = b.get("zoom_part")
    if zi is None or not b.get("parts"):
        return full
    p = b["parts"][zi]
    pw, ph = (p[2] - p[0]) * 1.4, (p[3] - p[1]) * 1.4
    z = max(1.0, min(1.5, vw / max(1, pw), vh / max(1, ph)))
    w, h = vw / z, vh / z
    cx, cy = (p[0] + p[2]) / 2, (p[1] + p[3]) / 2
    x0 = min(max(full[0], cx - w / 2), full[2] - w)
    y0 = min(max(full[1], cy - h / 2), full[3] - h)
    close = (x0, y0, x0 + w, y0 + h)
    start = times[zi + 1]
    stop = min(start + 3.5, b["dur"] - 1.6)
    k = ease((t - start) / 1.2) * (1 - ease((t - stop) / 1.2))
    return tuple(a + (c - a) * k for a, c in zip(full, close))


def frame(b, times, t, C, chapter, silent=False):
    img = Image.new("RGB", (W, H), C["paper"])
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((42, 33, 230, 77), 22, fill=C["primary"])
    d.text((136, 55), chapter, font=font(22, True), fill="white", anchor="mm")
    parts = parts_of(b)
    prog = {p: ease((t - s) / 0.7) for p, s in zip(parts, times)}
    if b["kind"] == "title":
        k = ease(t / 0.8)
        kit_draw(d, b.get("kit") or "book", W / 2, 430, 1.25, t, C)
        d.text((W / 2, 760 + 20 * (1 - k)), b["title"], font=font(74, True), fill=mix("#ffffff", C["primary"], k), anchor="mm")
    else:
        k = ease(t / 0.5)
        d.text((W / 2, 112 - 12 * (1 - k)), b["title"], font=font(54, True), fill=C["primary"], anchor="mm")
    if b["kind"] == "figure":
        view = view_at(b, times, t)
        pic = b["pic"]
        crop = pic.crop(tuple(int(v) for v in view))
        bw, bh = STAGE[2] - STAGE[0], STAGE[3] - STAGE[1]
        s = min(bw / crop.width, bh / crop.height)
        size = (max(1, int(crop.width * s)), max(1, int(crop.height * s)))
        # what is revealed: the whole figure faintly, each part fully once the voice reaches it
        # the whole figure is there; while the voice is on one part, the rest dims a little
        active = [i for i in range(len(b["parts"])) if t >= times[i + 1]]
        lit = active[-1] if active else None
        dim = 0.0
        if lit is not None:     # on from the first part, off 2.5 s after the last
            dim = ease((t - times[1]) / 0.4) * (1 - ease((t - min(times[-1] + 2.5, b["dur"] - 1.5)) / 0.5))
        base = int(255 * (1 - 0.5 * dim) * prog.get("fig", 0))
        reveal = Image.new("L", pic.size, base)
        rd = ImageDraw.Draw(reveal)
        if lit is not None and dim > 0:
            rd.rectangle(b["parts"][lit], fill=int(255 * prog.get("fig", 0)))
        alpha = ImageChops.multiply(pic.split()[3], reveal).crop(tuple(int(v) for v in view))
        shown = crop.convert("RGB").resize(size, Image.LANCZOS)
        x = STAGE[0] + (bw - size[0]) // 2
        y = STAGE[1] + (bh - size[1]) // 2
        img.paste(shown, (x, y), alpha.resize(size, Image.LANCZOS))
        if lit is not None and dim > 0.05:
            i = lit
            p = b["parts"][i]
            bx = [x + (p[0] - view[0]) * s, y + (p[1] - view[1]) * s, x + (p[2] - view[0]) * s, y + (p[3] - view[1]) * s]
            bx = [max(x - 6, bx[0]) - 6, max(y - 6, bx[1]) - 6, min(x + size[0] + 6, bx[2]) + 6, min(y + size[1] + 6, bx[3]) + 6]
            if bx[2] - bx[0] > 20 and bx[3] - bx[1] > 20:
                d.rounded_rectangle(bx, 18, outline=mix("#ffffff", C["accent"], dim), width=5)
    elif b["kind"] in ("picture", "kit"):
        kk = prog.get("fig", 0)
        if b["kind"] == "picture":
            pic = b["pic"]
            box = (90, 170, 990, 940)
            s = min((box[2] - box[0]) / pic.width, (box[3] - box[1]) / pic.height) * (0.94 + 0.06 * kk)
            size = (max(1, int(pic.width * s)), max(1, int(pic.height * s)))
            p = pic.resize(size, Image.LANCZOS)
            x = box[0] + (box[2] - box[0] - size[0]) // 2
            y = box[1] + (box[3] - box[1] - size[1]) // 2 + int(20 * (1 - kk))
            shadow = Image.new("RGBA", size, (30, 30, 40, 0))
            shadow.putalpha(p.split()[3].point(lambda a: int(a * 0.16 * kk)).filter(ImageFilter.GaussianBlur(14)))
            img.paste(shadow, (x + 10, y + 16), shadow)
            img.paste(p.convert("RGB"), (x, y), p.split()[3].point(lambda v: int(v * kk)))
        else:
            if kk > 0:
                kit_draw(d, b["kit"], 520, 560, 1.35 * (0.85 + 0.15 * kk), t, C)
        draw_points(d, b["points"], (1060, 200, 1830, 920), [prog.get(("point", i), 0) for i in range(len(b["points"]))], C)
    elif b["kind"] == "visual":
        draw_visual(d, b["visual"], [prog.get(("item", i), 0) for i in range(len(b["visual"]["items"]))], t, C)
    elif b["kind"] == "chart":
        draw_chart(d, b["chart"], (260, 210, 1660, 920), [prog.get(("bar", i), 0) for i in range(len(b["chart"]["items"]))], C)
    elif b["kind"] == "table":
        draw_table(d, b["section"], (140, 210, 1780, 930), [prog.get(("row", i), 0) for i in range(7)], C)
    elif b["kind"] == "flow":
        draw_flow(d, items_of(b["section"]), (110, 230, 1810, 900), [prog.get(("item", i), 0) for i in range(5)], C)
    elif b["kind"] == "cards":
        draw_cards(d, items_of(b["section"]), (110, 210, 1810, 930), [prog.get(("item", i), 0) for i in range(5)], C, [])
    if b.get("credit"):
        d.text((W - 36, H - 30), b["credit"][:140], font=font(19), fill="#8a8f99", anchor="rm")
    if not silent:
        for start, text, end in b["cues"]:
            if start <= t < end + 0.15:
                text = text.replace("AI added · ", "")
                text = re.sub(r"\s+", " ", re.sub(r"[^\u0000-\u024F\u2010-\u2027\u00B7]", "", text)).strip()
                if not text:
                    continue
                w = d.textlength(text, font=font(32))
                d.rounded_rectangle((W / 2 - w / 2 - 22, H - 118, W / 2 + w / 2 + 22, H - 64), 18, fill=C["primary"])
                d.text((W / 2, H - 91), text, font=font(32), fill="white", anchor="mm")
    d.rectangle((42, H - 12, 42 + (W - 84) * min(1, t / b["dur"]), H - 6), fill=C["accent"])
    return img


def encode(frames, path, audio=None, dur=None):
    cmd = [str(FFMPEG), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"]
    if audio:
        cmd += ["-i", str(audio), "-af", "apad", "-t", f"{dur:.2f}", "-c:a", "aac"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        proc.stdin.write(f.tobytes())
    proc.stdin.close(); proc.wait()


NARRATE = """You write narration for beats of an educational video. Each beat shows one slide; the
current narration only reads its title. For each beat write 30 to 55 words that explain the slide to a student,
in the order the figure is read (left to right, top to bottom), naming its parts. Use ONLY facts in the given
text and figure words; no new numbers, names or examples. Plain spoken English, no lists, no markdown.
Return JSON {"beats": {"<n>": "..."}}."""


def call_gemini(system, user):
    env = dict(line.split("=", 1) for line in BACKEND_ENV.read_text(encoding="utf-8").splitlines()
               if "=" in line and not line.startswith("#"))
    model = env.get("SLIDESHIFT_PIPELINE_MODEL", "models/gemini-3.5-flash-lite").strip()
    for attempt in range(4):
        reply = httpx.post("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                           headers={"Authorization": "Bearer " + env["GEMINI_API_KEY"].strip()},
                           json={"model": model, "temperature": 0.3, "response_format": {"type": "json_object"},
                                 "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
                           timeout=180)
        if reply.status_code != 429:
            break
        time.sleep(20)
    reply.raise_for_status()
    body = reply.json()
    return json.loads(body["choices"][0]["message"]["content"]), body.get("usage", {})


YES = ("✓", "✔", "✅", "☑", "Yes", "yes")
NO = ("✗", "✘", "❌", "✕", "No", "no")


def speakable(text):
    """Nothing a voice would read as a symbol name: no emoji, ticks, crosses or arrows."""
    return not re.search(r"[^\u0000-\u024F\u2010-\u2027\u00B7\u2032\u2033]", text)


def narration_ok(text, material):
    """Facts must come from the slide: numbers and names. Ordinary explaining words are fine."""
    if not 20 <= len(text.split()) <= 90:
        return False, "length"
    if not speakable(text):
        return False, "has symbols the voice would read out"
    if re.search(r"\b(beat|scene|video|slide number)\b", text.lower()):
        return False, "talks about the video itself"
    have = set(re.findall(r"\d+(?:\.\d+)?", material))
    for n in re.findall(r"\d+(?:\.\d+)?", text):
        if n not in have:
            return False, f"number {n} is not on the slide"
    known = material.lower()
    names = [m.group(0) for m in re.finditer(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-zA-Z]{2,}", text)]
    new_names = [n for n in names if n.lower()[:5] not in known and n not in ("This", "These", "The", "When", "Here")]
    if new_names:
        return False, f"names not on the slide: {new_names[:4]}"
    words = [w for w in re.findall(r"[a-z]{7,}", text.lower())]
    missing = [w for w in words if w[:6] not in known]
    if words and len(missing) / len(words) > 0.7:
        return False, f"mostly words not on the slide: {missing[:5]}"
    return True, "ok"


def table_narration(section):
    """A table slide read row by row in plain words, by code (used when the model's line is refused)."""
    headers = section.get("headers") or []
    rows = section.get("rows") or []
    if len(headers) < 3 or not rows:
        return None
    lines = []
    for row in rows[:6]:
        name = str(row[0]).replace(chr(10), " ").strip()
        has = [headers[c] for c in range(1, len(row) - 1) if c < len(headers) and str(row[c]).strip() in YES]
        lacks = [headers[c] for c in range(1, len(row) - 1) if c < len(headers) and str(row[c]).strip() in NO]
        last = str(row[-1]).strip()
        verdict = {True: f"so it is {headers[-1].rstrip('?').lower().replace('agent', 'an agent')}",
                   False: f"so it is not {headers[-1].rstrip('?').lower().replace('agent', 'an agent')}"}.get(
            True if last in YES else False if last in NO else None, "")
        def joined(names, last):
            names = [n.lower() for n in names]
            return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {last} " + names[-1]
        part = f"A {name.lower()} has {joined(has, 'and') if has else 'none of these'}"
        if lacks:
            part += f" but no {joined(lacks, 'or')}"
        lines.append(part + (f", {verdict}" if verdict else "") + ".")
    return " ".join(lines)


def speak(text, path):
    import asyncio
    import edge_tts

    async def run():
        talk = edge_tts.Communicate(text, "en-US-AndrewNeural", boundary="WordBoundary")
        audio, words = bytearray(), []
        async for chunk in talk.stream():
            if chunk["type"] == "audio":
                audio += chunk["data"]
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                words.append((chunk["text"], start, start + chunk["duration"] / 1e7))
        return bytes(audio), words

    if path.is_file() and path.with_suffix(".json").is_file():
        return path.read_bytes(), json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    audio, words = asyncio.run(run())
    path.write_bytes(audio)
    path.with_suffix(".json").write_text(json.dumps(words), encoding="utf-8")
    return audio, words


def renarrate(beats, figures_of, out, report):
    short_beats = [b for b in beats if b["k"] >= 1 and len(b["say"].split()) < 12]
    if not short_beats:
        return
    path = out / "narration.json"
    material = {}
    for b in short_beats:
        figure_words = " ".join(w["text"] for f in figures_of.get(b["n"], []) for w in f["words"])
        material[b["n"]] = (" ".join(strings(b["section"])) + " " + figure_words).strip()
    if path.is_file():
        saved = json.loads(path.read_text(encoding="utf-8"))
    else:
        user = "\n\n".join(f"Beat {b['n']}: {b['title']}\nSlide text and figure words: {material[b['n']][:900]}"
                            for b in short_beats)
        reply, usage = call_gemini(NARRATE, user)
        saved = {"beats": reply.get("beats", {}), "usage": usage}
        path.write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "tts").mkdir(exist_ok=True)
    for b in short_beats:
        text = str(saved["beats"].get(str(b["n"]), "")).strip()
        ok, why = narration_ok(text, material[b["n"]] + " " + b["title"])
        report.append({"beat": b["n"], "old": b["say"], "new": text, "check": why})
        if not ok:
            continue
        audio, words = speak(text, out / "tts" / f"b{b['n']}.mp3")
        dur = len(audio) * 8 / 48_000
        cues = []
        for i in range(0, len(words), 7):
            group = words[i:i + 7]
            cues.append([group[0][1], " ".join(w[0] for w in group), group[-1][2]])
        b.update(say=text, audio=audio, dur=round(dur + 0.5, 2), cues=cues)


VISUAL_TYPES = {"cycle": (3, 6), "flow": (2, 5), "stack": (3, 6), "compare": (2, 5), "cards": (2, 4), "bars": (2, 6)}
ZOOM_SHARE = 0.25          # at most a quarter of the scenes zoom
SMALL_TEXT = 18            # text under this many pixels on screen is hard to read

DIRECT = """You are the director of a short teaching video made from lecture slides. For each slide you get its text,
and for most slides the lecturer's figure with facts about it. Ask yourself, for each slide:
1. How can I make this simpler for a student?
2. Is the figure sharp, and is its information enough and clear at video size? (text_px is the height of its text
   on screen; under 18 is hard to read.) Or would a simple chart explain it better?
Weigh it like this: a chart drawn by code is sharp, uses the theme colours and builds step by step with the
voice; a kept figure is shown still, its parts only outlined. So keep a figure only when it holds something a
simple chart can not show (a photo, an illustration, a diagram with many connections, a picture of a real
thing). Rebuild when the figure is really boxes of text, columns, a cycle, steps, levels or a side by side
comparison, and always consider rebuilding when "stretched" is true (it will look soft) or text_px is under 18.
Then decide one of:
- "keep": the figure is clear and worth showing as it is. Set "zoom" to the label of the ONE part worth a closer
  look ONLY when its text is too small to read; otherwise null. Most slides need no zoom.
- "rebuild": replace the figure (or a text only slide) with a simple chart drawn in the video's colours:
  cycle (3 to 6 steps that repeat), flow (2 to 5 steps in order), stack (3 to 6 levels from basic to advanced,
  listed from the bottom level up), compare (two sides, 2 to 5 rows of matching pairs: label is the left side,
  detail the right side; set "left" and "right" to the two side names), cards (2 to 4 separate ideas),
  bars (2 to 6 numbers written on the slide, in "value"). Choose this when the figure is blurry, crowded,
  decorative, or is really a list or a sequence drawn as a picture, or when a text slide holds a sequence,
  levels, a comparison or numbers.
- "none": no figure or chart helps (course admin, thanks, a part title).
For cards and flow, give each item an "icon": the drawing that best stands for it, one of: """ + ", ".join(KIT) + """.
Labels and details use words from the slide text or the figure only: a label at most 4 words, a detail at most
10 words. No new facts, no numbers that are not on the slide.
For a table, explain it row by row in words ("a smart thermostat has autonomy and perception, so it is an
agent"); never read out symbols such as ticks or crosses.
Also write "say": 35 to 60 words of narration that explains the slide simply, in the order the visual is built,
naming each label as it appears. Spoken English, no lists, never mention slides, beats, scenes or the video.
Return JSON {"slides": {"<n>": {"simpler": "...", "figure_ok": true or false, "why": "...",
"decision": "keep" or "rebuild" or "none", "zoom": null or "...",
"visual": null or {"type": "...", "title": "...", "left": "...", "right": "...",
"items": [{"label": "...", "detail": "...", "value": "...", "icon": "..."}]}, "say": "..."}}}"""


def figure_facts(fig):
    pic = fig["picture"]
    shown = min((STAGE[2] - STAGE[0]) / pic.width, (STAGE[3] - STAGE[1]) / pic.height)
    heights = sorted(w["box"][3] - w["box"][1] for w in fig["words"]) or [0]
    return {"pixels": f"{pic.width}x{pic.height}", "shown_at": round(shown, 2),
            "text_px": round(heights[len(heights) // 4] * shown * 0.8),
            "stretched": shown > 1.6, "words": len(fig["words"])}


def jpeg_uri(picture, side=768):
    im = flat(picture)
    im.thumbnail((side, side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def material_of(b, figures_of):
    figure_words = " ".join(w["text"] for f in figures_of.get(b["n"], []) for w in f["words"])
    return (b["title"] + " " + " ".join(strings(b["section"])) + " " + figure_words).strip()


def direct(beats, figures_of, out):
    path = out / "director.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    content = [{"type": "text", "text": "The slides of one chapter follow."}]
    for b in beats:
        if b["k"] < 1:
            continue
        figs = figures_of.get(b["n"], [])
        text = f"Slide {b['n']}: {b['title']}\nText: {' '.join(strings(b['section']))[:700]}"
        if figs:
            fig = max(figs, key=lambda f: f["picture"].width * f["picture"].height)
            text += f"\nFigure facts: {json.dumps(figure_facts(fig))}"
            content.append({"type": "text", "text": text})
            content.append({"type": "image_url", "image_url": {"url": jpeg_uri(fig["picture"])}})
        else:
            content.append({"type": "text", "text": text + "\nNo figure."})
    reply, usage = call_gemini(DIRECT, content)
    result = {"slides": reply.get("slides", {}), "usage": usage}
    path.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    return result


def on_slide(text, material, share):
    """Numbers must be on the slide; most content words too (first 5 letters)."""
    nums = set(re.findall(r"\d+(?:\.\d+)?", material))
    if any(n not in nums for n in re.findall(r"\d+(?:\.\d+)?", str(text))):
        return False
    known = material.lower()
    ws = [w for w in re.findall(r"[a-z]{4,}", str(text).lower()) if w not in STOP]
    return not ws or sum(w[:5] in known for w in ws) / len(ws) >= share


def check_visual(v, material, heading):
    if not isinstance(v, dict) or v.get("type") not in VISUAL_TYPES:
        return None, "no visual"
    lo, hi = VISUAL_TYPES[v["type"]]
    items = []
    for i in v.get("items") or []:
        if not isinstance(i, dict) or not str(i.get("label", "")).strip():
            continue
        label, detail = str(i["label"]).strip(), str(i.get("detail") or "").strip()
        if len(label.split()) > 5 or not on_slide(label, material, 0.7):
            return None, f"label {label!r} is not on the slide"
        if detail and (len(detail.split()) > 14 or not on_slide(detail, material, 0.6)):
            detail = ""
        item = {"label": label, "detail": detail, "icon": i.get("icon") if i.get("icon") in KIT else None}
        if v["type"] == "bars":
            value = str(i.get("value", "")).strip().rstrip("%")
            if number(value) is None or value not in set(re.findall(r"\d+(?:\.\d+)?", material)):
                return None, f"value {value!r} is not on the slide"
            item["value"] = value
        items.append(item)
    if not lo <= len(items) <= hi:
        return None, f"{len(items)} items for a {v['type']}"
    title = str(v.get("title") or "").strip()
    out = {"type": v["type"], "title": title if title and on_slide(title, material, 0.6) else heading, "items": items}
    if v["type"] == "compare":
        left, right = str(v.get("left") or "").strip(), str(v.get("right") or "").strip()
        if not (left and right and on_slide(left, material, 0.7) and on_slide(right, material, 0.7)):
            return None, "compare sides are not on the slide"
        out.update(left=left, right=right)
    return out, "kept"


def voice_all(beats, directed, figures_of, out, report):
    """The director's narration for every slide, checked. A refused line is asked again once with the reason;
    still refused: a table is read by code, and a line the voice can not say is never kept."""
    (out / "tts").mkdir(exist_ok=True)
    results = {}
    for b in beats:
        entry = directed["slides"].get(str(b["n"])) or {}
        text = str(entry.get("say") or "").strip()
        if b["k"] < 1:
            continue
        ok, why = narration_ok(text, material_of(b, figures_of)) if text else (False, "missing")
        rows = b["section"].get("rows") or []
        if ok and len(rows) >= 2:              # a table is explained row by row
            def named_row(label):
                ws = [w for w in re.findall(r"[a-z]{4,}", str(label).lower())]
                return sum(w[:5] in text.lower() for w in ws) >= max(1, len(ws) - 1)
            named = sum(named_row(r[0]) for r in rows)
            if named < len(rows):
                ok, why = False, f"names {named} of {len(rows)} rows"
        results[b["n"]] = (text, ok, why)
    refused = [b for b in beats if b["n"] in results and not results[b["n"]][1]]
    path = out / "director_retry.json"
    if refused:
        if path.is_file():
            retry = json.loads(path.read_text(encoding="utf-8"))
        else:
            user = "\n\n".join(
                f"Slide {b['n']}: {b['title']}\nText: {material_of(b, figures_of)[:700]}\n"
                f"Your line was refused because: {results[b['n']][2]}. Write it again." for b in refused)
            reply, usage = call_gemini(RETRY, user)
            retry = {"say": reply.get("say", {}), "usage": usage}
            path.write_text(json.dumps(retry, indent=1, ensure_ascii=False), encoding="utf-8")
        for b in refused:
            text = str(retry["say"].get(str(b["n"])) or "").strip()
            if text:
                ok, why = narration_ok(text, material_of(b, figures_of))
                results[b["n"]] = (text, ok, "retry: " + why)
    for b in beats:
        if b["n"] not in results:
            continue
        text, ok, why = results[b["n"]]
        if not ok:
            coded = table_narration(b["section"])
            if coded:
                text, ok, why = coded, True, why + "; table read by code"
            elif not speakable(b["say"]):
                text, ok, why = re.sub(r"[^\u0000-\u024F]", " ", b["say"]), True, why + "; symbols removed"
        report.append({"beat": b["n"], "old": b["say"], "new": text, "check": why, "used": ok})
        if not ok:
            continue
        text = re.sub(r"\s+", " ", text).strip()
        audio, words = speak(text, out / "tts" / f"b{b['n']}_{hashlib.sha1(text.encode()).hexdigest()[:8]}.mp3")
        dur = len(audio) * 8 / 48_000
        cues = [[g[0][1], " ".join(w[0] for w in g), g[-1][2]] for g in (words[i:i + 7] for i in range(0, len(words), 7))]
        b.update(say=text, audio=audio, dur=round(dur + 0.6, 2), cues=cues)


RETRY = """You write narration for a teaching video. Each line below was refused by a check; the reason is given.
Write each again: 35 to 60 words, explaining the slide simply, using only facts, names and numbers on the slide,
no symbols, never mentioning slides, beats or the video. For a table, go row by row in words.
Return JSON {"say": {"<n>": "..."}}."""


def main():
    run_id, name = sys.argv[1], sys.argv[2]
    out = HERE / "fpa4" / name
    out.mkdir(parents=True, exist_ok=True); CACHE.mkdir(parents=True, exist_ok=True)
    beats, book, theme, chapter_title = load(run_id)
    P, A = theme.get("primary", "#232F3B"), theme.get("accent", "#6463EF")
    C = {"primary": P, "accent": A, "ink": "#2b2f36", "paper": "#FFFFFF", "soft": mix(A, "#ffffff", 0.55),
         "faint": mix(P, "#ffffff", 0.92)}
    for b in beats:
        b["figs"] = b["section"].get("figures") or []
    judge = Judge()
    moves = []
    figures_of = assign_figures(beats, book, judge, moves)
    for b in beats:
        b["figs"] = figures_of.get(b["n"], [])
    planned = plan(beats, out)
    report = []
    voice_report = []
    directed = direct(beats, figures_of, out)
    voice_all(beats, directed, figures_of, out, voice_report)
    decisions = []
    for b in beats:
        entry = directed["slides"].get(str(b["n"])) or {}
        b["decision"] = entry.get("decision")
        b["why"] = entry.get("why")
        b["visual"] = None
        if b["decision"] == "rebuild":
            b["visual"], vnote = check_visual(entry.get("visual"), material_of(b, figures_of), b["title"])
        else:
            vnote = "-"
        b["zoom"] = entry.get("zoom") if b["decision"] == "keep" else None
        decisions.append({"beat": b["n"], "title": b["title"], "simpler": entry.get("simpler"),
                          "figure_ok": entry.get("figure_ok"), "decision": b["decision"], "why": b["why"],
                          "visual": (entry.get("visual") or {}).get("type"), "visual_check": vnote, "zoom": b["zoom"]})
    print("decisions", json.dumps(decisions, ensure_ascii=False)[:3000], flush=True)
    print("narration", json.dumps(voice_report, ensure_ascii=False)[:1500], flush=True)
    build(beats, figures_of, planned, judge, report)
    zooms = sorted([b for b in beats if b.get("zoom_part") is not None], key=lambda b: b.get("text_px", 99))
    allowed = max(1, round(ZOOM_SHARE * len(beats)))
    for i, b in enumerate(zooms):                        # zoom only small text, and only a few scenes
        if i >= allowed or b.get("text_px", 99) >= SMALL_TEXT:
            b["zoom_part"] = None
    kinds = {}
    for b in beats:
        kinds[b["kind"]] = kinds.get(b["kind"], 0) + 1
    (out / "report.json").write_text(json.dumps({"run": run_id, "usage": planned.get("usage"), "scenes": kinds,
                                                 "figure_moves": moves, "narration": voice_report,
                                                 "director": decisions, "director_usage": directed.get("usage"),
                                                 "zooms": [b["n"] for b in beats if b.get("zoom_part") is not None],
                                                 "beats": report}, indent=1,
                                                ensure_ascii=False, default=str), encoding="utf-8")
    print("scenes", kinds, "moves", moves, flush=True)
    shots = []
    for b in beats:
        times = voice_times(b)
        shots.append(frame(b, times, min(b["dur"] - 0.2, max((times[-1] if times else 0) + 3.0, b["dur"] * 0.9)), C,
                           "CHAPTER 01").resize((480, 270)))
    cols = 4
    sheet = Image.new("RGB", (cols * 486, math.ceil(len(shots) / cols) * 276), "#cccccc")
    for i, s in enumerate(shots):
        sheet.paste(s, ((i % cols) * 486, (i // cols) * 276))
    sheet.save(out / "sheet.png")
    if "--video" in sys.argv:
        parts = []
        for b in beats:
            audio = out / f"b{b['n']}.mp3"
            audio.write_bytes(b["audio"])
            times = voice_times(b)
            frames = (frame(b, times, i / FPS, C, "CHAPTER 01") for i in range(int(b["dur"] * FPS) + 1))
            encode(frames, out / f"b{b['n']}.mp4", audio, b["dur"])
            parts.append(out / f"b{b['n']}.mp4")
            print("beat", b["n"], "encoded", flush=True)
        (out / "parts.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
        subprocess.run([str(FFMPEG), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                        str(out / "parts.txt"), "-c", "copy", str(out / f"{name}_round4.mp4")], check=True)
        print("video done", flush=True)
    if "--slides" in sys.argv:
        for n in [int(x) for x in sys.argv[sys.argv.index("--slides") + 1].split(",")]:
            b = beats[n - 1]
            times = silent_times(b)
            length = (times[-1] if times else 0) + 3.0
            bb = {**b, "dur": length}
            frames = (frame(bb, times, i / FPS, C, "CHAPTER 01", silent=True) for i in range(int(length * FPS) + 1))
            encode(frames, out / f"slide_{n}.mp4")
            print("slide done", n, flush=True)


if __name__ == "__main__":
    main()
