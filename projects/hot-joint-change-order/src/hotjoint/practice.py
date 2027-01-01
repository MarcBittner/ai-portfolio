"""Sixty made-up cases with a hidden cause, put to the same deciding code."""

import json
from functools import lru_cache
from pathlib import Path

from . import analysis, generate, records

ANSWERS = Path(__file__).with_name("answers.json")


@lru_cache(maxsize=1)
def score():
    out = dict.fromkeys(("cases", "right", "wrong", "cannot", "unanswerable_named", "unanswerable",
                         "lists", "complete"), 0)
    for number, kind in enumerate(json.loads(ANSWERS.read_text())):
        files, truth = generate.make_case(1000 + number, kind)
        result = analysis.run(records.load(files))
        verdict = result["verdict"]
        out["cases"] += 1
        out["unanswerable"] += kind == "untold"
        if verdict == "untold":
            out["cannot"] += 1
            out["unanswerable_named"] += kind == "untold"
        else:
            out["right" if verdict == kind else "wrong"] += 1
            out["lists"] += 1
            out["complete"] += truth["affected"] <= set(result["hits"])
    return out
