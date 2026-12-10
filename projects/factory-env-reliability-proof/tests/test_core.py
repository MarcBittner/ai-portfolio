from fastapi.testclient import TestClient

from proof import evaluate, measure, report
from proof.api import app
from proof.world import BY_ID

client = TestClient(app)


def test_eval_all_pass():
    result = evaluate.run()
    assert result["passed"] == result["total"]


def test_maintenance_and_single_probe_are_not_downtime():
    avail = measure.availability(BY_ID["clean"]["events"])
    assert avail["downtime_min"] == 0
    assert [e["counted"] for e in avail["events"]] == [False, False]


def test_budget_boundary():
    def event(minutes):
        return [{"day": 1, "minutes": minutes, "failing_probes": ["us-east", "eu-west"], "what": "x",
                 "announced_maintenance": False}]

    assert measure.availability(event(43))["budget_left_min"] > 0
    over = measure.availability(event(44))
    assert over["budget_left_min"] < 0 and over["pct"] < 99.9


def test_added_outage_turns_availability_red():
    body = client.post("/api/scorecard", json={"month": "failover", "extra_outage_min": 20}).json()
    assert "Availability" in body["missed"]


def test_old_restore_test_is_not_proof():
    body = client.post("/api/scorecard", json={"month": "clean", "restore_test_age_days": 90}).json()
    assert body["not_proven"] == ["Recovery time (RTO)", "Data loss window (RPO)"]


def test_summary_without_model_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    body = client.post("/api/summary", json={"month": "slow-search"}).json()
    assert body["source"] == "code" and "part search" in body["text"]


def test_bad_model_draft_is_held_back(monkeypatch):
    monkeypatch.setattr(report.llm, "ask", lambda *a, **k: {"text": "All promises were met.", "label": "m", "tier": "t"})
    body = client.post("/api/summary", json={"month": "slow-search"}).json()
    assert body["rejected"] == "All promises were met." and body["problems"]


def test_good_model_draft_is_shown(monkeypatch):
    draft = "Availability was 100.0%. Part search and data pipeline freshness missed their targets."
    monkeypatch.setattr(report.llm, "ask", lambda *a, **k: {"text": draft, "label": "m", "tier": "t"})
    assert client.post("/api/summary", json={"month": "slow-search"}).json()["source"] == "model"


def test_bad_input():
    assert client.post("/api/scorecard", json={"month": "nope"}).status_code == 404
    assert client.post("/api/scorecard", json={"month": "clean", "extra_outage_min": -1}).status_code == 422
    assert client.get("/health").status_code == 200
