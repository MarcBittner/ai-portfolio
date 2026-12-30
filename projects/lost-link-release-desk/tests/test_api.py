from fastapi.testclient import TestClient

from lostlink.api import app

client = TestClient(app)


def test_rollout_answers_and_names_the_bad_field():
    assert client.post("/api/rollout", json={}).json()["site_visits"] == 0
    r = client.post("/api/rollout", json={"window": 0})
    assert r.status_code == 422 and r.json()["detail"].startswith("window:")


def test_policy_errors_name_the_field():
    r = client.post("/api/access", content="{}")
    assert r.status_code == 422 and r.json()["detail"].startswith("acls:")
    assert client.post("/api/access", content="x" * 9000).status_code == 413
