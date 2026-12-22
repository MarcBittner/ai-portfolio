import pytest
from fastapi.testclient import TestClient

from cause_finder.analyze import analyze, impact
from cause_finder.api import app
from cause_finder.telemetry import SCENARIOS, generate

client = TestClient(app)


@pytest.mark.parametrize("incident_id", SCENARIOS)
def test_finds_the_injected_cause_on_many_seeds(incident_id):
    sc = SCENARIOS[incident_id]
    for seed in range(25):
        result = analyze(generate(incident_id, seed=seed), sc.service)
        assert result["cause"] == sc.fault, seed
        assert result["alerts"][0]["minute"] >= result["onset"]


@pytest.mark.parametrize("incident_id", SCENARIOS)
def test_healthy_services_raise_nothing(incident_id):
    window = generate(incident_id)
    for service in window.series:
        if service != SCENARIOS[incident_id].service:
            result = analyze(window, service)
            assert result["alerts"] == [] and result["cause"] is None


def test_log_change_is_caught_although_requests_are_healthy():
    result = analyze(generate("log-bill"), "link-api")
    assert [a["rule"] for a in result["alerts"]] == ["Log ingestion over twice normal"]


def test_unrelated_deploy_is_not_blamed_for_load():
    result = analyze(generate("slow-quotes"), "quote-service")
    deploy = next(h for h in result["hypotheses"] if h["id"] == "deploy")
    assert not deploy["supported"]


@pytest.mark.parametrize(
    "incident_id, damage",
    [("transfers-failing", "failed_requests"), ("log-bill", "extra_log_gb"),
     ("slow-quotes", "failed_requests"), ("slow-quotes", "slow_minutes")])
def test_fix_removes_the_damage(incident_id, damage):
    service = SCENARIOS[incident_id].service
    before = impact(generate(incident_id).series[service])
    after = impact(generate(incident_id, fixed=True).series[service])
    assert after[damage] < before[damage] * 0.15


def test_api_walk():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Know what broke" in client.get("/").text
    rows = client.get("/api/incidents").json()["incidents"]
    assert len(rows) == 3
    for row in rows:
        base = f"/api/incidents/{row['id']}"
        detail = client.get(base).json()
        assert "azurerm_monitor_scheduled_query_rules_alert_v2" in (
            detail["fix"]["terraform"])
        assert client.post(f"{base}/replay").status_code == 200
        text = client.get(f"{base}/postmortem").text
        assert "## Ruled out" in text and "## Actions" in text


def test_bad_requests():
    assert client.get("/api/incidents/nope").status_code == 404
    url = "/api/incidents/log-bill/postmortem?price_per_gb=-1"
    assert client.get(url).status_code == 422
