import pytest

from pageline import ai, engine, gateway, guard
from pageline.evaluate import PER_CLASS, evaluate
from pageline.scenarios import BY_ID, SCENARIOS


@pytest.mark.parametrize("sid,declared,cause", [
    ("bad-deploy", True, "bad_deploy"), ("provider", True, "dependency"), ("cert", True, "certificate"),
    ("blip", False, None), ("unclear", True, "unknown"),
])
def test_guided_scenarios(sid, declared, cause):
    sc = BY_ID[sid]
    assert engine.confirm(sc.failures)["declared"] is declared
    if cause:
        assert engine.root_cause(sc)["cause"] == cause


def test_scattered_single_failures_never_page():
    assert not engine.confirm({"us-east": (1, 5, 9), "us-west": (2, 8), "eu-central": (4,)})["declared"]


def test_declared_when_second_region_confirms():
    assert engine.confirm({"us-east": (3, 4), "us-west": (8, 9)})["declared_at"] == 9 * 30


@pytest.mark.parametrize("sc", SCENARIOS, ids=lambda s: s.id)
def test_template_update_passes_its_own_guard(sc):
    inc = engine.confirm(sc.failures)
    assert guard.check_update(sc, engine.template_update(sc, inc), True) == []


@pytest.mark.parametrize("text,why", [
    ("Checkout is fixed.", "still failing"),
    ("Checkout is failing because of release 4f9c2ab.", "internal"),
    ("Checkout is down and will be fixed within 10 minutes.", "promise"),
    ("Checkout is down because our payment provider is broken.", "someone else"),
    ("We are looking into an issue.", "which feature"),
])
def test_guard_blocks(text, why):
    assert any(why in p for p in guard.check_update(BY_ID["bad-deploy"], text, True))


def test_bad_model_draft_is_rejected_and_replaced(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("SUMMARY: It was the database [E9].\nPUBLIC: Checkout is fixed.", "free", ""))
    sc = BY_ID["bad-deploy"]
    d = ai.draft(sc, engine.confirm(sc.failures), engine.root_cause(sc), "t", True)
    assert d["summary"]["by"] == d["update"]["by"] == "code"
    assert d["summary"]["rejected"] and d["update"]["rejected"]


def test_good_model_draft_is_kept(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("SUMMARY: The release [E1] introduced the error [E2].\nPUBLIC: Checkout is failing for customers. We are working on it.", "free", ""))
    sc = BY_ID["bad-deploy"]
    d = ai.draft(sc, engine.confirm(sc.failures), engine.root_cause(sc), "t", True)
    assert d["summary"]["by"] == d["update"]["by"] == "model"


def test_eval_gate():
    for row in evaluate()["rows"]:
        assert row["page_decision_right"] >= PER_CLASS * 0.95, row
        assert row["wrong_cause_named"] == 0, row
        if row["cause_runs"]:
            assert row["cause_right"] >= row["cause_runs"] * 0.95, row


@pytest.mark.parametrize("raw", [
    "SUMMARY: a [E1]\nPUBLIC: b",
    "a [E1]\nPUBLIC: b",
    "SUMMARY: a [E1]\n\nSUMMARY: b",
    "**SUMMARY:** a [E1]\n**PUBLIC:** b",
])
def test_split_reply(raw):
    assert ai.split_reply(raw) == ("a [E1]", "b")
