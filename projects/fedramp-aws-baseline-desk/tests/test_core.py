import pytest
from fastapi.testclient import TestClient

from fedbase import controls, drift, scaffold
from fedbase.api import app
from fedbase.samples import DECLARED, LIVE, PLANS

client = TestClient(app)


def test_clean_plan_is_audit_ready():
    assert controls.audit_plan(PLANS["clean"]["plan"])["verdict"] == "audit-ready"


def test_shortcut_database_fails_four_controls():
    rep = controls.audit_plan(PLANS["shortcut"]["plan"])
    assert {f["control"] for f in rep["findings"]} == {"SC-28", "SC-7", "CP-9", "CM-8"}
    assert {c["id"]: c["status"] for c in rep["controls"]}["SC-28"] == "FAIL"


def test_open_ssh_and_stale_image():
    assert controls.audit_plan(PLANS["ssh"]["plan"])["findings"][0]["control"] == "SC-7"
    assert controls.audit_plan(PLANS["stale"]["plan"])["findings"][0]["control"] == "SI-2"


def test_bad_plan_rejected():
    with pytest.raises(controls.BadInput):
        controls.audit_plan({})


def test_drift_finds_changed_unmanaged_and_patch_debt():
    rep = drift.compare(DECLARED, LIVE)
    kinds = {(d["address"], d["kind"]) for d in rep["drift"]}
    assert ("aws_db_instance.main", "changed") in kinds
    assert ("aws_security_group_rule.hotfix", "unmanaged") in kinds
    assert rep["patch_queue"] == [{"address": "aws_instance.bastion", "ami_age_days": 96}]
    assert rep["verdict"] == "not audit-ready"


def test_no_drift_when_identical():
    assert drift.compare(DECLARED, DECLARED)["drift"] == []


def test_database_request_builds_files_that_pass_audit():
    out = scaffold.render(scaffold.read_request("postgres database called ledger-db for prod, keep backups 30 days"))
    assert out["request"]["backup_days"] == 30 and out["audit"]["verdict"] == "audit-ready"
    assert "ledger-db/main.tf" in out["files"]


def test_request_for_open_access_is_refused():
    r = client.post("/api/request", json={"text": "public database called x, no backup"}).json()
    assert r["files"] == {} and "public" in r["refusal"]


def test_api_roundtrip_and_errors():
    assert client.get("/health").status_code == 200
    assert client.post("/api/audit", json={"plan": PLANS["shortcut"]["plan"]}).json()["verdict"] == "not audit-ready"
    assert client.post("/api/audit", json={"plan": {}}).status_code == 422
    assert client.post("/api/drift", json={"declared": [{}], "live": []}).status_code == 422
    assert client.get("/").status_code == 200
