"""Every unusable reply and every failed call in a run is counted by type (app/errors.py).

Failed model calls are tested against the fake provider in test_llm_stream.py.
These tests cover replies that can not be used, the browser, and the counts in the summary.
"""
import pytest

from app import errors, knobs as knob_defs, lesson
from app.pipeline import evaluate, summarise
from app.schemas import SlideElement, SlideIR, Theme

THEME = Theme(primary="#840132", accent="#F2A541", background="#FFFFFF", text="#1A1A1A")
SLIDE = SlideIR(number=1, title="Sorting", elements=[
    SlideElement(id="a", kind="title", text="Sorting"),
    SlideElement(id="b", kind="text", text="Bubble sort compares neighbours and swaps them"),
])
GOOD_SPEC = '{"layout": "bullets", "title": "Sorting", "items": ["Bubble sort compares neighbours and swaps them"]}'


class NoBrowser:
    """A browser that could not be started."""
    available = False
    reason = "No browser could be started"


def types(outcome: dict) -> list[str]:
    return errors.from_checks(outcome["checks"])


@pytest.mark.parametrize("reply, mode, expected", [
    ("", "template", "empty_reply"),
    ("Sure! Here is the slide.", "template", "bad_json"),
    ('{"layout": "bullets", "title": "x", "items": [', "template", "bad_json"),
    ('{"layout": "quiz", "question": "q", "options": ["a", "b"]}', "template", "bad_schema"),
    ("Here is your slide.", "raw_html", "bad_html"),
])
def test_unusable_reply_has_its_error_type(reply, mode, expected):
    knobs = knob_defs.validate({"output_mode": mode, "components": ["bullets", "steps"]})
    assert types(evaluate(reply, SLIDE, 1, THEME, knobs, None, False)) == [expected]


def test_cut_off_reply_is_counted_as_truncated():
    knobs = knob_defs.validate({})
    outcome = evaluate(GOOD_SPEC, SLIDE, 1, THEME, knobs, None, truncated=True)
    assert outcome["html"] and "truncated" in types(outcome)


@pytest.mark.parametrize("reply, expected", [
    ("", "empty_reply"),
    ("Here is your lesson!", "bad_json"),
    ('{"title": "x", "sections": []}', "bad_schema"),
])
def test_unusable_lesson_plan_has_its_error_type(reply, expected):
    knobs = knob_defs.validate({})
    assert types(lesson.evaluate(reply, [SLIDE], THEME, knobs, None, False)) == [expected]


def test_browser_that_did_not_start_is_counted():
    knobs = knob_defs.validate({})
    assert types(evaluate(GOOD_SPEC, SLIDE, 1, THEME, knobs, NoBrowser(), False)) == ["browser"]
    assert types(evaluate(GOOD_SPEC, SLIDE, 1, THEME, knobs, None, False)) == []    # no browser asked for


def test_good_reply_has_no_error_type():
    knobs = knob_defs.validate({})
    assert types(evaluate(GOOD_SPEC, SLIDE, 1, THEME, knobs, None, False)) == []


def test_summary_counts_errors_by_type():
    def entry(status, error_type="", attempts=()):
        return {"slide": 1, "repeat": 1, "status": status, "error_type": error_type, "checks": [],
                "attempts": list(attempts), "input_tokens": 0, "output_tokens": 0, "latency": 0.0,
                "calls": len(attempts), "has_html": False, "text": "", "timings": {}}

    attempt = {"kind": "generate", "input_tokens": 0, "output_tokens": 0, "retries": 0,
               "errors": ["truncated", "bad_json"]}
    repair = {**attempt, "kind": "repair", "errors": ["timeout"]}
    run = {"model": "m", "results": [entry("error", "rate_limit"), entry("error", "rate_limit"),
                                     entry("fail", attempts=[attempt, repair])]}
    counts = {kind: bucket["count"] for kind, bucket in summarise(run, {}, 1.0)["error_types"].items()}
    assert counts == {"rate_limit": 2, "truncated": 1, "bad_json": 1, "timeout": 1}
    assert summarise(run, {}, 1.0)["error_types"]["rate_limit"]["label"] == errors.LABELS["rate_limit"]
