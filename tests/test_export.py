"""Downloads: a lesson as one HTML file, a template run as one PDF or PPTX (app/export.py).

The deck files use the real browser, as the layout check does. They must hold every slide as it is
now, in order, without the slides deleted by an edit.
"""
import io

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app import edits, export, pipeline
from app.checks import LayoutChecker
from test_edits import finished_run

RUN = "a1b2c3d4e5f6"


@pytest.fixture(scope="module")
def browser():
    with LayoutChecker() as checker:
        if not checker.available:
            pytest.skip(checker.reason)
        yield checker


def test_the_deck_pdf_has_one_page_per_slide_and_leaves_out_a_deleted_one(tmp_path, monkeypatch, browser):
    finished_run(tmp_path, monkeypatch, mode="template")
    pages = export.deck_pages(pipeline.get_run(RUN), 1)
    with pymupdf.open(stream=export.deck_pdf(pages, browser), filetype="pdf") as pdf:
        assert pdf.page_count == 4
        assert "Body text of slide number 1 here" in pdf[0].get_text()
        assert "Body text of slide number 4 here" in pdf[3].get_text()
    edits.add(RUN, {"action": "delete_slide", "slide": 2, "repeat": 1})
    pages = export.deck_pages(pipeline.get_run(RUN), 1)
    with pymupdf.open(stream=export.deck_pdf(pages, browser), filetype="pdf") as pdf:
        assert pdf.page_count == 3
        assert "slide number 2" not in "".join(page.get_text() for page in pdf)
        assert "2 / 3" in pdf[1].get_text()


def test_the_deck_pptx_has_one_picture_slide_per_slide(tmp_path, monkeypatch, browser):
    from pptx import Presentation

    finished_run(tmp_path, monkeypatch, mode="template")
    data = export.deck_pptx(export.deck_pages(pipeline.get_run(RUN), 1), browser)
    deck = Presentation(io.BytesIO(data))
    assert len(deck.slides) == 4
    assert abs(deck.slide_width / deck.slide_height - 16 / 9) < 0.01
    for slide in deck.slides:
        assert [shape.shape_type for shape in slide.shapes] == [13]           # one picture
        assert slide.shapes[0].width == deck.slide_width


def test_a_lesson_is_not_a_deck(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        export.deck_pages(pipeline.get_run(RUN), 1)


def test_a_lesson_downloads_as_an_html_file(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch)
    from app.main import app
    response = TestClient(app).get(f"/api/runs/{RUN}/slides/0/1/html?download=1")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == f'attachment; filename="lesson_{RUN}.html"'
    assert "Body text of slide number 1 here" in response.text
    viewed = TestClient(app).get(f"/api/runs/{RUN}/slides/0/1/html")
    assert "content-disposition" not in viewed.headers


def test_the_deck_route_refuses_other_kinds_and_lessons(tmp_path, monkeypatch):
    finished_run(tmp_path, monkeypatch)
    from app.main import app
    client = TestClient(app)
    assert client.get(f"/api/runs/{RUN}/deck.docx").status_code == 404
    assert client.get(f"/api/runs/{RUN}/deck.pdf").status_code == 400
