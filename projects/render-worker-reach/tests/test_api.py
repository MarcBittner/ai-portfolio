from fastapi.testclient import TestClient

from renderreach import sample
from renderreach.api import app

client = TestClient(app)


def test_page_health_and_review():
    assert "Made-up data" in client.get("/").text
    assert client.get("/health").json()["status"] == "ok"
    r = client.post("/api/review", json={"plan": client.get("/api/sample").json(), "fixes": []})
    assert r.json()["verdict"] == "block"


def test_errors_have_one_form():
    for body in (b"not json", b"[]", b'{"plan": 3}', b'{"plan": {}}'):
        r = client.post("/api/review", content=body, headers={"content-type": "application/json"})
        assert r.status_code == 422 and isinstance(r.json()["detail"], str), body
    r = client.post("/api/review", json={"plan": sample.plan(), "fixes": ["nope"]})
    assert r.status_code == 422 and "fixes" in r.json()["detail"]
    assert client.post("/api/review", content=b"x" * 300_001).status_code == 413
