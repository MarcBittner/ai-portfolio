from fastapi.testclient import TestClient

from ivr_sim import llm
from ivr_sim.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "IVR to CRM and payment flow simulator" in c.get("/").text


def test_design_run_diagnose_query():
    d = c.post("/api/design", json={"requirements": "Callers pay by card and we log a note."}).json()
    assert "payment" in d["features"] and d["lint"] == [] and "keyword" in d["source"]
    r = c.post("/api/run", json={"scenario": "slow_payment", "policy": "naive", "flow": d["flow"]}).json()
    assert r["verdict"]["label"] == "wrong"
    dg = c.post("/api/diagnose", json={"run_id": r["run_id"]}).json()
    assert dg["verdict"] == "duplicate_charge" and dg["explain"]["source"].startswith("offline")
    q = c.post("/api/query", json={"run_id": r["run_id"], "sql": "SELECT COUNT(*) FROM charges"}).json()
    assert q["rows"] == [[2]]
    assert c.post("/api/query", json={"run_id": r["run_id"], "sql": "DELETE FROM charges"}).status_code == 422


def test_errors():
    assert c.post("/api/run", json={"scenario": "x"}).status_code == 404
    assert c.post("/api/run", json={"flow": {"start": "a"}}).status_code == 422
    assert c.post("/api/lint", json={"flow": {"nodes": {}}}).status_code == 422
    assert c.post("/api/diagnose", json={}).status_code == 422
    assert c.post("/api/diagnose", json={"run_id": "call_9999"}).status_code == 404
    assert c.post("/api/diagnose", json={"events": [{"x": 1}]}).status_code == 422
    assert c.post("/api/run", json={"local_time": "noon"}).status_code == 422


def test_matrix_shows_naive_vs_hardened():
    m = {r["scenario"]: r for r in c.get("/api/matrix").json()}
    assert m["slow_payment"]["naive"]["charges"] == 2 and m["slow_payment"]["hardened"]["charges"] == 1
    assert all(r["hardened"]["label"] != "wrong" for r in m.values())


def test_model_reply_validated(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('["payment","hours_routing"]', "free", "free hosted model"))
    d = c.post("/api/design", json={"requirements": "anything", "use_llm": True}).json()
    assert d["model"] == d["features"] and "hours_routing" in d["features"] and d["source"] == "free hosted model"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("I think so", "fallback", "small model"))
    d = c.post("/api/design", json={"requirements": "Callers pay by card.", "use_llm": True}).json()
    assert d["model"] is None and "rejected" in d["source"] and "payment" in d["features"]


def test_diagnose_note_must_cite_real_event(monkeypatch):
    r = c.post("/api/run", json={"scenario": "token_expired", "policy": "naive"}).json()
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("The token failed at #999.", "free", "free hosted model"))
    d = c.post("/api/diagnose", json={"run_id": r["run_id"], "use_llm": True}).json()
    assert "rejected" in d["explain"]["source"]
    ev = d["findings"][0]["evidence"][0]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(f"The token was refused at #{ev}.", "free", "free hosted model"))
    d = c.post("/api/diagnose", json={"run_id": r["run_id"], "use_llm": True}).json()
    assert d["explain"]["source"] == "free hosted model"


def test_eval_endpoint():
    assert c.get("/api/eval").json()["gate"]["pass"] is True
