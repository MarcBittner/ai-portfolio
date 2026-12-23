from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from access_gate import policy as pol
from access_gate.app import app, store

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean():
    store.reset()


def what_if(change, ring="all", exclude=()):
    return client.post("/api/what-if", json={"change": change, "ring": ring, "exclude": list(exclude)}).json()


def roll(mode, approver="eng02", **change):
    body = {"change": "admin-keys", "ring": "pilot", "exclude": ["emergency-access"], **change}
    return client.post("/api/rollout", json={**body, "mode": mode, "author": "eng01", "approver": approver})


def test_compliant_device_blocks_clinics_jobs_and_emergency_accounts():
    r = what_if("compliant-device")
    assert r["verdict"] == "BLOCKED"
    assert r["blocked"] == len(r["hits"]) == 17
    assert any("emergency access" in s for s in r["stops"])
    assert {h["id"] for h in r["hits"] if h["kind"] == "workload"} == {"svc-lab-results", "svc-scheduling"}
    assert all(h["reason"] == "device state unknown, counted as not compliant"
               for h in r["hits"] if h["id"].startswith("affil"))


def test_exclusions_remove_emergency_and_workload_hits():
    r = what_if("compliant-device", exclude=["emergency-access", "service-accounts"])
    assert r["blocked"] == 13 and r["excluded"] == 4
    assert not any(h["kind"] != "person" for h in r["hits"])


def test_stop_lines_account_for_every_refused_account():
    for change in pol.CHANGES:
        r = what_if(change)
        assert r["blocked"] == len(r["hits"])
        assert bool(r["stops"]) == bool(r["hits"]) or any("inside the policy" in s for s in r["stops"])


def test_pilot_ring_of_compliant_device_is_safe():
    assert what_if("compliant-device", ring="pilot")["verdict"] == "SAFE TO ENFORCE"


def test_enforce_needs_report_only_and_a_second_person():
    assert roll("enforce", change="compliant-device").json()["detail"].startswith("Run this exact policy")
    assert roll("report", change="compliant-device").json()["state"] == "enabledForReportingButNotEnforced"
    assert "second person" in roll("enforce", approver="eng01", change="compliant-device").json()["detail"]
    assert roll("enforce", change="compliant-device").json()["state"] == "enabled"
    assert roll("enforce", change="block-legacy").status_code == 409


def test_blocked_gate_refuses_enforcement_even_after_report():
    roll("report", ring="all", exclude=[])
    r = roll("enforce", ring="all", exclude=[])
    assert r.status_code == 409 and "BLOCKED" in r.json()["detail"]


def test_code_matches_policy():
    r = roll("report").json()
    assert "authentication_strength_policy_id" in r["terraform"]
    assert r["graph"]["body"]["grantControls"]["authenticationStrength"]["id"] == pol.PHISHING_RESISTANT
    assert 'var.group_ids["emergency-access"]' in r["terraform"]


def elevate(**kw):
    body = {"user": "eng02", "role": "Global Administrator", "hours": 2, "reason": "CHG-2041 policy fix",
            "approver": "eng01", **kw}
    return client.post("/api/access/elevate", json=body)


def test_elevation_rules_and_expiry():
    assert "own elevation" in elevate(approver="eng02").json()["detail"]
    assert "limited to 2 hours" in elevate(hours=8).json()["detail"]
    assert "not eligible" in elevate(user="eng01").json()["detail"]
    assert elevate().status_code == 200
    assert len(client.get("/api/access").json()["active"]) == 1
    assert client.post("/api/access/advance").json()["active"] == []


def test_leaver_failure_alerts_then_finishes_on_rerun():
    first = {e["id"]: e for e in client.post("/api/lifecycle/run").json()}
    assert first["hr-1"]["status"] == first["hr-2"]["status"] == "done"
    assert first["hr-3"]["status"] == "failed" and first["hr-3"]["alert"]
    assert first["hr-3"]["account"]["enabled"] is False
    second = {e["id"]: e for e in client.post("/api/lifecycle/run").json()}
    assert second["hr-3"]["status"] == "done" and second["hr-3"]["account"]["groups"] == []
    assert second["hr-2"]["account"]["groups"] == ["all-staff", "billing"]


def test_evidence_chain_detects_edits():
    roll("report")
    elevate()
    assert client.get("/api/evidence").json()["verify"]["ok"]
    store.log[0]["actor"] = "someone-else"
    assert client.get("/api/evidence").json()["verify"] == {"ok": False, "entries": 2, "broken_at": 1}


def test_page_and_health():
    assert client.get("/health").json() == {"status": "ok"}
    assert "lock out a clinic" in client.get("/").text


def test_committed_terraform_matches_the_gate():
    text = (Path(__file__).parents[1] / "terraform" / "policies.tf").read_text()
    for change in pol.CHANGES:
        p = pol.policy(change, "all", list(pol.EXCLUSIONS))
        assert pol.terraform(p, "enabledForReportingButNotEnforced") in text
