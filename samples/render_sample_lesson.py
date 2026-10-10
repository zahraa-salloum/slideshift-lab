"""Renders the two hand written lesson plans for ch01_first2.pdf into HTML pages.

Run from the project folder:  .venv\Scripts\python.exe samples\render_sample_lesson.py
No model is called. It shows what the renderer does with a good plan.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import ingest, knobs, lesson          # noqa: E402
from app.schemas import Theme                  # noqa: E402

HERE = Path(__file__).resolve().parent
THEME = Theme(primary="#840132", accent="#F2A541", background="#FFFFFF", text="#1A1A1A")
JOBS = [("ch01_lesson_plan.json", "ch01_lesson.html", {}),
        ("ch01_lesson_plan_rich.json", "ch01_lesson_rich.html",
         {"ai_explanations": True, "lesson_components": list(lesson.COMPONENTS)})]

work = HERE / "_work"
work.mkdir(exist_ok=True)
source = work / "source.pdf"
source.write_bytes((HERE / "ch01_first2.pdf").read_bytes())
deck = ingest.ingest(source, "sample000000", "ch01_first2.pdf")

for plan_name, out_name, overrides in JOBS:
    settings = knobs.validate(overrides)
    outcome = lesson.evaluate((HERE / plan_name).read_text(encoding="utf-8"), deck.slides, THEME, settings, None, False)
    (HERE / out_name).write_text(outcome["html"], encoding="utf-8")
    print(out_name, {check["name"]: check["status"] for check in outcome["checks"]})
