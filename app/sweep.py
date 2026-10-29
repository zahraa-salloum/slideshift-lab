"""Settings sweep: find the best knob values for template mode and lesson mode, one knob at a time.

    .venv\\Scripts\\python.exe -m app.sweep --mode template            run the template sweep (Gemini)
    .venv\\Scripts\\python.exe -m app.sweep --mode both --dry-run      show the plan, call nothing
    .venv\\Scripts\\python.exe -m app.sweep --provider mock --model mock-model --name mocktest

Method (coordinate descent). Start from the knob defaults. For each stage, change one knob through its
values with everything else held at the best values found so far, run each value with N repeats, and
keep the winner for the next stage. A new value only wins if it beats the current one by more than
the spread between its repeats, and only if it does not show more of the instructor's three failures.
At the end the defaults and the best values are run on the full deck to confirm.

Every test is a normal lab run (start_run), so it appears in the runs list and in /api/runs.csv with
a label starting "sweep". The sweep state is saved after every run in data/sweeps/<name>/state.json,
so a stopped sweep picks up where it left off. Knobs that change how the checks measure (color
tolerance, text match, minimum font) are never swept, because loosening them would only game the score.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
import uuid
from pathlib import Path
from statistics import mean

from app import config, ingest, pipeline
from app import knobs as knob_defs
from app.schemas import RunRequest, Theme

SWEEPS_DIR = config.DATA_DIR / "sweeps"
DECK_FILE = Path(__file__).resolve().parent.parent / "samples" / "ch01.pdf"
# Chosen to cover the hard cases of ch01.pdf: title and quote, colored terms, a diagram picture,
# dense text, bar and scatter charts, a table, numbers, text running into a chart, flow and box
# diagrams, a long numbered list and an easy summary.
SUBSET = [1, 4, 7, 10, 12, 16, 18, 24, 29, 34, 42, 60, 63, 65, 70]
THEME = Theme(primary="#2876DD", accent="#FEE000", background="#FFFFFF", text="#000000")
# The instructor's three failures: wrong brand color, footer text not on the slide, overlapping diagrams.
INSTRUCTOR_CHECKS = ("colors", "footer_text", "layout")

# One stage per knob, in the order we expect them to matter most. "when" skips a stage whose knob
# does nothing with the best values so far. "full" stages run on the whole deck instead of the subset.
STAGES = {
    "template": [
        {"knob": "input_mode", "values": ["text", "image", "both", "auto"]},
        {"knob": "image_width", "values": [768, 1024, 1536],
         "when": lambda best: best["input_mode"] != "text"},
        {"knob": "figure_mode", "values": ["keep", "rebuild"]},
        {"knob": "slides_per_call", "values": [1, 3, 5]},
        {"knob": "json_mode", "values": [False, True], "when": lambda best: best["slides_per_call"] == 1},
        {"knob": "use_tools", "values": [False, True]},
        {"knob": "max_tool_calls", "values": [3, 6, 10], "when": lambda best: best["use_tools"]},
        {"knob": "repair_loops", "values": [0, 1, 2, 3]},
        {"knob": "enhancement", "values": ["faithful", "light", "rich"]},
        {"knob": "instruction_style", "values": ["negative", "positive"]},
        {"knob": "deck_context", "values": ["none", "outline", "neighbours"]},
        {"knob": "temperature", "values": [0.0, 0.2, 0.5, 0.8, 1.2]},
        {"knob": "auto_fit", "values": [True, False]},
        {"knob": "auto_nest", "values": [True, False]},
    ],
    "lesson": [
        {"knob": "input_mode", "values": ["text", "image", "both", "auto"]},
        {"knob": "figure_mode", "values": ["keep", "rebuild"]},
        {"knob": "lesson_structure", "values": ["free", "keep"]},
        {"knob": "lesson_layout", "values": ["scroll", "slides"]},
        {"knob": "enhancement", "values": ["faithful", "light", "rich"]},
        {"knob": "ai_explanations", "values": [False, True]},
        {"knob": "use_tools", "values": [False, True]},
        {"knob": "repair_loops", "values": [0, 1, 2, 3]},
        {"knob": "lesson_repair_input", "values": ["full", "focused"],
         "when": lambda best: best["repair_loops"] > 0},
        {"knob": "instruction_style", "values": ["negative", "positive"]},
        {"knob": "temperature", "values": [0.0, 0.2, 0.5, 0.8, 1.2]},
        # Long lesson knobs only matter on a long deck.
        {"knob": "max_tokens", "values": [4096, 8192, 16384], "full": True},
        {"knob": "lesson_part_size", "values": [0, 10, 20], "full": True},
        {"knob": "lesson_part_split", "values": ["count", "topic"], "full": True,
         "when": lambda best: best["lesson_part_size"] > 0},
    ],
}


# ------------------------------------------------------------------ scoring
def entry_score(entry: dict) -> float:
    """Share of the automatic checks this result passed. Warnings and skipped checks do not count,
    a call that failed scores 0."""
    if entry.get("status") == "error":
        return 0.0
    passed = sum(1 for check in entry["checks"] if check["status"] == "pass")
    failed = sum(1 for check in entry["checks"] if check["status"] == "fail")
    return passed / (passed + failed) if passed + failed else 0.0


def score_run(run: dict) -> dict:
    """The numbers the sweep compares runs on."""
    results = run.get("results") or []
    by_repeat: dict[int, list[float]] = {}
    for entry in results:
        by_repeat.setdefault(entry["repeat"], []).append(entry_score(entry))
    per_repeat = [mean(scores) for _, scores in sorted(by_repeat.items())]
    summary = run.get("summary") or {}
    checks = summary.get("checks") or {}
    return {
        "score": round(mean(per_repeat), 4) if per_repeat else 0.0,
        # Half the range between the best and the worst repeat: how much the score moves by chance.
        "spread": round((max(per_repeat) - min(per_repeat)) / 2, 4) if len(per_repeat) > 1 else 0.0,
        "per_repeat": [round(value, 4) for value in per_repeat],
        "instructor_fails": sum((checks.get(name) or {}).get("fail", 0) for name in INSTRUCTOR_CHECKS),
        "pass_rate": round(summary.get("passed", 0) / summary["slides"], 4) if summary.get("slides") else 0.0,
        "errors": summary.get("errors", 0),
        "closeness": summary.get("closeness_mean"),
        "cost": summary.get("cost"),
        "seconds": summary.get("wall_seconds"),
        "status": run.get("status"),
    }


def pick_winner(current: str, scored: dict[str, dict]) -> str:
    """Keep the current value unless another beats it by more than the noise of both, without more
    of the instructor's failures. Among those that do, the highest score wins."""
    base = scored[current]
    winners = [value for value, result in scored.items()
               if value != current
               and result["score"] - base["score"] > max(result["spread"], base["spread"])
               and result["instructor_fails"] <= base["instructor_fails"]]
    if not winners:
        return current
    return max(winners, key=lambda value: scored[value]["score"])


def changed_knobs(knobs: dict) -> dict:
    """The knobs that differ from the lab defaults (an optional knob that is off counts as its default)."""
    defaults = knob_defs.defaults()
    return {key: value for key, value in knobs.items() if defaults.get(key) != value}


# ---------------------------------------------------------------- the sweep
class Sweep:
    def __init__(self, name: str, provider: str, model: str, repeats: int, budget: float | None,
                 dry_run: bool = False) -> None:
        self.folder = SWEEPS_DIR / name
        self.name = name
        self.provider = provider
        self.model = model
        self.repeats = repeats
        self.budget = budget
        self.dry_run = dry_run
        self.planned = 0
        self.seen: set[str] = set()       # settings a dry run has already counted
        self.state = {"provider": provider, "model": model, "repeats": repeats, "deck_id": None,
                      "runs": {}, "stages": {}, "best": {}}
        path = self.folder / "state.json"
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            if (saved["provider"], saved["model"], saved["repeats"]) != (provider, model, repeats):
                raise SystemExit(f"Sweep '{name}' was started with {saved['provider']} {saved['model']} "
                                 f"and {saved['repeats']} repeats. Use another --name for a new setup.")
            self.state = saved

    def save(self) -> None:
        if self.dry_run:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "state.json").write_text(json.dumps(self.state, indent=1), encoding="utf-8")

    def deck_id(self) -> str:
        """The sweep reads samples/ch01.pdf once, with the current ingest code, and keeps that deck."""
        if self.state["deck_id"]:
            return self.state["deck_id"]
        if self.dry_run:
            return "dry-run"
        deck_id = uuid.uuid4().hex[:12]
        folder = config.DECKS_DIR / deck_id
        folder.mkdir(parents=True)
        source = folder / "source.pdf"
        source.write_bytes(DECK_FILE.read_bytes())
        # Saved as the upload endpoint saves it, so the lab can open the deck too.
        deck = ingest.ingest(source, deck_id, DECK_FILE.name)
        (folder / "deck.json").write_text(deck.model_dump_json(indent=1), encoding="utf-8")
        self.state["deck_id"] = deck_id
        self.save()
        return deck_id

    def spent(self) -> float:
        return sum((record["result"].get("cost") or 0) for record in self.state["runs"].values())

    def run(self, mode: str, knobs: dict, full: bool, label: str) -> dict | None:
        """Run one setting, or reuse the result of the same setting from earlier in the sweep."""
        changed = changed_knobs(knobs)
        key =json.dumps({"mode": mode, "full": full, "knobs": changed}, sort_keys=True)
        if key in self.state["runs"]:
            return self.state["runs"][key]["result"]
        if self.dry_run:
            if key not in self.seen:
                self.seen.add(key)
                self.planned += 1
                print(f"  would run: {label}")
            return None
        if self.budget is not None and self.spent() >= self.budget:
            raise SystemExit(f"Budget of ${self.budget} reached (spent ${self.spent():.4f}). "
                             "Run again with a larger --budget to continue.")
        request = RunRequest(deck_id=self.deck_id(), slides=[] if full else SUBSET, provider=self.provider,
                             model=self.model, theme=THEME,
                             knobs={**knobs, "output_mode": mode, "repeats": self.repeats},
                             label=f"sweep {self.name} {label}")
        print(f"  running: {label}", flush=True)
        run_id = pipeline.start_run(request)["id"]
        try:
            while (run := pipeline.get_run(run_id))["status"] == "running":
                time.sleep(2)
        except KeyboardInterrupt:
            pipeline.cancel_run(run_id)
            raise
        result = score_run(run)
        print(f"    score {result['score']:.3f} (spread {result['spread']:.3f}), "
              f"instructor failures {result['instructor_fails']}, cost ${result['cost'] or 0:.4f}", flush=True)
        # A run that stopped part way (three failed calls in a row, usually the key, quota or rate
        # limit) is not scored, so a bad minute at the provider does not count against a setting.
        if run["status"] != "done":
            raise SystemExit(f"Run {run_id} stopped: {run['error']}\n"
                             "Check the key, the quota or the rate limit, then run the same command again. "
                             "The sweep picks up at this run.")
        self.state["runs"][key] = {"run_id": run_id, "label": label, "mode": mode, "full": full,
                                   "knobs": changed, "result": result}
        self.save()
        return result

    def sweep_mode(self, mode: str) -> None:
        print(f"\n=== {mode} mode ===")
        defaults = knob_defs.defaults()
        best = dict(self.state["best"].get(mode) or defaults)
        for stage in STAGES[mode]:
            knob, full = stage["knob"], stage.get("full", False)
            if "when" in stage and not stage["when"](best):
                continue
            print(f"[{knob}]{' (full deck)' if full else ''}")
            scored: dict[str, dict] = {}
            for value in stage["values"]:
                result = self.run(mode, {**best, knob: value}, full, f"{mode} {knob}={value}")
                if result is not None:
                    scored[json.dumps(value)] = result
            current = json.dumps(best[knob])
            if self.dry_run or current not in scored:
                continue
            winner = pick_winner(current, scored)
            best[knob] = json.loads(winner)
            self.state["stages"][f"{mode}:{knob}"] = {"mode": mode, "knob": knob, "full": full,
                                                      "kept": current, "winner": winner, "scored": scored}
            self.state["best"][mode] = best
            self.save()
            print(f"  -> {knob} = {winner}")
        # Confirm on the whole deck: the defaults against the best values.
        print("[confirm on the full deck]")
        # The same setting may have run already in a full deck stage, so the results are kept by name here.
        confirm = {"defaults": self.run(mode, defaults, True, f"{mode} confirm defaults"),
                   "best": self.run(mode, best, True, f"{mode} confirm best")}
        if not self.dry_run:
            self.state.setdefault("confirm", {})[mode] = confirm
            self.save()

    def report(self) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        rows = [{"run_id": r["run_id"], "label": r["label"], "mode": r["mode"], "full_deck": r["full"],
                 "changed_knobs": json.dumps(r["knobs"], sort_keys=True),
                 **{k: v for k, v in r["result"].items() if k != "per_repeat"},
                 "per_repeat": " ".join(str(v) for v in r["result"]["per_repeat"])}
                for r in self.state["runs"].values()]
        if rows:
            with open(self.folder / "results.csv", "w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

        lines = [f"# Settings sweep: {self.name}", "",
                 f"Model: {self.provider} {self.model}. Deck: {DECK_FILE.name}, slides {SUBSET} "
                 f"unless marked full deck. Repeats per setting: {self.repeats}. "
                 f"Total cost: ${self.spent():.4f}.", "",
                 "Score is the share of automatic checks passed (warnings not counted, failed calls score 0). "
                 "Spread is half the range between repeats. A value only replaces the current one when it "
                 "beats it by more than the spread of both and has no more instructor failures "
                 "(colors, footer text, layout).", ""]
        for mode in ("template", "lesson"):
            stages = [s for s in self.state["stages"].values() if s["mode"] == mode]
            if not stages:
                continue
            lines += [f"## {mode.capitalize()} mode", ""]
            for stage in stages:
                lines += [f"### {stage['knob']}{' (full deck)' if stage['full'] else ''}", "",
                          "| Value | Score | Spread | Instructor failures | Pass rate | Closeness | Cost | |",
                          "|---|---|---|---|---|---|---|---|"]
                for value, r in stage["scored"].items():
                    mark = "winner" if value == stage["winner"] else ("start" if value == stage["kept"] else "")
                    lines.append(f"| {value} | {r['score']:.3f} | {r['spread']:.3f} | {r['instructor_fails']} | "
                                 f"{r['pass_rate']:.2f} | {r['closeness'] if r['closeness'] is not None else ''} | "
                                 f"${r['cost'] or 0:.4f} | {mark} |")
                lines.append("")
            best = self.state["best"].get(mode) or {}
            changed = changed_knobs(best)
            lines += [f"Best values (changed from the defaults): `{json.dumps(changed, sort_keys=True)}`"
                      if changed else "Best values: the defaults. No knob beat its default by more than the noise.", ""]
            confirm = self.state.get("confirm", {}).get(mode) or {}
            if confirm:
                lines += ["Full deck check:", "", "| Setting | Score | Spread | Instructor failures | Pass rate | Cost |",
                          "|---|---|---|---|---|---|"]
                for setting, res in confirm.items():
                    lines.append(f"| {setting} | {res['score']:.3f} | {res['spread']:.3f} | "
                                 f"{res['instructor_fails']} | {res['pass_rate']:.2f} | ${res['cost'] or 0:.4f} |")
                lines.append("")
        path = self.folder / "report.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        return path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Find the best settings, one knob at a time.")
    parser.add_argument("--mode", choices=["template", "lesson", "both"], default="both")
    parser.add_argument("--provider", default="gemini")
    parser.add_argument("--model", default="models/gemini-3.5-flash-lite")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--name", default="ch01", help="sweep name, the folder under data/sweeps")
    parser.add_argument("--budget", type=float, default=10.0, help="stop when this many USD are spent")
    parser.add_argument("--dry-run", action="store_true", help="print the runs it would start, call nothing")
    args = parser.parse_args(argv)
    config.ensure_dirs()

    sweep = Sweep(args.name, args.provider, args.model, args.repeats, args.budget, args.dry_run)
    modes = ["template", "lesson"] if args.mode == "both" else [args.mode]
    try:
        for mode in modes:
            sweep.sweep_mode(mode)
    finally:
        if args.dry_run:
            print(f"\n{sweep.planned} new runs at most (stages that depend on earlier winners "
                  "may be skipped or added).")
        else:
            print(f"\nReport: {sweep.report()}")


if __name__ == "__main__":
    main()
