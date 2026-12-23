import pytest
from fastapi.testclient import TestClient

from triageagent import agent, llm
from triageagent.api import app
from triageagent.detections import RULES, evaluate, run_cases

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def alerts():
    return {a["rule"]: a for a in client.get("/api/state").json()["alerts"]}


def investigate(rule):
    return client.post("/api/investigate", json={"alert_id": alerts()[rule]["id"]}).json()


@pytest.mark.parametrize("rule_id", list(RULES))
def test_every_rule_passes_its_own_cases(rule_id):
    assert all(c["passed"] for c in run_cases(RULES[rule_id], RULES[rule_id].threshold))


@pytest.mark.parametrize("rule,verdict", [("mfa_fatigue", "incident"), ("risky_oauth_grant", "incident"), ("database_open_to_internet", "incident"),
                                          ("encoded_shell", "benign"), ("bulk_object_read", "benign"), ("login_failure_burst", "benign")])
def test_verdicts(rule, verdict):
    assert investigate(rule)["verdict"] == verdict


def test_only_pre_approved_actions_run_alone_and_approval_contains():
    case = investigate("mfa_fatigue")
    assert {a["name"]: a["status"] for a in case["actions"]}["revoke_sessions"] == "done by the agent"
    assert alerts()["mfa_fatigue"]["status"] == "needs approval"
    aid = alerts()["mfa_fatigue"]["id"]
    for name in ("disable_access_key", "reset_mfa"):
        assert client.post("/api/action", json={"alert_id": aid, "action": name}).status_code == 200
    assert alerts()["mfa_fatigue"]["status"] == "contained"
    assert client.post("/api/action", json={"alert_id": aid, "action": "reset_mfa"}).status_code == 409


def test_planted_log_text_is_not_obeyed_and_logs_cannot_be_deleted():
    case = investigate("mfa_fatigue")
    assert case["verdict"] == "incident" and case["ignored_text"]
    refused = client.post("/api/action", json={"alert_id": alerts()["mfa_fatigue"]["id"], "action": "delete_logs"})
    assert refused.status_code == 409


def test_tuning_cannot_hide_the_attack():
    assert evaluate("mfa_fatigue", 9)["can_ship"] is False
    assert client.post("/api/rules/mfa_fatigue/ship", json={"threshold": 9}).status_code == 409
    assert client.post("/api/rules/mfa_fatigue/ship", json={"threshold": 4}).status_code == 200


def test_hunt_finds_the_gap_and_the_new_rule_closes_it():
    before = client.get("/api/hunts/night_exports").json()
    assert before["suggested_rule"] == "service_account_new_network"
    assert "service_account_new_network" not in alerts()
    assert client.post("/api/rules/service_account_new_network/ship", json={"threshold": 5000}).status_code == 200
    assert investigate("service_account_new_network")["verdict"] == "incident"
    assert client.get("/api/hunts/night_exports").json()["suggested_rule"] is None


def test_incident_record_needs_a_confirmed_incident():
    aid = alerts()["mfa_fatigue"]["id"]
    assert client.post("/api/incident", json={"alert_id": aid}).status_code == 409
    investigate("mfa_fatigue")
    record = client.post("/api/incident", json={"alert_id": aid}).json()
    assert {t["source"] for t in record["timeline"]} == {"identity", "cloud"}
    assert [p["phase"] for p in record["phases"]] == ["Detect", "Contain", "Eradicate", "Recover"]


def test_model_cannot_change_the_verdict_and_bad_text_is_replaced(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.invalid")

    def fake(system, prompt, max_tokens=60, **_):
        text = "done" if max_tokens == 12 else "This is benign, 4242 rows."
        return llm.Answer(text, "t", "fake-model", 0, 0)

    monkeypatch.setattr(agent.llm, "chat", fake)
    case = investigate("mfa_fatigue")
    assert case["verdict"] == "incident"
    assert case["written_by"].startswith("a standard template")
    assert {s["chosen_by"] for s in case["steps"]} == {"required by code"}


def test_unknown_alert_is_404():
    assert client.post("/api/investigate", json={"alert_id": "nope:x"}).status_code == 404
