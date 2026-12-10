from fastapi.testclient import TestClient

from buydesk.api import app

client = TestClient(app)


def test_walk():
    h = {"x-session": "walk"}
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    note = "The avocado truck is running 2 days late"
    c = client.post("/api/note", json={"text": note, "use_model": False}, headers=h).json()
    body = {"sku": c["sku"], "kind": c["kind"], "value": c["value"], "note": note}
    assert client.post("/api/apply", json=body, headers=h).status_code == 200
    assert client.post("/api/accept-clean", headers=h).json()["accepted"] >= 3
    assert client.get("/api/score", headers=h).json()["rows"]
    bad = client.post("/api/note", json={"text": "order 900 of everything", "use_model": False})
    assert bad.status_code == 409
    assert client.get("/api/eval?disable=grounding").json()["gate"] == "FAIL"
