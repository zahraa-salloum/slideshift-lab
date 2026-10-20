"""The browser keeps the settings a user changed, and only those.

Found on 20 October 2026: the UI saved every setting, also the ones never touched. A default
improved later (the lesson prompt got a line asking for card titles from the slide) never
reached a user with saved settings, because the old default came back as if they had typed it.
"""
import json
import socket
import threading
import time

import pytest
import uvicorn

from app import main

OLD_PROMPT = "an older default lesson prompt"


@pytest.fixture(scope="module")
def lab():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture()
def page(lab):
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as playwright:
        browser = None
        for channel in ("msedge", "chrome", None):
            try:
                browser = playwright.chromium.launch(channel=channel, headless=True) if channel \
                    else playwright.chromium.launch(headless=True)
                break
            except Exception:  # noqa: BLE001 - try the next browser
                continue
        if browser is None:
            pytest.skip("no browser")
        context = browser.new_context()
        yield context.new_page()
        browser.close()


def open_lab(page, url: str, lesson_default: str | None = None) -> None:
    """Open the lab. With `lesson_default`, the server's default lesson prompt is replaced by it,
    as if the default had changed since the last visit."""
    page.unroute("**/api/config")
    if lesson_default is not None:
        def changed(route):
            config = route.fetch().json()
            for knob in config["knobs"]:
                if knob["key"] == "system_lesson":
                    knob["default"] = lesson_default
            config["defaults"]["system_lesson"] = lesson_default
            route.fulfill(json=config)
        page.route("**/api/config", changed)
    page.goto(url)
    page.wait_for_function("() => state.config && state.values && state.values.system_lesson !== undefined")


def stored(page) -> dict:
    return json.loads(page.evaluate("() => localStorage.getItem(STORE_KEY)") or "{}")


def test_a_default_improved_later_reaches_a_user_with_saved_settings(page, lab):
    open_lab(page, lab, lesson_default=OLD_PROMPT)
    page.evaluate("() => { state.values.temperature = 0.7; save(); }")     # any saved change at all
    open_lab(page, lab)                                                     # the default has improved since
    assert page.evaluate("() => state.values.system_lesson") != OLD_PROMPT
    assert page.evaluate("() => state.values.temperature") == 0.7


def test_only_settings_the_user_changed_are_saved(page, lab):
    open_lab(page, lab)
    page.evaluate("() => { localStorage.clear(); state.values.temperature = 0.9; state.enabled.top_p = true; save(); }")
    saved = stored(page)
    assert saved["values"] == {"temperature": 0.9}
    assert saved["enabled"] == {"top_p": True}


def test_a_prompt_the_user_edited_is_kept_over_a_new_default(page, lab):
    open_lab(page, lab)
    page.evaluate("() => { state.values.system_lesson = 'my own prompt'; save(); }")
    open_lab(page, lab, lesson_default="a newer default")
    assert page.evaluate("() => state.values.system_lesson") == "my own prompt"
