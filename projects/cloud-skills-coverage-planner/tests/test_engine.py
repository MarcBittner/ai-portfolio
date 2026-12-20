import copy

import pytest
from fastapi.testclient import TestClient

from cscp import engine
from cscp.api import app


def sample():
    return copy.deepcopy(engine.SAMPLE)


def test_uncovered_skill_scores_three_times_criticality():
    d = sample()
    rows = {(r["component"], r["skill"]): r for r in engine.coverage(d)["rows"]}
    r = rows[("on-call", "sre-incident")]
    assert r["state"] == "uncovered" and r["risk"] == 9


def test_single_person_is_flagged_and_two_holders_is_covered():
    d = sample()
    rows = {(r["component"], r["skill"]): r for r in engine.coverage(d)["rows"]}
    assert rows[("eks-prod", "k8s-cluster")]["state"] == "single-person"
    assert rows[("terraform-state", "tf-state")]["state"] == "covered"


def test_plan_lowers_risk_each_step_and_verifies():
    d = sample()
    steps = engine.plan(d)
    v = engine.verify_plan(d, steps)
    assert v["risk_after"] < v["risk_before"]
    assert [s["risk_after"] for s in steps] == sorted((s["risk_after"] for s in steps), reverse=True)


def test_studying_a_cert_halves_the_effort():
    d = {"components": [{"name": "x", "criticality": 3, "iac": True, "alarms": True, "skills": ["aws-cost"]}],
         "team": [{"name": "A", "certs": [], "studying": ["aws-saa"]}, {"name": "B", "certs": [], "studying": []}]}
    first = engine.plan(d)[0]
    assert first["person"] == "A" and first["already_studying"] and first["weeks"] == 4


def test_design_rules_fire():
    rules = {(f["rule"], f["component"]) for f in engine.design_findings(sample()["components"])}
    assert ("DS-HA-001", "orders-db") in rules
    assert ("DS-IAC-001", "release-pipeline") in rules
    assert ("DS-OBS-001", "vpc-core") in rules
    assert ("DS-BND-001", "orders-db") in rules


def test_cheapest_cover_covers_every_gap_skill():
    d = sample()
    need = {g["skill"] for g in engine.coverage(d)["gaps"]}
    got = {s for c in engine.cheapest_cover(d) for s in engine.CERTS[c]["skills"]}
    assert need <= got


def test_fully_covered_team_has_empty_plan():
    d = {"components": [{"name": "x", "iac": True, "alarms": True, "skills": ["aws-cost"]}],
         "team": [{"name": "A", "certs": ["aws-saa"]}, {"name": "B", "certs": ["aws-saa"]}]}
    assert engine.plan(d) == []


@pytest.mark.parametrize("bad", [
    {"components": [{"name": "x", "skills": ["nope"]}], "team": []},
    {"components": [{"name": "x"}, {"name": "x"}], "team": []},
    {"components": [], "team": [{"name": "A", "certs": ["zzz"]}]},
    {"components": [{"name": "x", "criticality": 7}], "team": []},
])
def test_bad_input_is_refused(bad):
    with pytest.raises(ValueError):
        engine.validate(bad)


def test_api_roundtrip():
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    s = c.get("/api/sample").json()
    r = c.post("/api/analyze", json=s)
    assert r.status_code == 200 and r.json()["plan"]
    assert c.post("/api/analyze", json={"components": [{"name": "x", "skills": ["bad"]}], "team": []}).status_code == 422
    assert "Skills Coverage" in c.get("/").text
