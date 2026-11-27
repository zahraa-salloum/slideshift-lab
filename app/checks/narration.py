"""Checks on the script of an explainer video (video.py), before any voice or frame is made.

The model writes what is said over each section of the finished lesson page. The page itself
already passed its checks, so these only guard what is new: the spoken words and what is
highlighted while they are spoken.

  narration_source  every scene's narration must come from the slides: its content words are
                    covered as in the lesson text check, and every number in it is on the slides.
                    Words that only guide the listener ("let us look at", "next") are allowed.
  highlights        a highlighted phrase must be on the screen of its section. One that is not
                    is removed by code and reported, the scene is kept.
  video_length      the whole video stays short, since it is meant for a small deck.
  sections_covered  sections the script skips are reported, not failed: a figure can be shown
                    with no words.
"""
from __future__ import annotations

from .closeness import number_set, numbers
from .lesson_text import Source, _collect, stem
from .text_source import tokens

# Words a narrator uses to guide the listener. They carry no content, so they never count as added.
NARRATION_WORDS = frozenset(
    "let us look see here now next first second third then finally last start begin end notice "
    "remember recall consider important key main idea point points mean means show shows shown "
    "talk discuss explain explains cover covers move turn take part section slide slides lesson "
    "today together quick quickly summary summarise summarize overview example examples term terms "
    "about again just more one two three four five each every both other another way ways".split())


def section_texts(page_html: str) -> dict[int, str]:
    """The visible text of each numbered section of the lesson page, and the title as section 0."""
    collector = _collect(page_html)
    texts: dict[int, list[str]] = {}
    for (text, role), section in zip(collector.segments, collector.sections):
        if role == "ui":
            continue
        number = int(section) if section.isdigit() else 0
        texts.setdefault(number, []).append(text)
    return {number: " ".join(parts) for number, parts in texts.items()}


def _phrase_on(phrase: str, screen: str) -> bool:
    wanted = " ".join(tokens(phrase))
    return bool(wanted) and wanted in " ".join(tokens(screen))


def check_script(scenes: list[dict], source_texts: list[str], page_html: str, strictness: float,
                 max_seconds: float, seconds_per_word: float) -> tuple[list[dict], list[dict]]:
    """(checks, scenes with every highlight that is not on its screen removed)."""
    screens = section_texts(page_html)
    source = Source(source_texts + [screens.get(0, "")], strictness)
    source.words |= {stem(word) for word in NARRATION_WORDS}
    allowed_numbers = number_set(source_texts)

    added: list[dict] = []
    dropped: list[dict] = []
    cleaned: list[dict] = []
    words_said = 0
    for position, scene in enumerate(scenes, start=1):
        at = f"Scene {position} (section {scene['section']})"
        text = scene["narration"]
        words_said += len(tokens(text))
        changed = [number for number in dict.fromkeys(numbers(text)) if number not in allowed_numbers]
        coverage = source.coverage(text)
        if changed:
            added.append({"kind": "changed_number",
                          "detail": f'{at}: "{text[:160]}" says the number(s) {", ".join(changed[:5])}, '
                                    "which are not on the slides."})
        elif coverage < strictness:
            added.append({"kind": "added_text",
                          "detail": f'{at}: "{text[:160]}" is not from the slides '
                                    f"({coverage:.0%} of its words match)."})
        screen = screens.get(scene["section"], "")
        kept = []
        for phrase in scene["highlight"]:
            if _phrase_on(phrase, screen):
                kept.append(phrase)
            else:
                dropped.append({"kind": "highlight",
                                "detail": f'{at}: "{phrase[:120]}" is not on this screen, so it is not highlighted.'})
        cleaned.append({**scene, "highlight": kept})

    seconds = round(words_said * seconds_per_word, 1)
    skipped = sorted(number for number in screens if number and number not in {s["section"] for s in scenes})
    checks = [
        {"name": "narration_source", "label": "Narration comes from the slides",
         "status": "fail" if added else "pass",
         "summary": f"{len(added)} scene(s) say something that is not on the slides" if added
                    else "Every scene says only what is on the slides",
         "findings": added[:25]},
        {"name": "highlights", "label": "Highlights are on the screen",
         "status": "warn" if dropped else "pass",
         "summary": f"{len(dropped)} highlight(s) removed by code" if dropped else "Every highlight is on its screen",
         "findings": dropped[:25]},
        {"name": "video_length", "label": "Video stays short",
         "status": "fail" if seconds > max_seconds else "pass",
         "summary": f"About {seconds:.0f} seconds of narration, the limit is {max_seconds:.0f}",
         "findings": [] if seconds <= max_seconds else [{"kind": "too_long",
                      "detail": f"The script has {words_said} words, about {seconds:.0f} seconds. "
                                f"Say less so it fits in {max_seconds:.0f} seconds."}],
         "seconds": seconds},
        {"name": "sections_covered", "label": "Every section is narrated",
         "status": "warn" if skipped else "pass",
         "summary": f"Section(s) {', '.join(map(str, skipped))} have no narration" if skipped
                    else "Every section has narration",
         "findings": [{"kind": "skipped", "detail": f"Section {number} is not in the video."} for number in skipped]},
    ]
    return checks, cleaned
