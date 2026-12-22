from fastapi.testclient import TestClient

from engagementdesk.api import app

client = TestClient(app)


def setup_function():
    client.post("/api/reset")


def test_signoff_is_refused_until_every_gap_is_fixed():
    r = client.post("/api/clients/lumen/signoff")
    assert r.status_code == 409 and "Multi-factor sign-in" in r.json()["detail"]
    for c in client.get("/api/clients/lumen").json()["controls"]:
        if c["gap"]:
            client.post(f"/api/clients/lumen/controls/{c['id']}/recollect")
    assert client.post("/api/clients/lumen/signoff").status_code == 200
    assert client.get("/api/clients/lumen").json()["signed_off"]


def test_worst_client_is_first_and_unknown_ids_are_rejected():
    body = client.get("/api/portfolio").json()
    assert body["clients"][0]["status"] == "will miss"
    assert client.get("/api/clients/nobody").status_code == 404
    assert client.post("/api/clients/harbor/assign", json={"analyst": "nobody"}).status_code == 422
    assert client.get("/health").json() == {"ok": True}
