import pytest
from fastapi.testclient import TestClient

from pmsdesk import reader
from pmsdesk.agent import handle
from pmsdesk.app import app
from pmsdesk.evals import evaluate

LATE = "Can we check out at 1pm tomorrow?"


@pytest.mark.parametrize("vendor,fee", [("harborstay", 35.0), ("innledger", 30.0)])
@pytest.mark.parametrize("fault", ["none", "flaky", "lost_reply"])
def test_late_checkout_writes_once(vendor, fee, fault):
    r = handle(LATE, vendor, fault)
    assert r["status"] == "done"
    assert r["after"]["checkout_hour"] == 13
    assert r["after"]["charges"] == [fee]


def test_naive_retry_double_charges_the_legacy_pms():
    r = handle(LATE, "innledger", "lost_reply", safe=False)
    assert r["after"]["charges"] == [30.0, 30.0]


def test_idempotency_key_saves_the_modern_pms_even_when_naive_has_none():
    r = handle("The AC is broken", "harborstay", "lost_reply")
    assert len(r["after"]["tickets"]) == 1


def test_outage_escalates_and_changes_nothing():
    r = handle(LATE, fault="down")
    assert r["status"] == "escalated"
    assert r["after"] == r["before"]
    assert "Nothing is final" in r["reply"]


def test_limits_set_by_the_support_lead():
    assert handle("Check out at 6pm please, late checkout")["status"] == "escalated"
    assert handle(LATE, controls={"max_auto_fee": 10})["status"] == "escalated"


def test_stale_and_portfolio_notes_are_ignored():
    r = handle(LATE)
    assert r["policy"]["id"] == "KB-3"
    assert {i["id"] for i in r["ignored"]} == {"KB-1", "KB-2"}


def test_invented_quote_is_rejected():
    out = reader.read(LATE, True, ask=lambda _: ('{"intent":"maintenance","evidence":"broken"}', "m"))
    assert out["intent"] == "late_checkout" and "never wrote" in out["note"]


def test_model_cannot_override_the_money_rule():
    out = reader.read("I want a refund", True, ask=lambda _: ('{"intent":"other","evidence":"refund"}', "m"))
    assert out["intent"] == "money"


def test_eval_gate_passes_and_naive_fails():
    report = evaluate()
    assert report["gate"] == "PASS"
    assert sum(r["double_writes"] for r in report["naive"]) > 0


def test_api():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert c.post("/api/handle", json={"message": LATE, "use_model": False}).json()["status"] == "done"
    assert c.post("/api/handle", json={"message": LATE, "vendor": "x"}).status_code == 422
    assert "property management" in c.get("/").text
