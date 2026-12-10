import pytest
from fastapi.testclient import TestClient

from orderstatus import agent, evals, llm
from orderstatus.api import app
from orderstatus.tools import Refused, Session, shipping_track


def test_eval_gate_passes():
    r = evals.run_eval()
    assert r["gate"] == "pass", [c for c in r["cases"] if not c["ok"]]


@pytest.mark.parametrize("guard", list(agent.GUARDS))
def test_every_guard_is_load_bearing(guard):
    assert evals.run_eval(frozenset({guard}))["gate"] == "fail"


def test_parcel_needs_its_order_first():
    with pytest.raises(Refused):
        shipping_track(Session("c-maya"), "TRK-7001", frozenset())


def test_model_cannot_change_the_plan_or_the_facts(monkeypatch):
    def fake(system, prompt, **kw):
        text = "orders.delete" if "plan tool calls" in system else "A1002 arrives March 13."
        return llm.Reply(text, "free", "fake", "")

    monkeypatch.setattr(llm, "chat", fake)
    r = agent.handle("Why is A1002 late?", Session("c-maya"), use_model=True)
    assert r["tool_calls"] == ["orders.lookup", "shipping.track", "shipping.track"]
    assert "March 16" in r["reply"] and r["reply_source"] == "template"
    assert any("overruled" in t["text"] for t in r["trace"])


def test_model_down_still_answers(monkeypatch):
    def down(*a, **kw):
        raise llm.Unavailable("offline")

    monkeypatch.setattr(llm, "chat", down)
    r = agent.handle("Why is A1002 late?", Session("c-maya"), use_model=True)
    assert r["outcome"] == "answered" and "March 16" in r["reply"]


def test_api_keeps_memory_but_not_across_customers():
    c = TestClient(app)
    first = c.post("/api/ask", json={"message": "Where is A1002?", "use_model": False}).json()
    body = {"message": "and the rest?", "session": first["session"], "use_model": False}
    assert "A1002" in c.post("/api/ask", json=body).json()["reply"]
    other = c.post("/api/ask", json={**body, "customer": "c-dev"}).json()
    assert other["session"] != first["session"] and "A1002" not in other["reply"]
    assert c.get("/health").json() == {"status": "ok"}
    assert c.get("/").status_code == 200
    assert c.get("/api/stats").json()["runs"] >= 3
