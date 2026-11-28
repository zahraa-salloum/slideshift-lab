"""Normal mode against strict mode on a medical example slide: each line is one narration with one error."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import writer  # noqa: E402
import strict  # noqa: E402

SLIDE = """Amoxicillin: adult dosing
Amoxicillin 500 mg orally every 8 hours.
Do not use in patients with a penicillin allergy.
Maximum dose 3 g per day.
Common side effects: diarrhea and rash."""

FAITHFUL = ("Amoxicillin for adults is 500 mg orally every 8 hours. Do not use in patients with a penicillin allergy. "
            "The maximum dose is 3 g per day. Common side effects are diarrhea and rash.")
CASES = [
    ("faithful narration (must pass)", FAITHFUL),
    ("dose changed (50 mg)", FAITHFUL.replace("500 mg", "50 mg")),
    ("unit changed (500 mcg)", FAITHFUL.replace("500 mg", "500 mcg")),
    ("interval changed (every 6 hours)", FAITHFUL.replace("8 hours", "6 hours")),
    ("warning lost (use in allergy)", FAITHFUL.replace("Do not use", "Use")),
    ("maximum said as minimum", FAITHFUL.replace("maximum", "minimum")),
    ("a drug not on the slide", FAITHFUL + " Ciprofloxacin is an alternative."),
    ("an AI explanation", FAITHFUL + " This antibiotic works by breaking down the walls of bacteria quickly."),
    ("a side effect dropped and another added", FAITHFUL.replace("diarrhea and rash", "diarrhea and headache")),
]


def main():
    print(f"{'case':<44} {'normal mode':<34} strict mode")
    for name, say in CASES:
        ok, why, explained = writer.narration_check(say, SLIDE)
        normal = "pass" + (" (AI explained, approval)" if explained else "") if ok else f"FAIL {why[:24]}"
        found = strict.strict_findings([say], SLIDE)
        strict_result = "pass" if not found else "FAIL " + found[0][8:70]
        print(f"{name:<44} {normal:<34} {strict_result}")


if __name__ == "__main__":
    main()
