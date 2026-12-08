import pytest

from pod_health import evalgate, memo, review, risk
from pod_health.desk import Desk, DeskError
from pod_health.evaluate import evaluate


def kinds(verifier):
    return {(f["item"], f["kind"]) for f in risk.run(verifier)}


def test_scanner_raises_lookalikes_and_verifier_drops_them():
    raw = {f["item"] for f in risk.scan()}
    assert {"W-106", "W-107", "W-113"} <= raw
    real = {i for i, _ in kinds(True)}
    assert not real & {"W-106", "W-107", "W-113"}
    assert kinds(True) == {("W-102", "stalled"), ("W-103", "blocked"), ("W-104", "poorly_scoped"),
                           ("W-105", "unowned"), ("W-109", "slipping")}


def test_dropped_reasons_are_stated():
    why = {r["item"]: r["why"] for r in risk.verify(risk.scan()) if r["verdict"] == "dropped"}
    assert "leave" in why["W-107"] and "2026-11-18" in why["W-106"] and "DEC-12" in why["W-113"]


def test_done_items_are_never_flagged():
    assert all(f["item"] != "W-110" for f in risk.scan())


def test_unowned_goes_to_least_loaded_available_engineer():
    f = next(x for x in memo.facts() if x["kind"] == "unowned")
    assert "Sam" not in f["option_a"] and "Hana" not in f["option_a"] and "Priya" not in f["option_a"]


def test_memo_validator():
    fs = memo.facts()
    assert not memo.validate("W-103 is blocked 7 days; W-105 has no owner.", fs)
    assert memo.validate("W-101 is blocked.", fs)
    assert memo.validate("W-103 is blocked 99 days.", fs)
    assert memo.validate("This will definitely land.", fs)


def test_review_rules():
    assert review.check("tomas", "He raised it once [E5].")["ok"]
    assert not review.check("tomas", "No citation here.")["ok"]
    assert "about someone else" in review.check("tomas", "Shipped it [E1].")["sentences"][0]["flags"][0]
    assert "does not exist" in review.check("tomas", "Shipped it [E99].")["sentences"][0]["flags"][0]
    assert not review.check("tomas", "He is lazy [E5].")["ok"]
    assert not review.check("tomas", "")["ok"]


def test_review_templates_pass_their_own_check_for_everyone():
    for who in ("elena", "tomas", "marcus", "hana", "dev"):
        assert review.check(who, review.template(who))["ok"]


def test_wilson_and_gate():
    lo, hi = evalgate.wilson(197, 200)
    assert 0.95 < lo < 0.96 and hi < 1.0
    t = {r["name"]: r["decision"] for r in evalgate.table()["candidates"]}
    assert t == {"prompt v4": "hold", "prompt v5": "ship", "prompt v6": "keep_current"}


def test_send_needs_manager_and_a_draft():
    d = Desk()
    with pytest.raises(DeskError) as e:
        d.send("manager", "")
    assert e.value.status == 409
    d.set_memo(memo.draft())
    with pytest.raises(DeskError) as e:
        d.send("elena", "")
    assert e.value.status == 403
    assert d.send("manager", "ok")["to"] == "Head of Engineering"
    assert d.verify_chain()
    d.audit[0]["detail"] = "tampered"
    assert not d.verify_chain()


def test_eval_gate_passes_offline():
    r = evaluate()
    assert r["pass"] and r["scanner_only"]["precision"] < 0.6


def test_eval_never_calls_the_model(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("eval must be offline")

    monkeypatch.setattr("pod_health.llm.chat", boom)
    assert evaluate()["pass"]


def test_spelled_out_numbers_are_checked():
    fs = memo.facts()
    assert not memo.validate("W-103 is blocked seven days; Kafka is at twenty-one days.", fs)
    assert memo.validate("W-103 is blocked twelve days.", fs)


def test_gate_explanation_may_state_the_computed_gap(monkeypatch):
    monkeypatch.setattr("pod_health.llm.chat", lambda *a, **k: {"text": "It is 1.0 points above today.", "tier": "fallback", "label": ""})
    assert evalgate.explain("prompt v4")["text"].startswith("It is 1.0")
    monkeypatch.setattr("pod_health.llm.chat", lambda *a, **k: {"text": "It is 7.0 points above.", "tier": "fallback", "label": ""})
    assert "7.0" not in evalgate.explain("prompt v4")["text"]
