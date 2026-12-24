import pytest
from fastapi.testclient import TestClient

from resolver import db, provider
from resolver.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    provider.set_down(False)
    db.reset()


def find(household, state=None):
    state = state or client.get("/api/state").json()
    return next(t for t in state["transfers"] if t["household"] == household)


def test_refusal_is_409_and_provider_timeout_is_424():
    r = client.post(f"/api/transfers/{find('HH-1001')['id']}/send")
    assert r.status_code == 409 and "may already have" in r.json()["detail"]
    provider.set_down(True)
    assert client.post("/api/check").status_code == 424


def test_guided_path():
    checked = client.post("/api/check").json()
    assert checked["report"]["was_paid"] == 2
    lost = find("HH-1003", checked["state"])
    assert lost["state"] == "ready"
    sent = client.post(f"/api/transfers/{lost['id']}/send").json()
    assert find("HH-1003", sent)["state"] == "paid"
    matched = client.post("/api/match").json()
    assert matched["report"]["paid_twice"] == [] and matched["state"]["totals"]["paid"]["count"] == 11
    declined = find("HH-1005", matched["state"])
    fixed = client.post(f"/api/transfers/{declined['id']}/number", json={"phone": "+000 555 0199"}).json()
    assert fixed["totals"]["paid"]["count"] == 12


def test_bad_input_reset_health_and_page():
    assert client.post("/api/transfers/999/send").status_code == 404
    tid = find("HH-1005")["id"]
    assert client.post(f"/api/transfers/{tid}/number", json={"phone": "hello"}).status_code == 422
    client.post("/api/check")
    assert client.post("/api/reset").json()["totals"]["unknown"]["count"] == 4
    assert client.get("/health").status_code == 200
    assert "Check with provider" in client.get("/").text
