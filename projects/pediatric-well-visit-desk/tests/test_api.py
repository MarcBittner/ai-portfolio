from fastapi.testclient import TestClient

from well_visit import api, llm

client = TestClient(api.app)


def test_health_page_and_script():
    assert client.get("/health").json()["ok"] is True
    assert "text/html" in client.get("/").headers["content-type"]
    assert "javascript" in client.get("/ui.js").headers["content-type"]


def test_unknown_chart():
    assert client.get("/api/prepare/zz").status_code == 404


def test_send_needs_approval_and_a_clean_note():
    text = client.post("/api/draft", json={"chart_id": "p2"}).json()["text"]
    assert client.post("/api/send", json={"chart_id": "p2", "text": text}).json()["sent"] is False
    ok = {"chart_id": "p2", "text": text, "clinician_approved": True}
    assert client.post("/api/send", json=ok).json()["sent"] is True
    bad = ok | {"text": text + " Give 5 ml."}
    assert client.post("/api/send", json=bad).json()["sent"] is False


def test_bad_model_draft_is_refused(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("MMR today.", "fallback", "small model"))
    d = client.post("/api/draft", json={"chart_id": "p2", "use_model": True}).json()
    assert d["rejected"]["problems"] and "HepB" in d["text"]
