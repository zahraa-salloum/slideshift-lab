"""The explainer video of a lesson (app/video.py, app/checks/narration.py, app/tts.py). The model and
the browser are faked, and the voice is the silent mock, so no test needs a network or a model.

What is under test: the model writes only the script, a script that says something not on the
slides never becomes a video, a highlight that is not on its screen is removed by code, a deck
that is too large is refused before any model call, and the player page can not be broken out
of by text from the model.
"""
import json

import pytest

from app import knobs as knob_defs, pipeline, tts, video
from app.checks.narration import check_script, section_texts
from app.llm import LLMResult
from test_edits import finished_run, no_browser, page

RUN = "a1b2c3d4e5f6"
SILENT = {"video_voice": "mock"}


@pytest.fixture(autouse=True)
def _no_browser(monkeypatch):
    monkeypatch.setattr(video, "LayoutChecker", no_browser)


def fake_model(monkeypatch, *replies):
    """call_llm answering in turn. Returns what it was sent."""
    sent = []

    def call(provider, model, system, user, images, knobs, context):
        sent.append({"system": system, "user": user, "images": images, "context": context})
        reply = replies[min(len(sent), len(replies)) - 1]
        return LLMResult(text=reply if isinstance(reply, str) else json.dumps(reply), input_tokens=9, output_tokens=4)

    monkeypatch.setattr(pipeline, "call_llm", call)
    return sent


def scene(number: int, **extra) -> dict:
    return {"section": number, "narration": f"Next, Topic {number}. Body text of slide number {number} here.",
            "highlight": [f"slide number {number}"], **extra}


GOOD = {"scenes": [{"section": 0, "narration": "Let us look at Edits.", "highlight": []}]
        + [scene(number) for number in range(1, 5)]}


def make(**request):
    return video.make(RUN, {"repeat": 1, "knobs": {**SILENT, **request.pop("knobs", {})}, **request})


# ----------------------------------------------------------- the request
def test_a_good_script_becomes_a_player_and_captions(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch)
    sent = fake_model(monkeypatch, GOOD)
    run = make()
    result = run["video"]
    assert result["status"] == "pass" and result["has_player"]
    assert [s["section"] for s in result["scenes"]] == [0, 1, 2, 3, 4]
    assert not sent[0]["images"]                               # the script is written from the plan, as text
    assert "Section 2:" in sent[0]["user"] and "Body text of slide number 2 here" in sent[0]["user"]
    folder = tmp_path / "runs" / RUN
    assert (folder / "video.html").exists() and (folder / "video.srt").exists()
    assert "00:00:00," in (folder / "video.srt").read_text(encoding="utf-8")
    assert run["video_log"][-1]["status"] == "pass" and run["video_log"][-1]["calls"] == 1


def test_without_a_browser_there_is_no_mp4_and_it_says_why(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch)
    fake_model(monkeypatch, GOOD)
    run = make()
    assert not run["video"]["has_mp4"] and "No MP4" in run["video"]["note"]


def test_a_voice_slower_than_the_estimate_is_reported(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch)
    fake_model(monkeypatch, GOOD)
    slow = lambda text, voice: tts.Speech(tts.silent_wav(20.0), "wav", 20.0, tts.spread(text, 20.0))  # noqa: E731
    monkeypatch.setattr(tts, "speak", slow)
    run = make(knobs={"video_max_seconds": 60})
    spoken = next(c for c in run["video"]["checks"] if c["name"] == "spoken_length")
    assert spoken["status"] == "warn" and run["video"]["has_player"]


def test_a_made_up_sentence_never_becomes_a_video(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch, repair_loops=0)
    bad = {"scenes": [scene(1, narration="Topic 1 was invented by Alan Turing during the war at Bletchley Park.")]}
    fake_model(monkeypatch, bad)
    run = make()
    assert run["video"]["status"] == "fail" and not run["video"]["has_player"]
    assert not (tmp_path / "runs" / RUN / "video.html").exists()
    failed = {c["name"] for c in run["video"]["checks"] if c["status"] == "fail"}
    assert failed == {"narration_source"}


def test_a_failed_script_is_repaired_like_a_run(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch, repair_loops=1)
    bad = {"scenes": [scene(1, narration="Body text of slide number 1 here was proven in 1987.")]}
    sent = fake_model(monkeypatch, bad, GOOD)
    run = make()
    assert run["video"]["status"] == "pass" and len(run["video"]["attempts"]) == 2
    assert "1987" in sent[1]["user"] and sent[1]["context"]["repair"]


def test_a_large_deck_is_refused_before_any_model_call(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch)
    monkeypatch.setattr(pipeline, "call_llm", lambda *a, **k: pytest.fail("no model call for a large deck"))
    with pytest.raises(video.VideoError, match="small deck"):
        make(knobs={"video_max_slides": 3})


def test_only_a_lesson_gets_a_video(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch, mode="template")
    with pytest.raises(video.VideoError, match="lesson"):
        make()


def test_the_page_is_not_changed_by_a_video(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch)
    before = page(RUN)
    fake_model(monkeypatch, GOOD)
    make()
    assert page(RUN) == before


def test_the_mock_model_writes_a_script_that_passes_at_temperature_zero(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch, temperature=0)
    from app import llm
    monkeypatch.setattr(pipeline, "call_llm", llm.call_llm)
    run = make()
    assert run["video"]["status"] == "pass", run["video"]["checks"]


# ------------------------------------------------------- reading a reply
@pytest.mark.parametrize("reply, problem", [
    ("not json", "JSON"),
    ('{"scenes": []}', "at least one scene"),
    ('{"scenes": [{"section": 9, "narration": "Hello"}]}', "section 9"),
    ('{"scenes": [{"section": 1, "narration": "  "}]}', "no narration"),
])
def test_a_script_that_can_not_be_used_is_a_format_failure(reply, problem):
    scenes, problems = video.parse_script(reply, 4)
    assert scenes is None and problem in " ".join(problems)


def test_anything_but_the_script_is_dropped():
    reply = json.dumps({"scenes": [{"section": "2", "narration": "Hello", "highlight": "a phrase",
                                    "color": "#FF0000", "html": "<b>x</b>"}], "style": "red"})
    scenes, _ = video.parse_script(reply, 4)
    assert scenes == [{"section": 2, "narration": "Hello", "highlight": ["a phrase"]}]


# ---------------------------------------------------------------- checks
PAGE = ('<header class="hero"><h1 data-role="heading">Edits</h1></header>'
        '<section class="sec" data-section="1"><h2><span data-role="heading">Topic 1</span></h2>'
        '<p>The CPU fetches 4 instructions per cycle</p></section>'
        '<section class="sec" data-section="2"><p>Caches hide memory latency</p></section>')
SOURCE = ["Topic 1", "The CPU fetches 4 instructions per cycle", "Caches hide memory latency"]


def run_checks(scenes, max_seconds=180):
    checks, cleaned = check_script(scenes, SOURCE, PAGE, 0.8, max_seconds, tts.MOCK_SECONDS_PER_WORD)
    return {c["name"]: c for c in checks}, cleaned


def test_guiding_words_are_allowed_in_the_narration():
    checks, _ = run_checks([{"section": 1, "narration": "Let us look at this first. The CPU fetches 4 instructions per cycle.",
                             "highlight": []}])
    assert checks["narration_source"]["status"] == "pass"


def test_a_changed_number_in_the_narration_fails():
    checks, _ = run_checks([{"section": 1, "narration": "The CPU fetches 8 instructions per cycle.", "highlight": []}])
    assert checks["narration_source"]["status"] == "fail"
    assert "8" in checks["narration_source"]["findings"][0]["detail"]


def test_a_highlight_that_is_not_on_its_screen_is_removed():
    checks, cleaned = run_checks([{"section": 2, "narration": "Caches hide memory latency.",
                                   "highlight": ["memory latency", "4 instructions per cycle"]}])
    assert cleaned[0]["highlight"] == ["memory latency"]          # the second phrase is on section 1, not 2
    assert checks["highlights"]["status"] == "warn"


def test_a_script_that_is_too_long_fails():
    long = " ".join(["Caches hide memory latency."] * 40)
    checks, _ = run_checks([{"section": 2, "narration": long, "highlight": []}], max_seconds=30)
    assert checks["video_length"]["status"] == "fail"


def test_a_skipped_section_is_reported_not_failed():
    checks, _ = run_checks([{"section": 1, "narration": "The CPU fetches 4 instructions per cycle.", "highlight": []}])
    assert checks["sections_covered"]["status"] == "warn"


def test_section_texts_reads_the_numbered_sections():
    texts = section_texts(PAGE)
    assert "Caches" in texts[2] and "Edits" in texts[0] and "Caches" not in texts[1]


# ------------------------------------------------------ voice and timing
def test_the_silent_voice_times_every_word_in_order():
    speech = tts.speak("Caches hide memory latency", "mock")
    assert speech.extension == "wav" and len(speech.words) == 4
    starts = [start for _, start, _ in speech.words]
    assert starts == sorted(starts) and speech.words[-1][2] <= speech.duration
    assert abs(tts.wav_seconds(speech.audio) - speech.duration) < 0.01


def test_an_unknown_voice_is_refused():
    with pytest.raises(tts.VoiceError):
        tts.speak("Hello", "robot")


def test_a_highlight_starts_when_its_first_word_is_said():
    words = [("Caches", 0.0, 0.5), ("hide", 0.5, 0.9), ("memory", 0.9, 1.4), ("latency", 1.4, 2.0)]
    assert video.highlight_times(["memory latency"], words, 2.2) == [0.9]
    assert video.highlight_times(["not said"], words, 2.2) == [1.1]          # half way, when it is never said


def test_captions_follow_each_scene():
    scenes = [{"duration": 2.0, "captions": [{"at": 0.0, "end": 1.5, "text": "One"}]},
              {"duration": 3.0, "captions": [{"at": 0.2, "end": 2.0, "text": "Two"}]}]
    text = video.srt(scenes)
    assert "00:00:02,200 --> 00:00:04,000\nTwo" in text and text.startswith("1\n00:00:00,000")


# ---------------------------------------------------------------- player
def test_text_from_the_model_can_not_break_out_of_the_player():
    evil = '</script><script>alert(1)</script><img src=x onerror=alert(2)>'
    scenes = [{"audio_uri": "data:audio/wav;base64,AA==", "narration": evil, "frame_uris": [],
               "captions": [{"at": 0, "end": 1, "text": evil}]}]
    html = video.player_html(evil, video.Theme(), scenes)
    assert "<script>alert(1)" not in html and "<img src=x" not in html
    assert html.count("</script>") == 2                         # the data block and the player code, nothing else


def test_every_video_setting_explains_itself():
    for key in video.VIDEO_KNOBS:
        knob = knob_defs.KNOB_INDEX[key]
        assert knob["group"] == "Explainer video" and knob["help"] and knob["expect"]
