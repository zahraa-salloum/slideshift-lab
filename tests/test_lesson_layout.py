"""Tests for the two lesson settings: page style (scroll or slides) and slide structure (free or keep)."""
import json

import pytest

from app import knobs as knob_defs
from app import lesson
from app.checks import LayoutChecker
from app.schemas import SlideElement, SlideIR, Theme

THEME = Theme(primary="#840132", accent="#F2A541", background="#FFFFFF", text="#1A1A1A")


def slide(number: int, title: str, *lines: str) -> SlideIR:
    elements = [SlideElement(id=f"s{number}t", kind="title", text=title)]
    elements += [SlideElement(id=f"s{number}e{i}", kind="text", text=line) for i, line in enumerate(lines)]
    return SlideIR(number=number, title=title, elements=elements)


SLIDES = [
    slide(1, "Stacks", "A stack is last in first out", "Push adds an element on top"),
    slide(2, "Queues", "A queue is first in first out", "Enqueue adds an element at the back"),
    slide(3, "Costs", "Push and pop take constant time"),
]


def section(number: int, heading: str, *items: str, component: str = "key_points") -> dict:
    return {"component": component, "heading": heading, "source_slides": [number], "reason": "test",
            "items": list(items)}


KEPT = [section(1, "Stacks", "A stack is last in first out", "Push adds an element on top"),
        section(2, "Queues", "A queue is first in first out", "Enqueue adds an element at the back"),
        section(3, "Costs", "Push and pop take constant time")]


def plan(*sections: dict) -> str:
    return json.dumps({"title": "Stacks and Queues", "subtitle": "", "sections": list(sections)})


@pytest.fixture(scope="module")
def browser():
    with LayoutChecker() as checker:
        yield checker


def run(reply: str, browser, **overrides) -> dict:
    knobs = knob_defs.validate(overrides)
    outcome = lesson.evaluate(reply, SLIDES, THEME, knobs, browser, False)
    return {check["name"]: check for check in outcome["checks"]} | {"_html": outcome["html"]}


def all_pass(checks: dict) -> bool:
    return all(check["status"] in ("pass", "skipped") for name, check in checks.items() if name != "_html")


# ------------------------------------------------------------------ page style
def test_scroll_is_the_default_and_has_no_slide_controls(browser):
    checks = run(plan(*KEPT), browser)
    assert all_pass(checks), checks
    assert 'id="next"' not in checks["_html"] and 'class="slides' not in checks["_html"]


def test_slides_style_passes_every_check(browser):
    checks = run(plan(*KEPT), browser, lesson_layout="slides")
    assert all_pass(checks), checks
    assert 'id="next"' in checks["_html"]


def test_slides_style_moves_with_space_and_arrow_keys(browser):
    if not browser.available:
        pytest.skip(browser.reason)
    html = run(plan(*KEPT), browser, lesson_layout="slides")["_html"]
    page = browser._page
    page.set_viewport_size({"width": 1280, "height": 720})
    page.set_content(html, wait_until="load")

    def state() -> tuple[str, int]:
        return page.inner_text("#count"), page.locator(".screen.active").count()

    assert state() == ("1 / 4", 1)                 # the title screen, then one screen for each heading
    page.keyboard.press("Space")
    assert state() == ("2 / 4", 1)
    assert page.locator(".screen.active h2").inner_text().endswith("Stacks")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")              # already on the last screen, stays there
    assert state() == ("4 / 4", 1)
    assert page.locator("#next").is_disabled()
    page.keyboard.press("ArrowLeft")
    assert state()[0] == "3 / 4"
    page.click("#prev")
    assert state()[0] == "2 / 4"
    page.keyboard.press("Home")
    assert state()[0] == "1 / 4" and page.locator("#prev").is_disabled()


def test_a_screen_that_is_too_tall_is_reported(browser):
    if not browser.available:
        pytest.skip(browser.reason)
    long_slide = slide(1, "Long", *[f"Point {i} says that sorting {i} thousand records takes time" for i in range(1, 31)])
    crowded = plan(section(1, "Long", *[element.text for element in long_slide.elements[1:]]))
    knobs = knob_defs.validate({"lesson_layout": "slides"})
    layout = next(check for check in lesson.evaluate(crowded, [long_slide], THEME, knobs, browser, False)["checks"]
                  if check["name"] == "layout")
    assert layout["status"] == "fail"
    assert any(finding["kind"] == "tall_screen" for finding in layout["findings"])
    # With kept slides the model can not split a slide, so the same thing is noted and does not fail.
    knobs = knob_defs.validate({"lesson_layout": "slides", "lesson_structure": "keep"})
    layout = next(check for check in lesson.evaluate(crowded, [long_slide], THEME, knobs, browser, False)["checks"]
                  if check["name"] == "layout")
    assert layout["status"] == "pass" and layout["findings"][0]["kind"] == "note"


# ------------------------------------------------------------- slide structure
def test_free_structure_lets_the_model_regroup(browser):
    merged = plan({"component": "compare", "heading": "Stack and queue", "source_slides": [1, 2], "reason": "test",
                   "groups": [{"label": "Stack", "items": ["A stack is last in first out", "Push adds an element on top"]},
                              {"label": "Queue", "items": ["A queue is first in first out",
                                                           "Enqueue adds an element at the back"]}]},
                  section(3, "Costs", "Push and pop take constant time"))
    checks = run(merged, browser)
    assert all_pass(checks), checks
    assert "slides_kept" not in checks


def test_keep_gives_one_screen_for_each_original_slide(browser):
    checks = run(plan(*KEPT), browser, lesson_structure="keep", lesson_layout="slides")
    assert all_pass(checks), checks
    assert checks["slides_kept"]["summary"].startswith("3 slide(s) in, 3 out")
    assert checks["_html"].count('class="screen"') == 3          # no extra title screen
    assert [f'data-slide="{n}"' in checks["_html"] for n in (1, 2, 3)] == [True, True, True]


def test_keep_on_a_scrolling_page_keeps_the_title_header(browser):
    checks = run(plan(*KEPT), browser, lesson_structure="keep")
    assert all_pass(checks), checks
    assert checks["_html"].count('class="screen"') == 4          # the header, then the three slides


def test_keep_rejects_merged_slides(browser):
    merged = plan({"component": "key_points", "heading": "Both", "source_slides": [1, 2], "reason": "test",
                   "items": ["A stack is last in first out", "Push adds an element on top",
                             "A queue is first in first out", "Enqueue adds an element at the back"]},
                  section(3, "Costs", "Push and pop take constant time"))
    checks = run(merged, browser, lesson_structure="keep")
    assert checks["slides_kept"]["status"] == "fail"
    assert "exactly one" in checks["slides_kept"]["findings"][0]["detail"]


def test_keep_catches_content_moved_to_another_slide(browser):
    moved = plan(section(1, "Stacks", "A stack is last in first out"),
                 section(2, "Queues", "A queue is first in first out", "Enqueue adds an element at the back",
                         "Push adds an element on top"),                 # this line belongs to slide 1
                 section(3, "Costs", "Push and pop take constant time"))
    assert all_pass({k: v for k, v in run(moved, browser).items() if k != "_html"} | {"_html": ""})   # fine when free
    checks = run(moved, browser, lesson_structure="keep")
    assert checks["slides_kept"]["status"] == "pass"             # the structure itself is right
    assert checks["added_text"]["status"] == "fail" and "Slide 2" in checks["added_text"]["findings"][0]["detail"]
    assert checks["lost_text"]["status"] == "fail" and "Slide 1" in checks["lost_text"]["findings"][0]["detail"]


def test_keep_rejects_wrong_order_and_a_skipped_slide(browser):
    wrong = plan(KEPT[1], KEPT[0])
    kept = run(wrong, browser, lesson_structure="keep")["slides_kept"]
    details = " ".join(finding["detail"] for finding in kept["findings"])
    assert kept["status"] == "fail" and "goes back to slide 1" in details and "Slide 3 has no section" in details


def test_the_model_is_told_about_both_settings():
    assert lesson.structure_rules(knob_defs.validate({})) == ""
    keep = lesson.structure_rules(knob_defs.validate({"lesson_structure": "keep", "lesson_layout": "slides"}))
    assert "Keep the original slides" in keep and "one screen for each original slide" in keep
    free = lesson.structure_rules(knob_defs.validate({"lesson_layout": "slides"}))
    assert "starts a new screen" in free and "Keep the original slides" not in free


def test_mock_planner_respects_kept_slides(browser):
    import random
    knobs = knob_defs.validate({"lesson_structure": "keep", "lesson_layout": "slides",
                                "lesson_components": list(lesson.COMPONENTS)})
    reply = lesson.mock_plan({"slides": [s.model_dump() for s in SLIDES]}, knobs, sloppy=0.0, rng=random.Random(2))
    outcome = lesson.evaluate(reply, SLIDES, THEME, knobs, browser, False)
    by_name = {check["name"]: check for check in outcome["checks"]}
    assert by_name["slides_kept"]["status"] == "pass", by_name["slides_kept"]
    assert by_name["added_text"]["status"] == "pass" and by_name["lost_text"]["status"] == "pass"


# ------------------------------------------------- figures and broken lines
def screens_of(html: str) -> list[str]:
    return html.split('<div class="screen"')[1:]


def render(sections: list[dict], **options) -> str:
    parsed = lesson.LessonPlan.model_validate(json.loads(plan(*sections)))
    return lesson.render_lesson(parsed, THEME, lambda text: True, False, **options)


TEXT_THEN_FIGURE = [section(1, "Stacks", "A stack is last in first out"),
                    {"component": "figure", "heading": "", "figures": ["s1f1"], "source_slides": [1]}]


def test_a_figure_with_no_heading_gets_its_own_screen_in_slides_style():
    # Llama 4 Scout, run 44a3c1917d58: the figure joined the text screen above it and the screen
    # grew to 884 px on a 720 px screen. A figure is big, so code gives it a screen of its own.
    html = render(TEXT_THEN_FIGURE, layout="slides")
    screens = screens_of(html)
    assert len(screens) == 3                                          # hero, text, figure
    assert 'data-component="figure"' in screens[2] and 'data-component="figure"' not in screens[1]


def test_a_figure_right_after_the_title_does_not_join_the_title_screen():
    html = render([TEXT_THEN_FIGURE[1], TEXT_THEN_FIGURE[0]], layout="slides")
    assert 'data-component="figure"' not in screens_of(html)[0]


def test_kept_slides_keep_their_figure_on_their_own_screen():
    html = render(TEXT_THEN_FIGURE, layout="slides", keep_slides=[1])
    assert len(screens_of(html)) == 1                                 # one screen per original slide


SCOUT_BROKEN_LINES = ("our focus is on Internet Security\nwhich consists of measures to:\n  - Deter,\n"
                      "prevent, detect, and correct security\nviolations\n  - Transmission & storage of information")


def test_lines_broken_by_the_pdf_are_joined_and_dashes_become_a_list():
    # Llama 4 Scout copied the PDF's line breaks into a text section, run 44a3c1917d58.
    html = render([{"component": "text", "heading": "Aim of Course", "text": SCOUT_BROKEN_LINES, "source_slides": [1]}])
    assert "<p>our focus is on Internet Security which consists of measures to:</p>" in html
    assert "<li>Deter, prevent, detect, and correct security violations</li>" in html
    assert "<li>Transmission &amp; storage of information</li>" in html
    assert "- Deter" not in html and "<p>violations</p>" not in html


def test_joined_lines_still_pass_the_text_checks(browser):
    slides = [slide(1, "Aim of Course", "our focus is on Internet Security", "which consists of measures to:",
                    "Deter, prevent, detect, and correct security violations", "Transmission & storage of information")]
    reply = plan({"component": "text", "heading": "Aim of Course", "text": SCOUT_BROKEN_LINES,
                  "source_slides": [1], "reason": "test"})
    outcome = lesson.evaluate(reply, slides, THEME, knob_defs.validate({}), browser, False)
    checks = {check["name"]: check for check in outcome["checks"]}
    assert checks["added_text"]["status"] == "pass" and checks["lost_text"]["status"] == "pass", checks
