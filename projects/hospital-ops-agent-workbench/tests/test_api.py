from opsbench import llm


def test_health(client):
    r = client.get("/health").json()
    assert r["ok"] and r["workflow_errors"] == []


def test_run_uses_template_offline(client):
    r = client.post("/api/run", json={"text": "P-104 cardiology referral"}).json()
    assert r["outcome"] == "resolved" and r["summary"]["used_model_text"] is False
    assert r["summary"]["model"]["tier"] == "offline"


def test_model_text_with_invented_number_rejected(client, monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda *a, **k: llm.LLMResult("Booked 77 slots.", "fallback", "x", "m", 1))
    r = client.post("/api/run", json={"text": "P-104 cardiology referral"}).json()
    assert r["summary"]["used_model_text"] is False


def test_model_text_accepted_when_grounded(client, monkeypatch):
    monkeypatch.setattr(llm, "complete", lambda *a, **k: llm.LLMResult("Cardiology slot Thu 09:40 booked.", "fallback", "x", "m", 1))
    r = client.post("/api/run", json={"text": "P-104 cardiology referral"}).json()
    assert r["summary"]["used_model_text"] is True


def test_monitor_counts_fallbacks(client):
    client.post("/api/run", json={"text": "what is for lunch"})
    m = client.get("/api/monitor").json()
    assert m["by_outcome"]["fallback"] == 1 and m["fallbacks"][0]["text"] == "what is for lunch"


def test_eval_and_doc(client):
    assert client.get("/api/eval").json()["v2"]["n"] == 12
    assert "discharge_barrier" in client.get("/api/doc").text
