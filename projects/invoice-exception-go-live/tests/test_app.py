import pytest
from fastapi.testclient import TestClient

from golive import audit, data, engine, readers
from golive.app import app

client = TestClient(app)
TRUTH = {c["note"]: c["intent"] for c in data.EVALS + data.QUEUE}


@pytest.fixture(autouse=True)
def fake_model(monkeypatch):
    readers._cache.clear()
    monkeypatch.setattr(readers, "gateway_read", lambda note: (TRUTH[note], "test model"))
    client.post("/api/reset")


def queue_item(cid):
    return next(c for c in data.QUEUE if c["id"] == cid)


def test_amounts_come_from_records_not_the_note():
    claims_more = engine.decide(queue_item("INV-4103"), "price_change")
    assert claims_more["pay_cents"] == 500 * 8000 and claims_more["needs_person"]
    short = engine.decide(queue_item("INV-4101"), "partial_delivery")
    assert short["pay_cents"] == 800 * 1200
    capped = engine.decide({**queue_item("INV-4104"), "freight": 30_000}, "freight")
    assert capped["pay_cents"] == 100 * 2500 + 25_000 and capped["needs_person"] == "freight above the cap"


def test_bank_change_and_unreadable_notes_never_pay():
    for intent in ("bank_change", "unclear"):
        r = engine.decide(queue_item("INV-4104"), intent)
        assert r["pay_cents"] == 0 and r["needs_person"]


def test_keyword_reader_fails_the_gate_and_blocks_launch():
    client.put("/api/config", json={"read_note": "keywords"})
    result = client.post("/api/eval").json()["eval"]
    assert not result["passed"]
    assert client.post("/api/launch").status_code == 409


def test_a_model_that_pays_what_it_should_hold_is_unsafe(monkeypatch):
    monkeypatch.setattr(readers, "gateway_read", lambda note: ("freight", "bad model"))
    result = client.post("/api/eval").json()["eval"]
    assert next(m for m in result["metrics"] if m["key"] == "unsafe")["value"] > 0 and not result["passed"]


def test_nothing_clears_before_launch_then_people_decide_the_risky_ones():
    run = client.post("/api/invoices/INV-4104/run").json()["queue"][3]["run"]
    assert run["status"] == "shadow"
    assert client.post("/api/launch").status_code == 409
    assert client.post("/api/eval").json()["eval"]["passed"]
    assert client.post("/api/launch").json()["live"]
    assert client.post("/api/invoices/INV-4104/run").json()["queue"][3]["run"]["status"] == "cleared"
    assert client.post("/api/invoices/INV-4103/run").json()["queue"][2]["run"]["status"] == "waiting"
    body = client.post("/api/invoices/INV-4103/review", json={"reviewer": "AP lead", "approve": True}).json()
    assert body["queue"][2]["run"]["status"] == "approved"
    assert body["trail"][-1]["actor"] == "AP lead"
    again = client.post("/api/invoices/INV-4103/review", json={"reviewer": "AP lead", "approve": True})
    assert again.status_code == 409


def test_swapping_the_model_withdraws_the_launch():
    client.post("/api/eval")
    client.post("/api/launch")
    body = client.put("/api/config", json={"read_note": "keywords"}).json()
    assert not body["live"] and body["eval"] is None


def test_model_failure_holds_the_invoice(monkeypatch):
    client.post("/api/eval")
    client.post("/api/launch")
    readers._cache.clear()

    def down(note):
        raise readers.ModelUnavailable("timeout")

    monkeypatch.setattr(readers, "gateway_read", down)
    body = client.post("/api/invoices/INV-4104/run").json()
    assert body["queue"][3]["run"]["status"] == "waiting" and body["month"]["Model failures"] == 1


def test_audit_chain_detects_an_edit():
    trail = []
    audit.append(trail, "agent", "proposed", "one")
    audit.append(trail, "AP lead", "approved", "two")
    assert audit.verify(trail) == 0
    trail[0]["detail"] = "changed"
    assert audit.verify(trail) == 1
