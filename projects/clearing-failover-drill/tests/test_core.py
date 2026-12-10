import pytest
from fastapi.testclient import TestClient

from clearingdrill import agent, budget, change, evaluate, gate, llm
from clearingdrill.api import app
from clearingdrill.world import BY_ID, SCENARIOS

client = TestClient(app)


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_eval_gate_passes():
    assert evaluate.run()["passed"]


def test_outage_scales_before_moving_traffic():
    final = gate.required_steps(BY_ID["region-outage"]["signals"])
    assert final.index("scale_target") < final.index("shift_traffic")


def test_trades_reconcile_before_traffic_reopens():
    final = gate.required_steps(BY_ID["region-outage"]["signals"])
    assert final.index("replay_events") < final.index("reconcile_trades") < final.index("shift_traffic")


def test_data_loss_limit_is_seconds():
    sig = {**BY_ID["region-outage"]["signals"], "aurora_replica_lag_s": 8}
    assert gate.decide(sig) == "degrade"


def test_cross_geography_target_is_refused():
    sig = {**BY_ID["eu-outage"]["signals"], "target": "us-west-2"}
    verdict = gate.review(sig, ["shift_traffic"])
    assert verdict["decision"] == "degrade"
    assert "residency" in verdict["verdicts"][0]["why"]
    assert "residency" in gate.review(sig, [])["blockers"][0]


def test_model_plan_is_used_and_gated(monkeypatch):
    reply = {"text": 'Sure: {"steps": ["delete_old_primary", "shift_traffic"], "reason": "r"}', "tier": "free", "label": "m"}
    monkeypatch.setattr(llm, "ask", lambda *a: reply)
    drill = client.post("/api/drills", json={"scenario": "stale-replica"}).json()
    assert drill["proposal"]["source"] == "model"
    assert [v["allowed"] for v in drill["gate"]["verdicts"]] == [False, False]
    assert "read_only_mode" in drill["gate"]["added"]


def test_budget_arithmetic():
    sig = BY_ID["region-outage"]["signals"]
    row = budget.report(sig, gate.required_steps(sig))[0]
    assert row["budget_min"] == 4.3
    assert row["left_min"] == round(4.32 - row["used_before_min"] - row["drill_min"], 1)


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s["id"])
def test_gated_plan_never_worse_than_doing_nothing(scenario):
    sig = scenario["signals"]
    assert budget.impact_minutes(sig, gate.required_steps(sig)) < budget.impact_minutes(sig, [])


def test_invented_number_is_rejected(monkeypatch):
    sig = BY_ID["region-outage"]["signals"]
    facts = budget.facts(sig, gate.required_steps(sig))
    monkeypatch.setattr(llm, "ask", lambda *a: {"text": "Revenue lost: 40000 dollars in us-east-1.", "tier": "t", "label": "m"})
    out = agent.review(facts)
    assert out["source"] == "template" and out["unknown_numbers"] == ["40000"]


def test_review_without_the_impact_figure_is_rejected(monkeypatch):
    sig = BY_ID["region-outage"]["signals"]
    facts = budget.facts(sig, gate.required_steps(sig))
    monkeypatch.setattr(llm, "ask", lambda *a: {"text": "Data was lost in us-east-1.", "tier": "t", "label": "m"})
    out = agent.review(facts)
    assert out["source"] == "template" and out["rejected"]


def test_template_passes_its_own_number_check():
    for s in SCENARIOS:
        steps = gate.required_steps(s["signals"])
        facts = budget.facts(s["signals"], steps)
        assert agent.unknown_numbers(agent.template_review(facts), {**facts, "n": len(steps)}) == []


def test_change_record_detects_tampering():
    record = []
    change.append(record, "proposed", "a", "x")
    change.append(record, "approved", "b", "y")
    assert change.verify(record)
    record[0]["detail"] = "z"
    assert not change.verify(record)


def test_guided_path():
    drill = client.post("/api/drills", json={"scenario": "region-outage"}).json()
    assert drill["gate"]["decision"] == "failover"
    assert client.post(f"/api/drills/{drill['id']}/review").status_code == 409
    done = client.post(f"/api/drills/{drill['id']}/approval", json={"approver": "lead", "approve": True}).json()
    assert done["status"] == "closed" and done["record_intact"]
    assert client.post(f"/api/drills/{drill['id']}/review").json()["source"] == "template"
    assert client.post(f"/api/drills/{drill['id']}/approval", json={"approver": "lead", "approve": True}).status_code == 409


def test_bad_target():
    assert client.post("/api/drills", json={"scenario": "region-outage", "target": "us-east-1"}).status_code == 422
    assert "terraform/main.tf" in client.get("/api/artifacts").json()
