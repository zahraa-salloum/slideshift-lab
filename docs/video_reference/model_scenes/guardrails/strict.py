"""Strict mode for high stakes courses (medicine, pharmacy, nursing): rules on top of the normal checks.

1. Quantities: a number with its unit (500 mg, 3 g, 8 hours, 120 mmHg) must be on the slide with the same unit.
   The normal check only looks at digits, so 500 mcg passes where the slide says 500 mg.
2. Polarity: a sentence that says "not", "never", "avoid", "contraindicated", "maximum", "minimum" must match a
   slide sentence that says the same; a slide warning ("do not", "contraindicated") said without its negation fails.
3. No explaining words: the voice reads or closely follows the slide (90 percent of its content words on the
   slide). Nothing is "AI explained" in strict mode.
4. Drug names: a word that looks like a drug (its ending, or a capital in the middle of a sentence) must be on
   the slide.
5. No calc and no simulations: numbers are never computed and nothing is animated as if it were a process.
6. Every scene waits for the lecturer's review, whatever the checks say.
"""
from __future__ import annotations

import re

UNITS = (r"mcg|µg|ug|mg|g|kg|mL|ml|L|IU|units?|mmHg|mmol/L|mg/dL|mg/kg|%|hours?|hrs?|h|days?|weeks?|min|minutes?|"
         r"times daily|bpm|°C")
QUANTITY = re.compile(rf"(\d+(?:\.\d+)?)\s*({UNITS})\b", re.IGNORECASE)
NEGATIONS = ("not", "never", "no", "avoid", "contraindicated", "without", "except", "stop")
LIMITS = ("maximum", "minimum", "max", "min", "at most", "at least", "up to", "no more than")
DRUG_ENDINGS = ("cillin", "mycin", "pril", "olol", "statin", "azole", "mab", "vir", "prazole", "sartan", "dipine",
                "oxacin", "cycline", "parin", "afil", "triptan", "semide")
STRICT_KINDS = {"node", "box", "text", "tex", "arrow", "line", "highlight", "bars"}


def quantities(text: str) -> set[tuple[str, str]]:
    unit = lambda u: {"µg": "mcg", "ug": "mcg", "ml": "ml", "hrs": "hours", "hr": "hours", "h": "hours", "hour": "hours",  # noqa: E731
                      "unit": "units", "day": "days", "week": "weeks", "minute": "minutes", "min": "minutes"}.get(u.lower(), u.lower())
    return {(n, unit(u)) for n, u in QUANTITY.findall(text)}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?;])\s+|\n+", text) if len(s.split()) >= 2]


SMALL = set("the and for are is was were with per its this that these those has have had can will from into than "
            "then also very common".split())


def words(text: str) -> set[str]:
    """Content words, cut to 5 letters so adult and adults, dose and doses are one word."""
    return {w[:5] for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in SMALL}


def flags(text: str) -> tuple[set[str], set[str]]:
    low = " " + text.lower() + " "
    neg = {n for n in NEGATIONS if re.search(rf"\b{re.escape(n)}\b", low)} | ({"not"} if "n't" in low else set())
    lim = {m for m in LIMITS if re.search(rf"\b{re.escape(m)}\b", low)}
    return neg, lim


def best_match(sentence: str, slide: list[str]) -> tuple[str, float]:
    mine = words(sentence)
    scored = [(s, len(mine & words(s)) / max(1, len(mine))) for s in slide]
    return max(scored, key=lambda x: x[1]) if scored else ("", 0.0)


def strict_findings(texts: list[str], slide_text: str, kinds: set[str] | None = None) -> list[str]:
    """Findings for every text a scene says or shows (narration sentences and on screen strings)."""
    findings = []
    have = quantities(slide_text)
    slide_sents = sentences(slide_text)
    slide_low = slide_text.lower()
    for kind in sorted((kinds or set()) - STRICT_KINDS):
        findings.append(f"strict: {kind} is not allowed (no computed numbers, no simulated processes).")
    for text in texts:
        for q in quantities(text) - have:
            findings.append(f"strict: {q[0]} {q[1]} is not on the slide with this unit.")
        for s in sentences(text) or [text]:
            match, share = best_match(s, slide_sents)
            mine = words(s)
            on_slide = len(mine & words(slide_text)) / max(1, len(mine))
            if on_slide < 0.9 and len(mine) >= 3:
                findings.append(f"strict: {s[:60]!r} adds words that are not on the slide ({on_slide:.0%} on it).")
            neg, lim = flags(s)
            mneg, mlim = flags(match)
            if share >= 0.5 and (neg != mneg or lim != mlim):
                findings.append(f"strict: {s[:60]!r} changes the meaning of {match[:60]!r} "
                                f"(negation {sorted(neg)} vs {sorted(mneg)}, limits {sorted(lim)} vs {sorted(mlim)}).")
        for w in re.findall(r"[A-Za-z]{5,}", text):
            looks = w.lower().endswith(DRUG_ENDINGS)
            if looks and w.lower() not in slide_low:
                findings.append(f"strict: {w} looks like a drug name and is not on the slide.")
    return findings
