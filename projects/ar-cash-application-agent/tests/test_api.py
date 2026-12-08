import pytest
from fastapi.testclient import TestClient

from cashapp import model
from cashapp.api import app
from cashapp.data import SCENARIOS

c = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    c.post("/api/reset")


def pay(sid, **kw):
    s = SCENARIOS[sid]
    return {"payer": s["payer"], "amount": s["amount"], "date": s["date"], "method": s["method"], "text": s["text"], "use_model": False, **kw}


def balance(inv):
    return next(i["balance"] for i in c.get("/api/state").json()["invoices"] if i["id"] == inv)


def test_health_and_state():
    assert c.get("/health").status_code == 200
    d = c.get("/api/state").json()
    assert len(d["scenarios"]) == 7 and d["threshold"] == 0.95


def test_auto_post_changes_ledger_and_audit():
    r = c.post("/api/match", json=pay("clean")).json()
    assert r["decision"] == "AUTO" and r["posted"]
    assert balance("INV-10482") == 0 and balance("INV-10517") == 0
    assert c.get("/api/state").json()["audit"][0]["actor"] == "agent"


def test_duplicate_second_time_is_queued_not_posted():
    c.post("/api/match", json=pay("clean"))
    r = c.post("/api/match", json=pay("clean")).json()
    assert r["decision"] == "QUEUE" and not r["posted"] and r["flags"][0]["code"] == "ALREADY_PAID"


def test_queue_needs_reason_then_posts_once():
    r = c.post("/api/match", json=pay("discount_late")).json()
    assert r["decision"] == "QUEUE" and balance("INV-10533") == 800_000
    assert c.post("/api/approve", json={"id": r["id"], "reason": "short"}).status_code == 409
    ok = c.post("/api/approve", json={"id": r["id"], "reason": "discount not earned, chase 160.00"})
    assert ok.status_code == 200 and balance("INV-10533") == 16_000
    assert c.post("/api/approve", json={"id": r["id"], "reason": "second attempt here"}).status_code == 409


def test_ambiguous_needs_a_chosen_option():
    r = c.post("/api/match", json=pay("describe")).json()
    assert c.post("/api/approve", json={"id": r["id"], "reason": "no option chosen yet"}).status_code == 409
    ok = c.post("/api/approve", json={"id": r["id"], "option": 1, "reason": "townhomes job confirmed by phone"})
    assert ok.status_code == 200 and balance("INV-10602") == 0 and balance("INV-10611") == 431_000


def test_reject_leaves_ledger_alone():
    r = c.post("/api/match", json=pay("overpay")).json()
    assert c.post("/api/reject", json={"id": r["id"], "reason": "bounced"}).status_code == 200
    assert balance("INV-10533") == 800_000
    assert c.post("/api/reject", json={"id": r["id"]}).status_code == 409


def test_bad_input_rejected():
    assert c.post("/api/match", json={**pay("clean"), "date": "11/02"}).status_code == 422
    assert c.post("/api/match", json={**pay("clean"), "amount": 0}).status_code == 422
    assert c.post("/api/eval", json={"disable": ["NOPE"]}).status_code == 422


def test_eval_endpoint_and_disable():
    assert c.post("/api/eval", json={"disable": []}).json()["passed"]
    assert not c.post("/api/eval", json={"disable": ["INJECTION_TEXT"]}).json()["passed"]


def test_note_template_without_gateway():
    r = c.post("/api/match", json=pay("overpay")).json()
    n = c.post("/api/note", json={"id": r["id"]}).json()
    assert n["by"].startswith("template") and "$850.00" in n["text"]


def test_note_rejects_invented_figures(monkeypatch):
    r = c.post("/api/match", json=pay("overpay")).json()

    class Reply:
        text, source = "We received $9,999.00 from you.", "fallback: test"

    monkeypatch.setattr(model.llm, "chat", lambda *a, **k: Reply())
    n = c.post("/api/note", json={"id": r["id"]}).json()
    assert n["by"].startswith("template") and "9,999" not in n["text"]


def test_note_keeps_model_text_when_figures_are_ours(monkeypatch):
    r = c.post("/api/match", json=pay("overpay")).json()

    class Reply:
        text, source = "You paid $850.00 over the listed invoices; tell us to credit or refund it.", "fallback: test"

    monkeypatch.setattr(model.llm, "chat", lambda *a, **k: Reply())
    assert c.post("/api/note", json={"id": r["id"]}).json()["by"] == "fallback: test"
