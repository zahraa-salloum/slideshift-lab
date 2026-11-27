"""A short narrated explainer video of a finished lesson (Make a video), after Papermorph
(github.com/DozenTwelve/Papermorph, MIT): a script, a voice with a timing for each word, the page
shown to those timings, then one file.

The design rule holds: the model writes only the script, as JSON. For each section of the lesson
page it says what to say and which phrases of that section to highlight while it is said. Code
does everything else:

  1. checks the script (checks/narration.py): the narration comes from the slides, numbers are the
     slides' numbers, a highlight is on its screen, the video stays short. A failure gets the
     repair loop of a run. A script that still fails makes no video.
  2. speaks each scene (tts.py) and gets a timing for every word.
  3. draws the frames: the lesson page built again by code with one section shown, and the phrase
     being said marked in the theme's accent color. The browser of the layout check takes them.
  4. writes a player page (one HTML file: frames, voice and captions inside, nothing loaded from
     outside), captions as .srt, and an MP4 when ffmpeg is found.

Only for a small deck (video_max_slides). The video is beside the PDF and the PowerPoint, not
inside them. Every attempt is kept in run["video_log"], the evidence for how often a script passes.
"""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path

from . import config, edits, knobs as knob_defs, lesson, pipeline, prompts, replies, tts
from .checks import LayoutChecker
from .checks.lesson_text import Source
from .checks.narration import check_script
from .checks.text_source import tokens
from .lesson import LessonPlan
from .lesson_render import render_lesson
from .llm import LLMError
from .schemas import Theme

FILES = ("video.html", "video.srt", "video.mp4")
VIDEO_KNOBS = ("video_voice", "video_max_slides", "video_max_seconds", "video_scene_words",
               "narration_strictness", "video_mp4")
MAX_HIGHLIGHTS = 3
MAX_PHRASE_CHARS = 80
CAPTION_WORDS = 10
FPS = 15

SYSTEM_VIDEO = """You write the narration of a short explainer video for university students. The video shows the sections of a finished lesson page one at a time, while a voice reads what you write.

Say only what the sections say. You may use short guiding words such as "Let us look at", "Next", "Notice" and "Remember". Every fact, example, name and number you say comes from the section you are narrating.

Return one JSON object and nothing else:
{"scenes": [{"section": 1, "narration": "What the voice says over section 1.", "highlight": ["a phrase copied from section 1"]}]}

section    the number of a section, as numbered below. Section 0 is the title screen.
narration  one to three short spoken sentences, at most {scene_words} words.
highlight  up to 3 short phrases copied exactly from that section's text, in the order you say them. They are marked on the screen while you speak.

Keep the sections in their order. The whole video is at most {seconds} seconds, about {total_words} words."""

USER_VIDEO = """The lesson page, as numbered sections:

{plan}

Write the script."""

REPAIR_VIDEO = """Your script failed these automatic checks:

{findings}

Your previous reply:
{previous}

Fix it and return the corrected JSON in exactly the same format. Return nothing else."""


class VideoError(edits.EditError):
    """A video that can not be made: not a lesson, too many slides, no voice, a failed model call."""


# ----------------------------------------------------------------- settings
def settings(run: dict, request: dict) -> dict:
    """The video knobs: the ones sent with the request, else the run's, else the defaults. A run made
    before these knobs existed has none of them."""
    sent = {key: value for key, value in (request.get("knobs") or {}).items() if key in VIDEO_KNOBS}
    known = {key: run["knobs"][key] for key in VIDEO_KNOBS if key in run["knobs"]}
    checked = knob_defs.validate({**known, **sent})
    return {key: checked[key] for key in VIDEO_KNOBS}


# -------------------------------------------------------------- the script
def parse_script(reply: str, last_section: int) -> tuple[list[dict] | None, list[str]]:
    """The scenes in a reply, each {"section", "narration", "highlight"}. Anything else is dropped.
    None and the problems when the reply can not be used."""
    try:
        data, _ = replies.read_object(pipeline._strip_fences(reply or ""))
    except json.JSONDecodeError as error:
        return None, [f"The JSON is not valid: {error.msg} at character {error.pos}."]
    except ValueError:
        return None, ["The reply does not contain a JSON object."]
    raw = data.get("scenes") if isinstance(data, dict) else None
    if not isinstance(raw, list) or not raw:
        return None, ['The reply must be {"scenes": [...]} with at least one scene.']
    scenes, problems = [], []
    for position, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            problems.append(f"Scene {position} is not an object.")
            continue
        section = item.get("section")
        if isinstance(section, str) and section.strip().isdigit():
            section = int(section)
        if not isinstance(section, int) or isinstance(section, bool) or not 0 <= section <= last_section:
            problems.append(f"Scene {position} names section {section!r}. Use a number from 0 to {last_section}.")
            continue
        narration = " ".join(str(item.get("narration") or "").split())
        if not narration:
            problems.append(f"Scene {position} has no narration.")
            continue
        highlight = item.get("highlight") or []
        if isinstance(highlight, str):
            highlight = [highlight]
        phrases = [" ".join(str(p).split())[:MAX_PHRASE_CHARS] for p in highlight if isinstance(p, (str, int, float))]
        scenes.append({"section": section, "narration": narration,
                       "highlight": [p for p in phrases if p][:MAX_HIGHLIGHTS]})
    if problems:
        return None, problems
    return scenes, []


def format_check(problems: list[str]) -> dict:
    return {"name": "format", "label": "Script can be read", "status": "fail" if problems else "pass",
            "summary": "; ".join(problems[:3]) if problems else "The script is valid JSON in the right format",
            "findings": [{"kind": "format", "detail": problem} for problem in problems[:10]]}


def evaluate(reply: str, last_section: int, source_texts: list[str], page_html: str, values: dict) -> dict:
    """{"raw", "scenes", "checks"} for one reply."""
    scenes, problems = parse_script(reply, last_section)
    if scenes is None:
        return {"raw": reply, "scenes": None, "checks": [format_check(problems)]}
    checks, cleaned = check_script(scenes, source_texts, page_html, values["narration_strictness"],
                                   values["video_max_seconds"], tts.MOCK_SECONDS_PER_WORD)
    return {"raw": reply, "scenes": cleaned, "checks": [format_check([])] + checks}


# --------------------------------------------------------------- the frames
FRAME_JS = r"""
([section, phrase]) => {
  for (const el of document.querySelectorAll('nav.nav, #bar, .tag')) el.style.display = 'none';
  const hero = document.querySelector('.hero');
  const sections = [...document.querySelectorAll('section.sec')];
  let target = hero;
  if (section === 0) {
    for (const s of sections) s.style.display = 'none';
  } else {
    if (hero) hero.style.display = 'none';
    for (const s of sections) s.style.display = s.dataset.section === String(section) ? '' : 'none';
    target = sections.find((s) => s.dataset.section === String(section)) || hero;
  }
  for (const el of document.querySelectorAll('[hidden], details')) {
    if (el.tagName === 'DETAILS') el.open = true;
  }
  const style = document.createElement('style');
  style.textContent = '.vh{background:var(--accent-soft);outline:3px solid var(--accent);border-radius:4px}'
    + 'html,body{overflow:hidden}';
  document.head.append(style);
  const wanted = (phrase || '').toLowerCase().replace(/\s+/g, ' ').trim();
  if (wanted && target) {
    const text = (el) => el.textContent.toLowerCase().replace(/\s+/g, ' ');
    const holders = [...target.querySelectorAll('*')].filter((el) => text(el).includes(wanted));
    const deepest = holders.filter((el) => ![...el.children].some((c) => text(c).includes(wanted)));
    if (deepest.length) deepest[0].classList.add('vh');
  }
  const wrap = document.querySelector('.wrap') || document.body;
  const height = target ? target.getBoundingClientRect().height + 80 : 720;
  wrap.style.zoom = String(Math.max(0.55, Math.min(1.3, 680 / Math.max(height, 1))));
  window.scrollTo(0, 0);
  if (target) target.scrollIntoView({block: 'center'});
}
"""


def frame_page(spec: dict, theme: Theme, values: dict, run_knobs: dict, slides: list, sources: dict) -> str:
    """The lesson page as one scrolling page, built by code from the current plan. The frames show it."""
    plan = LessonPlan.model_validate({key: spec.get(key) for key in ("title", "subtitle", "sections")
                                      if spec.get(key) is not None})
    covers = Source(lesson.source_texts(slides, run_knobs["include_notes"]), run_knobs["text_match"]).covers
    return render_lesson(plan, theme, covers, run_knobs["ai_explanations"], layout="scroll", figures=sources)


def highlight_times(phrases: list[str], words: list[tuple[str, float, float]], duration: float) -> list[float]:
    """When each highlight starts: when its first word is said, else spread evenly over the scene."""
    said = [" ".join(tokens(word)) for word, _, _ in words]
    times: list[float] = []
    cursor = 0
    for index, phrase in enumerate(phrases):
        first = (tokens(phrase) or [""])[0]
        found = next((i for i in range(cursor, len(said)) if said[i] == first), None)
        if found is None:
            at = duration * (index + 1) / (len(phrases) + 1)
        else:
            at = words[found][1]
            cursor = found + 1
        if times:
            at = max(at, times[-1] + 0.4)
        times.append(round(min(at, max(duration - 0.2, 0.0)), 3))
    return times


def captions(words: list[tuple[str, float, float]], text: str, duration: float) -> list[dict]:
    if not words:
        return [{"at": 0.0, "end": duration, "text": text}]
    lines = []
    for start in range(0, len(words), CAPTION_WORDS):
        chunk = words[start:start + CAPTION_WORDS]
        lines.append({"at": chunk[0][1], "end": chunk[-1][2], "text": " ".join(word for word, _, _ in chunk)})
    return lines


def _clock(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def srt(scenes: list[dict]) -> str:
    """Captions for the whole video, each scene starting where the one before ended."""
    blocks, offset, number = [], 0.0, 1
    for scene in scenes:
        for line in scene["captions"]:
            blocks.append(f"{number}\n{_clock(offset + line['at'])} --> {_clock(offset + line['end'])}\n{line['text']}\n")
            number += 1
        offset += scene["duration"]
    return "\n".join(blocks)


# --------------------------------------------------------------- the player
PLAYER_JS = r"""
const data = JSON.parse(document.getElementById('video-data').textContent);
const stage = document.getElementById('stage'), caption = document.getElementById('caption');
const count = document.getElementById('count'), play = document.getElementById('play');
const audio = new Audio();
let index = 0;
function show(t) {
  const scene = data.scenes[index];
  const frame = [...scene.frames].reverse().find((f) => f.at <= t) || scene.frames[0];
  if (frame && stage.dataset.src !== frame.src) { stage.src = frame.src; stage.dataset.src = frame.src; }
  stage.hidden = !frame;
  const line = scene.captions.find((c) => c.at <= t && t <= c.end + 0.3) || null;
  caption.textContent = line ? line.text : (frame ? '' : scene.narration);
}
function load(next, start) {
  index = Math.max(0, Math.min(data.scenes.length - 1, next));
  count.textContent = (index + 1) + ' / ' + data.scenes.length;
  audio.src = data.scenes[index].audio;
  show(0);
  if (start) audio.play();
}
audio.addEventListener('timeupdate', () => show(audio.currentTime));
audio.addEventListener('ended', () => {
  if (index < data.scenes.length - 1) load(index + 1, true); else play.textContent = 'Play again';
});
play.onclick = () => {
  if (audio.paused) { if (audio.ended && index === data.scenes.length - 1) load(0, false); audio.play(); play.textContent = 'Pause'; }
  else { audio.pause(); play.textContent = 'Play'; }
};
document.getElementById('prev').onclick = () => load(index - 1, !audio.paused);
document.getElementById('next').onclick = () => load(index + 1, !audio.paused);
load(0, false);
"""

PLAYER_CSS = """
*{box-sizing:border-box}
body{margin:0;background:var(--background);color:var(--text);font-family:system-ui,"Segoe UI",Arial,sans-serif}
.wrap{max-width:960px;margin:0 auto;padding:16px}
h1{color:var(--primary);font-size:22px;margin:0 0 12px}
.screen{position:relative;width:100%;aspect-ratio:16/9;border:1px solid var(--line);border-radius:8px;overflow:hidden;background:var(--background)}
.screen img{width:100%;height:100%;object-fit:contain;display:block}
#caption{min-height:3.2em;margin:10px 0;font-size:18px;line-height:1.5}
.bar{display:flex;gap:8px;align-items:center}
button{font:inherit;padding:8px 16px;border-radius:6px;border:2px solid var(--primary);background:var(--background);color:var(--primary);cursor:pointer}
button#play{background:var(--primary);color:var(--background)}
"""


def _data_uri(data: bytes, media: str) -> str:
    return f"data:{media};base64,{base64.b64encode(data).decode('ascii')}"


def player_html(title: str, theme: Theme, scenes: list[dict]) -> str:
    """One HTML file that plays the video: the frames, the voice and the captions are inside it.
    Every text is escaped or set with textContent, and the data block can not close its script tag."""
    data = {"scenes": [{"audio": scene["audio_uri"], "narration": scene["narration"], "captions": scene["captions"],
                        "frames": [{"at": at, "src": src} for at, src in scene["frame_uris"]]} for scene in scenes]}
    block = json.dumps(data, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    colors = ";".join(f"--{name}:{value}" for name, value in theme.colors().items())
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>{escape(title)}</title><style>:root{{{colors};--line:rgba(0,0,0,.15)}}{PLAYER_CSS}</style></head>"
            f"<body><div class=\"wrap\"><h1 data-role=\"heading\">{escape(title)}</h1>"
            "<div class=\"screen\"><img id=\"stage\" alt=\"The lesson section being explained\"></div>"
            "<p id=\"caption\" aria-live=\"polite\"></p>"
            "<div class=\"bar\" data-role=\"ui\"><button id=\"prev\" type=\"button\">Previous</button>"
            "<button id=\"play\" type=\"button\">Play</button><button id=\"next\" type=\"button\">Next</button>"
            "<span id=\"count\"></span></div></div>"
            f"<script id=\"video-data\" type=\"application/json\">{block}</script>"
            f"<script>{PLAYER_JS}</script></body></html>")


# ------------------------------------------------------------------ the MP4
def ffmpeg_path() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001 - not installed, or no binary for this machine
        return None


def build_mp4(scenes: list[dict], target: Path, ffmpeg: str) -> None:
    """One MP4 from the frames and voice of each scene. Raises RuntimeError with ffmpeg's last words."""
    def run(arguments: list[str]) -> None:
        done = subprocess.run([ffmpeg, "-y", "-loglevel", "error", *arguments], capture_output=True, timeout=600)
        if done.returncode:
            raise RuntimeError("ffmpeg failed: " + done.stderr.decode("utf-8", "replace").strip()[-300:])

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        parts = []
        for number, scene in enumerate(scenes):
            frames = scene["frames"]
            listing = []
            for index, (at, png) in enumerate(frames):
                name = f"s{number}f{index}.png"
                (folder / name).write_bytes(png)
                end = frames[index + 1][0] if index + 1 < len(frames) else scene["duration"]
                listing += [f"file '{name}'", f"duration {max(end - at, 0.05):.3f}"]
            listing.append(listing[-2])                      # the concat reader needs the last picture twice
            (folder / f"s{number}.txt").write_text("\n".join(listing) + "\n", encoding="utf-8")
            (folder / f"s{number}.{scene['extension']}").write_bytes(scene["audio"])
            part = folder / f"s{number}.mp4"
            run(["-f", "concat", "-safe", "0", "-i", str(folder / f"s{number}.txt"),
                 "-i", str(folder / f"s{number}.{scene['extension']}"),
                 "-vf", f"fps={FPS},scale={config.SLIDE_WIDTH}:{config.SLIDE_HEIGHT},format=yuv420p",
                 "-c:v", "libx264", "-c:a", "aac", "-ar", "44100", "-ac", "1", "-shortest", str(part)])
            parts.append(part)
        (folder / "all.txt").write_text("".join(f"file '{part.name}'\n" for part in parts), encoding="utf-8")
        run(["-f", "concat", "-safe", "0", "-i", str(folder / "all.txt"), "-c", "copy",
             "-movflags", "+faststart", str(target)])


# ------------------------------------------------------------- the request
def _attempt(result, kind: str, checks: list[dict]) -> dict:
    return {"kind": kind, "input_tokens": result.input_tokens, "output_tokens": result.output_tokens,
            "latency": result.latency, "raw": result.text[:20000],
            "checks": {check["name"]: check["status"] for check in checks}}


def write_script(run: dict, spec: dict, source_texts: list[str], page_html: str, values: dict) -> tuple[dict, list[dict]]:
    """The model writes the script, then the repair loop of a run: (best outcome, attempts)."""
    sections = spec.get("sections") or []
    provider = config.get_provider(run["provider"])
    total_words = int(values["video_max_seconds"] / tts.MOCK_SECONDS_PER_WORD)
    system = prompts.fill(SYSTEM_VIDEO, {"scene_words": str(values["video_scene_words"]),
                                         "seconds": str(values["video_max_seconds"]), "total_words": str(total_words)})
    user = prompts.fill(USER_VIDEO, {"plan": lesson.numbered_plan(spec)})
    context = {"mode": "video", "spec": spec, "scene_words": values["video_scene_words"], "repair": False, "attempt": 0}
    result = pipeline.call_llm(provider, run["model"], system, user, [], run["knobs"], context)
    best = evaluate(result.text, len(sections), source_texts, page_html, values)
    attempts = [_attempt(result, "generate", best["checks"])]
    loops = run["knobs"].get("repair_loops", 1)
    while pipeline.fail_count(best["checks"]) and loops > 0:
        loops -= 1
        repair = prompts.fill(REPAIR_VIDEO, {"findings": pipeline._findings_text(best["checks"]),
                                             "previous": best["raw"][:12000]})
        try:
            result = pipeline.call_llm(provider, run["model"], system, user + "\n\n" + repair, [], run["knobs"],
                                       {**context, "repair": True, "attempt": len(attempts)})
        except LLMError:
            break
        candidate = evaluate(result.text, len(sections), source_texts, page_html, values)
        attempts.append(_attempt(result, "repair", candidate["checks"]))
        if not pipeline.worse(candidate["checks"], best["checks"]):
            best = candidate
    return best, attempts


def _scene_media(scenes: list[dict], voice: str, page: str, browser) -> tuple[list[dict], str]:
    """Voice, frames and captions for every scene. (scenes, why there are no frames, or "")."""
    made, no_frames = [], ""
    for scene in scenes:
        speech = tts.speak(scene["narration"], voice)
        times = highlight_times(scene["highlight"], speech.words, speech.duration)
        frames: list[tuple[float, bytes]] = []
        if browser is not None and getattr(browser, "available", False):
            frames.append((0.0, browser.shoot(page, FRAME_JS, [scene["section"], ""])))
            frames += [(at, browser.shoot(page, FRAME_JS, [scene["section"], phrase]))
                       for at, phrase in zip(times, scene["highlight"])]
        else:
            no_frames = (getattr(browser, "reason", "") if browser is not None else "") or "No browser to draw the frames"
        made.append({**scene, "audio": speech.audio, "extension": speech.extension, "duration": speech.duration,
                     "words": speech.words, "highlight_times": times,
                     "captions": captions(speech.words, scene["narration"], speech.duration), "frames": frames})
    return made, no_frames


def make(run_id: str, request: dict) -> dict:
    """Writes, checks and builds the video of one lesson result. Returns the run."""
    run = edits._load(run_id)
    if run["knobs"].get("output_mode") != "lesson":
        raise VideoError("A video is made from a lesson page. Run the deck in lesson mode first.")
    values = settings(run, request)
    if len(run["slides"]) > values["video_max_slides"]:
        raise VideoError(f"This lesson has {len(run['slides'])} slides. A video is only made for a small deck of up to "
                         f"{values['video_max_slides']} slides (Explainer video settings).")
    repeat = int(request.get("repeat") or 1)
    entry = next((e for e in run["results"] if e["repeat"] == repeat), None)
    if entry is None or not entry.get("spec") or not entry.get("has_html"):
        raise VideoError("This result has no lesson page to explain.")
    if entry.get("status") != "pass":
        raise VideoError("The lesson page failed its checks. Fix it first, so the video only shows a checked page.")
    deck, all_slides, theme, sources = edits._context(run)
    mine = [action for action in run.get("edits") or [] if action["repeat"] == repeat]
    sources, _ = edits.figure_choices(sources, mine, run["knobs"]["show_original"], edits.image_loader(run))
    original = (entry.get("original") or entry).get("spec") or entry["spec"]
    actions = [action for action in mine if action["action"] != "figure_image"]
    _, kept, _ = edits.lesson_state(original, all_slides, actions, run["knobs"]["text_match"])
    spec = entry["spec"]
    source_texts = lesson.source_texts(kept, run["knobs"]["include_notes"])
    page = frame_page(spec, theme, values, run["knobs"], kept, sources)

    folder = pipeline._run_dir(run["id"])
    for name in FILES:
        (folder / name).unlink(missing_ok=True)
    log = {"repeat": repeat, "at": datetime.now().isoformat(timespec="seconds"), "model": run["model"],
           "voice": values["video_voice"]}
    try:
        best, attempts = write_script(run, spec, source_texts, page, values)
    except LLMError as error:
        raise VideoError(f"The model call failed: {error}") from None
    status = "pass" if best["scenes"] and not pipeline.fail_count(best["checks"]) else "fail"
    video = {**log, "status": status, "checks": best["checks"], "scenes": best["scenes"], "attempts": attempts,
             "has_player": False, "has_mp4": False, "note": ""}
    if status == "pass":
        try:
            with LayoutChecker() as browser:
                media, no_frames = _scene_media(best["scenes"], values["video_voice"], page, browser)
        except tts.VoiceError as error:
            video.update(status="fail", note=str(error))
            media, no_frames = [], ""
        if media:
            for scene in media:
                scene["audio_uri"] = _data_uri(scene["audio"], "audio/wav" if scene["extension"] == "wav" else "audio/mpeg")
                scene["frame_uris"] = [(at, _data_uri(png, "image/png")) for at, png in scene["frames"]]
            (folder / "video.html").write_text(player_html(spec.get("title") or "Lesson", theme, media), encoding="utf-8")
            (folder / "video.srt").write_text(srt(media), encoding="utf-8")
            video.update(has_player=True, seconds=round(sum(scene["duration"] for scene in media), 1),
                         scenes=[{key: scene[key] for key in ("section", "narration", "highlight", "duration",
                                                             "highlight_times")} for scene in media])
            if video["seconds"] > values["video_max_seconds"]:
                # The script check estimates the length from its words. A slow voice can still run over.
                video["checks"].append({"name": "spoken_length", "label": "Spoken video stays short", "status": "warn",
                                        "summary": f"The voice took {video['seconds']:.0f} seconds, the limit is "
                                                   f"{values['video_max_seconds']}",
                                        "findings": [{"kind": "too_long", "detail": "This voice is slower than the "
                                                      "estimate. Lower Words per scene or choose another voice."}]})
            ffmpeg = ffmpeg_path()
            if no_frames:
                video["note"] = f"No MP4: {no_frames}. The player shows the captions only."
            elif not values["video_mp4"]:
                video["note"] = "MP4 switched off in the settings."
            elif not ffmpeg:
                video["note"] = "No MP4: ffmpeg was not found. Install ffmpeg or imageio-ffmpeg. The player works without it."
            else:
                try:
                    build_mp4(media, folder / "video.mp4", ffmpeg)
                    video["has_mp4"] = True
                except (RuntimeError, OSError, subprocess.SubprocessError) as error:
                    video["note"] = f"No MP4: {error}"
    run["video"] = video
    run["video_log"] = list(run.get("video_log") or []) + [
        {**log, "status": video["status"], "calls": len(attempts), "seconds": video.get("seconds"),
         "has_mp4": video["has_mp4"], "note": video["note"],
         "checks": {check["name"]: check["status"] for check in best["checks"]},
         "input_tokens": sum(a["input_tokens"] for a in attempts),
         "output_tokens": sum(a["output_tokens"] for a in attempts)}]
    edits._save(run)
    return run


# --------------------------------------------------------------- mock model
INVENTED = "This idea was first described in 1987 and is the most important result of the whole course."


def mock_reply(context: dict, knobs: dict, sloppy: float, rng) -> str:
    """The offline model: one scene for the title and each section with a heading, made of the
    section's own words. A higher temperature sometimes adds a sentence that is not on the slides."""
    spec = context["spec"]
    limit = int(context.get("scene_words") or 45)
    scenes = [{"section": 0, "narration": f"Let us look at {spec.get('title') or 'this lesson'}.", "highlight": []}]
    for position, section in enumerate(spec.get("sections") or [], start=1):
        # Slide text only: a quiz or an AI note is not on the slides, so it is never narrated.
        body = [str(text) for text in [section.get("text") or ""]
                + [part for item in section.get("items") or [] if isinstance(item, dict)
                   for part in (item.get("title") or "", item.get("text") or "")]
                + [item for item in section.get("items") or [] if isinstance(item, str)] if str(text).strip()]
        if not body and not section.get("heading"):
            continue
        words = " ".join(body).split()[:limit - 4]
        narration = (f"Next, {section['heading']}. " if section.get("heading") else "") + " ".join(words)
        highlight = [" ".join(body[0].split()[:4])] if body else []
        scenes.append({"section": position, "narration": narration.strip(), "highlight": highlight})
    if len(scenes) > 1 and rng.random() < sloppy * 0.6:
        scenes[1]["narration"] += " " + INVENTED
    return json.dumps({"scenes": scenes}, ensure_ascii=False)
