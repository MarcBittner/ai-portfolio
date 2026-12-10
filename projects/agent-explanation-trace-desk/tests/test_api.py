from fastapi.testclient import TestClient

from explaintrace.api import app

client = TestClient(app)


def test_pages_and_routes():
    assert client.get("/health").status_code == 200
    assert "Why did the agent ask" in client.get("/").text
    assert len(client.get("/api/meta").json()["cases"]) == 12
    assert client.get("/api/gate?candidate=shared-cache").json()["verdict"] == "BLOCKED"
    assert client.get("/api/tamper/C-01").json()["first_bad_record"] >= 1
    assert client.get("/api/run/nope").status_code == 404


def test_run_never_sends_document_text_to_the_browser():
    body = client.get("/api/run/C-02?candidate=shared-cache").text
    assert "900-55-" not in body and "Gross pay" not in body


def test_rewrite_without_gateway_says_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.post("/api/rewrite/C-01").json()["source"].startswith("offline template")
