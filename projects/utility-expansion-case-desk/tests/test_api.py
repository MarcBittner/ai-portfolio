from fastapi.testclient import TestClient

from casedesk.app import app

client = TestClient(app)


def test_case_check_and_refusals():
    assert client.get("/health").json() == {"status": "ok"}
    body = {"account": "mesa", "module": "ev"}
    c = client.post("/api/case", json=body).json()
    assert client.post("/api/check", json=body | {"text": c["draft"]}).json()["ok"]
    assert not client.post("/api/check", json=body | {"text": c["sample_ai_text"]}).json()["ok"]
    assert client.post("/api/case", json=body | {"adoption_pct": 101}).status_code == 422
    assert client.post("/api/case", json={"account": "river", "module": "ev"}).status_code == 409
    assert client.get("/").status_code == 200
