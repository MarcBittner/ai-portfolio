import json

from fastapi.testclient import TestClient

from handoff import fhirreview, plan
from handoff.api import app
from handoff.messages import template

client = TestClient(app)


def codes(stories):
    return [i["code"] for i in plan.check(stories)]


def test_sample_plan_trips_every_rule():
    assert set(codes(plan.STORIES)) == {"phi_vendor", "no_ac", "order", "capacity"}


def test_fixes_reach_a_passing_plan_and_never_hand_phi_to_the_vendor():
    fixed, log = plan.propose_fixes(plan.STORIES)
    assert plan.check(fixed) == [] and log
    assert not [s for s in fixed if s["owner"] == "vendor" and "phi" in s["tags"] and s["sprint"]]


def test_story_without_criteria_is_pulled_and_its_dependants_wait():
    fixed, _ = plan.propose_fixes(plan.STORIES)
    s4 = next(s for s in fixed if s["id"] == "S4")
    assert s4["sprint"] == 0


def test_proposal_does_not_mutate_the_input():
    before = json.dumps(plan.STORIES)
    plan.propose_fixes(plan.STORIES)
    assert json.dumps(plan.STORIES) == before


def test_order_rule_needs_dependency_strictly_earlier():
    s = [dict(plan.STORIES[0], sprint=1), dict(plan.STORIES[1], owner="internal", sprint=1)]
    assert "order" in codes(s)


def test_sample_resource_is_blocked_with_each_defect_named():
    f = fhirreview.review(json.dumps(fhirreview.SAMPLE))
    paths = {x["path"] for x in f if x["level"] == "error"}
    assert {"status", "subject.reference", "effectiveDateTime", "valueQuantity.unit", "note"} <= paths


def test_clean_resource_passes():
    r = {"resourceType": "Observation", "status": "final", "subject": {"reference": "Patient/p-1"},
         "code": {"coding": [{"system": "http://loinc.org", "code": "4548-4"}]}, "effectiveDateTime": "2026-02-13",
         "valueQuantity": {"value": 6.9, "unit": "%", "system": "http://unitsofmeasure.org", "code": "%"}}
    assert fhirreview.review(json.dumps(r)) == []


def test_bad_json_is_reported_not_raised():
    assert fhirreview.review("{nope")[0]["level"] == "error"


def test_message_template_lists_problems():
    assert "BAA" in template(plan.check(plan.STORIES), [])


def test_api_round_trip_without_a_model():
    d = client.get("/api/sample").json()
    assert client.get("/health").status_code == 200
    r = client.post("/api/check", json={"stories": d["stories"]}).json()
    assert not r["ok"]
    fixed = client.post("/api/fix", json={"stories": d["stories"]}).json()
    assert fixed["issues"] == []
    m = client.post("/api/message", json={"stories": d["stories"]}).json()
    assert m["source"] == "rules" and m["text"]
    assert client.post("/api/fhir", json={"resource": json.dumps(d["fhir"])}).json()["blocked"]
