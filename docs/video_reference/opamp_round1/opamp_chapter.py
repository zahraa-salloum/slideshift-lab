"""Prototype: the connected chapter video on the ELEC 320 op amp deck (slides that are pictures).

New scene kinds for circuits, computed by code from the values on the slide:
* waves: the op amp circuit drawn beside an oscilloscope. The model names the circuit (inverting,
  non inverting, follower, summing, difference, integrator, differentiator) and copies the resistor,
  capacitor and input values from the slide; code computes the output with the op amp formulas.
* transfer: the output characteristic, vo against v2 - v1: the slope Aod, then saturation.
The slides are pictures, so their words are read by OCR and every label and value is checked against them.

Run: protovenv python -I opamp_chapter.py [--video]
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import fpa4  # noqa: E402
import explain_anim as ex  # noqa: E402
import chapter_anim as ca  # noqa: E402

font, ease, mix, wrap, short = fpa4.font, fpa4.ease, fpa4.mix, fpa4.wrap, fpa4.short
W, H, FPS = ca.W, ca.H, ca.FPS
HERE = Path(__file__).parent
DECK = HERE / "opamp"
OUT = HERE / "chapter" / "opamp"
SLIDES = [2, 3, 6, 7, 11, 12, 14, 16, 18]
THEME = {"primary": "#840031", "accent": "#FD6965"}
CIRCUITS = ("inverting", "noninverting", "follower", "summing", "difference", "integrator", "differentiator")

ex.CATALOG["waves"] = ("an op amp circuit working, with its input and output waveforms on a scope. params: circuit (one of "
                       + ", ".join(CIRCUITS) + "), r1, r2, c, vin: values exactly as written on the slide (for "
                       "example \"10k\", \"100k\", \"0.25\"), empty when not written. items: 1 to 3 short points.")
ex.CATALOG["transfer"] = ("an op amp's output characteristic: vo against the input difference, a steep straight part then "
                          "saturation at the supplies. params: none needed. items: 1 to 3 short points.")
ex.LIMITS["waves"] = (1, 3)
ex.LIMITS["transfer"] = (1, 3)
ca.LIMITS.update({"waves": (1, 3), "transfer": (1, 3)})
ca.TYPES = ca.TYPES + ("waves", "transfer")
ca.SYSTEM = ca.SYSTEM.replace("- cards: 2 to 4", "- waves: " + ex.CATALOG["waves"] + "\n- transfer: "
                              + ex.CATALOG["transfer"] + "\n- cards: 2 to 4") + (
    "\nA slide whose title names one of these circuits (inverting, non inverting, voltage follower or buffer, summing, "
    "difference, integrator, differentiator) MUST be a waves scene with that circuit, with r1, r2, vin copied when the "
    "slide writes them (an example slide usually does). The output characteristic is a transfer scene. "
    "Each say MUST be 30 to 55 words: explain what the student sees happening, not only names.")


# ---------------------------------------------------------------- the slides, read by OCR
def read_slides():
    cache = DECK / "ocr.json"
    if cache.is_file():
        return json.loads(cache.read_text(encoding="utf-8"))
    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR()
    found = {}
    for n in SLIDES:
        result, _ = ocr(str(DECK / f"slide_{n}.png"))
        lines = sorted(((min(p[1] for p in b), min(p[0] for p in b), t, (max(p[1] for p in b) - min(p[1] for p in b)))
                        for b, t, c in (result or []) if float(c) > 0.5))
        wordy = [line for line in lines[:6] if len(re.findall(r"[A-Za-z]{3,}", line[2])) >= 1 and len(line[2]) >= 6]
        title = (max(wordy[:3], key=lambda line: line[3])[2] if wordy else f"Slide {n}")
        found[n] = {"title": title, "text": " ".join(line[2] for line in lines)}
    cache.write_text(json.dumps(found, indent=1, ensure_ascii=False), encoding="utf-8")
    return found


def picked_slides():
    read = read_slides()
    picked = []
    for n in SLIDES:
        r = read[str(n)] if str(n) in read else read[n]
        picked.append({"n": n, "heading": r["title"], "section": {"heading": r["title"], "text": r["text"], "items": []},
                       "material": r["title"] + " " + r["text"]})
    return picked, [DECK / f"slide_{n}.png" for n in SLIDES]


# ---------------------------------------------------------------- values from the slide
def value(text):
    """'100k', '10 kΩ', '0.25', '1M' -> a number. None when it is not a value."""
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*([kKmMuµn]?)\s*(?:Ω|ohm|ohms|V|volts?|F)?\s*", str(text or ""))
    if not m:
        return None
    scale = {"": 1, "k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "n": 1e-9}[m.group(2)]
    return float(m.group(1)) * scale


def check_circuit(spec, material):
    """The circuit is one we can simulate; every value is written on the slide (its digits are in the OCR text)."""
    params = spec.get("params") or {}
    circuit = str(params.get("circuit") or "").lower().replace("-", "").replace(" ", "")
    if spec["type"] == "waves" and circuit not in CIRCUITS:
        return None, f"circuit {circuit!r} can not be simulated"
    digits = set(re.findall(r"\d+(?:\.\d+)?", material))
    kept = {"circuit": circuit}
    for key in ("r1", "r2", "c", "vin"):
        raw = str(params.get(key) or "").strip()
        number = value(raw)
        if raw and number is not None and re.match(r"-?\d+(?:\.\d+)?", raw).group(0).lstrip("-") in digits:
            kept[key] = {"shown": raw, "value": number}
    return {**spec, "params": kept}, "kept"


def gain_text(p):
    """The gain as code computes it from the values on the slide, with the formula."""
    c = p["circuit"]
    r1, r2 = p.get("r1"), p.get("r2")
    if c == "follower":
        return "Av = 1", 1.0
    if c in ("inverting", "noninverting", "difference") and r1 and r2:
        g = r2["value"] / r1["value"]
        if c == "noninverting":
            return f"Av = 1 + {r2['shown']} / {r1['shown']} = {1 + g:g}", 1 + g
        if c == "difference":
            return f"vo = {r2['shown']} / {r1['shown']} · (v2 − v1)", g
        return f"Av = −{r2['shown']} / {r1['shown']} = −{g:g}", -g
    if c == "inverting":
        return "Av = −R2 / R1", -4.0
    if c == "noninverting":
        return "Av = 1 + R2 / R1", 3.0
    if c == "difference":
        return "vo = (R2/R1)(v2 − v1)", 1.0
    if c == "summing":
        return "vo = −(v1 + v2 + v3)", -1.0
    if c == "integrator":
        return "vo = −(1/RC) ∫ vi dt", -1.0
    return "vo = −RC · dvi/dt", -1.0


# ---------------------------------------------------------------- circuit drawing
def resistor(d, a, b, C, label=""):
    (x0, y0), (x1, y1) = a, b
    n, amp = 6, 14
    pts = [(x0, y0)]
    for i in range(1, 2 * n):
        f = i / (2 * n)
        x, y = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
        off = amp if i % 2 else -amp
        if x0 == x1:
            x += off
        else:
            y += off
        pts.append((x, y))
    pts.append((x1, y1))
    d.line(pts, fill=C["ink"], width=4, joint="curve")
    if label:
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        d.text((mx, my - 34) if y0 == y1 else (mx + 30, my), label, font=font(26, True), fill=C["primary"],
               anchor="mm" if y0 == y1 else "lm")


def capacitor(d, a, b, C, label=""):
    (x0, y0), (x1, y1) = a, b
    mx = (x0 + x1) / 2
    d.line([(x0, y0), (mx - 8, y0)], fill=C["ink"], width=4)
    d.line([(mx + 8, y0), (x1, y1)], fill=C["ink"], width=4)
    d.line([(mx - 8, y0 - 24), (mx - 8, y0 + 24)], fill=C["ink"], width=6)
    d.line([(mx + 8, y0 - 24), (mx + 8, y0 + 24)], fill=C["ink"], width=6)
    if label:
        d.text((mx, y0 - 44), label, font=font(26, True), fill=C["primary"], anchor="mm")


def ground(d, x, y, C):
    d.line([(x, y), (x, y + 20)], fill=C["ink"], width=4)
    for i, w in enumerate((26, 17, 8)):
        d.line([(x - w, y + 20 + i * 8), (x + w, y + 20 + i * 8)], fill=C["ink"], width=4)


def wire(d, pts, C, glow=0.0):
    d.line(pts, fill=mix(C["ink"], C["accent"], glow), width=4, joint="curve")


def source(d, x, y, C, label):
    d.ellipse((x - 28, y - 28, x + 28, y + 28), outline=C["ink"], width=4)
    d.arc((x - 16, y - 10, x, y + 10), 180, 360, fill=C["accent"], width=4)
    d.arc((x, y - 10, x + 16, y + 10), 0, 180, fill=C["accent"], width=4)
    d.text((x, y - 50), label, font=font(26, True), fill=C["accent"], anchor="mm")


def opamp(d, cx, cy, C):
    d.polygon([(cx - 90, cy - 105), (cx - 90, cy + 105), (cx + 110, cy)], outline=C["primary"], fill=C["faint"])
    d.line([(cx - 90, cy - 105), (cx - 90, cy + 105), (cx + 110, cy), (cx - 90, cy - 105)], fill=C["primary"], width=5)
    d.text((cx - 70, cy - 52), "−", font=font(34, True), fill=C["primary"], anchor="mm")
    d.text((cx - 70, cy + 52), "+", font=font(34, True), fill=C["primary"], anchor="mm")
    return (cx - 90, cy - 52), (cx - 90, cy + 52), (cx + 110, cy)


def draw_circuit(d, p, C, glow):
    """The circuit of the scene, left of the scope. Values are the slide's, else the symbols R1, R2, C."""
    c = p["circuit"]
    r1 = (p.get("r1") or {}).get("shown") or "R1"
    r2 = (p.get("r2") or {}).get("shown") or ("Rf" if c == "summing" else "R2")
    cap = (p.get("c") or {}).get("shown") or "C"
    cx, cy = 470, 600
    minus, plus, out = opamp(d, cx, cy, C)
    ox = out[0] + 70
    wire(d, [out, (ox, out[1])], C, glow)
    d.ellipse((ox - 8, out[1] - 8, ox + 8, out[1] + 8), fill=C["primary"])
    d.text((ox + 16, out[1]), "vo", font=font(30, True), fill=C["primary"], anchor="lm")
    top = cy - 220
    if c in ("inverting", "integrator", "differentiator", "summing", "difference"):
        n = (minus[0] - 70, minus[1])
        wire(d, [n, minus], C, glow)
        wire(d, [n, (n[0], top)], C, glow)
        wire(d, [(out[0] + 30, top), (out[0] + 30, out[1])], C, glow)
        if c == "integrator":
            capacitor(d, (n[0], top), (out[0] + 30, top), C, cap)
        else:
            resistor(d, (n[0], top), (out[0] + 30, top), C, r2)
        if c == "summing":
            for k, dy in enumerate((-110, 0, 110)):
                y = n[1] + dy
                source(d, 140, y, C, f"v{k + 1}")
                resistor(d, (170, y), (n[0] - 40, y), C, "R" if k == 1 else "")
                wire(d, [(n[0] - 40, y), (n[0], y), n], C, glow)
        else:
            source(d, 140, n[1], C, "v1" if c == "difference" else "vi")
            if c == "differentiator":
                capacitor(d, (168, n[1]), n, C, cap)
            else:
                resistor(d, (168, n[1]), n, C, r1)
        if c == "difference":
            q = (plus[0] - 70, plus[1])
            source(d, 140, q[1] + 120, C, "v2")
            resistor(d, (168, q[1] + 120), (q[0], q[1] + 120), C, "R3")
            wire(d, [(q[0], q[1] + 120), q, plus], C, glow)
            resistor(d, (q[0], q[1] + 120), (q[0], q[1] + 220), C, "R4")
            ground(d, q[0], q[1] + 220, C)
        else:
            wire(d, [plus, (plus[0] - 40, plus[1]), (plus[0] - 40, plus[1] + 60)], C, glow)
            ground(d, plus[0] - 40, plus[1] + 60, C)
    else:   # noninverting, follower: the input goes to +
        source(d, 140, plus[1] + 90, C, "vi")
        wire(d, [(168, plus[1] + 90), (plus[0] - 50, plus[1] + 90), (plus[0] - 50, plus[1]), plus], C, glow)
        n = (minus[0] - 50, minus[1])
        wire(d, [minus, n, (n[0], top)], C, glow)
        if c == "follower":
            wire(d, [(n[0], top), (out[0] + 30, top), (out[0] + 30, out[1])], C, glow)
        else:
            resistor(d, (n[0], top), (out[0] + 30, top), C, r2)
            wire(d, [(out[0] + 30, top), (out[0] + 30, out[1])], C, glow)
            resistor(d, (n[0] - 0, n[1]), (n[0], n[1] + 150), C, r1)
            ground(d, n[0], n[1] + 150, C)


# ---------------------------------------------------------------- signals, computed by code
def signals(p, x):
    """(inputs, output) over phase x (radians), each a list of arrays. Output from the op amp law."""
    c = p["circuit"]
    _, g = gain_text(p)
    if c == "summing":
        ins = [np.sin(x), 0.6 * np.sin(2 * x + 1), 0.4 * np.ones_like(x)]
        return ins, -(ins[0] + ins[1] + ins[2])
    if c == "difference":
        v1, v2 = np.sin(x), 0.5 * np.sin(x + 1.2)
        return [v1, v2], g * (v2 - v1)
    if c == "integrator":
        vin = np.sign(np.sin(x))
        out = -np.cumsum(vin) * (x[1] - x[0]) if len(x) > 1 else -vin
        return [vin], out - out.mean()
    if c == "differentiator":
        tri = 2 / math.pi * np.arcsin(np.sin(x))
        return [tri], -np.sign(np.cos(x))
    vin = np.sin(x)
    return [vin], g * vin


def scope(d, box, C, curves, progress, names, amplitudes, colors=None):
    """One plot: a grid, a zero line, and curves drawn up to `progress` (0..1) with a bright dot at the tip."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, 18, fill="#fbfbfd", outline=C["faint"], width=3)
    for i in range(1, 8):
        gx = x0 + (x1 - x0) * i / 8
        d.line([(gx, y0 + 10), (gx, y1 - 10)], fill="#eceef3", width=2)
    mid = (y0 + y1) / 2
    d.line([(x0 + 10, mid), (x1 - 10, mid)], fill="#c9ccd6", width=2)
    top = max(1e-9, max(float(np.max(np.abs(cv))) for cv in curves))
    half = (y1 - y0) / 2 - 26
    cols = colors or [C["accent"], "#c2185b", "#9aa0a8"]
    for k, (cv, name) in enumerate(zip(curves, names)):
        count = max(2, int(len(cv) * progress))
        xs = np.linspace(x0 + 20, x1 - 20, len(cv))[:count]
        ys = mid - cv[:count] / top * half
        d.line(list(zip(xs, ys)), fill=cols[k % 3], width=6, joint="curve")
        d.ellipse((xs[-1] - 9, ys[-1] - 9, xs[-1] + 9, ys[-1] + 9), fill=cols[k % 3])
        d.text((x0 + 22 + k * 110, y0 + 24), name, font=font(28, True), fill=cols[k % 3], anchor="lm")
    if amplitudes:
        d.text((x1 - 20, y0 + 24), amplitudes, font=font(26, True), fill=C["ink"], anchor="rm")


def draw_waves(d, spec, ks, t, C):
    p = spec["params"]
    progress = ease(min(1.0, t / max(1.0, spec.get("dur", 10) * 0.75)))
    glow = 0.5 + 0.5 * math.sin(t * 4)
    draw_circuit(d, p, C, glow * 0.6)
    x = np.linspace(0, 4 * math.pi, 400)
    ins, out = signals(p, x)
    names = ["v1", "v2", "v3"][:len(ins)] if len(ins) > 1 else ["vi"]
    amp_in = ""
    if p.get("vin"):
        amp_in = f"peak {p['vin']['shown']} V"
    scope(d, (900, 200, 1830, 520), C, ins, progress, names, amp_in)
    text, g = gain_text(p)
    amp_out = ""
    if p.get("vin") and p["circuit"] in ("inverting", "noninverting", "follower"):
        amp_out = f"peak {abs(g * p['vin']['value']):g} V"           # computed by code: Av × vi
    scope(d, (900, 560, 1830, 880), C, [out], max(0.0, progress - 0.03), ["vo"], amp_out, [C["primary"]])
    d.rounded_rectangle((900, 898, 1830, 952), 14, fill=C["faint"])
    d.text((1365, 925), text, font=font(32, True), fill=C["primary"], anchor="mm")


def draw_transfer(d, spec, ks, t, C):
    """vo against vd = v2 − v1: a steep straight line through zero, flat at the supplies. A dot sweeps vd."""
    x0, y0, x1, y1 = 360, 200, 1560, 900
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    d.line([(x0, cy), (x1, cy)], fill=C["ink"], width=3)
    d.line([(cx, y0), (cx, y1)], fill=C["ink"], width=3)
    d.text((x1 + 10, cy), "v2 − v1", font=font(30, True), fill=C["ink"], anchor="lm")
    d.text((cx, y0 - 12), "vo", font=font(30, True), fill=C["ink"], anchor="mb")
    sat = 260
    knee = 70
    pts = [(x0, cy + sat), (cx - knee, cy + sat), (cx + knee, cy - sat), (x1, cy - sat)]
    k = ease(t / 2.5)
    d.line(pts[:2] + [(pts[1][0] + (pts[2][0] - pts[1][0]) * k, pts[1][1] + (pts[2][1] - pts[1][1]) * k)],
           fill=C["primary"], width=7)
    if k > 0.99:
        d.line(pts[2:], fill=C["primary"], width=7)
        d.text((x1, cy - sat - 20), "V+", font=font(30, True), fill=C["primary"], anchor="rb")
        d.text((x0, cy + sat + 20), "V−", font=font(30, True), fill=C["primary"], anchor="lt")
        d.text((cx + knee + 20, cy - 40), "slope = Aod", font=font(30, True), fill=C["accent"], anchor="lm")
    if t > 2.5:
        vd = math.sin((t - 2.5) * 1.1)
        px = cx + vd * (x1 - cx) * 0.9
        py = cy - max(-sat, min(sat, (px - cx) / knee * sat))
        d.line([(px, cy), (px, py)], fill=C["soft"], width=3)
        d.line([(cx, py), (px, py)], fill=C["soft"], width=3)
        d.ellipse((px - 16, py - 16, px + 16, py + 16), fill=C["accent"])
        saturated = abs(py - cy) >= sat - 1
        d.text((W / 2, 925), "saturated: vo stays at the supply" if saturated else "linear: vo = Aod (v2 − v1)",
               font=font(30, True), fill=C["accent"] if saturated else C["primary"], anchor="mm")


_ORIGINAL = fpa4.draw_visual


def draw_any(d, v, ks, t, C):
    if v["type"] == "waves":
        return draw_waves(d, v, ks, t, C)
    if v["type"] == "transfer":
        return draw_transfer(d, v, ks, t, C)
    return _ORIGINAL(d, v, ks, t, C)


fpa4.draw_visual = draw_any
_POS = ca.item_pos


def item_pos(spec, i):
    if spec["type"] == "waves":
        return 1365, 540
    if spec["type"] == "transfer":
        return 960, 550
    return _POS(spec, i)


ca.item_pos = item_pos


SPOKEN = {1.0: "one", 2.0: "two", 3.0: "three", 4.0: "four", 5.0: "five", 10.0: "ten", 11.0: "eleven", 20.0: "twenty"}


def what_you_see(p):
    """One sentence about the scope, from the values code computed (never from the model)."""
    c = p["circuit"]
    _, g = gain_text(p)
    known = bool(p.get("r1") and p.get("r2"))      # a gain from the slide's own resistors, else no number
    size = (SPOKEN.get(abs(g), f"{abs(g):g}") + " times ") if known else ""
    if c == "inverting":
        line = f"On the scope, the output is {size}bigger than the input and upside down."
        if p.get("vin") and p.get("r1") and p.get("r2"):
            line += f" An input of {p['vin']['shown']} volts gives {g * p['vin']['value']:g} volts."
        return line
    if c == "noninverting":
        return f"On the scope, the output is {size}bigger than the input and in step with it."
    if c == "follower":
        return "On the scope, the output follows the input exactly: the gain is one."
    if c == "summing":
        return "On the scope, the output is the three inputs added together and turned upside down."
    if c == "difference":
        return "On the scope, the output follows the difference between the two inputs."
    if c == "integrator":
        return "On the scope, a square wave in becomes a triangle out: the output adds up the input over time."
    return "On the scope, a triangle wave in becomes a square wave out: the output follows how fast the input changes."


KEYWORDS = [("non-inverting", "noninverting"), ("noninverting", "noninverting"), ("inverting", "inverting"),
            ("follower", "follower"), ("buffer", "follower"), ("summing", "summing"), ("difference", "difference"),
            ("integrator", "integrator"), ("differentiator", "differentiator")]


def circuit_in(title):
    t = title.lower()
    return next((c for word, c in KEYWORDS if word in t), None)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    picked, pictures = picked_slides()
    planned = ca.plan(None, picked, pictures, OUT)
    stops, _, scenes, notes = ca.checked(planned["plan"], picked)
    by_n = {p["n"]: p for p in picked}
    for s in scenes:
        # A slide titled with a circuit is shown working, even when the model's labels were refused.
        named = circuit_in(by_n[s["n"]]["heading"])
        if named and s["type"] not in ("waves", "transfer"):
            notes.append({"slide": s["n"], "made a circuit scene by code": named})
            raw = next((r for r in planned["plan"].get("scenes") or [] if r.get("section") == s["n"]), {})
            s.update(type="waves", params={**(raw.get("params") or {}), **(s.get("params") or {}), "circuit": named},
                     items=s["items"][:3] or [{"label": by_n[s["n"]]["heading"], "detail": ""}])
        if s["type"] in ("waves", "transfer"):
            kept, why = check_circuit(s, by_n[s["n"]]["material"])
            if kept is None:
                notes.append({"slide": s["n"], "circuit refused": why})
                s.update(type="cards")
            else:
                s.update(kept)
                if s["type"] == "waves":                       # what the scope shows, said by code
                    refused = any(n.get("section") == s["n"] and "narration" in n for n in notes)
                    head = re.sub(r"[^A-Za-z0-9 ,:-]", "", by_n[s["n"]]["heading"]).strip()
                    s["say"] = (f"{head}. " if refused else s["say"].rstrip() + " ") + what_you_see(s["params"])
    C = {"primary": THEME["primary"], "accent": THEME["accent"], "ink": "#2b2f36", "paper": "#FFFFFF",
         "soft": mix(THEME["accent"], "#ffffff", 0.55), "faint": mix(THEME["primary"], "#ffffff", 0.9)}
    (OUT / "tts").mkdir(exist_ok=True)
    import hashlib
    import time
    for s in scenes:
        path = OUT / "tts" / f"s{s['n']}_{hashlib.sha1(s['say'].encode()).hexdigest()[:8]}.mp3"
        for attempt in range(4):
            try:
                audio, words = fpa4.speak(s["say"], path)
                break
            except Exception as error:   # noqa: BLE001
                print("voice failed, again:", type(error).__name__, flush=True); time.sleep(5)
        s["audio"] = audio
        s["dur"] = round(len(audio) * 8 / 48_000 + 0.8, 2)
        s["cues"] = [[g[0][1], " ".join(w[0] for w in g), g[-1][2]] for g in (words[i:i + 7] for i in range(0, len(words), 7))]
        s["times"] = ca.item_times(s, s["cues"], s["dur"])
    report = {"usage": planned.get("usage"), "thread": stops, "notes": notes,
              "scenes": [{k: v for k, v in s.items() if k not in ("audio", "cues", "times")} for s in scenes]}
    (OUT / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps({"thread": stops, "notes": notes,
                      "scenes": [(s["n"], s["type"], (s.get("params") or {}).get("circuit"), s.get("carry")) for s in scenes]},
                     ensure_ascii=False, default=str), flush=True)
    tiles = []
    for i, s in enumerate(scenes):
        tiles.append(ca.scene_frame(s, s["times"], s["dur"] * 0.92, C, stops).resize((480, 270)))
    sheet = Image.new("RGB", (3 * 486, math.ceil(len(tiles) / 3) * 276), "#cccccc")
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % 3) * 486, (i // 3) * 276))
    sheet.save(OUT / "sheet.png")
    if "--video" in sys.argv:
        import subprocess
        parts = []
        for i, s in enumerate(scenes):
            mp3 = OUT / f"s{s['n']}.mp3"; mp3.write_bytes(s["audio"])
            frames = (ca.scene_frame(s, s["times"], f / FPS, C, stops) for f in range(int(s["dur"] * FPS)))
            ca.encode(frames, OUT / f"scene_{i}.mp4", mp3, s["dur"]); parts.append(OUT / f"scene_{i}.mp4")
            if i + 1 < len(scenes):
                ca.encode(ca.transition_frames(s, scenes[i + 1], C, stops), OUT / f"link_{i}.mp4", None, ca.TRANSITION)
                parts.append(OUT / f"link_{i}.mp4")
            print("scene", i, "done", flush=True)
        (OUT / "parts.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
        subprocess.run([str(ca.FFMPEG), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                        str(OUT / "parts.txt"), "-c", "copy", str(OUT / "opamp_connected.mp4")], check=True)
        print("video done", flush=True)


if __name__ == "__main__":
    main()
