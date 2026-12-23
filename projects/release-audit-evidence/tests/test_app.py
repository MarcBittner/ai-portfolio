import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from release_evidence import gate, ledger, sample
from release_evidence.app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh():
    client.post("/api/reset")


def release(state, service):
    return next(r for r in state["releases"] if r["service"] == service)


def test_unsafe_plan_is_blocked_on_every_sample_problem():
    plan = sample.PLANS["claims-api"][0]
    keys = sorted(f["control"]["key"] for f in gate.check_plan(plan))
    assert keys == ["access", "access", "backup", "encryption"]


def test_fixed_plans_are_clean():
    for _, fixed in sample.PLANS.values():
        assert gate.check_plan(fixed) == []


def test_accepted_risk_stops_blocking_until_it_expires():
    v = {"severity": "critical", "status": "open", "first_seen": "2026-01-01"}
    v["accepted_until"] = "2026-01-10"
    assert not gate.blocks_release(v, date(2026, 1, 10))
    assert gate.blocks_release(v, date(2026, 1, 11))


def test_full_path_from_blocked_to_released():
    url = "/api/releases/claims-api"
    first = client.post(url + "/gate").json()
    assert not release(first, "claims-api")["gate"]["passed"]
    assert client.post(url + "/approve", json={"approver": "Sam K."}).status_code == 409
    client.post(url + "/fix")
    assert not release(client.post(url + "/gate").json(), "claims-api")["gate"]["passed"]
    client.post("/api/vulns/CVE-SAMPLE-1042/patch")
    assert release(client.post(url + "/gate").json(), "claims-api")["gate"]["passed"]
    assert client.post(url + "/approve", json={"approver": " dana r. "}).status_code == 409
    done = client.post(url + "/approve", json={"approver": "Sam K."}).json()
    assert release(done, "claims-api")["released_by"] == "Sam K."
    status = {c["key"]: c["status"] for c in done["controls"]}
    assert status["change"] == status["encryption"] == "evidence on file"
    assert client.get("/api/evidence/verify").json()["intact"]
    assert client.get("/api/evidence/pack").json()["records"] == done["evidence"]


def test_edited_record_is_detected():
    chain = []
    ledger.append(chain, "access", "fail", "a@1", "broad policy")
    ledger.append(chain, "access", "pass", "a@2", "fixed")
    assert ledger.verify(chain) is None
    chain[0]["result"] = "pass"
    assert ledger.verify(chain) == 1


def test_command_line_exit_code(tmp_path):
    bad = tmp_path / "plan.json"
    bad.write_text(json.dumps(sample.PLANS["employer-portal"][0]))
    assert gate.main([str(bad)]) == 1
    bad.write_text(json.dumps(sample.PLANS["employer-portal"][1]))
    assert gate.main([str(bad)]) == 0
