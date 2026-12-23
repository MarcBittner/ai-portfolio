from fastapi.testclient import TestClient

from territoryplan.api import app

client = TestClient(app)


def test_page_health_and_territory():
    assert client.get("/health").json() == {"status": "ok"}
    assert "territory planner" in client.get("/").text
    assert len(client.get("/api/territory").json()["accounts"]) == 10


def test_deal_cannot_skip_its_gate():
    client.post("/api/reset")
    path = "/api/accounts/meridian/plays/documents"
    refused = client.post(f"{path}/advance")
    assert refused.status_code == 409 and "Security review passed" in refused.json()["detail"]
    for key in ("security_review", "field_cto"):
        client.post(f"{path}/check", json={"key": key, "done": True})
    assert client.post(f"{path}/advance").json()["stage"] == "Implementation"


def test_estimate_opens_a_deal():
    client.post("/api/reset")
    path = "/api/accounts/keystone/plays/service"
    assert client.post(f"{path}/advance").status_code == 409
    opened = client.post(f"{path}/deal", json={"units": 25000, "price_per_credit": 3}).json()
    assert opened["stage"] == "Discovery" and opened["annual_value"] == 36900


def test_note_is_classified_and_bad_input_refused():
    client.post("/api/reset")
    text = "We cannot roll this out until answers stay inside our access rules."
    read = client.post("/api/needs", json={"account_id": "keystone", "text": text}).json()["read"]
    assert read[0]["categories"] == ["Governance and data residency"] and read[0]["blocking"]
    assert client.post("/api/needs", json={"account_id": "none", "text": text}).status_code == 404
    assert client.post("/api/accounts/meridian/plays/documents/check",
                       json={"key": "stage", "done": True}).status_code == 422
    assert "# Customer needs" in client.get("/api/needs/brief.md").text
