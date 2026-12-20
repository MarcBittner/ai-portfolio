from fastapi.testclient import TestClient

from socboard import agent, cost, data, evaluate, reliability, second_opinion
from socboard.api import app

client = TestClient(app)


def test_every_alert_gets_a_verdict_and_confidence():
    for r in evaluate.run_all():
        assert r["verdict"] in ("malicious", "benign")
        assert 0 <= r["confidence"] <= 1


def test_silent_stolen_token_is_closed_wrongly_at_a_low_threshold_and_caught_at_the_default():
    low, default = evaluate.at(0.4), evaluate.at(0.6)
    assert low["missed_threats"] == data.VARIANTS
    assert default["missed_threats"] == 0


def test_higher_threshold_sends_more_alerts_to_people():
    rows = evaluate.sweep()
    assert [r["human_review"] for r in rows] == sorted(r["human_review"] for r in rows)


def test_burn_rate_pages_and_only_the_matching_fix_clears_it():
    assert reliability.evaluate("healthy")["alert"] == "none"
    assert reliability.evaluate("model_slow")["alert"] == "page"
    assert reliability.evaluate("model_slow", "add_workers")["alert"] == "page"
    assert reliability.evaluate("model_slow", "failover_small_model")["alert"] == "none"
    assert reliability.evaluate("queue_backlog", "add_workers")["alert"] == "none"


def test_routing_is_cheaper_than_always_large_and_total_matches_breakdown():
    routed, flat = cost.report(0.6, 1000), cost.report(0.6, 1000, routed=False)
    assert routed["per_investigation"] < flat["per_investigation"]
    assert flat["per_investigation"] == round(sum(flat["breakdown_large"].values()), 5)


def test_second_opinion_parse_rejects_anything_but_a_verdict():
    assert second_opinion.parse('{"verdict": "benign"}') == "benign"
    assert second_opinion.parse('{"verdict": "maybe"}') is None
    assert second_opinion.parse("no json") is None


def test_second_opinion_without_a_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = client.post("/api/second-opinion/A-001").json()
    assert out["answered"] is False


def test_review_needs_a_named_analyst_and_records_overrides():
    assert client.post("/api/review", json={"alert_id": "A-001", "verdict": "benign"}).status_code == 422
    out = client.post("/api/review", json={"alert_id": "A-001", "verdict": "benign", "analyst": "Sam"}).json()
    assert out["entry"]["overridden"] is True
    assert client.post("/api/review", json={"alert_id": "A-001", "verdict": "malicious", "analyst": "Sam"}).json()["entry"]["overridden"] is False


def test_unknown_alert_and_scenario_are_rejected():
    assert client.get("/api/investigate/A-999").status_code == 404
    assert client.post("/api/reliability", json={"scenario": "x"}).status_code == 422


def test_readiness_fails_at_a_threshold_that_closes_threats_and_passes_at_default():
    assert client.post("/api/readiness", json={"threshold": 0.4}).json()["ready"] is False
    assert client.post("/api/readiness", json={"threshold": 0.6}).json()["ready"] is True


def test_health_and_page():
    assert client.get("/health").json()["ok"] is True
    assert "AI-SOC investigation board" in client.get("/").text
    assert agent.decide({"confidence": 0.5}, 0.6) == "human_review"
