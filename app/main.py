"""HTTP layer for the lab. Thin on purpose: all logic lives in pipeline.py."""
from __future__ import annotations

import csv
import io
import json
import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from . import config, edits, errors, export, ingest, knobs, llm, palettes, patches, pipeline, tools, video
from .checks import LayoutChecker
from .schemas import RunRequest

config.ensure_dirs()
app = FastAPI(title="SlideShift Lab", docs_url="/api/docs", redoc_url=None)

# Generated slides are untrusted model output. They are served sandboxed, with
# no access to this app and no network access.
SLIDE_CSP = ("sandbox allow-scripts; default-src 'none'; style-src 'unsafe-inline'; "
             "script-src 'unsafe-inline'; img-src data:; font-src data:")
# The video player (video.py) also plays its voice, which is inside the page as data.
VIDEO_CSP = SLIDE_CSP + "; media-src data:"
CSV_KNOBS = ["output_mode", "input_mode", "temperature", "top_p", "top_k", "seed", "max_tokens", "effort",
             "enhancement", "slides_per_call", "deck_context", "context_before", "context_after", "repeats", "repair_loops", "auto_fit", "auto_nest", "figure_mode", "instruction_style",
             "lesson_part_size", "lesson_part_split", "lesson_repair_input", "use_tools", "max_tool_calls"]
LESSON_SUMMARY = ["lesson_parts", "truncated_calls", "repair_input_tokens", "repairs_with_hidden_sections"]
TOOL_SUMMARY = ["model_requests", "tool_calls", "tool_errors", "tool_seconds"]


def _check_id(value: str) -> str:
    if not config.ID_PATTERN.match(value):
        raise HTTPException(404, "Not found")
    return value


@app.get("/api/config")
def get_config() -> dict:
    return {
        "knobs": knobs.KNOBS,
        "defaults": knobs.defaults(),
        "providers": [config.public_provider(provider) for provider in config.load_providers()],
        "palettes": palettes.load(),
        "slide": {"width": config.SLIDE_WIDTH, "height": config.SLIDE_HEIGHT},
    }


@app.get("/api/providers/{provider_id}/models")
def provider_models(provider_id: str) -> dict:
    try:
        return {"models": llm.list_models(config.get_provider(provider_id))}
    except KeyError as error:
        raise HTTPException(404, str(error)) from error
    except llm.LLMError as error:
        raise HTTPException(502, str(error)) from error


@app.get("/api/providers/{provider_id}/reference-models")
def provider_reference_models(provider_id: str) -> dict:
    try:
        return {"groups": llm.list_reference_models(config.get_provider(provider_id))}
    except KeyError as error:
        raise HTTPException(404, str(error)) from error
    except llm.LLMError as error:
        raise HTTPException(502, str(error)) from error


# -------------------------------------------------------------------- decks
@app.post("/api/decks")
def upload_deck(file: UploadFile = File(...)) -> dict:
    name = Path(file.filename or "deck").name[:120]
    suffix = Path(name).suffix.lower()
    if suffix == ".ppt":
        raise HTTPException(400, "Old .ppt files are not supported. Open it in PowerPoint and save as .pptx or PDF.")
    if suffix not in (".pdf", ".pptx"):
        raise HTTPException(400, "Please upload a .pdf or .pptx file.")
    data = file.file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"The file is larger than {config.MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    if not data:
        raise HTTPException(400, "The file is empty.")
    magic_ok = data[:5] == b"%PDF-" if suffix == ".pdf" else data[:2] == b"PK"
    if not magic_ok:
        raise HTTPException(400, f"This file does not look like a real {suffix} file.")

    deck_id = uuid.uuid4().hex[:12]
    deck_dir = config.DECKS_DIR / deck_id
    deck_dir.mkdir(parents=True)
    source = deck_dir / f"source{suffix}"
    source.write_bytes(data)
    try:
        deck = ingest.ingest(source, deck_id, name)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except Exception as error:  # noqa: BLE001 - damaged or password protected files end up here
        raise HTTPException(400, f"The deck could not be read ({type(error).__name__}). "
                                 "It may be damaged or password protected.") from error
    if not deck.slides:
        raise HTTPException(400, "The deck has no slides.")
    (deck_dir / "deck.json").write_text(deck.model_dump_json(indent=1), encoding="utf-8")
    return deck.model_dump()


@app.get("/api/decks")
def list_decks() -> list[dict]:
    decks = []
    for folder in config.DECKS_DIR.iterdir():
        path = folder / "deck.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            decks.append({"id": data["id"], "name": data["name"], "slides": len(data["slides"]),
                          "modified": path.stat().st_mtime})
    return sorted(decks, key=lambda deck: deck["modified"], reverse=True)


@app.get("/api/decks/{deck_id}")
def get_deck(deck_id: str) -> dict:
    try:
        return pipeline.load_deck(_check_id(deck_id)).model_dump()
    except KeyError as error:
        raise HTTPException(404, str(error)) from error


@app.delete("/api/decks/{deck_id}")
def delete_deck(deck_id: str) -> dict:
    # Runs made from the deck are kept. They show without the original slide images.
    folder = config.DECKS_DIR / _check_id(deck_id)
    if not (folder / "deck.json").exists():
        raise HTTPException(404, "No such deck")
    shutil.rmtree(folder)
    return {"deleted": deck_id}


@app.get("/api/decks/{deck_id}/slides/{number}.png")
def deck_slide_image(deck_id: str, number: int) -> FileResponse:
    path = config.DECKS_DIR / _check_id(deck_id) / f"slide_{number}.png"
    if not path.exists():
        raise HTTPException(404, "No image for this slide")
    return FileResponse(path, media_type="image/png")


# --------------------------------------------------------------------- runs
@app.post("/api/runs")
def create_run(request: RunRequest) -> dict:
    try:
        return pipeline.start_run(request)
    except KeyError as error:
        raise HTTPException(404, str(error.args[0])) from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@app.get("/api/runs")
def get_runs() -> list[dict]:
    return pipeline.list_runs()


@app.get("/api/runs.csv")
def runs_csv() -> PlainTextResponse:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["run", "created", "label", "status", "deck", "provider", "model", *CSV_KNOBS,
                     "slides", "passed", "failed", "errors", "colors_fail", "added_text_fail",
                     "lost_text_fail", "footer_text_fail", "structure_fail", "layout_fail", "format_fail", "figures_fail",
                     "closeness", "consistency", "calls",
                     "input_tokens", "output_tokens", "model_seconds", "cost_usd", "cost_per_pass_usd",
                     "first_token_mean_seconds", "tokens_per_second", "render_seconds", "browser_seconds",
                     "check_seconds", "browser_start_seconds", "other_seconds", "wall_seconds",
                     "deck_read_seconds", "usage_units", "usage_unit_name",
                     *[f"errors_{kind}" for kind in errors.LABELS], "slides_with_image",
                     "figures", "figures_rebuilt", "figures_unverified", "figures_kept", "figures_fallback",
                     *LESSON_SUMMARY, "tools_offered", *TOOL_SUMMARY, *[f"tool_calls_{name}" for name in tools.NAMES]])
    for run in pipeline.list_runs():
        summary = run.get("summary") or {}
        checks = summary.get("checks") or {}
        writer.writerow([
            run["id"], run["created"], run["label"], run["status"], run["deck_name"], run["provider"],
            run["model"], *[run["knobs"].get(key) for key in CSV_KNOBS],
            summary.get("slides"), summary.get("passed"), summary.get("failed"), summary.get("errors"),
            *[(checks.get(name) or {}).get("fail", 0)
              for name in ("colors", "added_text", "lost_text", "footer_text", "structure", "layout", "format", "figures")],
            summary.get("closeness_mean"), summary.get("consistency_mean"), summary.get("calls"), summary.get("input_tokens"),
            summary.get("output_tokens"), summary.get("model_seconds"), summary.get("cost"),
            summary.get("cost_per_pass"),
            *[summary.get(key) for key in
              ("first_token_mean", "tokens_per_second", "render_seconds", "browser_seconds", "check_seconds",
               "browser_start_seconds", "other_seconds", "wall_seconds", "deck_read_seconds",
               "usage_units", "usage_unit_name")],
            *[((summary.get("error_types") or {}).get(kind) or {}).get("count", 0) for kind in errors.LABELS],
            sum(1 for value in (run.get("slide_input") or {}).values() if value != "text"),
            *[(summary.get("diagrams") or {}).get(key) for key in ("figures", "rebuilt", "unverified", "kept", "fallback")],
            *[summary.get(key) for key in LESSON_SUMMARY],
            " ".join(run["knobs"].get("tools") or []) if run["knobs"].get("use_tools") else "",
            *[summary.get(key) for key in TOOL_SUMMARY],
            *[(summary.get("tool_calls_by_name") or {}).get(name) for name in tools.NAMES],
        ])
    return PlainTextResponse(buffer.getvalue(), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="slideshift_runs.csv"'})


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    run = pipeline.get_run(_check_id(run_id))
    if not run:
        raise HTTPException(404, "Run not found")
    return run


@app.post("/api/runs/{run_id}/cancel")
def cancel_run(run_id: str) -> dict:
    pipeline.cancel_run(_check_id(run_id))
    return {"ok": True}


@app.post("/api/runs/{run_id}/edits")
def add_edit(run_id: str, action: dict) -> dict:
    """Delete a section or a slide of a finished run. The page is built and checked again, no model call."""
    try:
        return edits.add(_check_id(run_id), action)
    except KeyError as error:
        raise HTTPException(404, str(error.args[0])) from error
    except edits.EditError as error:
        raise HTTPException(400, str(error)) from error


@app.post("/api/runs/{run_id}/edits/undo")
def undo_edit(run_id: str, repeat: int = 1) -> dict:
    try:
        return edits.undo(_check_id(run_id), repeat)
    except KeyError as error:
        raise HTTPException(404, str(error.args[0])) from error
    except edits.EditError as error:
        raise HTTPException(400, str(error)) from error


def _patch_call(call, *args) -> dict:
    try:
        return call(*args)
    except KeyError as error:
        raise HTTPException(404, str(error.args[0])) from error
    except edits.EditError as error:
        raise HTTPException(400, str(error)) from error


@app.post("/api/runs/{run_id}/patch")
def preview_patch(run_id: str, request: dict) -> dict:
    """Change one slide through a prompt: one model call (and repairs), kept as a preview until accepted."""
    return _patch_call(patches.preview, _check_id(run_id), request)


@app.post("/api/runs/{run_id}/patch/accept")
def accept_patch(run_id: str) -> dict:
    return _patch_call(patches.accept, _check_id(run_id))


@app.post("/api/runs/{run_id}/patch/reject")
def reject_patch(run_id: str) -> dict:
    return _patch_call(patches.reject, _check_id(run_id))


@app.get("/api/runs/{run_id}/patch/{which}.html")
def patch_page(run_id: str, which: str) -> Response:
    """The sections (or slide) before and after the previewed change, served like a generated page."""
    if which not in ("before", "after"):
        raise HTTPException(404, "Not found")
    path = config.RUNS_DIR / _check_id(run_id) / f"patch_{which}.html"
    if not path.exists():
        raise HTTPException(404, "No preview")
    return HTMLResponse(path.read_text(encoding="utf-8"),
                        headers={"Content-Security-Policy": SLIDE_CSP, "X-Content-Type-Options": "nosniff"})


@app.post("/api/runs/{run_id}/video")
def make_video(run_id: str, request: dict) -> dict:
    """A short narrated video of a lesson result: one model call for the script (and repairs), then voice,
    frames and files made by code."""
    return _patch_call(video.make, _check_id(run_id), request)


@app.get("/api/runs/{run_id}/video.{kind}")
def video_file(run_id: str, kind: str, download: bool = False) -> Response:
    if kind not in ("html", "mp4", "srt"):
        raise HTTPException(404, "Not found")
    path = config.RUNS_DIR / _check_id(run_id) / f"video.{kind}"
    if not path.exists():
        raise HTTPException(404, "No video for this run")
    headers = {"Content-Security-Policy": VIDEO_CSP, "X-Content-Type-Options": "nosniff"}
    if download or kind != "html":
        headers["Content-Disposition"] = f'attachment; filename="lesson_video_{run_id}.{kind}"'
    media = {"html": "text/html; charset=utf-8", "mp4": "video/mp4", "srt": "text/plain; charset=utf-8"}[kind]
    return Response(path.read_bytes(), media_type=media, headers=headers)


@app.get("/api/runs/{run_id}/images/{name}")
def run_image(run_id: str, name: str) -> Response:
    """A new picture made by an image model for a figure (edits.py). It was drawn again as a PNG by code."""
    if not edits.IMAGE_NAME.match(name):
        raise HTTPException(404, "Not found")
    path = config.RUNS_DIR / _check_id(run_id) / edits.IMAGES_DIR / name
    if not path.exists():
        raise HTTPException(404, "Not found")
    return Response(path.read_bytes(), media_type="image/png",
                    headers={"Content-Security-Policy": SLIDE_CSP, "X-Content-Type-Options": "nosniff"})


@app.get("/api/runs/{run_id}/slides/{number}/{repeat}/html")
def run_slide_html(run_id: str, number: int, repeat: int, download: bool = False) -> Response:
    """The generated page. With `download` it comes as a file to save (Download as HTML)."""
    path = config.RUNS_DIR / _check_id(run_id) / f"s{number}_r{repeat}.html"
    if not path.exists():
        raise HTTPException(404, "No output for this slide")
    headers = {"Content-Security-Policy": SLIDE_CSP, "X-Content-Type-Options": "nosniff"}
    if download:
        name = "lesson" if number == 0 else f"slide_{number}"
        headers["Content-Disposition"] = f'attachment; filename="{name}_{run_id}.html"'
    return HTMLResponse(path.read_text(encoding="utf-8"), headers=headers)


@app.get("/api/runs/{run_id}/deck.{kind}")
def run_deck(run_id: str, kind: str, repeat: int = 1) -> Response:
    """Template mode: every slide of the run in one PDF or PPTX (export.py)."""
    if kind not in ("pdf", "pptx"):
        raise HTTPException(404, "Not found")
    run = pipeline.get_run(_check_id(run_id))
    if not run:
        raise HTTPException(404, "Run not found")
    try:
        data, media, name = export.download(run, repeat, kind)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except RuntimeError as error:
        raise HTTPException(503, str(error)) from error
    return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/runs/{run_id}/slides/{number}/{repeat}/pdf")
def run_slide_pdf(run_id: str, number: int, repeat: int) -> Response:
    """The generated page printed to PDF by the same browser the layout check uses.
    A lesson prints on A4 pages with its print styles, a template slide on one 1280 by 720 page."""
    run = pipeline.get_run(_check_id(run_id))
    path = config.RUNS_DIR / run_id / f"s{number}_r{repeat}.html"
    if not run or not path.exists():
        raise HTTPException(404, "No output for this slide")
    lesson = run["knobs"].get("output_mode") == "lesson"
    with LayoutChecker() as browser:
        try:
            data, _ = browser.pdf(path.read_text(encoding="utf-8"), slide=not lesson)
        except RuntimeError as error:
            raise HTTPException(503, str(error)) from error
    name = "lesson" if lesson else f"slide_{number}"
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{name}_{run_id}.pdf"'})


@app.get("/api/runs/{run_id}/slides/{number}/{repeat}/png")
def run_slide_png(run_id: str, number: int, repeat: int) -> FileResponse:
    path = config.RUNS_DIR / _check_id(run_id) / f"s{number}_r{repeat}.png"
    if not path.exists():
        raise HTTPException(404, "No screenshot for this slide")
    return FileResponse(path, media_type="image/png")


# ----------------------------------------------------------------- frontend
@app.get("/")
def index() -> FileResponse:
    return FileResponse(config.STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})


class _FreshStaticFiles(StaticFiles):
    """The UI changes often while testing, so the browser must never use an old copy of it."""

    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-store"
        return response


app.mount("/static", _FreshStaticFiles(directory=config.STATIC_DIR), name="static")
