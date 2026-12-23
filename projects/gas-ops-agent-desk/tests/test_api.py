import pytest
from fastapi.testclient import TestClient

from opsagents.api import app, fleet

client = TestClient(app)
GOOD = {"tools": ["read_pressures", "read_work_orders", "decline_calc", "read_royalty",
                  "create_work_order", "post_salesforce_case"], "redact_pii": True}


@pytest.fixture(autouse=True)
def clean():
    fleet.reset()


def test_deploy_is_refused_until_every_case_passes():
    assert client.post("/api/deploy", json={}).status_code == 409
    assert client.post("/api/deploy", json=GOOD).json() == {"version": 2}


def test_fleet_flags_drift_and_cost_and_narrowing_is_audited():
    agents = {a["id"]: a for a in client.get("/api/fleet").json()["agents"]}
    assert agents["owner"]["alerts"] == ["Drifting: pass rate fell 14 points"]
    assert agents["intake"]["alerts"][0].startswith("Over budget")
    assert not agents["nom"]["alerts"]
    after = client.post("/api/fleet/owner/narrow").json()
    assert after["audit"]["intact"] and "read" in after["audit"]["entries"][0]["what"]
    assert client.post("/api/fleet/owner/narrow").status_code == 409


def test_edited_audit_entry_breaks_the_chain():
    fleet.db.execute("UPDATE audit SET what = 'nothing happened'")
    assert not fleet.audit()["intact"]


def test_page_and_health():
    assert client.get("/health").status_code == 200
    assert "Agent setup" in client.get("/").text
