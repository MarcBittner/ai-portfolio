from vsearch_agent import diagnose as D
from vsearch_agent import evaluate


def test_eval_passes_its_gate_and_is_reproducible():
    a, b = evaluate.run(), evaluate.run()
    assert a == b and a["passed"]
    assert a["total"]["ready_only_if_valid"] == 1.0 and a["total"]["naive_rejected"] == 1.0


def test_eval_fails_when_the_diagnoser_is_broken():
    def broken(cust):
        out = D.analyze(cust)
        out["diagnosis"] = {**out["diagnosis"], "cause": "healthy"}
        return out

    rep = evaluate.run(broken)
    assert not rep["passed"] and rep["total"]["diagnosis"] < 0.5


def test_eval_catches_a_fix_marked_ready_without_a_pass():
    def liar(cust):
        out = D.analyze(cust)
        out["fix"] = {**out["fix"], "ready": True,
                      "validator": {**out["fix"]["validator"], "passed": False}}
        return out

    assert evaluate.run(liar)["total"]["ready_only_if_valid"] < 1.0
