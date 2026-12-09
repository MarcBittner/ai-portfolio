import pytest

from preflight import engine
from preflight.model import PreflightError
from preflight.scenarios import SCENARIOS

BANK = SCENARIOS["regulated-bank"].text


def h(text=BANK):
    return engine.review(text)["proposed"]["hash"]


def test_requests_need_a_named_approver():
    with pytest.raises(PreflightError):
        engine.request_changes(BANK, "  ", h())


def test_stale_hash_is_refused():
    with pytest.raises(engine.Stale):
        engine.request_changes(BANK, "Dana", "0" * 16)


def test_no_customer_action_means_nothing_to_request():
    ok = SCENARIOS["prepared-account"].text
    with pytest.raises(engine.Blocked):
        engine.request_changes(ok, "Dana", h(ok))


def test_approved_requests_are_drafted_not_sent_and_chained():
    out = engine.request_changes(BANK, "Dana", h())
    assert out["sent"] is False and len(out["requests"]) == 5
    assert out["audit"][0]["action"] == "approve" and out["audit"][0]["actor"] == "Dana"
    assert all(e["prev"] == p["hash"] for p, e in zip(out["audit"], out["audit"][1:], strict=False))
