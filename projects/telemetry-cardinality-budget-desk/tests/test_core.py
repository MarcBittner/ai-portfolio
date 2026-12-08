import pytest
from fastapi.testclient import TestClient

from cardbudget import evaluate, llm, service, slo
from cardbudget import rules as R
from cardbudget.api import app
from cardbudget.fleet import SCENARIOS

SC = SCENARIOS["id-explosion"]
DROP_ID = {"op": "drop_label", "metric": "workflow_completed_total", "label": "workflow_id"}
DROP_STATUS = {"op": "drop_label", "metric": "workflow_completed_total", "label": "status"}


def test_dropping_the_unbounded_label_removes_exactly_its_series():
    before, after = R.measure(SC, []), R.measure(SC, [DROP_ID])
    assert before["series"] - after["series"] == 6000 * 100
    assert after["usd_month"] < before["usd_month"]


def test_gate_blocks_what_an_alert_reads_and_replay_goes_blind():
    out = service.evaluate_rules(SC, [DROP_STATUS])
    assert out["status"] == "blocked"
    assert all(a["blind"] and a["fired_after_min"] is None for a in out["alerts"])


def test_all_burn_rate_alerts_fire_on_the_incident():
    fired = [a["fired_after_min"] for a in slo.replay(SC, [])["alerts"]]
    assert all(f is not None for f in fired) and fired == sorted(fired)


def test_approval_needs_a_name_the_reviewed_hash_and_a_safe_rule():
    h = service.evaluate_rules(SC, [DROP_ID])["hash"]
    with pytest.raises(service.Refused):
        service.decide(SC.id, [DROP_ID], " ", h, "approve")
    with pytest.raises(service.Refused):
        service.decide(SC.id, [DROP_ID], "a", "stale", "approve")
    with pytest.raises(service.Refused):
        service.decide(SC.id, [DROP_STATUS], "a", h, "approve")
    first = service.decide(SC.id, [DROP_ID], "a", h, "approve")
    assert service.decide(SC.id, [DROP_ID], "b", h, "reject")["prev"] == first["entry_hash"]


def test_infeasible_ask_escalates():
    assert "traces and exemplars" in service.planner_proposal("partner-ask")["escalation"]


def test_offline_eval_passes():
    assert evaluate.run()["passed"]


def test_summary_rejects_invented_numbers(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a: llm.Reply("Failures cost 999 dollars.", "fallback", "small model"))
    out = service.summary(SC.id, "v")
    assert out["tier"] == "offline" and "999" not in out["text"]


@pytest.mark.parametrize("raw", [None, [], ["x"], [{"op": "drop_metric", "metric": ["a"]}], [{"op": "hot_days", "days": True}]])
def test_malformed_rules_are_rejected(raw):
    assert service.evaluate_rules(SC, raw)["status"] == "rejected"


def test_api_offline_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    d = c.post("/api/advise", json={"scenario": "id-explosion"}).json()
    assert d["model"]["status"] == "unavailable" and d["planner"]["status"] == "better"
    assert c.post("/api/overview", json={"scenario": "nope"}).status_code == 404
