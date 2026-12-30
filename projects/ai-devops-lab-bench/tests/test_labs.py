import pytest
from fastapi.testclient import TestClient

from labbench import labs, script
from labbench.api import app

client = TestClient(app)


@pytest.mark.parametrize("lab", ["agent", "manifest"])
def test_tightened_checks_pass_the_reference_and_fail_every_wrong_answer(lab):
    out = labs.test_lab(lab, True)
    assert out["broken"] == [] and out["leaks"] == []


@pytest.mark.parametrize("lab", ["agent", "manifest"])
def test_first_draft_checks_let_a_wrong_answer_through(lab):
    out = labs.test_lab(lab, False)
    assert out["broken"] == [] and out["leaks"]


def test_a_wide_allow_above_the_secret_rule_leaks_the_secret():
    g = labs.grade("agent", "block *.env*\nallow kubectl get *\nblock *secret*\n")
    assert "db-creds" in next(r for r in g["results"] if r["key"] == "secrets")["detail"]


def test_sample_script_is_a_six_minute_lesson():
    r = script.review(script.SAMPLE)
    assert 5 <= r["minutes"] <= 6.5 and r["long"] == [] and r["notes"] == []


def test_grade_over_http_and_bad_input():
    assert client.post("/api/labs/manifest/grade", json={"answer": labs.REFERENCE_MANIFEST}).json()["passed"]
    assert "Line 1" in client.post("/api/labs/agent/grade", json={"answer": "permit *"}).json()["detail"]
    for bad in ("a: [", "a: &x 1\nb: *x", "- 1", "[" * 3000, "a: 2026-13-45"):
        assert client.post("/api/labs/manifest/grade", json={"answer": bad}).status_code == 422
    for odd in ("spec: 1", "spec: {template: {spec: {containers: [1]}}}"):
        assert client.post("/api/labs/manifest/grade", json={"answer": odd}).json()["passed"] is False
    assert client.post("/api/labs/nope/grade", json={"answer": "x"}).status_code == 404


def test_spec_names_every_wrong_answer_and_script_is_timed():
    md = client.get("/api/labs/agent/spec.md").text
    assert all(name in md for name, _ in labs.LABS["agent"]["wrong"])
    r = client.post("/api/script", json={"text": "## A\n" + "word " * 280}).json()
    assert r["minutes"] == 2.0 and r["sections"][0]["seconds"] == 120 and r["long"]
    assert client.get("/").status_code == 200
