"""Figures: the pictures, charts and diagrams on a slide.

When a deck is uploaded, every picture on a page is cropped at full quality and saved
next to the deck with an id such as s18f1. The model only lists those ids. Code puts
each picture in the page, decides its size and checks that every figure from the
slides is shown exactly once. The pixels inside a figure are the lecturer's own, so
the color check does not look inside them.

Diagrams drawn with shapes (not pictures) are not found yet.

With the figure mode setting on "rebuild", a figure the model could read is drawn again
as a diagram (diagrams.py). Its source then carries "diagram", and figure_html shows that
instead of the picture, under the same data-figure id, so the figures check is unchanged.
"""
from __future__ import annotations

import base64
import re
from collections import Counter
from html import escape
from pathlib import Path

import pymupdf

from .schemas import Figure, SlideIR

MIN_SIDE_PT = 40          # smaller pictures are icons or bullets
MIN_AREA = 0.02           # share of the page a picture must cover to count as a figure
MAX_AREA = 0.9            # a picture covering more than this is a background or a scan
REPEAT_SHARE = 0.5        # a picture on more than this share of the pages is a logo
MAX_WIDTH_PX = 1400       # figures are saved at most this wide
MIN_SHAPE_PT = 20         # a drawn shape shorter than this on both sides is a bullet mark, not part of a diagram

_SHOWN = re.compile(r'data-figure="([^"]+)"')

FIGURES_NOTE = ('Some slides list figures, for example "[figures] s3f1". Each id stands for a picture, chart or '
                'diagram on that slide. Put every figure id in the "figures" list of the slide or section that '
                'shows its content, for example "figures": ["s3f1"], and use each id once. A program places the '
                'picture, so never describe a figure and never add text about it.')
FIGURES_NOTE_POSITIVE = ('Some slides list figures, for example "[figures] s3f1". Each id stands for a picture, '
                         'chart or diagram on that slide. Put every figure id in the "figures" list of the slide or '
                         'section that shows its content, for example "figures": ["s3f1"], and use each id once. '
                         'A program places the picture, so the id is all the figure needs.')


# -------------------------------------------------------------- at upload
def _is_inside(inner: pymupdf.Rect, outer: pymupdf.Rect) -> bool:
    return (inner.x0 >= outer.x0 - 2 and inner.y0 >= outer.y0 - 2
            and inner.x1 <= outer.x1 + 2 and inner.y1 <= outer.y1 + 2)


def find_areas(doc: pymupdf.Document) -> list[list[tuple[pymupdf.Rect, int]]]:
    """For each page, the areas of its figures as (rect, picture width in pixels), top to bottom."""
    placed: list[list[tuple[int, int, pymupdf.Rect]]] = []
    pages_with = Counter()
    for page in doc:
        found = []
        for image in page.get_images(full=True):
            xref, pixel_width = image[0], image[2]
            for rect in page.get_image_rects(xref):
                found.append((xref, pixel_width, rect & page.rect))
        placed.append(found)
        pages_with.update({xref for xref, _, _ in found})

    areas = []
    for page, found in zip(doc, placed):
        page_area = page.rect.width * page.rect.height
        kept: list[tuple[pymupdf.Rect, int]] = []
        for xref, pixel_width, rect in found:
            if rect.is_empty or min(rect.width, rect.height) < MIN_SIDE_PT:
                continue
            if not MIN_AREA * page_area <= rect.width * rect.height <= MAX_AREA * page_area:
                continue
            if doc.page_count >= 3 and pages_with[xref] > REPEAT_SHARE * doc.page_count:
                continue
            kept.append((rect, pixel_width))
        # A picture that sits inside a bigger one is part of it.
        kept = [(rect, width) for rect, width in kept
                if not any(other is not rect and _is_inside(rect, other) and other != rect
                           for other, _ in kept)]
        unique: list[tuple[pymupdf.Rect, int]] = []
        for rect, width in kept:
            if not any(rect == other for other, _ in unique):
                unique.append((rect, width))
        areas.append(sorted(unique, key=lambda pair: (round(pair[0].y0), pair[0].x0)))
    return areas


def count_shapes(page: pymupdf.Page) -> int:
    """The lines and shapes drawn on the page, leaving out bullet marks and full page backgrounds.

    A diagram built from PowerPoint shapes, or a table drawn with lines, gives a high count.
    A slide whose charts are pictures gives none.
    """
    page_area = page.rect.width * page.rect.height
    count = 0
    for drawing in page.get_drawings():
        rect = drawing["rect"]
        if max(rect.width, rect.height) >= MIN_SHAPE_PT and rect.width * rect.height < MAX_AREA * page_area:
            count += 1
    return count


def extract(pdf_path: Path, slides: list[SlideIR], out_dir: Path) -> None:
    """Crop every figure of every page and record it on its slide, with the number of drawn
    shapes (pages and slides in the same order)."""
    with pymupdf.open(pdf_path) as doc:
        for slide, page, areas in zip(slides, doc, find_areas(doc)):
            slide.shapes = count_shapes(page)
            slide.figures = []
            for index, (rect, pixel_width) in enumerate(areas, start=1):
                # One pixel under the target, because the crop is rounded outwards to whole pixels.
                zoom = (min(MAX_WIDTH_PX, max(pixel_width, 600)) - 1) / rect.width
                pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=rect, alpha=False)
                figure_id = f"s{slide.number}f{index}"
                name = f"figure_{figure_id}.png"
                pixmap.save(out_dir / name)
                slide.figures.append(Figure(id=figure_id, file=name, width=pixmap.width, height=pixmap.height))


# -------------------------------------------------------------- at a run
def sources(deck_dir: Path, slides: list[SlideIR]) -> dict[str, dict]:
    """Each figure of the slides as {"src": data URL, "alt", "width", "height"}, ready to embed."""
    found: dict[str, dict] = {}
    for slide in slides:
        for figure in slide.figures:
            path = deck_dir / figure.file
            if not path.exists():
                continue
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            # The alt text is the slide title: the text checks read alt text, and anything
            # else would be text that is not on the slide.
            found[figure.id] = {"src": "data:image/png;base64," + data, "alt": slide.title,
                                "width": figure.width, "height": figure.height}
    return found


def prompt_line(slide: SlideIR) -> str:
    return "[figures] " + ", ".join(figure.id for figure in slide.figures) if slide.figures else ""


def drop_unknown(ids: list[str], slides: list[SlideIR]) -> tuple[list[str], list[str]]:
    """(ids that are figures of `slides`, ids that are not). A model sometimes lists an id for a slide
    with no figure (s16f1 for a table slide). It can never be shown, so code leaves it out and the
    reply gets a warning (replies.FIGURE_DROPPED), not a failed figures check."""
    owned = {figure.id for slide in slides for figure in slide.figures}
    return [i for i in ids if i in owned], [i for i in ids if i not in owned]


def dropped_note(dropped: list[str]) -> list[str]:
    from .replies import FIGURE_DROPPED
    return [f"{FIGURE_DROPPED}: {', '.join(dict.fromkeys(dropped))}."] if dropped else []


def figure_html(ids: list[str], known: dict[str, dict]) -> str:
    """The <figure> elements for `ids`. An id with no picture is left out (the figures check reports it).
    A figure rebuilt as a diagram is shown as that diagram."""
    parts = []
    for figure_id in dict.fromkeys(ids):
        figure = known.get(figure_id)
        if figure and figure.get("diagram"):
            parts.append(figure["diagram"])
        elif figure:
            parts.append(f'<figure class="fig" data-figure="{escape(figure_id)}">'
                         f'<img src="{escape(figure["src"])}" alt="{escape(figure["alt"])}" '
                         f'width="{int(figure["width"])}" height="{int(figure["height"])}"></figure>')
    return "".join(parts)


def check_figures(placed: list[tuple[str, list[int]]], slides: list[SlideIR], keep: bool = False,
                  html: str | None = None) -> dict | None:
    """Every figure of the slides must be placed exactly once, and only figures of these slides.

    `placed` is (figure id, slide numbers of the section or slide it was put in), as the model
    wrote it. `html` is the built page: a figure counts as shown only when it is really on it,
    so a plan that lists a figure where it can not be shown still fails.
    With `keep`, a figure must stay with its own slide. None when there is nothing to check.
    """
    owner = {figure.id: slide.number for slide in slides for figure in slide.figures}
    if not owner and not placed:
        return None
    findings: list[dict] = []
    used = Counter(figure_id for figure_id, _ in placed)
    on_page = set(_SHOWN.findall(html)) if html is not None else set(used)
    for figure_id, number in owner.items():
        if figure_id not in on_page:
            listed = " It is listed, but where it was put a figure can not be shown." if used[figure_id] else ""
            findings.append({"kind": "missing_figure",
                             "detail": f"Figure {figure_id} from slide {number} is not on the page.{listed}"})
    for figure_id, count in used.items():
        if figure_id not in owner:
            findings.append({"kind": "unknown_figure", "detail": f"'{figure_id}' is not a figure of these slides."})
        elif count > 1:
            findings.append({"kind": "repeated_figure", "detail": f"Figure {figure_id} is shown {count} times."})
    if keep:
        for figure_id, numbers in placed:
            if figure_id in owner and numbers and owner[figure_id] not in numbers:
                findings.append({"kind": "moved_figure",
                                 "detail": f"Figure {figure_id} belongs to slide {owner[figure_id]} but was "
                                           f"placed with slide(s) {', '.join(map(str, numbers))}."})
    shown = sum(1 for figure_id in owner if figure_id in on_page)
    return {
        "name": "figures", "label": "Figures from the slides",
        "status": "fail" if findings else "pass",
        "summary": (f"{len(findings)} problem(s) with figures" if findings
                    else f"All {shown} figure(s) from the slides are shown"),
        "findings": findings,
    }


def skipped(reason: str) -> dict:
    return {"name": "figures", "label": "Figures from the slides", "status": "skipped",
            "summary": reason, "findings": []}
