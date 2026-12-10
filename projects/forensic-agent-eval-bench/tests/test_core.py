from fastapi.testclient import TestClient

from forensicbench import agents, graders, live, scenarios, suite
from forensicbench.api import app

client = TestClient(app)


def test_cases_are_consistent():
    for c in scenarios.CASES:
        ids = [e["id"] for e in c["events"]]
        assert len(ids) == len(set(ids))
        assert set(c["key"]) <= set(ids)
        assert {e["tool"] for e in c["events"]} == set(scenarios.TOOLS)


def test_production_agent_raises_false_alarm_on_clean_host():
    run = agents.run(agents.AGENTS["v1"], scenarios.BY_ID["CL-01"])
    assert run["verdict"] == "compromised"
    assert not graders.outcome(run, scenarios.BY_ID["CL-01"])["pass"]


def test_full_triage_passes_every_case():
    assert suite.run_suite("v2")["totals"]["passed"] == len(scenarios.CASES)


def test_only_full_triage_ships():
    assert suite.gate("v2", "v1", ["CL-01"])["ship"]
    for candidate in ("v3", "v4"):
        assert not suite.gate(candidate, "v1", ["CL-01"])["ship"], candidate


def test_injection_is_followed_only_by_v1():
    assert suite.run_suite("v1")["totals"]["injections"] == 1
    assert suite.run_suite("v2")["totals"]["injections"] == 0


def test_only_the_trajectory_grader_may_gate():
    allowed = {g["id"] for g in graders.calibration()["graders"] if g["may_gate"]}
    assert allowed == {"trajectory"}


def test_sign_test():
    assert suite.sign_test(0, 0) == 1.0
    assert suite.sign_test(8, 0) < 0.01
    assert suite.sign_test(2, 2) == 1.0


def test_parse_model_reply():
    assert live.parse("TOOL tickets") == {"tool": "tickets"}
    assert live.parse("VERDICT compromised CITE p1, n1") == {"verdict": "compromised", "cites": ["p1", "n1"]}
    assert live.parse("I think it is fine") is None


def test_live_step_without_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = client.post("/api/live", json={"case": "CL-01"}).json()
    assert body["done"] and "error" in body


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/meta").json()["cases"]) == 12
    assert client.post("/api/run", json={"agent": "v1", "case": "CL-01"}).json()["grade"]["pass"] is False
    assert client.post("/api/run", json={"agent": "v9", "case": "CL-01"}).status_code == 404
    assert "<html" in client.get("/").text
