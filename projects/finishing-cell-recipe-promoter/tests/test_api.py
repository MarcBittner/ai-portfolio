from fastapi.testclient import TestClient

from finishcell import api

client = TestClient(api.app)


def test_health_and_index():
    assert client.get("/health").json()["status"] == "ok"
    assert "Finishing cell recipe promoter" in client.get("/").text


def test_notes_runs_promotion():
    assert len(client.get("/api/notes").json()) == 7
    assert any(r["result"]["verdict"] == "insufficient" for r in client.get("/api/runs").json())
    assert any(d["decision"] == "promote" for d in client.get("/api/promotion").json()["decisions"])


def test_note_and_tune():
    assert client.post("/api/note", json={"text": "Parts are rough at 2.2 Ra, rework 5 hours a week."}).json()["status"] == "ready"
    assert client.post("/api/note", json={"text": "short"}).status_code == 422
    assert client.post("/api/tune", json={"material": "steel-weld", "ra": [3, 3, 3, 3, 3]}).json()["verdict"] == "pass"
    assert "error" in client.post("/api/tune", json={"material": "wood", "ra": [1]}).json()
