"""Ready made palettes. A palette only fills the four locked theme colors, so it must keep every
color pair our pages put together readable. The same rule decides later whether an admin's
palette is accepted in the main project."""
import json

from app import main, palettes
from app.schemas import Theme


def test_every_shipped_palette_is_readable_and_loaded():
    raw = json.loads(palettes.PALETTES_FILE.read_text(encoding="utf-8"))["palettes"]
    loaded = palettes.load()
    assert len(loaded) == len(raw) == 10                 # none was dropped by the rule
    assert len({p["id"] for p in loaded}) == 10


def test_each_palette_matches_its_color_hunt_source():
    for entry in json.loads(palettes.PALETTES_FILE.read_text(encoding="utf-8"))["palettes"]:
        code = entry["source"].rsplit("/", 1)[1].upper()
        colors = {code[i:i + 6] for i in range(0, 24, 6)}
        assert {entry[role].lstrip("#") for role in ("primary", "accent", "background", "text")} == colors


def test_the_default_theme_is_readable():
    assert palettes.readability_problems(Theme()) == []


def test_unreadable_pairs_are_named():
    pale = Theme(primary="#F8E8EE", accent="#FDCEDF", background="#F9F5F6", text="#F2BED1")   # a popular pastel
    problems = palettes.readability_problems(pale)
    assert any(p.startswith("text on background") for p in problems)
    assert any(p.startswith("background on primary") for p in problems)


def test_an_unreadable_palette_in_the_file_is_left_out(tmp_path, monkeypatch):
    path = tmp_path / "palettes.json"
    path.write_text(json.dumps({"palettes": [
        {"id": "ok", "name": "ok", "primary": "#12355B", "accent": "#F2A541", "background": "#FFFFFF", "text": "#1A1A1A"},
        {"id": "pale", "name": "pale", "primary": "#F8E8EE", "accent": "#FDCEDF", "background": "#F9F5F6",
         "text": "#F2BED1"}]}), encoding="utf-8")
    monkeypatch.setattr(palettes, "PALETTES_FILE", path)
    assert [p["id"] for p in palettes.load()] == ["ok"]


def test_the_ui_gets_the_palettes():
    assert len(main.get_config()["palettes"]) == 10
