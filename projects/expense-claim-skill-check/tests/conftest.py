import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text())


@pytest.fixture
def right():
    return {case["id"]: case["lines"] for case in load("evals/evals.json")["evals"]}


def lines_from(right_claim):
    """The right answer of one claim in the form submit_decision takes."""
    rule = {"pay": "TR-1", "part": "LO-3", "stop": "GEN-1", "ask": "GEN-3"}
    return [{"line": i, "action": a, "amount_usd": v, "rule": rule[a], "reason": why}
            for i, (v, a, why) in enumerate(right_claim, 1)]
