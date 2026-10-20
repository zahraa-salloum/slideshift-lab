"""Models the lab can not run yet (Cloudflare image models) are listed for reference only.
They come from a separate request and never reach the model list a run is picked from."""
from fastapi.testclient import TestClient

from app import config, llm, main

CATALOGUE = [
    {"name": "@cf/meta/llama-4-scout-17b-16e-instruct", "task": {"name": "Text Generation"}},
    {"name": "@cf/black-forest-labs/flux-1-schnell", "task": {"name": "Text-to-Image"}},
    {"name": "@cf/moondream/moondream3.1-9B-A2B", "task": {"name": "Image-to-Text"}},
]


class FakeResponse:
    status_code = 200
    text = ""

    def json(self):
        return {"result": CATALOGUE, "result_info": {"total_pages": 1}}


def _cloudflare():
    return {"id": "cloudflare", "type": "openai", "api_key": "x", "missing": [],
            "base_url": "https://example.test", "models_url": "https://example.test/models/search",
            "models_id_field": "name", "models_task": "Text Generation",
            "reference_tasks": ["Text-to-Image", "Image-to-Text"]}


def test_runnable_list_keeps_only_text_models(monkeypatch):
    monkeypatch.setattr(llm.httpx, "get", lambda *a, **k: FakeResponse())
    assert llm.list_models(_cloudflare()) == ["@cf/meta/llama-4-scout-17b-16e-instruct"]


def test_reference_list_is_grouped_by_task(monkeypatch):
    monkeypatch.setattr(llm.httpx, "get", lambda *a, **k: FakeResponse())
    assert llm.list_reference_models(_cloudflare()) == {
        "Text-to-Image": ["@cf/black-forest-labs/flux-1-schnell"],
        "Image-to-Text": ["@cf/moondream/moondream3.1-9B-A2B"],
    }


def test_provider_without_reference_tasks_lists_nothing():
    assert llm.list_reference_models({"id": "groq", "type": "openai", "missing": []}) == {}


def test_cloudflare_names_its_reference_tasks_and_the_ui_sees_them():
    cloudflare = config.get_provider("cloudflare")
    assert cloudflare["reference_tasks"] == ["Text-to-Image", "Image-to-Text"]
    assert config.public_provider(cloudflare)["reference_tasks"] == cloudflare["reference_tasks"]


def test_route_returns_the_groups(monkeypatch):
    monkeypatch.setattr(main.config, "get_provider", lambda provider_id: _cloudflare())
    monkeypatch.setattr(llm.httpx, "get", lambda *a, **k: FakeResponse())
    reply = TestClient(main.app).get("/api/providers/cloudflare/reference-models")
    assert reply.status_code == 200
    assert reply.json()["groups"]["Text-to-Image"] == ["@cf/black-forest-labs/flux-1-schnell"]
