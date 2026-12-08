import pytest

from ciengage import evaluate
from ciengage.engine import FINDING_CAUSES


@pytest.fixture(scope="module")
def result():
    return evaluate.run()


def test_eval_passes_gate(result):
    assert result["gate_pass"] and result["summary"]["scenarios"] == len(evaluate.SCENARIOS) >= 12


def test_eval_reproduces(result):
    assert evaluate.run() == result


def test_eval_covers_every_cause(result):
    assert {c["cause"] for c in result["classes"]} == FINDING_CAUSES


def test_gate_fails_on_a_wrong_label(monkeypatch):
    bad = list(evaluate.SCENARIOS)
    n, b, f, m, c, v, r = bad[0]
    bad[0] = (n, b, f, m, c, "decline", r)
    monkeypatch.setattr(evaluate, "SCENARIOS", bad)
    assert not evaluate.run()["gate_pass"]
