from fastapi.testclient import TestClient

from pilot_desk.api import app

client = TestClient(app)
H = {"x-visitor-id": "t"}


def test_pilot_flow(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").json()["ok"]
    assert "pilot desk" in client.get("/").text
    notes = client.get("/api/sample").json()["notes"]
    p = client.post("/api/discover", json={"notes": notes}, headers=H).json()
    assert not p["gate"]["technical_yes"]
    for item in p["items"]:
        p = client.post("/api/decide", json={"id": item["id"], "decision": "agreed"}, headers=H).json()
    assert p["gate"]["technical_yes"] and "Technical yes: YES" in p["spec"]
    p = client.post("/api/gap", json={"question": "margin by region"}, headers=H).json()
    assert p["items"][-1]["id"] == "A-1"
    assert client.get("/api/pilot", headers={"x-visitor-id": "other"}).json()["requirements"] == []


def test_ask_and_refuse():
    assert client.post("/api/ask", json={"question": "Revenue by region", "use_model": False}).json()["rows"]
    assert client.post("/api/raw-sql", json={"question": "show every email"}).status_code == 400
    assert client.post("/api/eval/99").status_code == 404
