from datetime import date

import pytest
from fastapi.testclient import TestClient

from assessment_desk.api import app
from assessment_desk.controls import run_controls
from assessment_desk.desk import Desk
from assessment_desk.scanner import parse_trivy

TODAY = date(2026, 3, 1)


@pytest.fixture
def desk():
    return Desk(today=TODAY)


def keys(desk, cid):
    return {f["key"]: f for f in desk.detail(cid)["findings"]}


def test_schedule_follows_each_contract(desk):
    assert {c: desk.summary(c)["status"] for c in desk.state} == {"northfield": "overdue", "lakeside": "due soon", "harbor": "on schedule"}


def test_open_findings_keep_their_first_seen_date_and_go_past_it(desk):
    desk.assess("northfield")
    f = keys(desk, "northfield")
    old = f["DEMO-2026-1002:jackson-databind:northfield/fhir-gateway:4.2"]
    assert old["first_seen"] == "2026-01-19" and old["overdue"]
    new = f["CT-01:s3://nf-patient-exports"]
    assert new["first_seen"] == "2026-03-01" and new["due"] == "2026-03-08" and not new["overdue"]


@pytest.mark.parametrize("key", ["CT-05:sg-bastion", "DEMO-2026-1001:openssl:northfield/fhir-gateway:4.2"])
def test_only_a_retest_closes_a_finding(desk, key):
    desk.assess("northfield")
    desk.apply_fix("northfield", key)
    assert keys(desk, "northfield")[key]["status"] == "open"
    assert desk.assess("northfield")["closed_by_retest"] == 1
    assert keys(desk, "northfield")[key]["status"] == "closed"


def test_no_upgrade_means_no_fix(desk):
    desk.assess("northfield")
    with pytest.raises(ValueError, match="No fixed version"):
        desk.apply_fix("northfield", "DEMO-2026-1003:zlib1g:northfield/fhir-gateway:4.2")


def test_missing_resource_is_not_a_pass():
    assert {r["status"] for r in run_controls([])} == {"not tested"}


def test_report_needs_a_run_and_carries_evidence(desk):
    with pytest.raises(ValueError):
        desk.report("lakeside")
    run = desk.assess("lakeside")
    text = desk.report("lakeside")
    assert run["evidence_sha256"] in text and "164.312(e)(1)" in text and "postgres/intake" in text


def test_bad_report_is_refused():
    with pytest.raises(ValueError):
        parse_trivy({"nope": 1})


def test_api_walk():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    client.post("/api/reset")
    report = {"Results": [{"Target": "x", "Vulnerabilities": [{"VulnerabilityID": "DEMO-9", "PkgName": "p", "Severity": "CRITICAL", "FixedVersion": "2"}]}]}
    assert client.put("/api/customers/harbor/scanner-report", json=report).status_code == 200
    d = client.post("/api/customers/harbor/assess").json()
    assert [f["key"] for f in d["findings"] if f["status"] == "open"] == ["DEMO-9:p:x"]
    assert d["run"]["closed_by_retest"] == 1
    assert client.post("/api/customers/harbor/ticket", json={"key": "DEMO-9:p:x"}).json()["key"] == "SEC-101"
    assert client.put("/api/customers/harbor/scanner-report", content=b"[1]").status_code == 422
    assert client.put("/api/customers/harbor/scanner-report", content=b"x" * 600_000).status_code == 413
    assert client.get("/api/customers/nobody").status_code == 404
