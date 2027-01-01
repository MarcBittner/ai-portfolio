from fastapi.testclient import TestClient

from releasecheck.app import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Which one do you stop?" in client.get("/").text


def test_one_visitors_rule_does_not_reach_the_next():
    mine = client.post("/api/check", json={"rules": {"parts": {"may_break": 0}}}).json()
    yours = client.post("/api/check", json={}).json()
    assert mine["releases"][2]["decision"] == "stop"
    assert yours["releases"][2]["decision"] == "release"


def test_a_rule_that_makes_no_sense_is_refused():
    for body in ({"rules": {"parts": {"may_break": -1}}}, {"rules": {"parts": {"never": "x"}}},
                 {"rules": {"nobody": {}}}, {"rules": {"parts": {"never": "x" * 5000}}}):
        assert client.post("/api/check", json=body).status_code == 422
