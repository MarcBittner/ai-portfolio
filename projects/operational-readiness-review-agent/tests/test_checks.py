import copy

import pytest

from orr import checks, evidence
from orr.data import EXPECTED_FAILS, SERVICES


@pytest.mark.parametrize("sid", list(SERVICES))
def test_each_service_fails_exactly_its_seeded_checks(sid):
    got = {i["id"]: i["status"] for i in checks.review(sid)["items"] if i["status"] in ("fail", "partial")}
    assert got == EXPECTED_FAILS[sid]


def test_every_evidence_id_resolves():
    for sid in SERVICES:
        for i in checks.review(sid)["items"]:
            assert i["evidence"]
            for e in i["evidence"]:
                assert evidence.resolve(e) is not None, e


def test_blocker_failure_makes_service_not_ready():
    assert checks.review("edge-function-runtime")["verdict"] == "not ready"
    assert checks.review("edge-function-runtime")["blockers"] == ["ALT1", "CAP1"]
    assert checks.review("object-storage-api")["verdict"] == "ready with conditions"


def test_clean_service_is_ready_and_single_tenant_checks_are_not_applicable(monkeypatch):
    clean = copy.deepcopy(SERVICES["object-storage-api"])
    clean["telemetry"]["change_events"] = True
    clean["runbooks_drilled_days"] = 30
    clean["tenancy"] = "single"
    monkeypatch.setitem(SERVICES, "clean", clean)
    r = checks.review("clean")
    assert r["verdict"] == "ready" and r["gaps"] == []
    assert {i["id"] for i in r["items"] if i["status"] == "na"} == {"OBS2", "CAP4", "DEG4"}


def test_alert_actionability_uses_paging_alerts_only(monkeypatch):
    s = copy.deepcopy(SERVICES["connection-pooler"])
    monkeypatch.setitem(SERVICES, "x", s)
    item = next(i for i in checks.review("x")["items"] if i["id"] == "ALT4")
    assert item["status"] == "pass" and "7 of 9" in item["detail"]


def test_runbook_structure_names_the_missing_section():
    item = next(i for i in checks.review("backup-scheduler")["items"] if i["id"] == "RUN2")
    assert "lacks Rollback" in item["detail"] and "Escalate" in item["detail"]


def test_unknown_evidence_does_not_resolve():
    assert evidence.resolve("connection-pooler/nope") is None
    assert evidence.resolve("nobody/alerts") is None
    assert evidence.resolve("PM-99") is None
