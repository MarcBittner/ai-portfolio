"""The web side: one check, one rule change, nothing kept between visitors."""
from fastapi.testclient import TestClient

from releasecheck.api import app

web = TestClient(app)


def decisions(response):
    return {r["key"]: r["decision"] for r in response.json()["releases"]}


def test_health_and_first_screen():
    assert web.get("/health").status_code == 200
    page = web.get("/").text
    assert "Check the three releases" in page and "made up" in page
    start = web.get("/api/start").json()
    assert [c["key"] for c in start["clients"]] == ["claims", "letters", "parts"]


def test_check_then_change_one_rule_and_the_next_visitor_sees_the_default():
    assert decisions(web.post("/api/check", json={}))["claims"] == "stop"
    changed = {"rules": {"claims": {"may_break": 20, "never": None}}}
    assert decisions(web.post("/api/check", json=changed))["claims"] == "release"
    assert decisions(web.post("/api/check", json={}))["claims"] == "stop"


def test_the_count_comes_with_the_check():
    count = web.post("/api/check", json={}).json()["count"]
    assert count["check"]["right"] == 32 and count["average"]["slipped"] == 8


def test_a_rule_that_makes_no_sense_is_refused_in_words():
    for rules in ({"claims": {"may_break": -1, "never": None}}, {"claims": {"may_break": 1, "never": "no such"}},
                  {"nobody": {"may_break": 1, "never": None}}, {"claims": {"may_break": 10**9, "never": None}}):
        response = web.post("/api/check", json={"rules": rules})
        assert response.status_code == 422 and isinstance(response.json()["detail"], str)


def test_a_dead_gateway_does_not_break_the_check(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:1")
    result = web.post("/api/check", json={})
    assert result.status_code == 200
    assert result.json()["stuck"]["writer"] == "rule, the model did not answer"
