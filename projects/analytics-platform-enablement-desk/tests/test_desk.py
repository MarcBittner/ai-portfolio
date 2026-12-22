import pytest
from fastapi.testclient import TestClient

from enablement.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def decide(rid, decision="grant", by=""):
    return client.post(f"/api/requests/{rid}", json={"decision": decision, "approved_by": by})


def test_matrix_allows_blocks_and_asks_for_the_named_approver():
    assert decide("REQ-101").json()["note"] == 'GRANT ROLE ANALYST_READ TO USER "SAM";'
    assert decide("REQ-102").status_code == 409
    assert decide("REQ-102", by="Finance controller").status_code == 409
    assert decide("REQ-102", by="Compliance officer").json()["status"] == "granted"
    assert decide("REQ-104", by="Data platform lead").status_code == 409
    assert decide("REQ-104", "decline").json()["status"] == "declined"
    assert decide("REQ-101").status_code == 409
    assert decide("REQ-999").status_code == 404


def test_access_review_finds_drift_and_revokes_it():
    drift = client.get("/api/access").json()["drift"]
    assert {(d["login"], d["role"]) for d in drift} == {("marcus", "SYSADMIN"), ("ines", "RISK_PII_READ"),
                                                        ("sam", "User")}
    r = client.post("/api/revoke", json={"login": "marcus", "tool": "Snowflake", "role": "SYSADMIN"})
    assert r.json()["statement"] == 'REVOKE ROLE SYSADMIN FROM USER "MARCUS";'
    assert client.post("/api/revoke", json={"login": "leo", "tool": "Snowflake", "role": "LOADER"}).status_code == 409


def test_cost_attribution_adds_up_and_flags():
    c = client.get("/api/costs").json()
    assert c["total_nov"] == sum(w["nov"] for w in c["warehouses"]) == 5120
    flags = {t["team"]: t["flag"] for t in c["teams"]}
    assert flags["Data Science"] == "spike" and flags["Unattributed"] == "needs an owner"
    assert flags["Analytics"] == ""
    note = client.get("/api/costs/note").json()["note"]
    assert "610 to 1490" in note and "Sigma: 56 of 120 seats idle" in note


def test_runbooks_decide_what_may_be_restarted():
    def act(i, a):
        return client.post(f"/api/incidents/{i}", json={"action": a})

    assert act("INC-501", "restart").json()["status"] == "restarted"
    assert act("INC-503", "restart").status_code == 409
    assert act("INC-504", "restart").status_code == 409
    assert client.get("/api/adoption").json()["metrics"]["runbook_coverage_pct"] == 75
    assert act("INC-504", "runbook").status_code == 200
    assert client.get("/api/adoption").json()["metrics"]["runbook_coverage_pct"] == 75
    assert act("INC-504", "restart").status_code == 409
    assert "host key mismatch" in act("INC-504", "escalate").json()["note"]


def test_pages_serve():
    assert client.get("/health").json() == {"ok": True}
    assert "Data platform enablement desk" in client.get("/").text
