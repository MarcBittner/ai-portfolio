"""Runs the page's rules over the 60 made-up mornings and compares them with the second program's answers."""

import json
from pathlib import Path

from . import rules

DATA = Path(__file__).parent / "data"


def score():
    cases = json.loads((DATA / "mornings.json").read_text())
    answers = json.loads((DATA / "answers.json").read_text())
    wrong, trap = [], 0
    for case, answer in zip(cases, answers, strict=True):
        got = rules.evaluate(case)
        figures = {k: {f: o[f] for f in ("usable", "ready", "extra")} for k, o in got["offers"].items()}
        same = figures == answer["offers"] and all(got[f] == answer[f] for f in ("right", "keeps", "ready"))
        if not same:
            wrong.append(case["id"])
        naive = got["naive"]
        if got["keeps"] and naive and got["offers"][naive]["ready"] > case["promised_day"]:
            trap += 1
    return {"total": len(cases), "right": len(cases) - len(wrong), "wrong": wrong, "trap": trap}
