"""Runs the checker over cases whose right answers were written before, and counts."""

import functools
import json
import pathlib

from .check import check
from .vary import variant

CASES = pathlib.Path(__file__).resolve().parents[2] / "cases"
LETTER = {"fine": "F", "cut": "C", "unknown": "U"}


def answer(result):
    strangers = f"{len(result['strangers'])}{'?' if result['strangers_unknown'] else ''}"
    return strangers, "".join(LETTER[s["state"]] for s in result["services"])


@functools.cache
def _cases(name):
    path = CASES / name
    return json.loads(path.read_text(encoding="utf-8"))["cases"] if path.exists() else []


def score(name):
    right, let_through, stopped, misses = 0, 0, 0, []
    cases = _cases(name)
    for case in cases:
        try:
            got = answer(check(variant(case)))
        except (AttributeError, IndexError, KeyError, StopIteration, TypeError, ValueError):  # a case the checker cannot even read is a miss, and it is not let through
            got = ("error", "error")
        truth = (case["strangers"], case["services"])
        all_clear, should_be = got == ("0", "FFFFF"), truth == ("0", "FFFFF")
        right += got == truth
        let_through += all_clear and not should_be
        stopped += should_be and not all_clear
        if got != truth:
            misses.append({"id": case["id"], "why": case["why"], "right": truth, "got": got})
    return {"total": len(cases), "right": right, "let_through": let_through, "stopped": stopped, "misses": misses}


def first_run(name):
    """The figure recorded the first time the checker met the helper's cases, before any repair."""
    return json.loads((CASES / name).read_text(encoding="utf-8"))
