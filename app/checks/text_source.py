"""Text checks: nothing added, nothing lost.

added text  every visible piece of text in the output must come from the
            source slide (or be an allowed interface word such as "Next").
lost text   the words of the source slide must still be in the output.
"""
from __future__ import annotations

import re
import unicodedata
from html.parser import HTMLParser

BLOCK_TAGS = {
    "p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "tr", "section", "article",
    "header", "footer", "nav", "aside", "main", "button", "br", "figcaption", "label", "summary",
    "blockquote", "pre", "dt", "dd", "caption", "text", "tspan", "option", "ul", "ol", "table",
}
SKIP_TAGS = {"script", "style", "template", "title", "noscript", "head"}
_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)


def tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text).lower()
    return _TOKEN.findall(text)


class _TextCollector(HTMLParser):
    """Splits visible text into segments at block level tags."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.segments: list[tuple[str, str]] = []
        self._buffer: list[str] = []
        self._stack: list[str] = []
        self._skip_depth = 0

    def _place(self) -> str:
        for tag in reversed(self._stack):
            if tag in ("footer", "header", "nav", "button", "table", "svg", "aside"):
                return tag
        return self._stack[-1] if self._stack else "body"

    def _flush(self) -> None:
        text = " ".join("".join(self._buffer).split())
        if text:
            self.segments.append((text, self._place()))
        self._buffer = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip_depth += 1
        if tag in BLOCK_TAGS:
            self._flush()
        if tag not in ("br", "img", "hr", "meta", "link", "input"):
            self._stack.append(tag)
        for name, value in attrs:
            if name in ("alt", "title", "aria-label", "placeholder") and value and not self._skip_depth:
                self.segments.append((" ".join(value.split()), f"{name} attribute"))

    def handle_endtag(self, tag):
        if tag in BLOCK_TAGS:
            self._flush()
        if tag in SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        if tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass

    def handle_data(self, data):
        if not self._skip_depth:
            self._buffer.append(data)

    def close(self):
        super().close()
        self._flush()


def visible_segments(html: str) -> list[tuple[str, str]]:
    collector = _TextCollector()
    try:
        collector.feed(html)
        collector.close()
    except Exception:
        pass
    return collector.segments


def visible_text(html: str) -> str:
    return "\n".join(text for text, _ in visible_segments(html))


def check_text(html: str, source_texts: list[str], strictness: float, ui_words: list[str]) -> list[dict]:
    """Return two check results: added text and lost text."""
    source_tokens_list = tokens(" ".join(source_texts))
    source_set = set(source_tokens_list)
    source_joined = " ".join(source_tokens_list)
    allowed_ui = {" ".join(tokens(word)) for word in ui_words if word.strip()}

    segments = visible_segments(html)
    output_set: set[str] = set()
    added: list[dict] = []
    for text, place in segments:
        seg_tokens = tokens(text)
        output_set.update(seg_tokens)
        words = [token for token in seg_tokens if not token.isdigit()]
        if not words:
            continue  # numbers only, for example the page number
        normalised = " ".join(seg_tokens)
        if normalised in allowed_ui:
            continue
        if normalised in source_joined:
            continue
        coverage = sum(1 for token in seg_tokens if token in source_set) / len(seg_tokens)
        if coverage < strictness:
            added.append({
                "kind": "added_text",
                "detail": f'"{text[:160]}" in <{place}> is not in the source slide '
                          f"({coverage:.0%} of its words match).",
            })

    lost: list[dict] = []
    total = kept = 0
    for source in source_texts:
        src_tokens = tokens(source)
        if not src_tokens:
            continue
        present = sum(1 for token in src_tokens if token in output_set)
        total += len(src_tokens)
        kept += present
        if present / len(src_tokens) < strictness:
            lost.append({
                "kind": "lost_text",
                "detail": f'"{source[:160]}" from the source is missing or changed '
                          f"({present / len(src_tokens):.0%} of its words survive).",
            })
    recall = kept / total if total else 1.0

    return [
        {
            "name": "added_text",
            "label": "No added text",
            "status": "fail" if added else "pass",
            "summary": f"{len(added)} piece(s) of text not found in the source" if added
                       else "Every piece of text comes from the source",
            "findings": added[:25],
        },
        {
            "name": "lost_text",
            "label": "No lost text",
            "status": "fail" if lost else "pass",
            "summary": (f"{len(lost)} source block(s) missing or changed. " if lost else "")
                       + f"{recall:.0%} of source words kept",
            "findings": lost[:25],
            "recall": round(recall, 4),
        },
    ]
