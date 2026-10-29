"""Deterministic template renderer.

Turns a SlideSpec into one self contained 1280 by 720 HTML slide. Every
color comes from the four theme variables and every position from the CSS
below, so the model has no way to change either.
"""
from __future__ import annotations

from html import escape

from .config import SLIDE_HEIGHT, SLIDE_WIDTH
from .diagram_render import page_assets
from .figures import figure_html, on_fixed_slides
from .schemas import Item, SlideSpec, Theme

BASE_FONT_PX = 24
SMALLEST_EM = 0.85          # the smallest scaled text in the stylesheet (table cells)
FIT_SCALES = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5]
WIDE = 1.4                  # a figure this many times wider than tall goes under the text, not beside it
DENSE_ROWS = 8              # a table with more rows gets tighter rows, so a long one still fits the slide

CSS = """
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{width:%(w)dpx;height:%(h)dpx;overflow:hidden;position:relative;
  background:var(--background);color:var(--text);
  font-family:"Segoe UI",Arial,Helvetica,sans-serif;font-size:%(font)spx;line-height:1.35}
.strip{height:14px;background:var(--primary)}
.content{padding:40px 64px 0 64px}
h1{margin:0;color:var(--primary);font-size:1.75em;line-height:1.15}
.rule{width:96px;height:6px;background:var(--accent);margin:14px 0 26px 0}
.subtitle{font-size:1.1em;margin-top:10px}
ul,ol{margin:0;padding:0;list-style:none}
li{position:relative;padding-left:1.4em;margin-bottom:0.55em}
ul li::before{content:"";position:absolute;left:0;top:0.45em;width:0.5em;height:0.5em;background:var(--accent)}
ul li.plain,ol>li.plain{padding-left:0;counter-increment:none}
ul li.plain::before,ol>li.plain::before{content:none}
ul.sub{margin-top:0.4em;font-size:0.9em}
ul.sub li{margin-bottom:0.3em}
ul.sub li::before{background:var(--background);border:2px solid var(--accent)}
ol{counter-reset:step}
ol>li{counter-increment:step}
ol>li::before{content:counter(step);position:absolute;left:0;top:0;color:var(--primary);font-weight:700}
.hidden{visibility:hidden}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:48px}
.col h2{margin:0 0 12px 0;padding-top:10px;border-top:6px solid var(--accent);color:var(--primary);font-size:1.15em}
table{border-collapse:collapse;width:100%%;font-size:0.85em}
th{background:var(--primary);color:var(--background);text-align:left;padding:10px 14px}
td{padding:10px 14px;border-bottom:2px solid var(--primary)}
table.dense{line-height:1.2}
table.dense th,table.dense td{padding:0.25em 0.6em}
.caption{margin:0 0 14px 0}
.callout{border-left:12px solid var(--accent);padding:6px 0 6px 28px;font-size:1.3em;margin-bottom:24px}
.controls{margin-top:22px}
button{font:inherit;font-size:0.85em;padding:8px 22px;margin-right:12px;cursor:pointer;
  background:var(--primary);color:var(--background);border:2px solid var(--primary)}
.options button{display:block;width:100%%;text-align:left;margin:0 0 12px 0;
  background:var(--background);color:var(--text)}
.options button.right{background:var(--primary);color:var(--background)}
.options button.wrong{border-color:var(--accent);text-decoration:line-through}
.question{font-size:1.15em;margin-bottom:20px}
.explanation{margin-top:14px}
.cover{height:%(h)dpx;background:var(--primary);color:var(--background);
  display:flex;flex-direction:column;justify-content:center;padding:0 96px}
.cover h1{color:var(--background);font-size:2.4em}
.cover .rule{margin:22px 0}
.withfig{display:grid;grid-template-columns:1fr 1fr;gap:40px;align-items:start}
.side{display:flex;flex-direction:column;gap:16px}
.fig img{display:block;width:auto;height:auto;max-width:100%%;max-height:480px;margin:0 auto}
.side.many .fig img{max-height:232px}
.content.below{display:flex;flex-direction:column;height:%(below)dpx;padding-bottom:48px}
.figs{flex:1;min-height:0;display:flex;gap:24px;justify-content:center;margin-top:18px}
.figs .fig{min-height:0;min-width:0;height:100%%}
.figs .fig img{max-height:100%%}
.pageno{position:absolute;right:28px;bottom:16px;font-size:%(foot)dpx;color:var(--text)}
.cover-pageno{color:var(--background)}
"""

STEPS_SCRIPT = """
(function(){var items=document.querySelectorAll('ol > li'),shown=1;
function draw(){for(var i=0;i<items.length;i++){items[i].classList.toggle('hidden',i>=shown);}}
document.getElementById('next').onclick=function(){if(shown<items.length){shown++;draw();}};
document.getElementById('back').onclick=function(){if(shown>1){shown--;draw();}};
})();
"""

QUIZ_SCRIPT = """
(function(){var answer=%d,buttons=document.querySelectorAll('.options button');
function mark(i){buttons[i].className=(i===answer)?'right':'wrong';}
for(var i=0;i<buttons.length;i++){(function(i){buttons[i].onclick=function(){mark(i);};})(i);}
document.getElementById('show').onclick=function(){mark(answer);
document.getElementById('explanation').className='explanation';};
})();
"""


def min_scale(min_font_px: int) -> float:
    """Smallest scale that keeps the smallest template text readable."""
    return min_font_px / (BASE_FONT_PX * SMALLEST_EM)


def fit_scales(min_font_px: int) -> list[float]:
    floor = min_scale(min_font_px)
    return [scale for scale in FIT_SCALES if scale >= floor - 1e-9] or [1.0]


def _list(items: list[Item], tag: str = "ul", hide_after_first: bool = False) -> str:
    parts = []
    for index, item in enumerate(items):
        names = (["hidden"] if hide_after_first and index > 0 else []) + ([] if item.bullet else ["plain"])
        cls = f' class="{" ".join(names)}"' if names else ""
        sub = ""
        if item.sub:
            sub = '<ul class="sub">' + "".join(f"<li>{escape(entry)}</li>" for entry in item.sub) + "</ul>"
        parts.append(f"<li{cls}>{escape(item.text)}{sub}</li>")
    return f"<{tag}>{''.join(parts)}</{tag}>"


def _heading(spec: SlideSpec) -> str:
    if not spec.title:
        return ""
    return f"<h1>{escape(spec.title)}</h1><div class=\"rule\"></div>"


def _body(spec: SlideSpec, figures: dict[str, dict]) -> tuple[str, str]:
    """Return (inner html, inline script) for the slide.

    Figures sit beside the content, or fill the slide in the figure layout. A cover and a quiz have none.
    """
    if spec.layout == "title":
        subtitle = f'<div class="subtitle">{escape(spec.subtitle)}</div>' if spec.subtitle else ""
        return (f'<div class="cover"><h1>{escape(spec.title)}</h1>'
                f'<div class="rule"></div>{subtitle}</div>'), ""
    content, script = _content(spec)
    pictures = figure_html(spec.figures, on_fixed_slides(figures)) if spec.layout != "quiz" else ""
    shown = [figures[figure_id] for figure_id in spec.figures if figure_id in figures]
    if pictures and (spec.layout == "figure" or all(f["width"] >= WIDE * f["height"] for f in shown)):
        # Wide figures go under the content and take the rest of the slide.
        return (f'<div class="strip"></div><div class="content below">{_heading(spec)}{content}'
                f'<div class="figs">{pictures}</div></div>'), script
    if pictures:
        side = "side many" if len(set(spec.figures)) > 1 else "side"
        content = f'<div class="withfig"><div>{content}</div><div class="{side}">{pictures}</div></div>'
    return f'<div class="strip"></div><div class="content">{_heading(spec)}{content}</div>', script


def _content(spec: SlideSpec) -> tuple[str, str]:
    """What goes under the heading, for every layout but the cover: (html, inline script)."""
    if spec.layout == "bullets":
        return _list(spec.items), ""

    if spec.layout == "steps":
        controls = ('<div class="controls"><button id="back" type="button">Back</button>'
                    '<button id="next" type="button">Next</button></div>')
        return _list(spec.items, "ol", hide_after_first=True) + controls, STEPS_SCRIPT

    if spec.layout == "two_column":
        columns = []
        for column in (spec.left, spec.right):
            heading = f"<h2>{escape(column.heading)}</h2>" if column and column.heading else ""
            columns.append(f'<div class="col">{heading}{_list(column.items if column else [])}</div>')
        return f'<div class="cols">{"".join(columns)}</div>', ""

    caption = f'<p class="caption">{escape(spec.text)}</p>' if spec.text else ""
    if spec.layout == "table":
        header = ""
        if spec.headers:
            header = "<tr>" + "".join(f"<th>{escape(cell)}</th>" for cell in spec.headers) + "</tr>"
        rows = "".join(
            "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>" for row in spec.rows
        )
        dense = ' class="dense"' if len(spec.rows) > DENSE_ROWS else ""
        return f"{caption}<table{dense}>{header}{rows}</table>", ""

    if spec.layout == "callout":
        box = f'<div class="callout">{escape(spec.text)}</div>' if spec.text else ""
        return box + (_list(spec.items) if spec.items else ""), ""

    if spec.layout == "figure":
        return caption, ""

    # quiz
    options = "".join(f'<button type="button">{escape(option)}</button>' for option in spec.options)
    explanation = (f'<div id="explanation" class="explanation hidden">{escape(spec.explanation)}</div>'
                   if spec.explanation else '<div id="explanation" class="explanation hidden"></div>')
    html = (f'<div class="question">{escape(spec.question)}</div>'
            f'<div class="options">{options}</div>'
            '<div class="controls"><button id="show" type="button">Show answer</button></div>'
            + explanation)
    return html, QUIZ_SCRIPT % spec.answer_index


def render_slide(spec: SlideSpec, theme: Theme, number: int, total: int,
                 scale: float = 1.0, min_font_px: int = 14, figures: dict[str, dict] | None = None) -> str:
    """Build the full HTML document for one slide. `figures` are the pictures from figures.sources()."""
    font = f"{BASE_FONT_PX * scale:.2f}".rstrip("0").rstrip(".")
    css = CSS % {"w": SLIDE_WIDTH, "h": SLIDE_HEIGHT, "font": font, "foot": max(14, min_font_px),
                 "below": SLIDE_HEIGHT - 14}
    variables = ";".join(f"--{name}:{value}" for name, value in theme.colors().items())
    inner, script = _body(spec, figures or {})
    diagram_css, diagram_script = page_assets(inner)
    css += diagram_css
    script += diagram_script
    page_class = "pageno cover-pageno" if spec.layout == "title" else "pageno"
    script_tag = f"<script>{script}</script>" if script else ""
    return (
        "<!DOCTYPE html>\n"
        f'<html lang="en"><head><meta charset="utf-8"><title>Slide {number}</title>'
        f"<style>:root{{{variables}}}{css}</style></head>"
        f"<body>{inner}<div class=\"{page_class}\">{number} / {total}</div>{script_tag}</body></html>"
    )
