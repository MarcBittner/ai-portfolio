from fastapi.testclient import TestClient

from readiness.api import app

client = TestClient(app)


def test_page_and_health():
    assert client.get("/health").json()["status"] == "ok"
    assert "rollback desk" in client.get("/").text


def test_no_go_cannot_ship_and_a_fixed_plan_is_not_enough():
    body = {"release": "not-ready", "approver": "x", "plan": "Revert to the previous image on any burn alert; the on-call SRE decides; no schema change."}
    r = client.post("/api/ship", json=body)
    assert r.status_code == 409 and "2 open" in r.json()["detail"]


def test_ship_needs_an_approver():
    assert client.post("/api/ship", json={"release": "clean"}).status_code == 409


def test_customer_window_releases_the_bundle():
    held = client.post("/api/ship", json={"release": "customer", "approver": "x"}).json()
    sent = client.post("/api/ship", json={"release": "customer", "approver": "x", "customer_window": "Sat 02:00"}).json()
    assert "held" in held["audit"][-1] and "released" in sent["audit"][-1]


def test_offline_labels(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.post("/api/review-plan", json={"release": "clean"}).json()["tier"] == "offline"
    assert client.post("/api/update", json={"release": "quality-drop"}).json()["tier"] == "offline"


def test_unknown_release():
    assert client.post("/api/readiness", json={"release": "nope"}).status_code == 404
