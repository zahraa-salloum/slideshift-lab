"""Deleting a saved deck from the lab: the folder goes, other decks and runs stay."""
import json

from fastapi.testclient import TestClient

from app import config
from app.main import app

DECK = "a1b2c3d4e5f6"
OTHER = "f6e5d4c3b2a1"


def _saved_deck(folder, deck_id):
    (folder / deck_id).mkdir(parents=True)
    (folder / deck_id / "deck.json").write_text(json.dumps({"id": deck_id, "name": f"{deck_id}.pdf", "slides": []}))


def test_a_deleted_deck_leaves_the_list_and_the_others_stay(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DECKS_DIR", tmp_path)
    _saved_deck(tmp_path, DECK)
    _saved_deck(tmp_path, OTHER)
    client = TestClient(app)
    assert client.delete(f"/api/decks/{DECK}").status_code == 200
    assert not (tmp_path / DECK).exists()
    assert [deck["id"] for deck in client.get("/api/decks").json()] == [OTHER]


def test_deleting_a_missing_deck_or_a_bad_id_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DECKS_DIR", tmp_path)
    (tmp_path / "keep.txt").write_text("x")
    client = TestClient(app)
    assert client.delete(f"/api/decks/{DECK}").status_code == 404
    assert client.delete("/api/decks/..").status_code in (404, 405)
    assert (tmp_path / "keep.txt").exists()
