from opsbench import engine
from opsbench.evaluate import ab, score


def test_workflows_valid():
    assert engine.validate(engine.WORKFLOWS) == []


def test_validate_catches_bad_edge_and_tool():
    bad = {"w": {"start": "a", "states": {"a": {"tool": "nope", "ok": "zzz", "fail": "escalated"}}}}
    errs = engine.validate(bad)
    assert any("unknown tool" in e for e in errs) and any("unknown state" in e for e in errs)


def test_discharge_books_ride_when_missing():
    r = engine.run("P-101 is medically cleared", "v2")
    assert r.outcome == "resolved" and "book wheelchair van" in r.actions


def test_unauthorized_referral_escalates():
    assert engine.run("P-105 needs an orthopedics referral", "v2").outcome == "escalated"


def test_unknown_patient_escalates():
    assert engine.run("P-999 is ready to leave", "v2").outcome == "escalated"


def test_out_of_scope_falls_back():
    assert engine.run("cafeteria menu", "v2").outcome == "fallback"


def test_v2_beats_v1_without_regression():
    r = ab()
    assert r["v2"]["intent_acc"] > r["v1"]["intent_acc"]
    assert r["regressions"] == [] and r["fixed"]


def test_v2_fully_correct():
    assert score("v2")["misses"] == []
