from fastapi.testclient import TestClient

from scsd import api, brief


def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


def test_health_and_index(monkeypatch):
    c = client(monkeypatch)
    assert c.get("/health").json()["status"] == "ok"
    page = c.get("/").text
    assert "SaaS connector sync desk" in page and "Synthetic" in page


def test_catalog_and_sync(monkeypatch):
    c = client(monkeypatch)
    cat = c.get("/api/catalog").json()
    assert set(cat["connectors"]) == {"drive", "directory", "apps"} and len(cat["scenarios"]) == 6
    r = c.post("/api/sync", json={"connector": "drive", "scenario": "rate-limited", "policy": "naive"}).json()
    assert r["final"] == "failed" and r["diagnosis"][0]["id"] == "D-RATE" and "store" not in r
    assert r["posture"]["caveat"].startswith("Partial view")


def test_unknown_inputs_404(monkeypatch):
    c = client(monkeypatch)
    for body in ({"connector": "x"}, {"scenario": "x"}, {"policy": "x"}):
        assert c.post("/api/sync", json=body).status_code == 404


def test_note_without_gateway_is_labelled(monkeypatch):
    n = client(monkeypatch).post("/api/note", json={"connector": "drive", "scenario": "crash", "policy": "naive"}).json()
    assert "rules-written" in n["source"] and "Cause" in n["text"]


def test_slo_endpoint(monkeypatch):
    s = client(monkeypatch).post("/api/slo", json={"runs": [{"final": "failed"}]}).json()
    assert s["failed"] == 3


def test_note_rejects_invented_figures(monkeypatch):
    class R:
        text = "It failed 99 times."
        tier = "free"
        label = "free hosted model"

    c = client(monkeypatch)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(brief.llm, "chat", lambda *a, **k: R())
    n = c.post("/api/note", json={"connector": "drive", "scenario": "crash", "policy": "naive"}).json()
    assert "rejected" in n["source"]
    monkeypatch.setattr(R, "text", "Duplicates: 75 rows were written twice.", raising=False)
    n = c.post("/api/note", json={"connector": "drive", "scenario": "crash", "policy": "naive"}).json()
    assert n["source"] == "free hosted model"
