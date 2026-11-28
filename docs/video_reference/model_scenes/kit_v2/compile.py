"""Kit v2: the model gives structure, code lays it out and runs it (KIT2.md).

compile_scene(spec) turns the model's structure into drawing pieces of the renderer (Kit.tsx): every position
and size is chosen here, every algorithm (DFS, BFS, UCS) runs here, every circuit output is computed here.
Each piece says where its content comes from: "slide" (checked against the slide), "code" (computed) or
"ui" (fixed words of the kit, like "Fringe").
"""
from __future__ import annotations

import heapq
import math
import re

FULL = (80, 215, 1840, 935)
LEFT = (80, 215, 1150, 935)
SIDE = (1210, 215, 1840, 935)


def est_lines(text: str, width: float, size: float) -> int:
    return max(1, math.ceil(len(text) * size * 0.52 / max(40.0, width)))


def fit_box(title: str, body: str, width: float, title_size=34, body_size=26) -> float:
    h = 36 + est_lines(title, width - 40, title_size) * title_size * 1.3
    if body:
        h += 10 + est_lines(body, width - 40, body_size) * body_size * 1.35
    return h + 24


# ---------------------------------------------------------------- lists
def lay_list(v, region, out):
    items = v.get("items") or []
    style = v.get("style") or "cards"
    x0, y0, x1, y1 = region
    if style == "bullets":
        sizes = (30, 24)
        heights = [fit_box(i.get("title", ""), i.get("body", ""), x1 - x0, *sizes) for i in items]
        gap = 22
        while sum(heights) + gap * (len(items) - 1) > y1 - y0 and sizes[0] > 20:
            sizes = (sizes[0] - 2, sizes[1] - 2)
            heights = [fit_box(i.get("title", ""), i.get("body", ""), x1 - x0, *sizes) for i in items]
        y = y0 + max(0, (y1 - y0 - sum(heights) - gap * (len(items) - 1)) / 2)
        for k, (item, h) in enumerate(zip(items, heights)):
            out.append(dict(id=f"i{k}", kind="box", x=x0, y=round(y), w=x1 - x0, h=round(h), title=item.get("title", ""),
                            body=item.get("body", ""), titleSize=sizes[0], bodySize=sizes[1], style="primary" if k % 2 == 0 else "accent",
                            at=item.get("at"), src="slide"))
            y += h + gap
        return
    n = max(1, len(items))
    gap = 90 if style == "steps" else 40
    w = (x1 - x0 - gap * (n - 1)) / n
    h = max(fit_box(i.get("title", ""), i.get("body", ""), w) for i in items) if items else 200
    h = min(h, y1 - y0)
    y = y0 + (y1 - y0 - h) / 2
    for k, item in enumerate(items):
        out.append(dict(id=f"i{k}", kind="box", x=round(x0 + k * (w + gap)), y=round(y), w=round(w), h=round(h),
                        title=item.get("title", ""), body=item.get("body", ""), style="primary" if k % 2 == 0 else "accent",
                        at=item.get("at"), src="slide"))
        if style == "steps" and k:
            out.append(dict(id=f"a{k}", kind="arrow", **{"from": f"i{k - 1}", "to": f"i{k}"}, style="accent", at=item.get("at"), src="ui"))


def lay_compare(v, region, out):
    x0, y0, x1, y1 = region
    rows = v.get("rows") or []
    col = (x1 - x0 - 120) / 2
    out.append(dict(id="hl", kind="box", x=x0, y=y0, w=round(col), h=80, title=v.get("left", ""), style="primary", at=0, src="slide"))
    out.append(dict(id="hr", kind="box", x=round(x0 + col + 120), y=y0, w=round(col), h=80, title=v.get("right", ""), style="accent",
                    at=0, src="slide"))
    space = y1 - y0 - 110
    h = min(150, (space - 18 * (len(rows) - 1)) / max(1, len(rows)))
    for k, r in enumerate(rows):
        y = y0 + 110 + k * (h + 18)
        out.append(dict(id=f"l{k}", kind="box", x=x0, y=round(y), w=round(col), h=round(h), title=r.get("left", ""), titleSize=28,
                        style="primary", at=r.get("at"), src="slide"))
        out.append(dict(id=f"r{k}", kind="box", x=round(x0 + col + 120), y=round(y), w=round(col), h=round(h), title=r.get("right", ""),
                        titleSize=28, style="accent", at=r.get("at"), src="slide"))
        out.append(dict(id=f"c{k}", kind="arrow", **{"from": f"l{k}", "to": f"r{k}"}, style="accent", at=r.get("at"), src="ui"))


def lay_cycle(v, region, out):
    x0, y0, x1, y1 = region
    items = v.get("items") or []
    n = len(items)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    bw, bh = 290, 100
    rx, ry = (x1 - x0) / 2 - bw / 2 - 10, (y1 - y0) / 2 - bh / 2 - 10
    for k, item in enumerate(items):
        a = -math.pi / 2 + 2 * math.pi * k / n
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        out.append(dict(id=f"i{k}", kind="box", x=round(x - bw / 2), y=round(y - bh / 2), w=bw, h=bh, title=item.get("label", ""),
                        titleSize=30, style="primary" if k % 2 == 0 else "accent", at=item.get("at"), src="slide"))
    for k, item in enumerate(items):
        out.append(dict(id=f"a{k}", kind="arrow", **{"from": f"i{k}", "to": f"i{(k + 1) % n}"}, style="soft",
                        at=items[(k + 1) % n].get("at") if k + 1 < n else items[-1].get("at"), src="ui"))
    if v.get("center"):
        out.append(dict(id="ctr", kind="text", x=round(cx), y=round(cy - 22), text=v["center"], size=36, align="center",
                        style="primary", at=items[0].get("at") if items else 0, src="slide"))
    out.append(dict(id="mv", kind="mover", along=[f"i{k}" for k in range(n)] + ["i0"], style="accent",
                    at=items[-1].get("at") if items else 0, per=1.2, loop=True, src="ui"))


def lay_stack(v, region, out):
    x0, y0, x1, y1 = region
    items = v.get("items") or []
    n = max(1, len(items))
    gap = 16
    h = (y1 - y0 - gap * (n - 1)) / n
    for k, item in enumerate(items):        # item 0 is the basic level, at the bottom
        y = y1 - (k + 1) * h - k * gap
        indent = k * 40
        out.append(dict(id=f"i{k}", kind="box", x=round(x0 + indent), y=round(y), w=round(x1 - x0 - 2 * indent), h=round(h),
                        title=item.get("title", ""), body=item.get("body", ""), titleSize=min(32, h * 0.32), bodySize=min(24, h * 0.24),
                        style="primary" if k % 2 == 0 else "accent", at=item.get("at"), src="slide"))


def lay_chart(v, region, out):
    x0, y0, x1, y1 = region
    bars = [{"label": b.get("label", ""), "value": float(b["valueNumber"])} for b in v.get("bars") or [] if "valueNumber" in b]
    out.append(dict(id="ch", kind="bars", x=x0, y=y0 + 40, w=x1 - x0, h=y1 - y0 - 80, items=bars, style="primary",
                    at=v.get("at"), src="slide"))


def lay_formulas(v, region, out):
    x0, y0, x1, y1 = region
    lines = v.get("lines") or []
    n = max(1, len(lines))
    step = min(150, (y1 - y0) / n)
    for k, line in enumerate(lines):
        out.append(dict(id=f"f{k}", kind="tex", x=round(x0 + 40), y=round(y0 + (y1 - y0 - step * n) / 2 + k * step), tex=line.get("tex", ""),
                        size=56, style="primary", at=line.get("at"), src="slide"))


# ---------------------------------------------------------------- trees and graphs, and the search run by code
def tree_layout(nodes, children, root, region):
    x0, y0, x1, y1 = region
    depth, order = {root: 0}, []

    def walk(n, d):
        depth[n] = d
        kids = children.get(n, [])
        if not kids:
            order.append(n)
        for c in kids:
            walk(c, d + 1)
    walk(root, 0)
    levels = max(depth.values()) + 1
    cell_w = (x1 - x0) / max(1, len(order))
    cell_h = (y1 - y0) / levels
    pos = {}

    def place(n):
        kids = children.get(n, [])
        if not kids:
            pos[n] = (x0 + (order.index(n) + 0.5) * cell_w, y0 + (depth[n] + 0.5) * cell_h)
        else:
            for c in kids:
                place(c)
            pos[n] = (sum(pos[c][0] for c in kids) / len(kids), y0 + (depth[n] + 0.5) * cell_h)
    place(root)
    r = max(18, min(52, cell_w * 0.36, cell_h * 0.3))
    return pos, r


def graph_layout(nodes, adj, start, region):
    x0, y0, x1, y1 = region
    layer, seen, frontier = {start: 0}, {start}, [start]
    while frontier:
        nxt = []
        for n in frontier:
            for m in adj.get(n, []):
                if m not in seen:
                    seen.add(m); layer[m] = layer[n] + 1; nxt.append(m)
        frontier = nxt
    for n in nodes:
        layer.setdefault(n, max(layer.values(), default=0) + 1)
    cols = max(layer.values()) + 1
    by = {}
    for n in nodes:
        by.setdefault(layer[n], []).append(n)
    pos = {}
    for c, members in by.items():
        for k, n in enumerate(members):
            pos[n] = (x0 + (c + 0.5) * (x1 - x0) / cols, y0 + (k + 0.5) * (y1 - y0) / len(members))
    r = max(20, min(50, (x1 - x0) / cols * 0.3, (y1 - y0) / max(len(m) for m in by.values()) * 0.3))
    return pos, r


def search(run, start, goal, adj, cost, tree):
    """The expansion order and the fringe before each expansion, as the algorithm runs (no model involved)."""
    steps = []
    if run == "ucs":
        fringe = [(0.0, 0, start, (start,))]
        counter = 1
        while fringe and len(steps) < 25:
            g, _, n, path = heapq.heappop(fringe)
            path_seen = set(path[:-1])
            if not tree and n in {s["node"] for s in steps}:
                continue
            steps.append({"node": n, "fringe": [f"{p[-1]}" for _, _, _, p in sorted(fringe)], "g": g})
            if n == goal:
                break
            for m in adj.get(n, []):
                if tree or m not in path_seen:
                    heapq.heappush(fringe, (g + cost.get((n, m), 1.0), counter, m, path + (m,)))
                    counter += 1
        return steps
    fringe = [start]
    expanded = set()
    while fringe and len(steps) < 25:
        n = fringe.pop() if run == "dfs" else fringe.pop(0)
        if not tree and n in expanded:
            continue
        steps.append({"node": n, "fringe": list(fringe)})
        expanded.add(n)
        if n == goal:
            break
        kids = [m for m in adj.get(n, []) if tree or m not in expanded]
        fringe.extend(reversed(kids) if run == "dfs" else kids)     # DFS: the leftmost child is expanded first
    return steps


def lay_search(v, region_main, region_side, out, is_tree):
    nodes = {n["id"]: n.get("label", n["id"]) for n in v.get("nodes") or []}
    adj, cost = {}, {}
    for e in v.get("edges") or []:
        a, b = e[0], e[1]
        adj.setdefault(a, []).append(b)
        if len(e) > 2 and e[2] not in (None, ""):
            cost[(a, b)] = float(e[2])
    start = v.get("root") if is_tree else v.get("start")
    run = v.get("run") or "none"
    main = region_main if run != "none" else FULL
    if is_tree:
        pos, r = tree_layout(nodes, adj, start, main)
    else:
        pos, r = graph_layout(list(nodes), adj, start, main)
    at = v.get("at")
    for e in v.get("edges") or []:
        a, b = e[0], e[1]
        label = str(e[2]) if len(e) > 2 and e[2] not in (None, "") else None
        out.append(dict(id=f"e_{a}_{b}", kind="arrow", **{"from": f"n_{a}", "to": f"n_{b}"}, label=label, style="soft", at=at, src="slide"))
    for n, label in nodes.items():
        x, y = pos[n]
        out.append(dict(id=f"n_{n}", kind="node", x=round(x), y=round(y), r=round(r), label=label,
                        style="accent" if n == v.get("goal") else "primary", at=at, src="slide"))
    if run == "none":
        return []
    steps = search(run, start, v.get("goal"), adj, cost, is_tree)
    run_at = v.get("run_at")
    for k, s in enumerate(steps):
        x, y = pos[s["node"]]
        out.append(dict(id=f"x{k}", kind="node", x=round(x), y=round(y), r=round(r), label=nodes[s["node"]], filled=True,
                        style="accent" if s["node"] == v.get("goal") else "primary", at=("step", k), overlay=True, src="code"))
    out.append(dict(id="mv", kind="mover", along=[f"n_{s['node']}" for s in steps], style="accent", at=("step", 0), trail=False, src="code"))
    sx0, sy0, sx1, sy1 = region_side
    name = {"dfs": "Fringe (a stack: last in, first out)", "bfs": "Fringe (a queue: first in, first out)",
            "ucs": "Fringe (cheapest path cost first)"}[run]
    out.append(dict(id="fh", kind="text", x=sx0, y=sy0, text=name, size=26, style="ink", at=run_at, src="ui"))
    out.append(dict(id="eh", kind="text", x=sx0, y=sy0 + 200, text="Expanded, in order", size=26, style="ink", at=run_at, src="ui"))
    for k, s in enumerate(steps):
        fr = ", ".join(nodes.get(m, m) for m in s["fringe"]) or "empty"
        out.append(dict(id=f"fr{k}", kind="text", x=sx0, y=sy0 + 50, text=fpa_short(fr, 60), size=34, style="primary",
                        at=("step", k), until=("step", k + 1) if k + 1 < len(steps) else None, src="code"))
        done = " ".join(nodes[t["node"]] for t in steps[:k + 1])
        out.append(dict(id=f"ex{k}", kind="text", x=sx0, y=sy0 + 250, text=fpa_short(done, 40), size=34, style="accent",
                        at=("step", k), until=("step", k + 1) if k + 1 < len(steps) else None, src="code"))
    if steps and steps[-1]["node"] == v.get("goal"):
        extra = f", path cost {steps[-1]['g']:g}" if run == "ucs" else ""
        out.append(dict(id="gl", kind="text", x=sx0, y=sy0 + 400, text=f"Goal {nodes[v['goal']]} reached after {len(steps)} expansions{extra}",
                        size=28, style="primary", at=("step", len(steps) - 1), src="code"))
    return steps


def fpa_short(text, n):
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


# ---------------------------------------------------------------- circuits
def value(text):
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*([kKMmuµn]?)\s*(?:Ω|ohms?|V|F)?\s*", str(text or ""))
    return float(m.group(1)) * {"": 1, "k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "n": 1e-9}[m.group(2)] if m else None


def ohms(shown):
    return re.sub(r"^([\d.]+)\s*([kKM]?)$", lambda m: f"{m.group(1)}\\,\\text{{{m.group(2)}}}\\Omega", shown)


def lay_circuit(v, out):
    c = v.get("circuit")
    at = v.get("at")
    ox, oy = 90, 300
    P = lambda x, y: [x + ox, y + oy]          # noqa: E731
    r1, r2, cap, vin = (str(v.get(k) or "").strip() for k in ("r1", "r2", "c", "vin"))
    lab1 = f"R_1 = {ohms(r1)}" if r1 else ("C" if c == "differentiator" else "R_1")
    lab2 = f"R_2 = {ohms(r2)}" if r2 else ("C" if c == "integrator" else "R_2")
    add = lambda **kw: out.append({"at": at, "src": "ui", **kw})   # noqa: E731
    add(id="op", kind="opamp", x=ox + 445, y=oy + 345)
    add(id="wo", kind="wire", points=[P(560, 345), P(690, 345)])
    add(id="vo", kind="tex", x=ox + 705, y=oy + 322, tex="v_o", size=40, style="primary")
    add(id="wf1", kind="wire", points=[P(330, 290), P(300, 290), P(300, 110), P(380, 110)])
    add(id="wf2", kind="wire", points=[P(520, 110), P(620, 110), P(620, 345)])
    feedback = "capacitor" if c == "integrator" else "resistor"
    if c == "follower":
        add(id="wf3", kind="wire", points=[P(380, 110), P(520, 110)])
    else:
        add(id="rf", kind=feedback, **{"from": P(380, 110), "to": P(520, 110)}, label=lab2)
    if c in ("inverting", "integrator", "differentiator"):
        add(id="src", kind="source", x=ox + 80, y=oy + 380, label="v_i")
        add(id="ws", kind="wire", points=[P(80, 352), P(80, 290), P(160, 290)])
        add(id="r1", kind="capacitor" if c == "differentiator" else "resistor", **{"from": P(160, 290), "to": P(280, 290)}, label=lab1,
            labelBelow=True)
        add(id="wr", kind="wire", points=[P(280, 290), P(330, 290)])
        add(id="wp", kind="wire", points=[P(330, 400), P(290, 400), P(290, 470)])
        add(id="g1", kind="ground", x=ox + 290, y=oy + 470)
        add(id="wg", kind="wire", points=[P(80, 408), P(80, 470)])
        add(id="g2", kind="ground", x=ox + 80, y=oy + 470)
    else:
        if c == "noninverting":
            add(id="r1", kind="resistor", **{"from": P(160, 290), "to": P(280, 290)}, label=lab1, labelBelow=True)
            add(id="wr", kind="wire", points=[P(280, 290), P(330, 290)])
            add(id="wl", kind="wire", points=[P(160, 290), P(120, 290), P(120, 340)])
            add(id="g0", kind="ground", x=ox + 120, y=oy + 340)
        add(id="src", kind="source", x=ox + 200, y=oy + 470, label="v_i")
        add(id="ws", kind="wire", points=[P(200, 442), P(200, 400), P(330, 400)])
        add(id="wg", kind="wire", points=[P(200, 498), P(200, 530)])
        add(id="g2", kind="ground", x=ox + 200, y=oy + 530)
    # gain, computed by code from the slide's values
    g, tex1, tex2 = None, None, None
    a, b = value(r1), value(r2)
    if c == "follower":
        g, tex1 = 1.0, "A_v = 1"
    elif c in ("inverting", "noninverting") and a and b:
        g = -b / a if c == "inverting" else 1 + b / a
        tex1 = (f"A_v = -\\frac{{R_2}}{{R_1}} = -\\frac{{{ohms(r2)}}}{{{ohms(r1)}}} = {g:g}" if c == "inverting"
                else f"A_v = 1 + \\frac{{R_2}}{{R_1}} = 1 + \\frac{{{ohms(r2)}}}{{{ohms(r1)}}} = {g:g}")
    elif c == "inverting":
        tex1 = "A_v = -\\frac{R_2}{R_1}"
    elif c == "noninverting":
        tex1 = "A_v = 1 + \\frac{R_2}{R_1}"
    elif c == "integrator":
        tex1 = "v_o = -\\frac{1}{RC}\\int v_i\\,dt"
    else:
        tex1 = "v_o = -RC\\,\\frac{dv_i}{dt}"
    vin_v = value(vin)
    if g is not None and vin_v is not None:
        tex2 = f"v_o = A_v\\,v_i = {g:g} \\times {vin}\\,\\text{{V}} = {g * vin_v:g}\\,\\text{{V}}"
    wave_in = {"integrator": "square", "differentiator": "triangle"}.get(c, "sine")
    wave_out = {"integrator": "triangle", "differentiator": "square"}.get(c, "sine")
    invert = c in ("inverting", "integrator", "differentiator") and (g is None or g < 0)
    add(id="sc1", kind="scope", x=960, y=215, w=880, h=250, traces=[{"label": "v_i", "wave": wave_in, "gainValue": 1}])
    add(id="sc2", kind="scope", x=960, y=490, w=880, h=250,
        traces=[{"label": "v_o", "wave": wave_out, "gainValue": abs(g) if g else 1, "invert": invert, "color": "primary"}])
    out.append(dict(id="eq1", kind="tex", x=960, y=770, tex=tex1, size=40, style="primary", at=at, src="code"))
    if tex2:
        out.append(dict(id="eq2", kind="tex", x=960, y=850, tex=tex2, size=40, style="ink", at=at, src="code"))


# ---------------------------------------------------------------- the scene
def compile_scene(spec):
    v = spec.get("visual") or {}
    kind = v.get("kind")
    notes = spec.get("notes") or []
    forms = spec.get("formulas") or []
    side_used = bool(notes or forms) or (kind in ("tree", "graph") and (v.get("run") or "none") != "none")
    main = LEFT if side_used else FULL
    out, steps = [], []
    if kind == "list":
        lay_list(v, main, out)
    elif kind == "compare":
        lay_compare(v, main, out)
    elif kind == "cycle":
        lay_cycle(v, main, out)
    elif kind == "stack":
        lay_stack(v, main, out)
    elif kind == "chart":
        lay_chart(v, main, out)
    elif kind == "formulas":
        lay_formulas(v, main, out)
    elif kind in ("tree", "graph"):
        steps = lay_search(v, LEFT, SIDE, out, kind == "tree")
    elif kind == "circuit":
        lay_circuit(v, out)
    # notes and formulas in the side column (below the fringe when a search runs)
    sx0, sy, sx1, sy1 = SIDE
    if steps:
        sy += 470
    for k, n in enumerate(notes[:3]):
        h = fit_box(n.get("text", ""), "", sx1 - sx0, 28)
        out.append(dict(id=f"nt{k}", kind="box", x=sx0, y=round(sy), w=sx1 - sx0, h=round(h), title=n.get("text", ""), titleSize=28,
                        style="primary" if k % 2 == 0 else "accent", at=n.get("at"), src="slide"))
        sy += h + 16
    for k, f in enumerate(forms[:3]):
        if "calc" in f:
            out.append(dict(id=f"fm{k}", kind="calc", x=sx0, y=round(sy), tex=f["calc"], expr=f.get("expr", ""), vars=f.get("vars") or {},
                            size=34, style="primary", at=f.get("at"), src="code"))
        else:
            out.append(dict(id=f"fm{k}", kind="tex", x=sx0, y=round(sy), tex=f.get("tex", ""), size=34, style="primary", at=f.get("at"),
                            src="slide"))
        sy += 70
    return out, steps
