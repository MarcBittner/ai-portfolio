import pytest
from fastapi.testclient import TestClient

from proto_kit import llm, store
from proto_kit.api import app

client = TestClient(app)
SID = {"x-session": "t1"}


def h(user="dana", sid="t1"):
    return {"x-session": sid, "x-demo-user": user}


@pytest.fixture(autouse=True)
def fresh():
    store._sessions.clear()


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "rapid-prototype-ai-app-kit" in client.get("/").text


def test_sample_workspace_preloaded_with_audit():
    d = client.get("/api/ws/invoice-finance", headers=h()).json()
    assert len(d["adrs"]) >= 4 and d["audit"][0]["action"] == "preload"


def test_reject_then_undo_restores_state_and_audits_both():
    before = client.get("/api/ws/invoice-finance", headers=h()).json()
    r = client.post("/api/ws/invoice-finance/adr/ADR-1/decide", json={"status": "rejected"}, headers=h()).json()
    assert next(x for x in r["adrs"] if x["id"] == "ADR-1")["status"] == "rejected"
    u = client.post("/api/ws/invoice-finance/undo", headers=h()).json()
    assert u["adrs"] == before["adrs"] and u["risks"] == before["risks"]
    assert [x["action"] for x in u["audit"]][-2:] == ["adr_rejected", "undo"]


def test_edit_is_marked_human_and_undoable():
    r = client.post("/api/ws/invoice-finance/adr/ADR-2/edit", json={"decision": "Two services."}, headers=h()).json()
    adr = next(x for x in r["adrs"] if x["id"] == "ADR-2")
    assert adr["decision"] == "Two services." and adr["source"] == "human"
    u = client.post("/api/ws/invoice-finance/undo", headers=h()).json()
    assert next(x for x in u["adrs"] if x["id"] == "ADR-2")["source"] == "rules"


def test_edit_validation():
    assert client.post("/api/ws/invoice-finance/adr/ADR-2/edit", json={"decision": " "}, headers=h()).status_code == 422
    assert client.post("/api/ws/invoice-finance/adr/ADR-2/edit", json={"decision": "x" * 800}, headers=h()).status_code == 422


def test_viewer_cannot_write_or_see_other_client():
    assert client.get("/api/ws/invoice-finance", headers=h("viewer-a")).status_code == 200
    w = client.post("/api/ws/invoice-finance/adr/ADR-1/decide", json={"status": "accepted"}, headers=h("viewer-a"))
    assert w.status_code == 403
    assert client.get("/api/ws/clinic-messaging", headers=h("viewer-a")).status_code == 404
    assert client.get("/api/ws/invoice-finance", headers=h("viewer-b")).status_code == 404
    assert [w["id"] for w in client.get("/api/workspaces", headers=h("viewer-b")).json()] == ["clinic-messaging"]


def test_sessions_are_isolated():
    client.post("/api/ws/invoice-finance/adr/ADR-1/decide", json={"status": "accepted"}, headers=h(sid="a"))
    other = client.get("/api/ws/invoice-finance", headers=h(sid="b")).json()
    assert next(x for x in other["adrs"] if x["id"] == "ADR-1")["status"] == "proposed"


def test_unknown_user_401():
    assert client.get("/api/ws/invoice-finance", headers=h("mallory")).status_code == 401


def test_brief_edit_rebuilds_and_undoes():
    r = client.put("/api/ws/invoice-finance/brief", json={"text": "We build a web portal for schools; FERPA applies. Launch in 20 weeks with 5 engineers."}, headers=h()).json()
    assert r["plan"]["weeks"] == 20 and any(c["category"] == "ferpa" for c in r["checklist"])
    u = client.post("/api/ws/invoice-finance/undo", headers=h()).json()
    assert u["plan"]["weeks"] == 8


def test_checklist_toggle():
    r = client.post("/api/ws/invoice-finance/checklist/C1/toggle", headers=h()).json()
    assert r["checklist"][0]["done"] is True


def test_nothing_to_undo():
    assert client.post("/api/ws/invoice-finance/undo", headers=h()).status_code == 409


def test_offline_suggest_labels_source():
    d = client.post("/api/ws/leak-sensors/suggest", json={"use_llm": True}, headers=h()).json()
    assert "offline" in d["source"] and d["suggestions"] == [] and not d["summary"]["ai"]
    assert "risks" in d["summary"]["text"]


def _reply(text):
    return llm.Reply(text, "fallback", "small fallback model")


def test_model_suggestion_kept_audited_and_undoable(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    n = client.get("/api/ws/leak-sensors", headers=h()).json()
    count = len(n["risks"])
    monkeypatch.setattr(llm, "chat", lambda s, p, v="", m=400: _reply(
        f"{count} risks, 0 high; 14 engineer-weeks fit in 33.6 available." if "Rewrite" in s else
        "RISK: Alert delivery depends on phone push | QUOTE: sends leak alerts to homeowners"))
    d = client.post("/api/ws/leak-sensors/suggest", json={"use_llm": True}, headers=h()).json()
    assert d["summary"]["ai"] and d["suggestions"][0]["valid"]
    sid = d["suggestions"][0]["id"]
    r = client.post("/api/ws/leak-sensors/suggestion/accept", json={"id": sid}, headers=h()).json()
    assert len(r["risks"]) == count + 1 and r["audit"][-1]["ai"] is True
    assert len(client.post("/api/ws/leak-sensors/undo", headers=h()).json()["risks"]) == count


def test_made_up_quote_is_rejected_and_cannot_be_accepted(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply("RISK: FDA clearance | QUOTE: the client needs FDA clearance"))
    d = client.post("/api/ws/leak-sensors/suggest", json={"use_llm": True}, headers=h()).json()
    s = d["suggestions"][0]
    assert not s["valid"] and "not in the brief" in s["reason"]
    assert client.post("/api/ws/leak-sensors/suggestion/accept", json={"id": s["id"]}, headers=h()).status_code == 404


def test_viewer_cannot_ask_model():
    assert client.post("/api/ws/invoice-finance/suggest", json={"use_llm": False}, headers=h("viewer-a")).status_code == 403


def test_limit_reached_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", boom)
    d = client.post("/api/ws/leak-sensors/suggest", json={"use_llm": True}, headers=h()).json()
    assert "limit" in d["source"]


def test_eval_endpoint():
    assert client.get("/api/eval").json()["gate_passed"] is True
