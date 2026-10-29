"""Settings sweep (app/sweep.py): the score, the rule that picks a winner, and a whole mock sweep.

The rule must not crown a value that only won by chance, and must never prefer a value that shows
more of the instructor's three failures. A stopped sweep must pick up without running anything twice.
No real model is called.
"""
import json

import pytest

from app import config, pipeline, sweep
from app import knobs as knob_defs


def check(name: str, status: str) -> dict:
    return {"name": name, "label": name, "status": status, "summary": "", "findings": []}


def entry(repeat: int, statuses: dict[str, str], status: str = "pass") -> dict:
    return {"repeat": repeat, "status": status, "checks": [check(n, s) for n, s in statuses.items()]}


def scored(score: float, spread: float = 0.0, fails: int = 0) -> dict:
    return {"score": score, "spread": spread, "instructor_fails": fails}


def test_entry_score_counts_pass_and_fail_only():
    assert sweep.entry_score(entry(1, {"colors": "pass", "layout": "fail", "ai_text": "warn"})) == 0.5
    assert sweep.entry_score(entry(1, {"colors": "pass"}, status="error")) == 0.0
    assert sweep.entry_score(entry(1, {})) == 0.0


def test_score_run_averages_per_repeat_and_counts_instructor_failures():
    run = {"status": "done",
           "results": [entry(1, {"colors": "pass", "layout": "pass"}), entry(2, {"colors": "fail", "layout": "pass"})],
           "summary": {"slides": 2, "passed": 1, "errors": 0, "closeness_mean": 0.9, "cost": 0.01,
                       "checks": {"colors": {"pass": 1, "fail": 1}, "layout": {"pass": 2, "fail": 0},
                                  "lost_text": {"pass": 0, "fail": 5}}}}
    result = sweep.score_run(run)
    assert result["per_repeat"] == [1.0, 0.5]
    assert result["score"] == 0.75 and result["spread"] == 0.25
    assert result["instructor_fails"] == 1          # lost_text is not one of the three
    assert result["pass_rate"] == 0.5


def test_a_win_inside_the_noise_keeps_the_current_value():
    assert sweep.pick_winner("a", {"a": scored(0.80, 0.05), "b": scored(0.84, 0.02)}) == "a"
    assert sweep.pick_winner("a", {"a": scored(0.80, 0.01), "b": scored(0.84, 0.05)}) == "a"


def test_a_clear_win_replaces_the_current_value_and_the_best_of_them_wins():
    values = {"a": scored(0.80, 0.01), "b": scored(0.86, 0.01), "c": scored(0.90, 0.02)}
    assert sweep.pick_winner("a", values) == "c"


def test_more_instructor_failures_never_win():
    assert sweep.pick_winner("a", {"a": scored(0.80, fails=0), "b": scored(0.99, fails=1)}) == "a"


def test_no_knob_that_changes_the_measurement_is_swept():
    swept = {stage["knob"] for stages in sweep.STAGES.values() for stage in stages}
    assert not swept & {"color_tolerance", "allow_neutrals", "text_match", "min_font_px", "ui_text"}
    for stages in sweep.STAGES.values():
        for stage in stages:
            knob_defs.validate({stage["knob"]: stage["values"][0]})     # every value is a valid knob value
            assert knob_defs.KNOB_INDEX[stage["knob"]]["default"] in stage["values"] or stage["knob"] in (
                "max_tool_calls",)


class _NoBrowser:
    available, reason, browser_name = False, "no browser in this test", ""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None


@pytest.fixture
def small_sweep(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DECKS_DIR", tmp_path / "decks")
    monkeypatch.setattr(config, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(sweep, "SWEEPS_DIR", tmp_path / "sweeps")
    monkeypatch.setattr(sweep, "SUBSET", [2, 5])
    monkeypatch.setattr(pipeline, "LayoutChecker", lambda: _NoBrowser())
    monkeypatch.setattr(sweep.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(sweep, "STAGES", {"template": [
        {"knob": "temperature", "values": [0.2, 0.8]},
        {"knob": "slides_per_call", "values": [5, 2]},
        {"knob": "json_mode", "values": [False, True], "when": lambda best: best["slides_per_call"] == 3},
    ]})
    config.ensure_dirs()
    return tmp_path


def test_a_mock_sweep_runs_reuses_and_reports(small_sweep):
    sweep.main(["--mode", "template", "--provider", "mock", "--model", "mock-model", "--repeats", "2",
                "--name", "t"])
    state = json.loads((small_sweep / "sweeps" / "t" / "state.json").read_text(encoding="utf-8"))
    labels = sorted(record["label"] for record in state["runs"].values())
    # The default appears in both stages and in the confirm step on the full deck, and runs once each way.
    assert len(state["runs"]) == len(labels) == len(set(labels))
    assert "template json_mode=False" not in labels               # skipped, its "when" did not hold
    assert any(label == "template confirm defaults" for label in labels)
    runs = pipeline.list_runs()
    assert len(runs) == len(state["runs"])
    assert all(run["label"].startswith("sweep t template") for run in runs)
    assert all(run["knobs"]["repeats"] == 2 for run in runs)
    report = (small_sweep / "sweeps" / "t" / "report.md").read_text(encoding="utf-8")
    assert "### temperature" in report and "### slides_per_call" in report
    # Both confirm rows are there even when a setting already ran earlier, and switched off optional
    # knobs (top p, seed) are not reported as changed.
    assert "| defaults |" in report and "| best |" in report
    assert '"top_p"' not in report and '"seed"' not in report
    assert all("top_p" not in record["knobs"] for record in state["runs"].values())
    assert (small_sweep / "sweeps" / "t" / "results.csv").exists()

    # Running the same command again starts nothing new.
    sweep.main(["--mode", "template", "--provider", "mock", "--model", "mock-model", "--repeats", "2",
                "--name", "t"])
    assert len(pipeline.list_runs()) == len(runs)


def test_a_sweep_refuses_to_mix_setups(small_sweep):
    sweep.main(["--mode", "template", "--provider", "mock", "--model", "mock-model", "--repeats", "1",
                "--name", "t"])
    with pytest.raises(SystemExit):
        sweep.main(["--mode", "template", "--provider", "mock", "--model", "mock-model", "--repeats", "2",
                    "--name", "t"])


def test_the_budget_stops_the_sweep(small_sweep):
    with pytest.raises(SystemExit, match="Budget"):
        sweep.main(["--mode", "template", "--provider", "mock", "--model", "mock-model", "--repeats", "1",
                    "--name", "t", "--budget", "0"])


def test_a_run_that_stopped_part_way_is_not_scored(small_sweep, monkeypatch):
    real = pipeline.get_run

    def stopped(run_id):
        run = real(run_id)
        return {**run, "status": "error", "error": "Stopped after 3 failed model calls in a row."}

    monkeypatch.setattr(sweep.pipeline, "get_run", stopped)
    with pytest.raises(SystemExit, match="picks up at this run"):
        sweep.main(["--mode", "template", "--provider", "mock", "--model", "mock-model", "--repeats", "1",
                    "--name", "t"])
    state_file = small_sweep / "sweeps" / "t" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {"runs": {}}
    assert state["runs"] == {}
