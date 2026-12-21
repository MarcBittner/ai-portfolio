import copy

import pytest
from fastapi.testclient import TestClient

from ssg.api import app
from ssg.core import assess, rationalize, soc2, validate
from ssg.sample import APPS


def test_unowned_apps_flagged():
    r = assess(APPS)
    assert {g["app"] for g in r["inventory"]["gaps"] if g["gap"] == "no-owner"} == {"m365", "chat2", "lms"}


def test_sensitive_without_sso_flagged():
    r = assess(APPS)
    assert any(g["app"] == "lms" and g["gap"] == "no-sso" for g in r["inventory"]["gaps"])


def test_duplicate_crm_retired_into_soc2_vendor():
    acts = {a["app"]: a for a in rationalize(validate(APPS))["actions"]}
    assert acts["crm2"]["action"] == "retire" and acts["crm2"]["migrate_to"] == "crm"
    assert acts["mail2"]["migrate_to"] == "mail"


def test_savings_never_exceed_cost():
    r = rationalize(validate(APPS))
    assert 0 < r["savings"] < r["total_cost"]


def test_control_not_credited_without_evidence():
    apps = copy.deepcopy(APPS)
    for a in apps:
        a["evidence"] = []
    s = soc2(validate(apps))
    assert s["credited"] == 0


def test_control_credited_when_clean_and_evidenced():
    apps = copy.deepcopy(APPS)
    for a in apps:
        a["owner"] = a["owner"] or "it"
    s = {c["id"]: c for c in soc2(validate(apps))["controls"]}
    assert s["CC2.1"]["status"] == "evidenced"
    assert s["CC9.2"]["status"] == "gap"


def test_unknown_flow_target_dropped():
    apps = copy.deepcopy(APPS)
    apps[0]["flows"].append("ghost")
    assert "ghost" not in validate(apps)[0]["flows"]


@pytest.mark.parametrize("bad", [[], [{"id": "a"}], [{"id": "a", "name": "A"}, {"id": "a", "name": "B"}]])
def test_invalid_registry(bad):
    with pytest.raises(ValueError):
        validate(bad)


def test_api_round_trip():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    apps = c.get("/api/sample").json()["apps"]
    r = c.post("/api/assess", json={"apps": apps}).json()
    assert r["inventory"]["count"] == len(apps) and r["plan"]
    assert c.post("/api/assess", json={"apps": []}).status_code == 422
